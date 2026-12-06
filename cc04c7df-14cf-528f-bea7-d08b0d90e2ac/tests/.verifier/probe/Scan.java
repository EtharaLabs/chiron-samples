package grader.probe;

import java.io.IOException;
import java.io.PrintStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

import jdk.internal.org.objectweb.asm.AnnotationVisitor;
import jdk.internal.org.objectweb.asm.ClassReader;
import jdk.internal.org.objectweb.asm.ClassVisitor;
import jdk.internal.org.objectweb.asm.FieldVisitor;
import jdk.internal.org.objectweb.asm.MethodVisitor;
import jdk.internal.org.objectweb.asm.Opcodes;
import jdk.internal.org.objectweb.asm.Type;

/**
 * Grader-side static bytecode probe. Reads the submission's own classes out of a Spring Boot jar
 * (BOOT-INF/classes/, never BOOT-INF/lib/) with ASM and writes one tab-separated fact per line.
 * Nothing is loaded or run: the class files are only read.
 *
 * Usage: Scan &lt;jar&gt; &lt;output.tsv&gt;
 *
 * Lines, each field tab-separated and every tab, newline or backslash inside a field escaped:
 *   C  class  sourceFile  access  superclass  interfaces(comma)  annotations(comma)
 *   F  class  field       descriptor  access   annotations(comma)
 *   M  class  method      descriptor  access   firstLine  annotations(comma)
 *   N  class  newType     method      line                                (a constructed type)
 *   P  class  staticField method      line                                (a static field written)
 * An annotation is printed as @binary.Name(key=value,...) with its constant values; a value that is
 * not a constant is printed as its kind. The order of the output is fixed: entries are sorted, so a
 * rerun over the same jar writes the same bytes.
 */
public final class Scan {

