import java.lang.reflect.*;
import java.util.*;
import org.junit.jupiter.api.*;
/** Runs the repository's simple lifecycle-based tests without an unavailable Maven provider. */
public class TestRunner {
    static void call(Method m,Object instance) throws Throwable {
        m.setAccessible(true);
        try { m.invoke(Modifier.isStatic(m.getModifiers()) ? null : instance); }
        catch (InvocationTargetException e) { throw e.getCause(); }
    }
    static void lifecycle(Class<?> cls,Object instance,Class<? extends java.lang.annotation.Annotation> annotation) throws Throwable {
        for(Method m:cls.getDeclaredMethods()) if(m.isAnnotationPresent(annotation)) call(m,instance);
    }
    public static void main(String[] names) throws Throwable {
        int count=0,failed=0;
        for(String name:names) {
            Class<?> cls=Class.forName(name);
            Constructor<?> constructor=cls.getDeclaredConstructor(); constructor.setAccessible(true);
            lifecycle(cls,null,BeforeAll.class);
            List<Method> tests=new ArrayList<>();
            for(Method m:cls.getDeclaredMethods()) if(m.isAnnotationPresent(Test.class)) tests.add(m);
            tests.sort(Comparator.comparingInt(m -> m.isAnnotationPresent(Order.class) ? m.getAnnotation(Order.class).value() : Integer.MAX_VALUE));
            for(Method m:tests) {
                Object instance=constructor.newInstance();
                try { lifecycle(cls,instance,BeforeEach.class); call(m,instance); count++; }
                catch(Throwable e) { failed++; System.err.println(name+"."+m.getName()+": "+e); e.printStackTrace(); }
                finally { lifecycle(cls,instance,AfterEach.class); }
            }
            lifecycle(cls,null,AfterAll.class);
        }
        System.out.println(count+" passed; "+failed+" failed");
        if(failed>0) System.exit(1);
    }
}
