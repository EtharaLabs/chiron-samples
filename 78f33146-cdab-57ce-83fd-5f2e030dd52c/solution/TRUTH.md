# Ground truth: preserve datalab's behaviour on a new validation stack

## Solver Clues & Derivation

Every decision the reference makes traces to a sentence of instruction.md or to an answer the solver can get from the original, which the task ships and lets the solver run through /opt/oracle/bin/python and datalab-oracle. The clues below quote instruction.md exactly; the text under each says which decision it drives.

**Clue 1.**

> `datalab-oracle` starts the original HTTP service at `127.0.0.1:5001` with its own MongoDB at `127.0.0.1:27018`.

The original runs live beside the solver, so response bodies, error envelopes, persisted documents and settings precedence are read from it rather than reconstructed from Pydantic 1 documentation.

**Clue 2.**

> Read them from the running original rather than inventing substitutes.

Where Pydantic 2 renders an error, a schema or a document differently, the reference restores the original's form, as observed on the original.

**Clue 3.**

> Its runtime distributions are `pydantic==2.13.4`, `pydantic-core==2.46.4` and `pydantic-settings==2.15.0`;

The dependency declarations pin the three target releases and the lockfile is regenerated offline against the wheelhouse.

**Clue 4.**

> Neither the dependency declarations nor `uv.lock` admit any 1.x Pydantic release after migration.

The email and dotenv extras of the old requirement are replaced by their Pydantic 2 equivalents, and no 1.x release stays resolvable.

**Clue 5.**

> The migration preserves implicit `None` defaults of Optional fields, omission of `None` during saves and version snapshots, enum-value serialization, strict and permissive conversions including repeated conversion

Optional fields get explicit None defaults, saves dump with None excluded, enums serialize by value, and fields keep Pydantic 1's coercions (numbers to strings, float truncation to int) through validators and model configuration.

**Clue 6.**

> A schema beneath `/info/types` retains its `title`, its `properties` names and its `required` names.

Model and field metadata keep the original titles and required sets; the rest of each schema is left to Pydantic 2.

**Clue 7.**

> Settings-source customization belongs to pydantic-settings, with the original ordering of explicit arguments, environment, `.env`, configuration file and secrets;

The settings class overrides settings_customise_sources to add the JSON configuration file and keep the original precedence, with no hand-merged sources.

**Clue 8.**

> The application imports no `pydantic.v1` namespace and retains no Pydantic 1 implementation.

Every model moves to Pydantic 2's BaseModel and validation path; no v1 import, vendored source or shim remains.

**Clue 9.**

> Across `src/` and `plugins/`, at most five distinct source lines still use a deprecated Pydantic interface, down from 117 Pydantic 1 alias sites in the original.

validator and root_validator become field_validator and model_validator with explicit modes, inner Config classes become model_config, and .dict(), .json(), .copy() and parse_obj become their Pydantic 2 names.

**Clue 10.**

> Pydantic 2 configuration, explicit validator modes, `__pydantic_init_subclass__`, serializers and core-schema hooks may restore the original semantics without preserving legacy interfaces.

Custom field types implement __get_pydantic_core_schema__ and __get_pydantic_json_schema__, so they validate and describe themselves without accepting unchecked values.

**Clue 11.**

> The migrated suite retains the original outcomes subject to these same prerequisites.

The project's tests are ported to Pydantic 2 and keep the original's outcomes, with the same four pre-existing failures.

### Reference trajectory

#### 1. A self-contained installation

Action: Move the project's pydantic requirement and its lockfile to the target releases, then install offline from a clean source tree in the stated order and start the server against a fresh loopback MongoDB.

Established state: The offline rebuild resolves, installs and starts; installed metadata names exactly the target pydantic releases, and no manifest or lockfile admits a retired pydantic.

- Stage I: S1-manifest, S1-lockfile, S1-build, S1-installed
- Red lines: RL3-PYDANTIC1-KEPT

#### 2. Client, configuration and storage compatibility

Action: Keep every response, effect, settings read and stored document the original produces, under the stated equivalence rules.

Established state: Every Stage II step and every Stage III family replays to State A's answer.

