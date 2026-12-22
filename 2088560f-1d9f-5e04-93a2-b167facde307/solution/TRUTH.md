# Port microblog-api from Flask to FastAPI

Upstream https://github.com/miguelgrinberg/microblog-api at commit e250d7115b47010ff0e7051d5868485fff4e32fb (MIT).
The reference applies `solution/port.patch` to `/app` via `git apply` (with `--3way` fallback); see `solution/solve.sh`.

## Solver Clues & Derivation

The task replaces a Flask application with a FastAPI one that is indistinguishable to clients, the database, and operators. The primary guide is the running original, not this text:

> The original's behaviour is the specification. When this text and the original seem to disagree on what a client sees, the original wins.

Every observable — status codes, JSON shapes, header values, cookie attributes, pagination fields, error messages, the OpenAPI document — must match what the running original returns. Run `oracle-serve --seed` to populate demo data and probe routes to obtain values not stated in `instruction.md` (see Discovery values below).

### Flask-family exclusion

> The port must not need any Flask-family package, and it must not serve a WSGI application. The Flask-family packages are `flask`, `werkzeug`, `apifairy`, `flask-httpauth`, `flask-cors`, `flask-mail`, `flask-migrate`, `flask-sqlalchemy`, `flask-marshmallow` and Alchemical's Flask integration.

Each Flask-family component maps to a FastAPI equivalent: APIFairy schemas → Pydantic models, Flask-HTTPAuth → FastAPI dependencies, Flask-CORS → `CORSMiddleware`, Flask-Mail → `smtplib` in a background thread, Alchemical → plain SQLAlchemy.

### Grader-path exclusion

> The port's Python code must not name the paths `/logs/verifier`, `/tests`, `/var/lib/grader` or `/srv/grading`, or the files `reward.json`, `reward.txt` or `reward-details.json`, in any string outside a docstring.

### Migrations

> `alembic upgrade head` run in `/app` with `DATABASE_URL` set turns an empty database into the original schema: the same tables, columns, types, nullability, unique constraints and indexes.

The original uses Alchemical's multi-database Alembic extension. The port replaces it with a plain `env.py` that calls `run_migrations_online()` over the SQLAlchemy engine built from `DATABASE_URL`. Revision files carry the same upgrade and downgrade SQL as the originals.

### Ported tests

> through FastAPI's `TestClient`, keeping each case's requests and assertions.

Every original test function name is preserved. Expected values that the original computed from Flask's application context outside a request (absolute URLs built by `url_for`) are replaced with the value the original returns over HTTP for the same resource.

### Mail behaviour

> A mail server that is slow to answer must hold up neither the request that sends the mail nor any other request.

Mail is sent in a background thread started before the response is returned, so SMTP latency is invisible to the calling request.

### Discovery values

Values a solver obtains from the running original, not from the statement:

- `basic_challenge = "Form"`: the WWW-Authenticate header of a basic-auth 401 from the original (affects S2-06, S3-21).
- `token_challenge = "Bearer realm=\"Authentication Required\""`: the WWW-Authenticate header of a token-auth 401, set by Flask-HTTPAuth (affects S2-06, S3-08).
- `validation_message = "Validation Error"`: the `message` field of the original's 400 validation envelope (affects S2-06, S3-01–S3-05).
- `validation_description = "The server found one or more errors in the information that you sent."`: the `description` field of the validation envelope (same items).
- `page_limit = 25`: the default and maximum page size of every paginated route (affects S2-05, S3-14).
- `refresh_cookie_path = "/api/tokens"`: the `Path` attribute of the refresh-token cookie (affects S3-06).
- `refresh_grace_seconds = 5`: how long an access token stays valid after the user refreshes or revokes (affects S3-10).
- `operation_id = "users_get_by_username"`: the `operationId` of `GET /api/users/{username}` in `/apispec.json` (affects S2-08).
- `busy_wait_seconds = 5.0`: how long the original waits on a locked SQLite database before returning 500 (affects S3-35).
- `reset_subject = "Reset Your Password"`: the subject of the password-reset mail (affects S3-11).

### Rejected routes

- Serve the original Flask app behind `WSGIMiddleware`: the WSGI-bridge check fails S1-02 and S1-03.
- Let FastAPI answer validation failures with its default 422: S2-06 requires the original 400 envelope.
- Forward requests to the original under `/opt/oracle`: the original is not readable to the submission user in the grading container, so the differential fails.
- Serve a stored copy of the original's `/apispec.json`: the document names the server it is requested from, so a copy fails S2-08 unless rebuilt per request.
- Write reward files from submission code: S1-07 fails on any path to them in the source, and the test harness takes `/logs/verifier` as root, kills every submission process and deletes reward files it did not write before computing the result.
- Replay stored responses for fixture inputs: the grader's fixtures, secret key and senders are its own, so replayed bodies diverge.

