# Move folding-stats from WildFly and Java EE 8 to one Spring Boot jar

`/app` holds folding-stats, a Java 11 multi-module Maven repository. Today it ships as a web archive for WildFly 24 under the Java EE 8 web profile (JAX-RS, EJB singletons and timers, CDI), serves a REST API below `/folding` on top of PostgreSQL, calls two external services, and takes its configuration from environment variables. Re-platform it onto Spring Boot 2.6.3 so that it runs as one executable jar on JDK 17 and behaves, request for request, exactly as it does today. You may change anything in `/app`; the repository as you leave it there is the deliverable.

## What is installed

The machine has no network.

- `/opt/m2/target` is the target dependency set: a local Maven repository with Spring Boot 2.6.3, the libraries the application already uses, and the Maven plugins needed to build. Whatever it lacks is unavailable. The only retired-stack files in it are build tooling that Maven itself loads (`javax.enterprise:cdi-api:1.0`, `javax.inject:javax.inject:1` and the `org.jboss.weld` parent poms they inherit).
- `/opt/m2/original` resolves the original build on JDK 11. Use it only to build and run the original.
- Maven 3.8.6 is in `/opt/maven`, JDK 17 in `/opt/jdk-17`, JDK 11 in `/opt/jdk-11`, and PostgreSQL 16 is installed. `/opt/m2/settings-offline.xml` holds offline Maven settings; build against a writable copy of a set, not the set itself.
- The original runs beside you as a reference. `/opt/original/README.md` explains how to create its database, start it on WildFly 24 with stand-ins for both external services, choose its environment and clock, and run the repository's own `testsuite` module against a live server.

## What the result must be

**Build.** Maven 3.8.6's `package` phase at the root of the repository, run offline on JDK 17, builds it from the target set alone and produces exactly one Spring Boot executable jar whose manifest names a `Start-Class`. The build uses only the repository's sources: it relies on no build output, archive, class file, log, IDE or version-control state checked into the tree, on nothing in a home directory, and on no Maven repository other than the target set. It needs no privileges and no environment setting of its own, and it finishes in the time a project of this size normally takes.

**Run.** `java -jar` on JDK 17 starts the jar from any working directory, with no argument and no file beside it, as an ordinary user. It is ready to serve in the usual start-up time of a Spring Boot application of this size and writes nothing outside its working directory and the system temporary directory. It serves HTTP on port 8080 under the context path `/folding`, as WildFly serves the original, and works against a database created from the repository's `docker/postgres/scripts/init/*.sql` with the admin login `root` / `shroot` and the read-only login `root2` / `shroot2`.

**Configuration.** It reads the same environment variables as the original, with the same defaults when one is unset and the same interpretation of every value. It reads them at start-up; its scheduled work follows the configuration of the current start, and nothing it scheduled outlives a restart.

**Time.** It takes the current date and time from the system clock, as the original does, and every answer or scheduled job that depends on them depends on them the same way.

## Same answers

With the same database, environment, external services and clock, every HTTP request to the migrated application gets the answer the original gives: the same status, headers and body. That holds for the whole API and for every input, and it covers what happens over time as well: scheduled and background work, failures of the external services, and restarts on an existing database.

Answers that WildFly and RESTEasy produce rather than the application's code belong to that behaviour too, for example to request bodies that are missing, empty or not the JSON expected, to requests no endpoint accepts, and to unhandled errors. Every request the original's application receives, whatever its method, headers, content type, path or query string, reaches the migrated application and gets the same answer; the embedded server rejects nothing the original accepts.

## A native Spring Boot application

Remove the Java EE / WildFly stack completely: the Java EE and Jakarta EE APIs, JAX-RS, EJB, CDI, the `javax.inject` / `jakarta.inject` API, RESTEasy, Jersey, Weld, WildFly and JBoss modules. None of them may remain in a `pom.xml`, build script, container file or source file, or in the dependency graph the build resolves, and no WildFly or Java EE deployment descriptor (`beans.xml`, `standalone.xml`, `jboss-web.xml`, `ejb-jar.xml`, `standalone.conf`, `jboss-deployment-structure.xml`) stays in the tree. A retired name in a comment or in documentation is harmless, and a module that never used the retired stack may stay as it is.

- No source of a retired framework, copied, vendored or rewritten under another name, and no compiled class or archive of the original application stays in the tree.
- Nothing hands a request to the original implementation or imitates the retired programming model: no bridge, adapter, compatibility layer, embedded container, child process or proxy, and no home-made `@Path`, `@GET` or `@Stateless` lookalike dispatched by reflection. Spring MVC's own `org.springframework.web.servlet.DispatcherServlet` itself, not a subclass of it, dispatches every request, and the jar's `Start-Class` is the application's entry point.
- At run time the application listens only on its HTTP port, connects only to its database and the two external services, starts no other process and loads classes only from its own jar. What it does depends only on its requests, configuration, database, external services and clock; it does not look for, read or react to anything else on the machine.
- Spring takes over the container's work. Spring's container creates and connects every component the Java EE container managed; Spring MVC's request mapping picks the handler for each request; Spring's JSON message conversion reads request bodies; Spring's exception handling (`@ExceptionHandler` methods or a `@ControllerAdvice`), Spring Boot's own error handling and the embedded server's error reporting produce error answers, and the project declares no `HandlerExceptionResolver` of its own (no class implementing or extending one, no `new` one, no method or variable declared as one); Spring's scheduling, asynchronous execution and application lifecycle run the timers, the background statistics parsing and the start-up cache warm-up and state initialisation. Authentication and roles, system-state checks and cross-origin headers each apply in one place for all requests, and no shared component carries data from one request into the next.

Code written in Spring's own terms to do what the original did is the work asked for. Framework-neutral code the original already had may stay.