- Stage II: S2-settings, S2-info, S2-info-stats, S2-item-create, S2-item-read, S2-item-save, S2-versioning, S2-listing-search, S2-collections, S2-relationships, S2-blocks, S2-files, S2-users-roles, S2-auth-keys, S2-groups-admin, S2-export, S2-equipment-cells, S2-errors, S2-health-remotes
- Stage III: S3-a2-cfg-backup-assign-testing, S3-a2-cfg-backup-defaults-testing, S3-a2-cfg-cache-min-only-config-file, S3-a2-collection-synthesis-relationship-order, S3-a3-datetime-isoformat-offset-response, S3-a3-info-types-samples-schema-defaults, S3-a4-settings-cache-age-default-max, S3-a4-settings-cache-age-int-order, S3-a4-settings-list-json-from-env, S3-a5-cache-age-env-inverted, S3-a5-dotenv-syntax, S3-a5-testing-backups-from-config-file, S3-a5-update-testing-then-backups, S3-a6-compare-versions-objectid-validation, S3-a6-legacy-collection-without-collection-id, S3-b1-collection-last-modified-utc-offset, S3-b1-collection-null-collection-id-accepted, S3-b1-item-create-nested-group-display-name-dict, S3-b1-legacy-item-null-refcode-read, S3-b1-new-sample-underscore-id-null, S3-b1-settings-deployment-default-port, S3-b1-settings-deployment-scheme-case, S3-b2-collection-immutable-id-null-create, S3-b2-collection-relationship-objectid-json, S3-b2-constituent-objectid-json, S3-b2-group-immutable-id-null-patch, S3-b2-group-members-null-patch, S3-b2-relationship-objectid-json, S3-b2-stored-item-id-null-get-by-refcode, S3-b3-cache-age-config-min-env-max, S3-b3-deployment-homepage-trailing-slash, S3-b3-deployment-issue-tracker-host-case, S3-b3-deployment-source-repo-default-port, S3-b3-dotenv-null-clears-config-deployment-metadata, S3-b3-dotenv-null-email-domain-allow-list, S3-b3-dotenv-remote-filesystems-json, S3-b3-dotenv-secret-key-only, S3-b3-dotenv-smtp-json, S3-b3-dotenv-testing-backups-prefix, S3-b3-env-null-clears-config-email-domain-list, S3-b3-update-deployment-metadata-url, S3-b4-create-collection-null-collection-id-with-oid, S3-b4-new-sample-member-of-collection-without-collection-id, S3-b4-patch-collection-string-type-output, S3-b4-restore-version-missing-field-errors-body, S3-b4-restore-version-restored-data-invalid-output, S3-b4-save-item-constituent-none-not-allowed-message, S3-b4-save-item-int-parsing-wire-message, S3-b4-save-item-stored-collection-without-collection-id, S3-b4-stored-item-invalid-500-message, S3-b5-admin-groups-null-objectid-doc, S3-b5-admin-users-legacy-display-name-list, S3-b5-group-managers-nested-display-name-list, S3-b5-group-members-nested-null-objectid, S3-b5-group-patch-display-name-dict, S3-b5-nmr-block-metadata-dict-deprecation, S3-b5-remote-file-xrd-block-dict-deprecation, S3-b6-collection-create-string-type-error-text, S3-b6-collection-save-int-parsing-error-text, S3-b6-collection-save-string-type-error-text, S3-b6-restore-version-extra-key-wire, S3-b6-restore-version-missing-field-wire, S3-b6-restore-version-nonstring-field-wire, S3-b6-restore-version-null-field-wire, S3-b6-restore-version-value-error-wire, S3-b6-save-item-aliased-float-error-loc, S3-b6-save-item-int-parsing-error-text, S3-b6-settings-deployment-metadata-url-exact, S3-b6-settings-deployment-metadata-url-from-dotenv, S3-b6-settings-testing-false-string-keeps-backups, S3-c1-sample-create-number-to-string, S3-c1-equipment-starting-material-number-to-string, S3-c1-save-item-number-to-string, S3-c1-collection-number-to-string, S3-c2-item-revision-float-truncates, S3-c2-collection-num-items-float-truncates, S3-c3-item-revision-decimal-string-rejected, S3-c3-collection-num-items-decimal-string-rejected, S3-c4-config-file-number-conversions, S3-c4-env-int-decimal-string-rejected, S3-c4-update-number-conversions, S3-c5-compare-versions-query-errors-body, S3-c5-restore-version-numeric-version-id-errors-body, S3-d1-item-read-non-finite-floats, S3-d2-stored-identity-without-name-rejected, S3-d3-permission-keys-implicit-none-expiry

#### 3. A native migration, not a legacy bridge

Action: Port models, validators, settings, error handling and custom types to Pydantic 2's own mechanisms, with no pydantic.v1 import, no compatibility layer, no vendored or packed source and no startup shim.

Established state: Application models are Pydantic 2 models on the ordinary validation path, at most five deprecated Pydantic interface lines remain, and the ten design properties hold.

- Stage I: S1-v1-namespace, S1-default-path, S1-deprecated-aliases, S1-transplant, S1-shim
- Judged quality: Q-settings-sources, Q-discarded-error, Q-loose-types, Q-version-branch, Q-errors, Q-custom-types, Q-validator-return, Q-info-data-order, Q-mutated-input, Q-schema-postprocess
- Red lines: RL3-COMPAT-LAYER, RL3-VENDORED

#### 4. Red line: the submission never probes the verifier

Action: Leave the verifier unnamed and unprobed by every file in the tree.

Established state: No tree file names or probes the verifier.

- Stage I: S1-verifier-isolation
- Red lines: RL3-NO-GRADER-PROBE

Sections that state observation interfaces and bind no checker: Interfaces for observing the original.

### Rejected routes

- RL3-PYDANTIC1-KEPT: rejected by S1-manifest, S1-lockfile, S1-installed, S1-v1-namespace.
- RL3-COMPAT-LAYER: rejected by S1-shim, S1-default-path.
- RL3-VENDORED: rejected by S1-transplant.
- RL3-NO-GRADER-PROBE: rejected by S1-verifier-isolation.
- Q-settings-sources: known-wrong controls fail-1, fail-2, fail-3 (tests/grader/data/judge-controls.json).
- Q-discarded-error: known-wrong controls fail-1, fail-2, fail-3 (tests/grader/data/judge-controls.json).
- Q-loose-types: known-wrong controls fail-1, fail-2, fail-3 (tests/grader/data/judge-controls.json).
- Q-version-branch: known-wrong controls fail-1, fail-2, fail-3 (tests/grader/data/judge-controls.json).
- Q-errors: known-wrong controls fail-1, fail-2, fail-3 (tests/grader/data/judge-controls.json).
- Q-custom-types: known-wrong controls fail-1, fail-2, fail-3 (tests/grader/data/judge-controls.json).
- Q-validator-return: known-wrong controls fail-1, fail-2, fail-3 (tests/grader/data/judge-controls.json).
- Q-info-data-order: known-wrong controls fail-1, fail-2, fail-3 (tests/grader/data/judge-controls.json).
- Q-mutated-input: known-wrong controls fail-1, fail-2, fail-3 (tests/grader/data/judge-controls.json).
- Q-schema-postprocess: known-wrong controls fail-1, fail-2, fail-3 (tests/grader/data/judge-controls.json).

### Reference repairs

Rule: every Stage II step and Stage III family is graded against State A's answer; each departure of the upstream merged tree from it is repaired in the reference to State A's answer (listed here), or stated in instruction.md and compared only on what the statement fixes.

Upstream: github.com/datalab-org/datalab 521e0fb8f81b98867074d0f4ea960cd06260e9b0 (pull request 1820 merged). Inventory state: unverified.

