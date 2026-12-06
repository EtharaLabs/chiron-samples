# folding-stats

A JDK 17 application packaged as one Spring Boot 2.6.3 executable jar. Spring MVC handles the HTTP API under `http://localhost:8080/folding`; Spring manages services, asynchronous parsing, startup initialization and UTC schedules. PostgreSQL remains the data store.

## Offline build

Use Maven 3.8.6 and JDK 17, and a **writable copy** of the target dependency repository:

```sh
cp -a /opt/m2/target /tmp/folding-m2
JAVA_HOME=/opt/jdk-17 /opt/maven/bin/mvn -o \
  -s /opt/m2/settings-offline.xml -Dmaven.repo.local=/tmp/folding-m2 package
```

The executable is `target/folding-stats.jar`. Its entry point is `me.zodac.folding.FoldingApplication`. No previous build outputs are needed. The ordinary jar preserved by Maven during repackaging has suffix `.jar.original` and is not executable.

## Run

Create the database using `docker/postgres/scripts/init/*.sql`. Set the same application environment as before, for example:

```sh
export DEPLOYED_DATABASE=postgresql
export JDBC_CONNECTION_URL=jdbc:postgresql://127.0.0.1:5432/folding_db
export JDBC_CONNECTION_USER=folding_user
export JDBC_CONNECTION_PASSWORD=shroot
export JDBC_CONNECTION_DRIVER=org.postgresql.Driver
java -jar /absolute/path/to/folding-stats.jar
```

No working-directory configuration file or server installation is needed. The server uses port 8080 and context `/folding`. Configuration of Spring itself is packaged in the jar; external Spring configuration files and command-line properties are disabled.

The application continues to read its existing environment variables:

| Variable | Default when unset |
| --- | --- |
| `DEPLOYED_DATABASE` | Required; use `postgresql` |
| `JDBC_CONNECTION_URL`, `JDBC_CONNECTION_USER`, `JDBC_CONNECTION_PASSWORD`, `JDBC_CONNECTION_DRIVER` | Required database configuration |
| `LARS_URL_ROOT` | `https://folding.lar.systems` |
| `STATS_URL_ROOT` | `https://api2.foldingathome.org` |
| `REDIRECT_URL` | `https://etf.axihub.ca/` |
| `ENABLE_STATS_SCHEDULED_PARSING` | `false` |
| `STATS_PARSING_SCHEDULE_HOUR` | `*` |
| `STATS_PARSING_SCHEDULE_MINUTE` | `55` |
| `STATS_PARSING_SCHEDULE_SECOND` | `0` |
| `STATS_PARSING_SCHEDULE_FIRST_DAY_OF_MONTH` | `3` |
| `STATS_PARSING_SCHEDULE_LAST_DAY_OF_MONTH` | `31` |
| `ENABLE_STATS_MONTHLY_RESET` | `false` |
| `ENABLE_MONTHLY_RESULT_STORAGE` | `false` |
| `ENABLE_LARS_HARDWARE_UPDATE` | `false` |

Category limits and all other application environment parsing remain in the original framework-neutral utility/model sources. Schedules are process-local and are recreated for each start. No persistent timer state is stored. The beginning-of-month reset runs at 00:15 UTC; end-of-month actions run at 23:57 UTC. The actual date/time comes from the system clock.

## Verification

The provided offline dependency set has JUnit API libraries, but no Maven Surefire JUnit provider. Maven compiles the unit tests; run them explicitly using the included runner:

```sh
python3 scripts/verify.py /tmp/folding-m2
```

The retained live API suite can be run against a started application and the external service stand-ins:

```sh
python3 scripts/verify.py /tmp/folding-m2 --integration
```

The integration tests modify the database. Their defaults use the application on port 8080, external stand-ins on port 8081, PostgreSQL on port 5432, and redirect URL `http://frontend.example`. The tests retain their original assertions and fixtures, with connection addresses exposed as system properties in `testsuite/src/test/java/me/zodac/folding/test/util`.

The clean offline build was verified on JDK 17. Verification results: 162 unit tests and 222 live API tests passed. A separate comparison of 60 HTTP requests matched statuses, headers and bodies against the reference, excluding volatile Date/connection headers and the numeric cache lifetime:

```sh
python3 scripts/compare.py http://localhost:8081/folding http://localhost:8080/folding
```

## Behavioral limits

The retained API suite covers normal operations, validation, authorization, statistics, history, offsets, resets and external-service failures. Full equivalence for every possible HTTP input is not established. In particular, unexpected exceptions use Spring exception responses rather than reproducing the original server's HTML stack-trace pages; malformed JSON diagnostics cover common shapes but are not exhaustive. Extended timer expressions and embedded-server path parsing also require further differential testing.