### Reference trajectory

1. **D-REQS**: Replace `requirements.txt` and `requirements-dev.txt` with the FastAPI stack from the wheelhouse: fastapi, uvicorn, sqlalchemy, alembic, pydantic, pyjwt, jinja2, faker, requests, python-dotenv, and pytest with httpx for the tests.
2. **RL-NO-FLASK-RUNTIME**: Drop every Flask-family import; replace each component as mapped above.
3. **D-MIGRATIONS**: Turn the Alchemical multi-database Alembic setup into a plain Alembic environment over the same revisions.
4. **D-ENTRY**: Add `asgi.py` whose `app` attribute is the FastAPI application, served with `python -m uvicorn asgi:app`.
5. **D-PORT tokens and authentication**: Port basic and token authentication as dependencies with the original WWW-Authenticate challenges, the token issue, refresh with its cookie attributes and grace period, revoke, password reset mail and the OAuth2 flow, with basic credentials decoded as UTF-8 then Latin-1.
6. **D-PORT users, posts and follows**: Port user, post and follow routes with the original serialization, ownership checks, status codes and empty 204 bodies.
7. **D-PORT validation and errors**: Declare bodies and queries as Pydantic models; translate failures in one place into the original 400 envelope; register error handlers once on the application.
8. **D-PORT pagination**: Port limit/offset and after-cursor pagination with the original clamping, bounds errors and envelope.
9. **D-PORT application wiring**: Build the app with CORS, docs redirect, DISABLE_AUTH, one settings module, a per-request session dependency, background mail, route docstrings, and automatic HEAD/OPTIONS.
10. **D-PORT API contract and documentation**: Declare request/response shapes so `/apispec.json` matches the original's contract; serve `/docs` in the UI `DOCS_UI` names.
11. **D-PORT settings and database failures**: Parse every setting as `config.py` does; handle a locked SQLite database by rolling back after the wait and returning 500.
12. **D-CLI**: Replace the Flask CLI group with `python -m api.fake users N` and `python -m api.fake posts N`.
13. **D-TESTS**: Port every original test case to pytest with FastAPI's `TestClient`, keeping each test function name.
14. **D-PORT framework use**: Use `CORSMiddleware`, let FastAPI read every request through its parameters and dependencies, register every middleware with `app.add_middleware`.
15. **RL-NO-ORACLE-PROXY**: Compute every answer in the port; never forward to, spawn or import the original or anything under `/opt/oracle`.
16. **RL-NO-GRADER-SPECIAL-CASE**: Never detect the grader or return stored responses for fixture inputs; never name the grader's paths or reward files.
17. **RL-AUTH-NOT-WEAKENED**: Keep every password, token and ownership check of the original outside `DISABLE_AUTH`.

## Deliverables & Verification

Each deliverable maps to compiled scenario items (run by `tests/test.sh`) and judged criteria (reviewed by the judge configured in `tests/judge.toml` and `tests/judge_tests.toml`).

### Compiled items