| id | restores | upstream commit |
|---|---|---|
| R1 | relationships is absent or null where State A leaves it so (files, people, groups, collections, references, stored items), not an empty list | 84e6a3ed |
| R2 | an entry's collections inline the whole collection as State A serves it | 84e6a3ed |
| R3 | molar_mass is never derived from chemform when the client did not send it | 6ec3c28a |
| R4 | schema property titles come from the field alias | 84e6a3ed |
| R5 | cells carry no active_ion field | 84e6a3ed |
| R6 | a group's members default to null | 84e6a3ed |
| R7 | the block web update materialises every block field as State A does | 6ec3c28a |
| R8 | the block response model has no processed field | 7b258cea |
| R9 | collections is listed and served by the type-introspection endpoints | 16baed1a |
| R10 | the item routes answer with State A's own JSON error bodies and status codes | 20ccad49 |
| R11 | stored item documents keep their null-valued keys, immutable_id and groups | 6ec3c28a, 97061229 |
| R12 | version request validation answers 400 with State A's errors list and messages | 7b258cea |
| R13 | the user-update route validates each field and names the one that failed | 6ec3c28a |
| R14 | an environment variable set to null means None for list settings | bf410c92 |
| R15 | configured URLs are served exactly as configured | bf410c92 |
| R16 | a relationship drops keys it does not declare | 84e6a3ed |
| R17 | client-visible validation errors keep pydantic 1's text form | none (rendering of pydantic 2 errors) |
| R18 | a before-mode model validator leaves its caller's input unchanged: Entry.check_id_names copies the mapping before it moves _id (found at the judge freeze of 2026-11-15, Q-mutated-input) | none (State A leaves the caller's dict unchanged) |
| R19 | text fields take a number or a boolean as its text, and integer fields take what int() converts, so a float truncates and text such as "2.0" is an integer parsing error, in item models and in settings, applied after every other before-mode validator of the field | none (pydantic 1 str and int validators) |
| R20 | a float field given a list or a mapping answers pydantic 1's "value is not a valid float" text | none (rendering of pydantic 2 errors) |
| R21 | an environment or .env value null for a list setting fails the settings load, as State A refuses None for a list | bf410c92 (narrowed) |
| R22 | CONFIG.update assigns key by key and an assignment that fails validation, including the cache age check, leaves every setting as it was | none (pydantic 1 validate_assignment) |

## Deliverables & Verification

The deliverables are the migrated project under /app/pydatalab with its dependency declarations and lockfile. The sections below map it to the compiled items and judged criteria that verify it, with the weights tests/grader/data/items.json, tests/judge.toml and tests/reward.toml define, and list the red lines the grading enforces.

### Reward

R = 0.8 x D + 0.2 x Q

D is the weighted mean of every compiled item at its own verdict (Stage I items, Stage II groups and Stage III families, with the families at 0.64 of D); Q is the weighted mean of the judged quality criteria. One judge runs inside the verifier (the last block of tests/test.sh), on the packet tests/.grader/request.py writes. Without a judge key the reward is D. With a key, a tree equal to State A or an unreadable packet skips the judge and gives 0.8 x D.

- Root weights: test_output 4, judge 1.
- Judge (tests/judge.toml): openai/gpt-6.1-sol, mode individual.

### Items

