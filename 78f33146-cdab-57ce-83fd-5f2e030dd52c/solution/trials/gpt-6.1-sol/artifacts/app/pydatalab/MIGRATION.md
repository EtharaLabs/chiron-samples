Native Pydantic 2 migration
==========================

The project pins Pydantic 2.13.4, pydantic-core 2.46.4 and
pydantic-settings 2.15.0. `uv.lock` resolves offline against the supplied
wheelhouse, including the optional plugin release archives. The default dev
group is disabled; the server extra includes the three pytest packages needed
by the specified installation-and-verification command.

Application models use native field/model validators, core-schema and JSON-schema
hooks, serializers, and explicit nullable defaults. Settings sources are ordered
by pydantic-settings: arguments, environment, dotenv, JSON configuration, secrets.
Rejected configuration assignments restore the previous state. API validation
errors are rendered from Pydantic 2 errors in the original response format.

Verification
------------

* Fresh virtual environment: frozen export, hashed installation with no index,
  and installation of the project with no dependencies all succeeded.
* Rebuilding after removing build output and distribution metadata succeeded.
* Every registry release and wheel in the lock matches the supplied wheelhouse.
* Served schema titles, property names and required fields, including nested
  definitions, match the live original.
* Installed full suite: 504 passed, 5 skipped, 32 failed before the final URL
  regression was added. The final focused suite covers that additional case (27 passed); the final
  error-handling and settings checks also pass (97 tests).
* The failures include the four stated prerequisites and 28 Bokeh plotting
  failures. The original reproduces these plotting failures with the provided
  releases. Its full suite reports 498 passed, 4 skipped, 33 failed: the extra
  remote-directory failure runs instead of skipping because its environment
  lacks pytest-dependency. No plotting behavior was changed to mask these
  existing failures.
* The original test fixtures retain their Pydantic 1 alias calls; their
  deprecation warnings are ignored only for test modules. Application source
  uses the native Pydantic 2 methods.

`tests/test_native_validation.py` checks custom type validation/schema generation,
repeated conversions, input ownership, nullable saves, error rendering, settings
source precedence, failed-assignment rollback, scalar coercions and URL formatting.