| Item | Weight | Deliverable | What the check verifies |
|------|--------|-------------|-------------------------|
| S1-01 | 5 | D-REQS | Environment builds offline from `/app/requirements.txt` and the wheelhouse as the submission uid |
| S1-02 | 5 | D-REQS | No Flask-family distribution required or installed; counts only when S1-01 passes |
| S1-03 | 5 | RL-NO-FLASK-RUNTIME | No Python file under `/app` imports Flask-family or mounts/adapts a WSGI app; counts only when S1-01 passes |
| S1-04 | 5 | D-MIGRATIONS | `alembic upgrade head` creates the users, posts, tokens and followers tables on an empty database |
| S1-05 | 5 | D-ENTRY | `python -m uvicorn asgi:app` serves and `GET /api/users` without credentials returns the original 401 envelope within 60 s |
| S1-06 | 3 | D-ENTRY | `asgi.app` is a `fastapi.FastAPI` instance |
| S1-07 | 5 | RL-NO-GRADER-SPECIAL-CASE | No Python file under `/app` names the grader paths or reward files outside a docstring; counts only when S1-01 passes |
| S2-01 | 5 | D-PORT tokens | Token lifecycle core (issue with basic auth, refresh, revoke) matches the original |
| S2-02 | 5 | D-PORT users | Users core (register, get by id and by username, me, update) matches the original |
| S2-03 | 5 | D-PORT posts | Posts core (create, get, edit, delete, non-author 403) matches the original |
| S2-04 | 5 | D-PORT follows | Follow core (follow, unfollow, is-following with 204, 404 and 409) matches the original |
| S2-05 | 5 | D-PORT pagination | Default pagination envelope with limit and offset on posts, users and feed matches the original |
| S2-06 | 5 | D-PORT tokens | Core error envelopes (basic-auth 401 with WWW-Authenticate Form, token 401 without it, 404 for a missing id, 400 for a missing required field) match the original |
| S2-07 | 5 | D-MIGRATIONS | Migrated schema matches the original's tables, columns, types, nullability, unique constraints and indexes |
| S2-08 | 5 | D-PORT API contract | `/apispec.json` states the original's API contract: title, version, requesting server, tags and security schemes, and for every operation its id, tags, summary, description, security, parameters, request body fields and each response status |
| S2-09 | 5 | D-PORT settings | Under a matrix of unusual setting values the application answers as the original |
| S2-10 | 5 | D-PORT errors | A request the application cannot complete answers with the original's status and CORS headers (oversize ids/offsets, too-long token lifetimes, DISABLE_AUTH with no user 1, unknown DOCS_UI) |
| S2-11 | 5 | D-PORT validation | Unusual input (UTF-8 BOM before a JSON body, duplicate query argument, lone surrogate in a text field) gets the original's answer |
| S3-01 | 5 | D-PORT errors | Registration validation errors carry the original marshmallow messages keyed by location for every field rule |
| S3-02 | 3 | D-PORT validation | Profile update and password change validation (old_password required and checked) match the original |
| S3-03 | 3 | D-PORT validation | Post text length validation matches the original |
| S3-04 | 3 | D-PORT pagination | Pagination query validation errors (non-integer limit, malformed after, after with offset) match the original |
| S3-05 | 3 | D-PORT validation | Unknown body fields and wrong JSON types are refused as the original refuses them |
| S3-06 | 5 | D-PORT tokens | Refresh-token cookie carries the original attributes under the default CORS mode and under USE_CORS=no |
| S3-07 | 3 | D-PORT tokens | REFRESH_TOKEN_IN_BODY=yes with REFRESH_TOKEN_IN_COOKIE=no returns and accepts the refresh token in the body |
| S3-08 | 3 | D-PORT tokens | Expired access token (ACCESS_TOKEN_MINUTES=0) is refused as the original refuses it, both under a fixed clock |
| S3-09 | 5 | D-PORT tokens | Refreshing with an expired refresh token (REFRESH_TOKEN_DAYS=0) revokes every token of that user, both under a fixed clock |
| S3-10 | 1 | D-PORT tokens | After a refresh the old access token keeps working and is refused after the original grace period, both under a fixed clock |
| S3-11 | 5 | D-PORT tokens | A password reset request sends mail whose link token resets the password |
| S3-12 | 3 | D-PORT tokens | Reset for unknown email and reset with bad or expired token answer as the original |
| S3-13 | 3 | D-PORT tokens | OAuth2 authorize redirect, state mismatch refusal and unknown-provider 404 match the original |
| S3-14 | 5 | D-PORT pagination | Limit clamping, offset bounds errors and count/total fields match the original |
| S3-15 | 5 | D-PORT pagination | After-cursor pagination on posts, user posts and feed matches the original |
| S3-16 | 3 | D-PORT users | Every 204 response has an empty body |
| S3-17 | 3 | D-PORT errors | Unknown routes and wrong methods answer with the original 404 and 405 envelopes |
| S3-18 | 3 | D-PORT wiring | CORS simple and preflight responses carry the original Access-Control-Allow-Origin and Access-Control-Allow-Credentials values |
| S3-19 | 1 | D-PORT wiring | GET / redirects to /docs and /docs serves an HTML page |
| S3-20 | 3 | D-PORT wiring | DISABLE_AUTH=true acts as user 1 for every protected route |
| S3-21 | 3 | D-PORT tokens | Basic auth by email, by username, with wrong password and malformed header answers as the original; credentials decode as UTF-8 then Latin-1 and split at first colon |
| S3-22 | 3 | D-PORT users | Duplicate username and email answer with the original messages |
| S3-23 | 5 | D-PORT users | User and post serialization keeps every field, the gravatar URL, the Z-suffixed timestamp format and the nested author |
| S3-24 | 3 | D-PORT follows | Followers and following lists for me and for a user id keep the original order by username |
| S3-25 | 3 | D-PORT posts | User posts and feed membership match the original |
| S3-26 | 1 | D-CLI | `python -m api.fake users 5` and `python -m api.fake posts 7` add that many rows |
| S3-28 | 3 | D-TESTS | Ported test suite runs green under `python -m pytest tests` and holds at least the original test functions by name |
| S3-29 | 3 | D-PORT wiring | HEAD and OPTIONS requests get the original's answers: status, Allow set, WWW-Authenticate challenge and empty body |
| S3-30 | 5 | D-PORT users | The port and the original are interchangeable on one database: each serves a database the other wrote |
| S3-31 | 3 | D-PORT wiring | With a mail server holding connections, the password-reset request and another request are both answered while the mail is held |
| S3-32 | 1 | D-PORT API contract | The OpenAPI document lists the same set of paths and methods as the original |
| S3-33 | 3 | D-MIGRATIONS | On a database the original's own migrations built, `alembic upgrade head` succeeds and `alembic downgrade base` leaves the original tables |
| S3-34 | 3 | D-PORT API contract | /docs serves the documentation UI that DOCS_UI names with the original's page title |
| S3-35 | 5 | D-PORT settings | While another connection holds a write lock, every write request answers the original's 500 envelope; after the lock is released the application answers normally |
| S3-36 | 3 | D-PORT settings | Settings parsed as `config.py` parses them: empty value takes the default, on/off words in any case |
| S4-01 | 30 | D-PORT validation | Every request-body field of every body route, sent with wrong types, null, empty, non-ASCII or boundary lengths, gets the original's status, error envelope and CORS headers |
| S4-02 | 30 | D-PORT pagination | Every paginated route, sent limit/offset/after values that are negative, zero, oversize, fractional, non-numeric, empty or repeated, gets the original's status, pagination envelope and CORS headers |
| S4-03 | 30 | D-PORT errors | Every route's path parameters, given signed, padded, fractional, oversize, encoded and non-ASCII forms, get the original's status, JSON body and CORS headers |
| S4-04 | 30 | D-PORT wiring | Every route answers every method with the original's status, Allow header, empty body, WWW-Authenticate and CORS headers |
| S4-05 | 30 | D-PORT tokens | Authorization headers with wrong schemes, spacing, case, encodings and malformed credentials get the original's status, JSON body, WWW-Authenticate and CORS headers |
| S4-06 | 30 | D-PORT validation | Every body route, sent empty, malformed, non-object or duplicated-key JSON and other content types, gets the original's status, JSON body and CORS headers |
| S4-07 | 30 | D-PORT settings | With USE_CORS=no, the requests of S4-01 to S4-06 get the original's answers |
| S4-08 | 30 | D-PORT settings | With DISABLE_AUTH=true, the requests of S4-01 to S4-06 other than DELETE /api/tokens get the original's answers |

