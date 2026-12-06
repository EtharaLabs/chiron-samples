#!/usr/bin/env python3
"""Run retained unit tests (default) or testsuite against the live application (--integration).
Usage: python3 scripts/verify.py /path/to/writable/target-repository [--integration]
"""
from pathlib import Path
import subprocess,sys,os
root=Path(__file__).resolve().parent.parent
repo=Path(sys.argv[1]).resolve()
jdk=Path(os.environ.get('JAVA_HOME','/opt/jdk-17'))/'bin'
integration='--integration' in sys.argv
sources=list((root/('testsuite/src/test/java' if integration else 'src/test/java')).rglob('*.java'))
# Exact test dependencies, never scan a home directory or use a second repository.
coords=['org/junit/jupiter/junit-jupiter-api/5.8.2','org/junit/platform/junit-platform-commons/1.8.2','org/opentest4j/opentest4j/1.2.0','org/apiguardian/apiguardian-api/1.1.2','org/assertj/assertj-core/3.22.0']
jars=[str(p) for c in coords for p in (repo/c).glob('*.jar')]
# Production dependency jars are already packaged and can be extracted without resolving anything.
import zipfile
out=root/'target/verification';out.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(root/'target/folding-stats.jar') as jar:
 for name in jar.namelist():
  if name.startswith('BOOT-INF/lib/') and name.endswith('.jar'):
   p=out/Path(name).name;p.write_bytes(jar.read(name));jars.append(str(p))
cp=os.pathsep.join([str(root/'target/classes'),str(out),*jars])
subprocess.run([str(jdk/'javac'),'-cp',cp,'-d',str(out),str(root/'scripts/TestRunner.java'),*map(str,sources)],check=True)
names=[str(p.relative_to(root/('testsuite/src/test/java' if integration else 'src/test/java'))).replace('/','.').removesuffix('.java') for p in sources if p.name.endswith('Test.java')]
subprocess.run([str(jdk/'java'),'-cp',cp,'TestRunner',*names],check=True)
