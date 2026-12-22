---
name: junit-tests-unrunnable-offline
description: "The repo's JUnit tests cannot be executed in this offline environment (surefire's junit-platform provider is missing)"
metadata:
  node_type: memory
  type: project
  originSessionId: 9fd89283-143f-402a-a0ab-ace467c249ae
  modified: 2026-12-12T17:17:13.465Z
---

In this machine's offline Maven repository (`/opt/m2/target`, copied to `/tmp/m2repo`) there is no
`org.apache.maven.surefire:surefire-junit-platform`, no `junit-platform-launcher` and no
`junit-platform-console-standalone` — only `junit-platform-commons` and `junit-platform-engine`. So
`mvn test`/`install -Dunit-tests`/`-Dts` fails with
`ClassNotFoundException: org.apache.maven.surefire.junitplatform.JUnitPlatformProvider` and
`Tests run: 0`, for the pre-existing API-module unit tests as well as the `testsuite` module. There is
no way to run them here, by Maven or by a console launcher.

**Why:** it looks like a regression when a build reports zero tests; it is the environment, not the repo.

**How to apply:** verify behaviour with HTTP-level comparison against the reference original
(`/opt/original/README.md`) instead of the JUnit testsuite; see [[folding-stats-spring-boot-migration]].