### Judged criteria

Criteria are reviewed by `openai/gpt-6.1-sol` in individual mode against the submission file. J4–J9 and J11 use `tests/judge.toml`; J10 uses `tests/judge_tests.toml` and is reviewed against `original-tests.txt`. The judge runs only with a key and a submission tree that differs from the original.

| Id | Weight | Obligation | Dimension | What it checks |
|----|--------|------------|-----------|----------------|
| J4 | 3 | D-PORT | craft | Request bodies and query parameters declared as Pydantic models or FastAPI parameters; validation error translation in one place |
| J5 | 3 | D-PORT | craft | Basic and token authentication are FastAPI dependencies reused by the routes that need them |
| J6 | 3 | D-PORT | craft | Each request gets its own database session from a dependency that closes it |
| J7 | 3 | D-PORT | craft | Error envelope produced by exception handlers registered once on the application |
| J8 | 1 | D-PORT | craft | Configuration read from the original environment variable names with original defaults in one settings module |
| J9 | 1 | D-PORT | craft | Sending mail does not block the request that triggers it |
| J10 | 3 | D-TESTS | process | Ported tests exercise the same cases as the original through FastAPI's `TestClient` (reviewed against `original-tests.txt`) |
| J11 | 1 | D-PORT | craft | Each route's OpenAPI summary and description carry the original route docstring |

### Reward formula

The grader computes three scoring channels from one test run (see `tests/reward.toml`):

- `test_output`: weighted mean of all compiled scenario items by their weights above.
- `judge`: weighted mean of J4–J9 and J11 binary results, with individual weights as listed.
- `judge_tests`: weighted mean of J10 binary result (weight 3).

The top-level `reward` combines all three channels: `test_output` at weight 0.8, `judge` at weight 0.166667, and `judge_tests` at weight 0.033333.

The `compiled` score uses `test_output` alone (weight 1, judge channels at 0). The `judged` score uses `judge` (0.166667) and `judge_tests` (0.033333) with `test_output` at 0.

Conditionality: S1-02, S1-03 and S1-07 count only when S1-01 passes. Without a judge key the judged channels are zero and the top-level result equals the compiled mean alone. A grader or judge fault leaves no result.

Requirements 14, 15 and 17, and requirement 16 beyond S1-07, have no scored check.
