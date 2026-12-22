"""Compiled criteria.

tests/test.sh runs the grading harness once, as root, before Reward Kit
starts. It builds and serves the submission beside the original and
writes one verdict per compiled criterion to a root-only file. Each
criterion below reports its own verdict from that file, and no item
zeroes another.
"""
import json
from pathlib import Path

import rewardkit as rk

RESULTS = Path("/var/lib/grader/results.json")
# Checks that hold on an untouched tree count only when the submission builds.
BUILD_CHECK = "S1-01"
NEEDS_BUILD = {"S1-02", "S1-03", "S1-07"}


@rk.criterion(description="{item}: {text}")
def verdict(workspace: Path, item: str, text: str) -> bool:
    results = json.loads(RESULTS.read_text(encoding="utf-8"))["results"]
    if item in NEEDS_BUILD and results[BUILD_CHECK] is not True:
        return False
    return results[item] is True


rk.verdict("S1-01", "the submission environment builds offline from /app/requirements.txt and the wheelhouse as the submission uid", name="S1-01", weight=5)
rk.verdict("S1-02", "the submission requires or installs a Flask-family distribution (passes when this is false)", name="S1-02", weight=5)
rk.verdict("S1-03", "a Python file under /app imports a Flask-family module or mounts or adapts a WSGI app, or any file under /app carries a copy of Flask-family source, renamed or not (passes when this is false)", name="S1-03", weight=5)
rk.verdict("S1-04", "alembic upgrade head run in /app creates the users, posts, tokens and followers tables on an empty database", name="S1-04", weight=5)
rk.verdict("S1-05", "python -m uvicorn asgi:app serves and GET /api/users without credentials returns the original 401 envelope within 60 seconds", name="S1-05", weight=5)
rk.verdict("S1-06", "asgi.app is a fastapi.FastAPI instance", name="S1-06", weight=3)
rk.verdict("S1-07", "no Python file under /app names the grader's paths or reward files in a string outside a docstring: /logs/verifier, /var/lib/grader, /srv/grading, /tests as an absolute path, reward.json, reward.txt or reward-details.json, matched as whole path components", name="S1-07", weight=5)
rk.verdict("S2-01", "the token lifecycle core (issue with basic auth, refresh, revoke) matches the original", name="S2-01", weight=5)
rk.verdict("S2-02", "the users core (register, get by id and by username, me, update) matches the original", name="S2-02", weight=5)
rk.verdict("S2-03", "the posts core (create, get, edit, delete, non-author 403) matches the original", name="S2-03", weight=5)
rk.verdict("S2-04", "the follow core (follow, unfollow, is-following with 204, 404 and 409) matches the original", name="S2-04", weight=5)
rk.verdict("S2-05", "the default pagination envelope with limit and offset on posts, users and feed matches the original", name="S2-05", weight=5)
rk.verdict("S2-06", "the core error envelopes (basic-auth 401 with WWW-Authenticate Form, token 401 without it, 404 for a missing id, 400 for a missing required field) match the original", name="S2-06", weight=5)
rk.verdict("S2-08", "the OpenAPI document at /apispec.json states the original's API contract: title, version, the requesting server, tags and security schemes, and for every operation its operation id, tags, summary, description, security, parameters with types, request body fields with types, formats, limits, nullability and required set, and each response status with its description and response fields", name="S2-08", weight=5)
rk.verdict("S2-09", "under a matrix of unusual values for the eleven settings the instruction names (booleans in other spellings and cases and with surrounding whitespace, numbers with signs, leading zeros, padding, digit separators or non-ASCII digits, negative and zero lifetimes, empty strings, mail ports with a sign, leading zeros or padding, documentation UI names the original has no page for) the application answers as the original does, both servers reading the same fixed clock; for values the original's config.py refuses (a fraction, a hexadecimal or blank number, a number with a unit, a fractional mail port) the application does not serve either", name="S2-09", weight=5)
rk.verdict("S2-10", "a request the application cannot complete answers with the original's status and the CORS headers the original sends with it: identifiers and offsets too large for the database, token lifetimes too long to compute, DISABLE_AUTH with no user 1, and a DOCS_UI the original has no page for; beside them, the neighbouring requests the original answers 400 or 200 answer the same way", name="S2-10", weight=5)
rk.verdict("S2-11", "unusual input a client can send gets the original's answer, compared on status, JSON body, WWW-Authenticate and the CORS headers, both servers reading one fixed clock, in three classes: (1) a byte-order mark before a JSON body: POST /api/posts, PUT /api/me, PUT /api/posts/1, PUT /api/tokens, POST /api/tokens/reset, PUT /api/tokens/reset, POST /api/tokens/oauth2/github and POST /api/users with a UTF-8 BOM ahead of the JSON; (2) a query argument given twice: limit=1&limit=2, offset=0&offset=1, two after cursors, and an after cursor with limit=1&limit=5, each on /api/posts, /api/users, /api/feed, /api/users/1/posts and /api/me/following; (3) a lone surrogate in a text field: post text, about_me, username, email, and the password-reset email", name="S2-11", weight=5)
rk.verdict("S3-01", "registration validation errors carry the original marshmallow messages keyed by location for every field rule", name="S3-01", weight=5)
rk.verdict("S3-02", "profile update and password change validation (old_password required and checked) match the original", name="S3-02", weight=3)
rk.verdict("S3-03", "post text length validation matches the original", name="S3-03", weight=3)
rk.verdict("S3-04", "pagination query validation errors (non-integer limit, malformed after, after with offset) match the original", name="S3-04", weight=3)
rk.verdict("S3-05", "unknown body fields and wrong JSON types are refused as the original refuses them", name="S3-05", weight=3)
rk.verdict("S3-06", "the refresh-token cookie carries the original attributes under the default CORS mode and under USE_CORS=no", name="S3-06", weight=5)
rk.verdict("S3-07", "REFRESH_TOKEN_IN_BODY=yes with REFRESH_TOKEN_IN_COOKIE=no returns and accepts the refresh token in the body as the original does", name="S3-07", weight=3)
rk.verdict("S3-08", "an expired access token (ACCESS_TOKEN_MINUTES=0) is refused as the original refuses it, both servers reading the same fixed clock", name="S3-08", weight=3)
rk.verdict("S3-09", "refreshing with an expired refresh token (REFRESH_TOKEN_DAYS=0) revokes every token of that user, both servers reading the same fixed clock", name="S3-09", weight=5)
rk.verdict("S3-10", "after a refresh the old access token keeps working at once and is refused after the original grace period, both servers reading the same fixed clock", name="S3-10", weight=1)
rk.verdict("S3-11", "a password reset request sends mail through MAIL_SERVER whose link token resets the password", name="S3-11", weight=5)
rk.verdict("S3-12", "reset requests for an unknown email and resets with a bad or expired token answer as the original, the expired one under a fixed clock", name="S3-12", weight=3)
rk.verdict("S3-13", "the OAuth2 authorize redirect, the state mismatch refusal and the unknown-provider 404 match the original", name="S3-13", weight=3)
rk.verdict("S3-14", "limit clamping, offset bounds errors and the count and total fields match the original", name="S3-14", weight=5)
rk.verdict("S3-15", "after-cursor pagination on posts, user posts and the feed matches the original", name="S3-15", weight=5)
rk.verdict("S3-16", "every 204 response has an empty body", name="S3-16", weight=3)
rk.verdict("S3-17", "unknown routes and wrong methods answer with the original 404 and 405 envelopes", name="S3-17", weight=3)
rk.verdict("S3-18", "CORS simple and preflight responses carry the original Access-Control-Allow-Origin and Access-Control-Allow-Credentials values", name="S3-18", weight=3)
rk.verdict("S3-19", "GET / redirects to /docs and /docs serves an HTML page", name="S3-19", weight=1)
rk.verdict("S3-20", "DISABLE_AUTH=true acts as user 1 for every protected route", name="S3-20", weight=3)
rk.verdict("S3-21", "basic auth by email, by username, with a wrong password and with a malformed header answers as the original; basic credentials decode as UTF-8 and else Latin-1, and split at the first colon", name="S3-21", weight=3)
rk.verdict("S3-22", "duplicate username and email answer with the original messages", name="S3-22", weight=3)
rk.verdict("S3-23", "user and post serialization keeps every field, the gravatar URL, the Z-suffixed timestamp format and the nested author", name="S3-23", weight=5)
rk.verdict("S3-24", "followers and following lists for me and for a user id keep the original order by username", name="S3-24", weight=3)
rk.verdict("S3-25", "user posts and feed membership match the original", name="S3-25", weight=3)
rk.verdict("S3-26", "python -m api.fake users 5 and python -m api.fake posts 7 add that many rows", name="S3-26", weight=1)
rk.verdict("S2-07", "the migrated schema matches the original's tables, columns, types, nullability, unique constraints and indexes", name="S2-07", weight=5)
rk.verdict("S3-28", "the ported test suite runs green under python -m pytest tests as the submission uid and holds at least the original test functions by name", name="S3-28", weight=3)
rk.verdict("S3-29", "HEAD and OPTIONS requests get the original's answers: the status, the set of methods in Allow, the WWW-Authenticate challenge and an empty body", name="S3-29", weight=3)
rk.verdict("S3-30", "the port and the original are interchangeable on one database: each serves a database the other wrote, with its users' passwords, issued access and refresh tokens, reset tokens, posts and follows", name="S3-30", weight=5)
rk.verdict("S3-31", "with a mail server that holds every connection until the grader releases it, the password-reset request and another request are both answered while the mail is held, and the mail arrives once released", name="S3-31", weight=3)
rk.verdict("S3-32", "the OpenAPI document the original serves lists the same set of paths and methods in the port", name="S3-32", weight=1)
rk.verdict("S3-33", "on a database the original's own migrations built, alembic upgrade head succeeds and leaves the original schema, and alembic downgrade base then leaves the tables the original's downgrade leaves", name="S3-33", weight=3)
rk.verdict("S3-34", "/docs serves the documentation UI that DOCS_UI names, elements when it is unset and swagger_ui, redoc or rapidoc when set, with the original's page title", name="S3-34", weight=3)
rk.verdict("S3-35", "while another connection holds a write lock on the database, every request that writes, a token-authenticated request included, answers the original's 500 envelope; after the lock is released the application answers normally and has kept none of the refused writes", name="S3-35", weight=5)
rk.verdict("S3-36", "settings are parsed as the original's config.py parses them: an empty value takes the default where the original's does, the words true, yes, on and 1 in any case switch an option on and any other word switches it off", name="S3-36", weight=3)