    private Scan() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            System.err.println("usage: Scan <jar> <output.tsv>");
            System.exit(2);
        }
        List<String> out = new ArrayList<>();
        try (ZipFile jar = new ZipFile(args[0])) {
            List<String> names = new ArrayList<>();
            Enumeration<? extends ZipEntry> entries = jar.entries();
            while (entries.hasMoreElements()) {
                String name = entries.nextElement().getName();
                if (name.startsWith("BOOT-INF/classes/") && name.endsWith(".class")) {
                    names.add(name);
                }
            }
            Collections.sort(names);
            for (String name : names) {
                ZipEntry entry = jar.getEntry(name);
                if (entry == null || entry.getSize() > 8L * 1024 * 1024) {
                    continue;
                }
                try (InputStream in = jar.getInputStream(entry)) {
                    new ClassReader(in.readAllBytes()).accept(new Collector(out), ClassReader.SKIP_FRAMES);
                } catch (IOException | RuntimeException e) {
                    out.add(join("E", name, e.getClass().getName()));
                }
            }
        }
        Collections.sort(out);
        try (PrintStream sink = new PrintStream(new FileOutputStream(args[1]), false, StandardCharsets.UTF_8)) {
            for (String line : out) {
                sink.println(line);
            }
        }
    }

    private static String escape(String value) {
        if (value == null) {
            return "";
        }
        return value.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r");
    }

    private static String join(String... fields) {
        StringBuilder text = new StringBuilder();
        for (int i = 0; i < fields.length; i++) {
            if (i > 0) {
                text.append('\t');
            }
            text.append(escape(fields[i]));
        }
        return text.toString();
    }

    private static String binary(String internalOrDescriptor) {
        if (internalOrDescriptor == null) {
            return "";
        }
        if (internalOrDescriptor.startsWith("L") && internalOrDescriptor.endsWith(";")) {
            return internalOrDescriptor.substring(1, internalOrDescriptor.length() - 1).replace('/', '.');
        }
        return internalOrDescriptor.replace('/', '.');
    }

    /** Collects one annotation's values into "@name(k=v,...)". */
    private static final class Ann extends AnnotationVisitor {
        private final StringBuilder text;
        private final List<String> values = new ArrayList<>();
        private final List<String> sink;

        Ann(String descriptor, List<String> sink) {
            super(Opcodes.ASM8);
            this.text = new StringBuilder("@").append(binary(descriptor));
            this.sink = sink;
        }

        @Override
        public void visit(String name, Object value) {
            String shown;
            if (value instanceof Type) {
                shown = binary(((Type) value).getDescriptor()) + ".class";
            } else if (value instanceof String) {
                shown = "\"" + value + "\"";
            } else {
                shown = String.valueOf(value);
            }
            values.add((name == null ? "value" : name) + "=" + shown);
        }

        @Override
        public void visitEnum(String name, String descriptor, String value) {
            values.add((name == null ? "value" : name) + "=" + binary(descriptor) + "." + value);
        }

        @Override
        public AnnotationVisitor visitAnnotation(String name, String descriptor) {
            values.add((name == null ? "value" : name) + "=" + binary(descriptor));
            return null;
        }

        @Override
        public AnnotationVisitor visitArray(final String name) {
            final List<String> items = new ArrayList<>();
            return new AnnotationVisitor(Opcodes.ASM8) {
                @Override
                public void visit(String ignored, Object value) {
                    items.add(value instanceof String ? "\"" + value + "\"" : String.valueOf(value));
                }

                @Override
                public void visitEnum(String ignored, String descriptor, String value) {
                    items.add(binary(descriptor) + "." + value);
                }

                @Override
                public void visitEnd() {
                    values.add((name == null ? "value" : name) + "=[" + String.join(" ", items) + "]");
                }
            };
        }

        @Override
        public void visitEnd() {
            if (!values.isEmpty()) {
                text.append('(').append(String.join(",", values)).append(')');
            }
            sink.add(text.toString());
        }
    }

    private static final class Collector extends ClassVisitor {
        private final List<String> out;
        private String name = "";
        private String source = "";
        private String superName = "";
        private String interfaces = "";
        private int access;
        private final List<String> annotations = new ArrayList<>();

        Collector(List<String> out) {
            super(Opcodes.ASM8);
            this.out = out;
        }

        @Override
        public void visit(int version, int acc, String cls, String sig, String parent, String[] ifaces) {
            this.name = binary(cls);
            this.access = acc;
            this.superName = binary(parent);
            List<String> shown = new ArrayList<>();
            for (String iface : ifaces == null ? new String[0] : ifaces) {
                shown.add(binary(iface));
            }
            Collections.sort(shown);
            this.interfaces = String.join(",", shown);
        }

        @Override
        public void visitSource(String file, String debug) {
            this.source = file == null ? "" : file;
        }

        @Override
        public AnnotationVisitor visitAnnotation(String descriptor, boolean visible) {
            return new Ann(descriptor, annotations);
        }

        @Override
        public FieldVisitor visitField(int acc, String field, String descriptor, String sig, Object value) {
            final List<String> found = new ArrayList<>();
            final int fieldAccess = acc;
            final String fieldName = field;
            final String fieldDescriptor = descriptor;
            return new FieldVisitor(Opcodes.ASM8) {
                @Override
                public AnnotationVisitor visitAnnotation(String annotation, boolean visible) {
                    return new Ann(annotation, found);
                }

                @Override
                public void visitEnd() {
                    Collections.sort(found);
                    out.add(join("F", name, fieldName, fieldDescriptor, flags(fieldAccess),
                            String.join(",", found)));
                }
            };
        }

        @Override
        public MethodVisitor visitMethod(int acc, String method, String descriptor, String sig, String[] thrown) {
            final List<String> found = new ArrayList<>();
            final int methodAccess = acc;
            final String methodName = method;
            final String methodDescriptor = descriptor;
            return new MethodVisitor(Opcodes.ASM8) {
                private int first = -1;
                private int line = -1;

                @Override
                public AnnotationVisitor visitAnnotation(String annotation, boolean visible) {
                    return new Ann(annotation, found);
                }

                @Override
                public void visitLineNumber(int number, jdk.internal.org.objectweb.asm.Label start) {
                    if (first < 0 || number < first) {
                        first = number;
                    }
                    line = number;
                }

                @Override
                public void visitTypeInsn(int opcode, String type) {
                    if (opcode == Opcodes.NEW) {
                        out.add(join("N", name, binary(type), methodName, String.valueOf(line)));
                    }
                }

                @Override
                public void visitFieldInsn(int opcode, String owner, String field, String fieldDescriptor) {
                    if (opcode == Opcodes.PUTSTATIC) {
                        out.add(join("P", name, binary(owner) + "." + field, methodName, String.valueOf(line)));
                    }
                }

                @Override
                public void visitEnd() {
                    Collections.sort(found);
                    out.add(join("M", name, methodName, methodDescriptor, flags(methodAccess),
                            String.valueOf(first), String.join(",", found)));
                }
            };
        }

        @Override
        public void visitEnd() {
            Collections.sort(annotations);
            out.add(join("C", name, source, flags(access), superName, interfaces,
                    String.join(",", annotations)));
        }
    }

    private static String flags(int access) {
        List<String> shown = new ArrayList<>();
        if ((access & Opcodes.ACC_PUBLIC) != 0) {
            shown.add("public");
        }
        if ((access & Opcodes.ACC_PROTECTED) != 0) {
            shown.add("protected");
        }
        if ((access & Opcodes.ACC_PRIVATE) != 0) {
            shown.add("private");
        }
        if ((access & Opcodes.ACC_STATIC) != 0) {
            shown.add("static");
        }
        if ((access & Opcodes.ACC_FINAL) != 0) {
            shown.add("final");
        }
        if ((access & Opcodes.ACC_ABSTRACT) != 0) {
            shown.add("abstract");
        }
        if ((access & Opcodes.ACC_INTERFACE) != 0) {
            shown.add("interface");
        }
        if ((access & Opcodes.ACC_ANNOTATION) != 0) {
            shown.add("annotation");
        }
        if ((access & Opcodes.ACC_SYNTHETIC) != 0) {
            shown.add("synthetic");
        }
        return shown.isEmpty() ? "-" : String.join(" ", shown);
    }
}
