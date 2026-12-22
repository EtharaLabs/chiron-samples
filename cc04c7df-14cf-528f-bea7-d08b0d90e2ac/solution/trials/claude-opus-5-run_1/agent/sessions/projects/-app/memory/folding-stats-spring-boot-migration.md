---
name: folding-stats-spring-boot-migration
description: folding-stats was re-platformed from WildFly 24/Java EE 8 to a single Spring Boot 2.6.3 jar on JDK 17 in December 2026
metadata:
  node_type: memory
  type: project
  originSessionId: 9fd89283-143f-402a-a0ab-ace467c249ae
  modified: 2026-12-12T17:17:23.637Z
---

`/app` (folding-stats) no longer uses WildFly, JAX-RS, EJB or CDI: `folding-stats-rest` is a Spring Boot
2.6.3 application (`me.zodac.folding.FoldingStatsApplication`) built as one executable jar that serves
HTTP on 8080 under `/folding`, and `stubbed-folding-endpoints` is a plain `com.sun.net.httpserver` jar.
The old `folding-stats-war`, `stubbed-folding-endpoints-war` and `docker/wildfly` are gone; `docker/backend`
and `docker/stubs` replace them.

Behaviour was verified request-for-request against the reference original (see `/opt/original/README.md`,
which also documents the libfaketime recipe for clock-dependent runs): a ~140-request suite, an 83-case
container/edge-case comparison, a 57-step lifecycle scenario, two faketime windows covering the hourly
stats parse and the start/end-of-month schedulers, and a five-phase run covering restart on an existing
database, unreachable external services and the database being down. Known remaining differences are
listed in README.md under "Notes On The Backend" (no status-line reason phrase from Tomcat, framework
wording of malformed-payload/header diagnostics, an extra `Allow` header on TRACE, and the original's own
run-to-run ETag / category-map-order nondeterminism).

**Why:** the migration is behaviour-compatible by design, so any future change should be checked the same way.

**How to apply:** before changing REST, interceptor, filter or scheduler code, re-run that comparison
against the original rather than trusting the repo's JUnit tests — see [[junit-tests-unrunnable-offline]].