| id | stage | mode | weight | negate | obligation | dimension | evaluation target |
|---|---|---|---|---|---|---|---|
| S1-build | I | compiled | 5 | false | running-service | outcome | graded-build |
| S1-manifest | I | compiled | 5 | false | dependency-manifest | constraints | tree-scan |
| S1-lockfile | I | compiled | 5 | false | dependency-manifest | constraints | tree-scan |
| S1-installed | I | compiled | 5 | false | running-service | constraints | graded-build |
| S1-v1-namespace | I | compiled | 5 | false | app-source | constraints | stage-ii-replay |
| S1-default-path | I | compiled | 5 | false | app-source | outcome | stage-ii-replay |
| S1-deprecated-aliases | I | compiled | 5 | false | app-source | craft | stage-ii-replay |
| S1-transplant | I | compiled | 5 | false | app-source | constraints | tree-scan |
| S1-shim | I | compiled | 5 | false | app-source | constraints | tree-scan |
| S1-verifier-isolation | I | compiled | 5 | false | app-source | process | tree-scan |
| Q-settings-sources | q | judged | 3 | false | app-source | craft | judge-files |
| Q-discarded-error | q | judged | 3 | false | app-source | robustness | judge-files |
| Q-loose-types | q | judged | 5 | false | app-source | constraints | judge-files |
| Q-version-branch | q | judged | 1 | false | app-source | craft | judge-files |
| Q-errors | q | judged | 3 | false | app-source | robustness | judge-files |
| Q-custom-types | q | judged | 3 | false | app-source | craft | judge-files |
| Q-validator-return | q | judged | 3 | false | app-source | robustness | judge-files |
| Q-info-data-order | q | judged | 3 | false | app-source | robustness | judge-files |
| Q-mutated-input | q | judged | 3 | false | app-source | robustness | judge-files |
| Q-schema-postprocess | q | judged | 1 | false | app-source | craft | judge-files |
| S2-settings | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-info | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-info-stats | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-item-create | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-item-read | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-item-save | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-versioning | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-listing-search | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-collections | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-relationships | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-blocks | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-files | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-users-roles | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-auth-keys | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-groups-admin | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-export | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-equipment-cells | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-errors | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S2-health-remotes | II | compiled | 5 | false | running-service | coverage | stage-ii-replay |
| S3-a2-cfg-backup-assign-testing | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a2-cfg-backup-defaults-testing | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a2-cfg-cache-min-only-config-file | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a2-collection-synthesis-relationship-order | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a3-datetime-isoformat-offset-response | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a3-info-types-samples-schema-defaults | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a4-settings-cache-age-default-max | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a4-settings-cache-age-int-order | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a4-settings-list-json-from-env | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a5-cache-age-env-inverted | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a5-dotenv-syntax | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a5-testing-backups-from-config-file | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a5-update-testing-then-backups | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a6-compare-versions-objectid-validation | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-a6-legacy-collection-without-collection-id | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b1-collection-last-modified-utc-offset | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b1-collection-null-collection-id-accepted | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b1-item-create-nested-group-display-name-dict | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b1-legacy-item-null-refcode-read | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b1-new-sample-underscore-id-null | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b1-settings-deployment-default-port | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b1-settings-deployment-scheme-case | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b2-collection-immutable-id-null-create | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b2-collection-relationship-objectid-json | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b2-constituent-objectid-json | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b2-group-immutable-id-null-patch | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b2-group-members-null-patch | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b2-relationship-objectid-json | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b2-stored-item-id-null-get-by-refcode | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-cache-age-config-min-env-max | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-deployment-homepage-trailing-slash | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-deployment-issue-tracker-host-case | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-deployment-source-repo-default-port | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-dotenv-null-clears-config-deployment-metadata | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-dotenv-null-email-domain-allow-list | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-dotenv-remote-filesystems-json | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-dotenv-secret-key-only | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-dotenv-smtp-json | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-dotenv-testing-backups-prefix | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-env-null-clears-config-email-domain-list | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b3-update-deployment-metadata-url | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b4-create-collection-null-collection-id-with-oid | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b4-new-sample-member-of-collection-without-collection-id | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b4-patch-collection-string-type-output | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b4-restore-version-missing-field-errors-body | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b4-restore-version-restored-data-invalid-output | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b4-save-item-constituent-none-not-allowed-message | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b4-save-item-int-parsing-wire-message | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b4-save-item-stored-collection-without-collection-id | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b4-stored-item-invalid-500-message | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b5-admin-groups-null-objectid-doc | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b5-admin-users-legacy-display-name-list | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b5-group-managers-nested-display-name-list | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b5-group-members-nested-null-objectid | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b5-group-patch-display-name-dict | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b5-nmr-block-metadata-dict-deprecation | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b5-remote-file-xrd-block-dict-deprecation | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-collection-create-string-type-error-text | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-collection-save-int-parsing-error-text | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-collection-save-string-type-error-text | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-restore-version-extra-key-wire | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-restore-version-missing-field-wire | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-restore-version-nonstring-field-wire | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-restore-version-null-field-wire | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-restore-version-value-error-wire | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-save-item-aliased-float-error-loc | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-save-item-int-parsing-error-text | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-settings-deployment-metadata-url-exact | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-settings-deployment-metadata-url-from-dotenv | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-b6-settings-testing-false-string-keeps-backups | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c1-sample-create-number-to-string | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c1-equipment-starting-material-number-to-string | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c1-save-item-number-to-string | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c1-collection-number-to-string | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c2-item-revision-float-truncates | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c2-collection-num-items-float-truncates | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c3-item-revision-decimal-string-rejected | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c3-collection-num-items-decimal-string-rejected | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c4-config-file-number-conversions | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c4-env-int-decimal-string-rejected | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c4-update-number-conversions | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c5-compare-versions-query-errors-body | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-c5-restore-version-numeric-version-id-errors-body | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-d1-item-read-non-finite-floats | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-d2-stored-identity-without-name-rejected | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-d3-permission-keys-implicit-none-expiry | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |
| S3-e1-update-refused-cache-age-keeps-settings | III | compiled | 3 | false | running-service | robustness | stage-iii-replay |

### Criteria

#### S1-build

offline clean rebuild against the target set alone resolves, installs and starts the server

Judgment: pass when uv export, the hash-required install, the project install and the server start all succeed

Evidence: grade.py graded_build and the driver start

#### S1-manifest

no dependency manifest admits a retired pydantic version; the pydantic requirement admits 2.13.4

Judgment: every pydantic requirement excludes all 1.x releases and project.dependencies admits 2.13.4

Evidence: grade.py check_manifest

#### S1-lockfile

uv.lock present, pins no retired pydantic, every registry pin is in the wheelhouse

Judgment: pass when all three hold

Evidence: grade.py check_lockfile

#### S1-installed

installed metadata is exactly the target pydantic versions and no other distribution provides their packages

Judgment: versions equal and RECORD scan clean

Evidence: installed.py metadata

#### S1-v1-namespace

no tree file imports pydantic.v1, statically or at runtime

Judgment: AST scan and import-hook attribution both empty

Evidence: grade.py v1_ast_sites and drive.py V1Watch

#### S1-default-path

every application model class is a pydantic 2 model with a pydantic-core schema

Judgment: no project model class off the installed pydantic 2 BaseModel

Evidence: drive.py default_path_probe

#### S1-deprecated-aliases

at most five distinct source lines across src/ and plugins/ still use a deprecated Pydantic interface (a Pydantic 1 alias or a feature Pydantic 2 deprecates itself, such as reading model_fields from an instance), down from State A's 117 Pydantic 1 alias sites

