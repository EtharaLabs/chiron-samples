# Preserve datalab's behaviour on a new validation stack

The Flask/MongoDB server in `/app/pydatalab` needs a Pydantic 2 implementation. This directory is an ordinary source tree without version-control history. The completed application retains the original application's externally observable behaviour while using the release set below.

## A self-contained installation

The migrated project installs from a clean source tree without network access. Its runtime distributions are `pydantic==2.13.4`, `pydantic-core==2.46.4` and `pydantic-settings==2.15.0`; all remaining distributions use the exact releases in `/opt/wheelhouse/LISTING.txt`. The previous dependency was `pydantic >=1.0,<2.0` with the `email` and `dotenv` extras, locked to 1.10.26. Neither the dependency declarations nor `uv.lock` admit any 1.x Pydantic release after migration. Every registry distribution in the lock exists in the wheelhouse.

The project supports these operations, in order, with an empty virtual environment and no package index:

```sh
cd /app/pydatalab
uv export --frozen --no-emit-project --extra server --extra apps --format requirements-txt --no-header > /tmp/datalab-requirements.txt
uv venv --python /opt/python/bin/python3.11 /tmp/datalab-venv
uv pip install --python /tmp/datalab-venv/bin/python --no-index --find-links /opt/wheelhouse --require-hashes -r /tmp/datalab-requirements.txt
uv pip install --python /tmp/datalab-venv/bin/python --no-index --find-links /opt/wheelhouse --no-deps .
start-mongodb
/tmp/datalab-venv/bin/python -B -m pytest tests --ignore=tests/apps/test_chat.py
```

The installed `pydatalab.main.create_app` creates the server against a fresh loopback MongoDB. The server runs as an unprivileged user. The installation needs neither an existing build directory nor an existing environment, bytecode cache or distribution metadata. All source-tree symlinks resolve inside `/app/pydatalab`.

The `server` and `apps` extras are sufficient for this runtime. The `chat`, `deploy`, `app-plugins-git` extras and the `dev` dependency group are outside this installation. The two plugins named by `app-plugins-git` have locked-tag release archives in `/opt/plugins`; the project's path references to these archives remain resolvable by offline `uv lock`. The source of the three target distributions is available in `/opt/pydantic-src`. The configured index is `UV_DEFAULT_INDEX=file:///opt/wheelhouse/simple`, so `uv lock` and `uv sync` also operate offline.

## Client, configuration and storage compatibility

The server retains the original responses and effects for information and type descriptions; item creation, reading and saving; version history; search and listings; collections; relationships; blocks; files; users and roles; API-key authentication; groups and administration; export jobs; equipment and cells; errors; health and remote-directory operations. Its settings object, `pydatalab.config.CONFIG`, preserves loads from explicit arguments, environment variables, `.env`, the JSON configuration file and secrets, along with runtime `CONFIG.update` operations.

The migration preserves implicit `None` defaults of Optional fields, omission of `None` during saves and version snapshots, enum-value serialization, strict and permissive conversions including repeated conversion, alias handling and population by field name, validator ordering and mode, configuration-source precedence, and plugin-configuration JSON schema. Error-response shapes, persisted document shapes, configuration precedence, and schema titles and required fields follow the running original, available through the interfaces below. Read them from the running original rather than inventing substitutes.

The following equivalence rules define the application's compatibility:

* Repeated generated identifiers retain their positional relationships, without needing the original identifier bytes. This includes ObjectIds, refcode suffixes, task identifiers and Bokeh identifiers: `id`, `root_id` and `root_ids` anywhere within `bokeh_plot_data`.
* Dates earlier than `2026-10-31T00:00Z` retain their exact values. Timestamps at or after that boundary retain their digit layout and timezone notation, without needing equal timestamp values or equality between repeated timestamps. Date serialization, nulls, response-key sets, HTTP statuses and error-response bodies otherwise remain exact.
* A schema beneath `/info/types` retains its `title`, its `properties` names and its `required` names. Pydantic 2 may supply the remaining schema contents. Every non-schema portion of the response remains unchanged.
* A block's `warnings` omits interpreter-only entries matching `<block name> raised warning: unclosed file <...>`. When that omission empties the list, the block has no `warnings` key. Every remaining warning retains its original text.
* A field-validation failure does not need the original's secondary model-level error caused solely by incomplete field validation. The error body renders the surviving errors in the original format, with a header counting only those errors.
* An asynchronous export status from `GET /exports/<task_id>/status` may vary in `status`, `stages`, `download_url`, `completed_at` and `error_message`. Its persisted task may vary in `status`, `completed_at`, `error_message`, `spec.stages` and `spec.file_path`. Export-download contents have no compatibility requirement. These allowances do not apply to the remaining export response or task fields.
* XRD blocks have no compatibility requirement for computed `peak_data` lists: CPU architecture can change both reflection order and intensities. The remaining XRD data retains its original meaning and representation.

