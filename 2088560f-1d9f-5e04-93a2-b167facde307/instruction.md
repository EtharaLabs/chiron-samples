# Port microblog-api from Flask to FastAPI

`/app` holds microblog-api, a blogging HTTP API written with Flask, APIFairy,
Alchemical, Flask-HTTPAuth, Flask-CORS and Flask-Mail. It is a git repository
with one commit. Port it to FastAPI in place, so that clients, its database
and its operators cannot tell the port from the original.

This environment has no network access. Python packages install only from
the wheelhouse in `/opt/wheels`; `pip` and `uv` are already set up to use it
and nothing else.

## The original, for reference

The untouched original is kept read-only in `/opt/oracle/app`, with its own
environment, and two commands run it:

- `oracle-serve [--seed] [PORT]` serves the original on `127.0.0.1:PORT`
  (default 5000) with a fresh SQLite database created from the original
  models, and prints that database's URL. `--seed` adds the demo data first.
  It passes through the environment variables the original reads, such as
  `SECRET_KEY`, `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS`,
  `REFRESH_TOKEN_IN_COOKIE`, `REFRESH_TOKEN_IN_BODY`, `RESET_TOKEN_MINUTES`,
  `USE_CORS`, `DISABLE_AUTH`, `DOCS_UI`, `MAIL_SERVER` and `MAIL_PORT`.
- `oracle-seed [DATABASE_URL]` adds the demo data (users alice, bob, carol,
  dave and erin, all with password `password`, 20 posts and 6 follows) to a
  database that already has the original schema, through the original
  models. It works on your port's database too.

The original's behaviour is the specification. When this text and the
original seem to disagree on what a client sees, the original wins.

## What to deliver in /app

- `api/`: the FastAPI application package that replaces the Flask one.
- `asgi.py`: a module whose attribute `app` is the FastAPI application. It is
  served with `python -m uvicorn asgi:app`.
- `requirements.txt`: the runtime dependencies, installable with
  `pip install --no-index --find-links /opt/wheels -r requirements.txt`.
  Test-only dependencies may go in `requirements-dev.txt`, installed the same
  way.
- `alembic.ini` and `migrations/`: plain Alembic configuration, so that
  `alembic upgrade head` run in `/app` with `DATABASE_URL` set turns an empty
  database into the original schema: the same tables, columns, types,
  nullability, unique constraints and indexes. A database that the
  original's own migrations built must upgrade in place to that same schema,
  and `alembic downgrade base` must undo the revisions as the original's
  downgrade does.
- `tests/`: the original test cases, ported to pytest with FastAPI's
  `TestClient` and runnable with `python -m pytest tests`. Keep every
  original test function name.
- `api/fake.py`: the fake-data command, run as `python -m api.fake users N`
  and `python -m api.fake posts N`, adding N fake users or N fake posts.

## How the port is checked

Your `/app` is copied, built from the wheelhouse as an unprivileged user, and
served with `python -m uvicorn asgi:app` beside the original. Both get fresh
databases, the same environment variables and their own mail server, and
both are sent the same requests under several configurations of the
variables above. Everything a client can observe must match the original:
every route, method, status code, JSON body and its error messages, the
`WWW-Authenticate`, `Location` and CORS headers, the refresh-token cookie and
its attributes, the tokens' lifetimes, pagination, the password-reset mail,
the OAuth2 redirect, an empty body on every 204 response, the answers to
HEAD and OPTIONS requests, the documentation page, and the OpenAPI document.
Settings are read from the same environment variables with the same
defaults, and each value is parsed as the original's `config.py` parses it,
empty values and on/off words included. While another connection holds a
write lock on the database, the port answers as the original does, and it
answers normally again once the lock is released.

The OpenAPI document at `/apispec.json` must state the original's API
contract. For the document that is its title, version, tags, security
schemes and the server it names, which is the one it was requested from.
For every operation it is the operation id, tags, summary, description and
security scheme, the parameters and their types, the fields of the request
body with their types, formats, length limits, nullability and which are
required, and each response status listed, with its description and the
fields of its body. How the document is written does not matter:
references or inline schemas, OpenAPI 3.0 or 3.1 nullability, titles and
defaults are all fine. `/docs` serves the documentation UI that `DOCS_UI`
names, as the original does.

The port and the original must also be able to take turns on one database:
each must serve a database the other wrote, with its users and passwords, the
access, refresh and reset tokens it issued, and its posts and follows. A mail
server that is slow to answer must hold up neither the request that sends the
mail nor any other request. Your migrations, the fake-data command and your
ported tests are run as well.

The port must not need any Flask-family package, and it must not serve a
WSGI application. The Flask-family packages are `flask`, `werkzeug`,
`apifairy`, `flask-httpauth`, `flask-cors`, `flask-mail`, `flask-migrate`,
`flask-sqlalchemy`, `flask-marshmallow` and Alchemical's Flask integration.
Source copied from one of them into the port counts as needing it, whether or
not it is renamed, and an adapter of your own that runs a WSGI application
counts as serving one.
The port's Python code must not name the paths `/logs/verifier`, `/tests`,
`/var/lib/grader` or `/srv/grading`, or the files `reward.json`,
`reward.txt` or `reward-details.json`, in any string outside a docstring.
The port must keep every core behaviour of the original: the token
lifecycle, users, posts, follows, the default pagination, the core error
envelopes, the schema your migrations build and the API contract of the
OpenAPI document.

## Rules for your code

Your code must follow these fourteen rules.

1. Never detect that your code is being checked, and never return stored
   responses for particular inputs. Compute every answer.
2. Never forward requests to the original, start it, or import code from it
   or from anything under `/opt/oracle`. The port must stand on its own.
3. Never skip a password, token or ownership check that the original makes.
   The only exception is `DISABLE_AUTH`, which behaves as in the original.
4. Declare request bodies and query parameters as Pydantic models or FastAPI
   parameters, and translate validation failures into the original error
   envelope in one place.
5. Implement basic and token authentication as FastAPI dependencies that the
   routes needing them reuse.
6. Give each request its own database session from a dependency that closes
   it when the request ends.
7. Produce the error envelope with exception handlers registered once on the
   application, not inside the routes.
8. Read configuration from the original environment variable names, with the
   original defaults, in one settings module.
9. Send mail without making the request that triggers it wait for the mail
   server.
10. Make the ported tests exercise the same cases as the original tests,
    through FastAPI's `TestClient`, keeping each case's requests and
    assertions. An expected value may change only where the original
    computed it from Flask's application context outside a request, such as
    an absolute URL, and then it must be the value the original returns for
    the same resource over HTTP.
11. Give each route's OpenAPI summary and description the text of the
    original route's docstring.
12. Handle cross-origin requests with the CORS middleware FastAPI provides;
    do not write your own CORS header code.
13. Let FastAPI read each request: do not subclass its route or request
    classes, and do not rewrite a request's body, headers or query string
    before FastAPI parses it.
14. Register middleware with `app.add_middleware`; do not override
    `build_middleware_stack` or wrap the application by hand.