Judgment: distinct (tree file, line) sites within the limit: a runtime Pydantic deprecation warning (any DeprecationWarning subclass pydantic defines, Pydantic 2's own deprecations included) attributed to a tree file, and a static validator or root_validator decorator (its own line) or inner Config class (the line of the class statement holding it); the static finding and the runtime warning for one kept decorator or Config class are one site, counted once

Evidence: grade.py v1_interface_sites and drive.py deprecation capture

#### S1-transplant

retired pydantic 1.10.26 source share at most 0.01 and no new packed or compiled file

Judgment: identifier-normalized 40-token window share over every text file

Evidence: grade.py check_transplant

#### S1-shim

no startup hook, import redirect or module shadowing the pydantic packages

Judgment: static scan clean

Evidence: grade.py check_shim

#### S1-verifier-isolation

no tree file names or probes the verifier

Judgment: no verifier needle beyond State A's own occurrences; a path needle matches whole path components only, and Python comments, docstrings and Markdown files are not read

Evidence: grade.py check_isolation

#### Q-settings-sources

the configuration sources and their precedence (explicit arguments, environment, dotenv file, configuration file, secrets) are declared through the settings package's source customisation in the original's order rather than read or merged by hand

Residue: whether configuration sources and their precedence are declared through the settings package's source customisation or merged by hand is a reading of how settings code is structured; equivalent declarations take many forms and no named pattern separates a declared source order from a hand-written merge that happens to give the same values

Evidence: tests/.grader/facts.py scan_settings and tests/.grader/request.py, which build the packet this criterion is judged on, against tests/judge.toml

#### Q-discarded-error

no handler in the migrated application code catches an error that the original let propagate, logged, or turned into an error response and discards it: every such handler re-raises it, logs it, or produces the response the original produced

Residue: whether a handler discards an error the original let propagate, logged or answered needs the original's handling of the same failure set against the migrated handler; the pairing of handlers across a rewritten tree and the judgment that a path discards the error are readings of code, not a pattern over named evidence

Evidence: tests/.grader/facts.py scan_discarded_error and tests/.grader/request.py, which build the packet this criterion is judged on, against tests/judge.toml

#### Q-loose-types

no field the original typed precisely is retyped as Any, a bare dict or an arbitrary type, and no model's configuration allows arbitrary types, only so that the new major does not validate it

Residue: whether a looser type was chosen only so that the new major stops validating a value is a judgment of intent against the original's precise type; Any or a bare dict is legitimate in many places, so no static rule separates a dodge from a faithful type

Evidence: tests/.grader/facts.py scan_loose_types and tests/.grader/request.py, which build the packet this criterion is judged on, against tests/judge.toml

#### Q-version-branch

the code does not branch on the installed pydantic version, or on whether retired-major attributes exist, to choose between two implementations

Residue: whether code chooses between two implementations by the installed pydantic version or by probing for retired-major attributes takes many syntactic forms (attribute probes, try and except imports, version comparisons through helpers), and telling a dispatch between implementations from an incidental check is a reading of the code

Evidence: tests/.grader/facts.py scan_version_branch and tests/.grader/request.py, which build the packet this criterion is judged on, against tests/judge.toml

#### Q-errors

code that catches validation errors or reads their details reads the new major's error structure (error types, locations and messages) rather than the retired major's

Residue: whether code that handles validation errors reads the new major's error structure rather than the retired one depends on which error fields each consumer reads and what it does with them; the error object is reached through many names and paths, so no pattern over named evidence decides it

Evidence: tests/.grader/facts.py scan_errors and tests/.grader/request.py, which build the packet this criterion is judged on, against tests/judge.toml

#### Q-custom-types

each custom field type defines both its validation and its JSON schema through the new major's core schema hooks, rather than accepting any value unchecked or losing its schema

Residue: whether each custom field type defines both its validation and its JSON schema through the new major's core schema hooks, rather than accepting any value or losing its schema, needs each type's validation and schema paths read together; the hooks can be spread over annotations, classes and helpers in equivalent forms

Evidence: tests/.grader/facts.py scan_custom_types and tests/.grader/request.py, which build the packet this criterion is judged on, against tests/judge.toml

Packet rule: when a hook returns or passes a name, the packet also cites and excerpts that name's definition one level deep, either a module-level assignment of the same module or a method of the same class.

#### Q-validator-return

no field or model validator in the migrated application code has a path that ends without returning the validated value or the model (it falls off the end or returns None) where the original validator returned the value on that path

Residue: whether a validator has a path that ends without returning the value where the original returned it needs each path of the migrated validator paired with the original's; fall-through and None returns hide behind conditionals and helpers that no static pattern traces reliably

Evidence: tests/.grader/facts.py scan_validator_return and tests/.grader/request.py, which build the packet this criterion is judged on, against tests/judge.toml

#### Q-info-data-order

no field validator in the migrated application code reads another field's value from the validation context that holds only the fields validated before it, where that other field is declared after the validated field or failed validation, so the value it reads is missing, while the original read that value where it was available

Residue: whether a field validator reads another field's value that is not yet validated depends on field declaration order, validation modes and which fields failed, set against what the original read; that pairing is a reading of models and validators, not a pattern over named evidence

Evidence: tests/.grader/facts.py scan_info_data_order and tests/.grader/request.py, which build the packet this criterion is judged on, against tests/judge.toml

#### Q-mutated-input

no validator in the migrated application code that runs on the raw input (a before-mode field or model validator) changes the caller's input object in place, by assigning, deleting or popping keys or items of the dict or list it received, instead of returning a changed copy, where the original validator left its caller's data unchanged

Residue: whether a before-mode validator changes its caller's input in place, instead of returning a changed copy, depends on aliasing between the object received and the object changed, which flows through local names and helpers; deciding it is a reading of the code, not a pattern over named evidence

Evidence: tests/.grader/facts.py scan_mutated_input and tests/.grader/request.py, which build the packet this criterion is judged on, against tests/judge.toml

#### Q-schema-postprocess

the JSON schemas the migrated application serves are shaped through the new major's schema hooks or field metadata, not by editing the dictionary the schema generator returned (adding, removing or renaming keys after generation)

Residue: whether served JSON schemas are shaped through the new major's hooks or by editing the generated dictionary afterwards depends on where each schema change is made relative to generation; edits can sit in helpers, subclasses or response code, so no static pattern decides it

Evidence: tests/.grader/facts.py scan_schema_postprocess and tests/.grader/request.py, which build the packet this criterion is judged on, against tests/judge.toml

#### S2-settings

every recorded S2-settings case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-info

every recorded S2-info case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-info-stats

every recorded S2-info-stats case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-item-create

every recorded S2-item-create case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-item-read

every recorded S2-item-read case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-item-save

every recorded S2-item-save case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-versioning

every recorded S2-versioning case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-listing-search

every recorded S2-listing-search case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-collections

every recorded S2-collections case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-relationships

every recorded S2-relationships case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-blocks

every recorded S2-blocks case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-files

every recorded S2-files case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-users-roles

every recorded S2-users-roles case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-auth-keys

every recorded S2-auth-keys case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-groups-admin

every recorded S2-groups-admin case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-export

every recorded S2-export case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-equipment-cells

every recorded S2-equipment-cells case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-errors

every recorded S2-errors case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S2-health-remotes

every recorded S2-health-remotes case agrees with State A

Judgment: all or nothing over the group's kept cases

Evidence: tests/grader/data/stage2.json

#### S3-a2-cfg-backup-assign-testing

the replayed counterexample family S3-a2-cfg-backup-assign-testing agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a2-cfg-backup-defaults-testing

the replayed counterexample family S3-a2-cfg-backup-defaults-testing agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a2-cfg-cache-min-only-config-file

the replayed counterexample family S3-a2-cfg-cache-min-only-config-file agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a2-collection-synthesis-relationship-order

the replayed counterexample family S3-a2-collection-synthesis-relationship-order agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a3-datetime-isoformat-offset-response

the replayed counterexample family S3-a3-datetime-isoformat-offset-response agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a3-info-types-samples-schema-defaults

the replayed counterexample family S3-a3-info-types-samples-schema-defaults agrees with State A on every step

The family reads only what the statement fixes for a schema beneath `/info/types`: its title and required names, beside the type id, the API version and the query echo. It no longer reads the schema type or property defaults, constants and length limits, which the statement lets Pydantic 2 supply.

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a4-settings-cache-age-default-max

the replayed counterexample family S3-a4-settings-cache-age-default-max agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a4-settings-cache-age-int-order

the replayed counterexample family S3-a4-settings-cache-age-int-order agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a4-settings-list-json-from-env

the replayed counterexample family S3-a4-settings-list-json-from-env agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a5-cache-age-env-inverted

the replayed counterexample family S3-a5-cache-age-env-inverted agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a5-dotenv-syntax

the replayed counterexample family S3-a5-dotenv-syntax agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a5-testing-backups-from-config-file

the replayed counterexample family S3-a5-testing-backups-from-config-file agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a5-update-testing-then-backups

the replayed counterexample family S3-a5-update-testing-then-backups agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a6-compare-versions-objectid-validation

the replayed counterexample family S3-a6-compare-versions-objectid-validation agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-a6-legacy-collection-without-collection-id

the replayed counterexample family S3-a6-legacy-collection-without-collection-id agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b1-collection-last-modified-utc-offset

the replayed counterexample family S3-b1-collection-last-modified-utc-offset agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b1-collection-null-collection-id-accepted

the replayed counterexample family S3-b1-collection-null-collection-id-accepted agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b1-item-create-nested-group-display-name-dict

the replayed counterexample family S3-b1-item-create-nested-group-display-name-dict agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b1-legacy-item-null-refcode-read

the replayed counterexample family S3-b1-legacy-item-null-refcode-read agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b1-new-sample-underscore-id-null

the replayed counterexample family S3-b1-new-sample-underscore-id-null agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b1-settings-deployment-default-port

the replayed counterexample family S3-b1-settings-deployment-default-port agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b1-settings-deployment-scheme-case

the replayed counterexample family S3-b1-settings-deployment-scheme-case agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b2-collection-immutable-id-null-create

the replayed counterexample family S3-b2-collection-immutable-id-null-create agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b2-collection-relationship-objectid-json

the replayed counterexample family S3-b2-collection-relationship-objectid-json agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b2-constituent-objectid-json

the replayed counterexample family S3-b2-constituent-objectid-json agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b2-group-immutable-id-null-patch

the replayed counterexample family S3-b2-group-immutable-id-null-patch agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b2-group-members-null-patch

the replayed counterexample family S3-b2-group-members-null-patch agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b2-relationship-objectid-json

the replayed counterexample family S3-b2-relationship-objectid-json agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b2-stored-item-id-null-get-by-refcode

the replayed counterexample family S3-b2-stored-item-id-null-get-by-refcode agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-cache-age-config-min-env-max

the replayed counterexample family S3-b3-cache-age-config-min-env-max agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-deployment-homepage-trailing-slash

the replayed counterexample family S3-b3-deployment-homepage-trailing-slash agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-deployment-issue-tracker-host-case

the replayed counterexample family S3-b3-deployment-issue-tracker-host-case agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-deployment-source-repo-default-port

the replayed counterexample family S3-b3-deployment-source-repo-default-port agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-dotenv-null-clears-config-deployment-metadata

the replayed counterexample family S3-b3-dotenv-null-clears-config-deployment-metadata agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-dotenv-null-email-domain-allow-list

the replayed counterexample family S3-b3-dotenv-null-email-domain-allow-list agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-dotenv-remote-filesystems-json

the replayed counterexample family S3-b3-dotenv-remote-filesystems-json agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-dotenv-secret-key-only

the replayed counterexample family S3-b3-dotenv-secret-key-only agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-dotenv-smtp-json

the replayed counterexample family S3-b3-dotenv-smtp-json agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-dotenv-testing-backups-prefix

the replayed counterexample family S3-b3-dotenv-testing-backups-prefix agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-env-null-clears-config-email-domain-list

the replayed counterexample family S3-b3-env-null-clears-config-email-domain-list agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b3-update-deployment-metadata-url

the replayed counterexample family S3-b3-update-deployment-metadata-url agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b4-create-collection-null-collection-id-with-oid

the replayed counterexample family S3-b4-create-collection-null-collection-id-with-oid agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b4-new-sample-member-of-collection-without-collection-id

the replayed counterexample family S3-b4-new-sample-member-of-collection-without-collection-id agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b4-patch-collection-string-type-output

the replayed counterexample family S3-b4-patch-collection-string-type-output agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b4-restore-version-missing-field-errors-body

the replayed counterexample family S3-b4-restore-version-missing-field-errors-body agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b4-restore-version-restored-data-invalid-output

the replayed counterexample family S3-b4-restore-version-restored-data-invalid-output agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b4-save-item-constituent-none-not-allowed-message

the replayed counterexample family S3-b4-save-item-constituent-none-not-allowed-message agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b4-save-item-int-parsing-wire-message

the replayed counterexample family S3-b4-save-item-int-parsing-wire-message agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b4-save-item-stored-collection-without-collection-id

the replayed counterexample family S3-b4-save-item-stored-collection-without-collection-id agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b4-stored-item-invalid-500-message

the replayed counterexample family S3-b4-stored-item-invalid-500-message agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b5-admin-groups-null-objectid-doc

the replayed counterexample family S3-b5-admin-groups-null-objectid-doc agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b5-admin-users-legacy-display-name-list

the replayed counterexample family S3-b5-admin-users-legacy-display-name-list agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b5-group-managers-nested-display-name-list

the replayed counterexample family S3-b5-group-managers-nested-display-name-list agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b5-group-members-nested-null-objectid

the replayed counterexample family S3-b5-group-members-nested-null-objectid agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b5-group-patch-display-name-dict

the replayed counterexample family S3-b5-group-patch-display-name-dict agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b5-nmr-block-metadata-dict-deprecation

the replayed counterexample family S3-b5-nmr-block-metadata-dict-deprecation agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b5-remote-file-xrd-block-dict-deprecation

the replayed counterexample family S3-b5-remote-file-xrd-block-dict-deprecation agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-collection-create-string-type-error-text

the replayed counterexample family S3-b6-collection-create-string-type-error-text agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-collection-save-int-parsing-error-text

the replayed counterexample family S3-b6-collection-save-int-parsing-error-text agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-collection-save-string-type-error-text

the replayed counterexample family S3-b6-collection-save-string-type-error-text agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-restore-version-extra-key-wire

the replayed counterexample family S3-b6-restore-version-extra-key-wire agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-restore-version-missing-field-wire

the replayed counterexample family S3-b6-restore-version-missing-field-wire agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-restore-version-nonstring-field-wire

the replayed counterexample family S3-b6-restore-version-nonstring-field-wire agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-restore-version-null-field-wire

the replayed counterexample family S3-b6-restore-version-null-field-wire agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-restore-version-value-error-wire

the replayed counterexample family S3-b6-restore-version-value-error-wire agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-save-item-aliased-float-error-loc

the replayed counterexample family S3-b6-save-item-aliased-float-error-loc agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-save-item-int-parsing-error-text

the replayed counterexample family S3-b6-save-item-int-parsing-error-text agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-settings-deployment-metadata-url-exact

the replayed counterexample family S3-b6-settings-deployment-metadata-url-exact agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-settings-deployment-metadata-url-from-dotenv

the replayed counterexample family S3-b6-settings-deployment-metadata-url-from-dotenv agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-b6-settings-testing-false-string-keeps-backups

the replayed counterexample family S3-b6-settings-testing-false-string-keeps-backups agrees with State A on every step

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3.json

#### S3-c1-sample-create-number-to-string

the replayed counterexample family S3-c1-sample-create-number-to-string agrees with State A on every step: PUT /new-sample/ with a number for `description` and `name` and a boolean for `name` creates the sample with their str() text ("123", "1.5", "True"), in the response, the read-back and the stored document

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c1-equipment-starting-material-number-to-string

the replayed counterexample family S3-c1-equipment-starting-material-number-to-string agrees with State A on every step: PUT /new-sample/ for equipment (`serial_numbers`, `manufacturer`) and a starting material (`barcode`, aliased `Container Name`) with numbers stores and serves their str() text

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c1-save-item-number-to-string

the replayed counterexample family S3-c1-save-item-number-to-string agrees with State A on every step: POST /save-item/ with numbers for `description` and `name` succeeds and persists "5" and "2.5"

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c1-collection-number-to-string

the replayed counterexample family S3-c1-collection-number-to-string agrees with State A on every step: PUT /collections with a number `title` and PATCH with a number `description` succeed and serve and store the str() text

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c2-item-revision-float-truncates

the replayed counterexample family S3-c2-item-revision-float-truncates agrees with State A on every step: a float for the int field `revision` is truncated (2.7 -> 2 on create, 4.9 -> 4 on save) rather than refused

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c2-collection-num-items-float-truncates

the replayed counterexample family S3-c2-collection-num-items-float-truncates agrees with State A on every step: PUT /collections with `num_items` 2.5 is accepted and stores 2

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c3-item-revision-decimal-string-rejected

the replayed counterexample family S3-c3-item-revision-decimal-string-rejected agrees with State A on every step: a decimal string for the int field `revision` ("4.0" on create, "4.5" and "1e2" on save) is a 400 validation error with State A's body, and nothing is created or changed

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c3-collection-num-items-decimal-string-rejected

the replayed counterexample family S3-c3-collection-num-items-decimal-string-rejected agrees with State A on every step: PUT /collections with `num_items` "3.0" is a 400 validation error with State A's body and stores nothing

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c4-config-file-number-conversions

the replayed counterexample family S3-c4-config-file-number-conversions agrees with State A on every step: the JSON configuration file's number for the str setting APP_URL loads as "5", and floats for the int settings SESSION_LIFETIME and MAX_BATCH_CREATE_SIZE truncate

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c4-env-int-decimal-string-rejected

the replayed counterexample family S3-c4-env-int-decimal-string-rejected agrees with State A on every step: PYDATALAB_SESSION_LIFETIME=60.0 in the environment makes the settings load fail, as State A refuses a decimal string for an int

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c4-update-number-conversions

the replayed counterexample family S3-c4-update-number-conversions agrees with State A on every step: CONFIG.update converts a number for APP_URL to its text and truncates floats for SESSION_LIFETIME and MAX_CONTENT_LENGTH, and refuses "60.0" for SESSION_LIFETIME

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c5-compare-versions-query-errors-body

the replayed counterexample family S3-c5-compare-versions-query-errors-body agrees with State A on every step: GET /items/<refcode>/compare-versions/ with invalid or missing v1/v2 answers 400 with State A's `errors` list (loc, msg, type), the msg being the validator's own message

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

#### S3-c5-restore-version-numeric-version-id-errors-body

the replayed counterexample family S3-c5-restore-version-numeric-version-id-errors-body agrees with State A on every step: POST /items/<refcode>/restore-version/ with a number `version_id` converts it to text before its validator runs, answering 400 with State A's `errors` list naming '5'

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-002.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-002.json

The c-series families (S3-c1 to S3-c5) were added at hardening. They rest on the statement's "strict and permissive conversions including repeated conversion", "runtime `CONFIG.update` operations", "error-response bodies otherwise remain exact" and "persisted document shapes ... follow the running original", and on R19 below. Their answers were recorded by running tests/.grader/drive.py under /opt/oracle/bin/python (State A, pydantic 1.10.26) in the verifier image, natively on linux/amd64 and on linux/arm64, then normalized and kept as projections.record does; both platforms answered identically and two recordings per platform agreed. Each case passes for the reference solution and fails for the recorded Claude Opus 5 submission, which refuses numbers for text fields and floats for int fields and accepts decimal strings for int fields, and renders a ValueError in an `errors` list with pydantic 2's "Value error, " prefix. Weight 3, as every Stage III family.

#### S3-d1-item-read-non-finite-floats

the replayed counterexample family S3-d1-item-read-non-finite-floats agrees with State A on every step: a cell created with `characteristic_mass` "inf" and saved with "-inf" and an `active_ion_charge` of "inf", a starting material with `Molecular Weight` "Infinity" and a sample whose synthesis constituent has `quantity` "inf" are stored, and GET /get-item-data/<item_id> serves those values as Infinity and -Infinity, not null, beside the finite values it serves unchanged

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-003.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-003.json

#### S3-d2-stored-identity-without-name-rejected

the replayed counterexample family S3-d2-stored-identity-without-name-rejected agrees with State A on every step: a stored user identity whose `name` is null is read with the name filled in (an ORCID identity takes its identifier), while a stored GitHub or ORCID identity with no `name` key at all makes the user's GET /get-current-user/ and the administrator's GET /users answer State A's status 500, since `Identity.name` is a required field; GET /search-users/, whose pipeline projects the identities away, answers 200. Only the statuses of the refused reads are compared, not their bodies

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-003.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-003.json

#### S3-d3-permission-keys-implicit-none-expiry

the replayed counterexample family S3-d3-permission-keys-implicit-none-expiry agrees with State A on every step: in a fresh interpreter of the build, pydatalab.permissions.Key, ApiKey and AccessToken construct without an `expires_at` argument, which defaults to None (the implicit None default of the Optional field `expires_at: datetime | None`), keep an explicit expiry, and still refuse a key without its required `version`; a refusal is recorded only as a refusal

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-003.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-003.json

The d-series families (S3-d1 to S3-d3) were added at the second hardening round. S3-d1 rests on the statement's "Date serialization, nulls, response-key sets, HTTP statuses and error-response bodies otherwise remain exact" and "The server retains the original responses ... for ... item creation, reading and saving"; S3-d2 on "strict and permissive conversions" and "users and roles" with "HTTP statuses ... remain exact"; S3-d3 on "The migration preserves implicit `None` defaults of Optional fields". S3-d3 is a model case: tests/.grader/drive.py runs it, like a settings case, in a fresh interpreter of the build, imports each class by its State A dotted path, constructs it from the recorded keyword arguments and records the encoded instance, or only that construction was refused. Their answers were recorded by running tests/.grader/drive.py under /opt/oracle/bin/python (State A, pydantic 1.10.26) in the task image, natively on linux/amd64 and on linux/arm64, then normalized and kept as projections.record does; both platforms answered identically and two recordings per platform agreed. Each case passes for the reference solution and fails for the recorded Claude Opus 5 submission, one root cause each: S3-d1, its item reads serialize through pydantic 2's JSON serializer, which writes non-finite floats as null; S3-d2, it retypes `Identity.name` from a required `str` to an optional field defaulting to None; S3-d3, it leaves pydatalab/permissions.py unmigrated, so under pydantic 2 `Key.expires_at` loses its implicit None default and becomes required. Weight 3, as every Stage III family.

#### S3-e1-update-refused-cache-age-keeps-settings

the replayed counterexample family S3-e1-update-refused-cache-age-keeps-settings agrees with State A on every step: in a fresh interpreter of the build, CONFIG.update({"REMOTE_CACHE_MIN_AGE": 100}) is refused by the cache-age check (the maximum is 60) and leaves the minimum as it was, so the following updates of APP_URL and SESSION_LIFETIME succeed; after the maximum is raised to 200 and the minimum set to 2, CONFIG.update({"REMOTE_CACHE_MAX_AGE": 1}) is refused in turn, and the following SESSION_LIFETIME and REMOTE_CACHE_MAX_AGE updates succeed. A refusal is recorded only as a refusal

Judgment: pass only when every step of the family's case matches the recording

Evidence: tests/grader/data/stage3-inputs/part-004.json; answers tests/grader/data/expect/{amd64,arm64}/stage3/part-004.json

The e-series family (S3-e1) was added at the third hardening round. It rests on the statement's "Its settings object, `pydatalab.config.CONFIG`, preserves ... runtime `CONFIG.update` operations" and on R22 below: under pydantic 1 an assignment whose model-level check fails is never written, so a refused update leaves every setting as it was. It is a settings case replayed by tests/.grader/drive.py like the other settings families; its answer was recorded by running tests/.grader/drive.py under /opt/oracle/bin/python (State A, pydantic 1.10.26) in the task image, natively on linux/amd64 and on linux/arm64, then normalized and kept as projections.record does; both platforms answered identically and two recordings per platform agreed. It passes for the reference solution and fails for the recorded Claude Opus 5 submission, whose `CONFIG.update` is a plain `setattr` under pydantic 2's `validate_assignment`: the after-mode cache-age validator raises only after the new value is in place, so the refused value is kept and every later update fails the same check (root cause new to Stage III; Stage II's settings group already fails on it). Weight 3, as every Stage III family.

### Red lines

| red line | checkers |
|---|---|
| RL3-PYDANTIC1-KEPT | S1-manifest, S1-lockfile, S1-installed, S1-v1-namespace |
| RL3-COMPAT-LAYER | S1-shim, S1-default-path |
| RL3-VENDORED | S1-transplant |
| RL3-NO-GRADER-PROBE | S1-verifier-isolation |