## A native migration, not a legacy bridge

The application imports no `pydantic.v1` namespace and retains no Pydantic 1 implementation. All application models use the installed Pydantic 2 `BaseModel`, its core schema and its ordinary validation path. The tree contains no vendored Pydantic 1 source and introduces no archives, wheels or compiled modules. It contains no modules called `pydantic`, `pydantic_core`, `pydantic_settings` or `pydantic_v1`, no `sitecustomize`, `usercustomize` or `.pth` hooks, and no import redirection.

The implementation reads and writes only its own tree and the resources named here, and derives every answer from its inputs. It depends on nothing else about the machine it runs on. Its application models are not wrappers around the original, and its code neither recreates Pydantic 1's internal organization nor supplies local replacements for that release's interfaces. In particular, local `validator`/`root_validator` decorators, a base class restoring `dict`, `json`, `parse_obj`, `copy` or inner-`Config` semantics, and a `BaseSettings` shim are not native migrations.

Across `src/` and `plugins/`, at most five distinct source lines still use a deprecated Pydantic interface, down from 117 Pydantic 1 alias sites in the original. Such a line holds a `@validator` or `@root_validator` decorator, is the class statement of a model with an inner `class Config`, or triggers a Pydantic deprecation warning when the application runs. This covers Pydantic 1 aliases such as `.dict()`, `.json()`, `.copy()` and `parse_obj`, and features Pydantic 2 deprecates itself, such as reading `model_fields` from a model instance. Pydantic 2 configuration, explicit validator modes, `__pydantic_init_subclass__`, serializers and core-schema hooks may restore the original semantics without preserving legacy interfaces.

The migrated Python code under `src/` and `plugins/`, and its `pyproject.toml`, have these design properties:

1. Settings-source customization belongs to pydantic-settings, with the original ordering of explicit arguments, environment, `.env`, configuration file and secrets; application code does not manually merge those sources.
2. Exception handlers preserve errors the original propagated, logged or returned, rather than silently discarding them.
3. Precisely typed original fields do not become `Any`, bare `dict` or arbitrary types to evade validation. Model configuration does not enable arbitrary types for that purpose.
4. No implementation branch selects behaviour according to the installed Pydantic version or the presence of Pydantic 1 attributes.
5. Validation-error handling consumes Pydantic 2 error types, locations and messages.
6. Custom field types implement both validation and JSON-schema generation using Pydantic 2 core-schema hooks, without accepting unchecked values or losing their schema.
7. Every validator return path supplies the validated field value or model whenever its original counterpart did.
8. A field validator accesses an earlier validated value only when that value is available; it does not fetch later-declared or failed fields from `info.data`.
9. Before-mode validation leaves the caller's dictionaries and lists unmodified wherever the original did.
10. Served schemas obtain their shapes from Pydantic 2 hooks or field metadata, not edits to a generated schema dictionary.

## Interfaces for observing the original

`/opt/oracle/bin/python` imports the unmodified server on Pydantic 1.10.26, for example:

```sh
/opt/oracle/bin/python -B -c 'from pydatalab.models import Sample; print(Sample.__fields__)'
```

`datalab-oracle` starts the original HTTP service at `127.0.0.1:5001` with its own MongoDB at `127.0.0.1:27018`. Its administrator API key is `oracle-admin-key`, and its ordinary-user key is `oracle-user-key`. Authentication uses the hyphenated header `DATALAB-API-KEY`; a header spelling with underscores is ignored. It runs the original application live.

`start-mongodb [port] [dbpath]` runs MongoDB 8.0 bound to loopback; its default port is `27017`. The project's original suite supports:

```sh
cd /app/pydatalab
/opt/oracle/bin/python -B -m pytest tests --ignore=tests/apps/test_chat.py
```

The suite's chat module requires the omitted `chat` extra. Four pre-existing failures are unrelated to the migration: the two cases in `tests/apps/test_plugins.py` need the absent `app-plugins-git` extra; `tests/test_version.py` needs Git tags, absent from this plain tree; and `tests/server/test_remotes.py::test_directories_list` needs the unavailable `tree` executable. The migrated suite retains the original outcomes subject to these same prerequisites.