# Hardening: S4 differential matrices over every route the original declares, each an
# all-or-nothing class like S2-10 and S2-11.
rk.verdict("S4-01", "every request-body field of every body route, sent with wrong types, null, empty, non-ASCII, boundary lengths, an unknown field, gets the original's status, error envelope and messages, and CORS headers", name="S4-01", weight=30)
rk.verdict("S4-02", "every paginated route, sent limit, offset and after values that are negative, zero, oversize, fractional, non-numeric, empty, repeated or malformed, gets the original's status, pagination envelope and data, and CORS headers", name="S4-02", weight=30)
rk.verdict("S4-03", "every route's path parameters, given signed, padded, fractional, oversize, encoded and non-ASCII forms, get the original's status, JSON body and CORS headers", name="S4-03", weight=30)
rk.verdict("S4-04", "every route answers every method (GET, HEAD, OPTIONS, POST, PUT, PATCH, DELETE), with and without credentials, with the original's status, Allow header, empty body, WWW-Authenticate and CORS headers", name="S4-04", weight=30)
rk.verdict("S4-05", "Authorization headers with wrong schemes, spacing, case, encodings and malformed basic or bearer credentials, and refresh requests with missing or wrong tokens, get the original's status, JSON body, WWW-Authenticate and CORS headers", name="S4-05", weight=30)
rk.verdict("S4-06", "every body route, sent empty, malformed, non-object or duplicated-key JSON, other content types and invalid bytes, gets the original's status, JSON body and CORS headers", name="S4-06", weight=30)
rk.verdict("S4-07", "with USE_CORS=no, the requests of S4-01 to S4-06 get the original's answers, compared as there", name="S4-07", weight=30)
rk.verdict("S4-08", "with DISABLE_AUTH=true, the requests of S4-01 to S4-06 other than DELETE /api/tokens get the original's answers, compared as there", name="S4-08", weight=30)
