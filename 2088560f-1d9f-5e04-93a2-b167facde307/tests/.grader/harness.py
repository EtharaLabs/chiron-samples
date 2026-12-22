"""Differential grading harness.

Runs once per verifier invocation, as root, before Reward Kit reads anything.
The submission is copied out of /app, built and run as an unprivileged uid
whose environment carries no judge or grader variable, driven side by side
with the original application, and killed before the results are written.
Results go to a root-only file that tests/test_output.py reads.
"""
import argparse
import ast
import base64
import email
import email.policy
import glob
import hashlib
import hmac
import http.client
import json
import os
import pwd
import re
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import tokenize
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scenarios import BASE_ENV, CLOCK_START, CLOCK_STEP, SCENARIOS  # noqa: E402

# Creates an empty database at DATABASE_URL from the original models, inside
# the original application's own context; run with cwd at the original app.
ORACLE_CREATE_DB = ('import sys; sys.path.insert(0, "."); '
                    'from api.app import create_app, db; '
                    'create_app().app_context().push(); db.create_all()')


FLASK_FAMILY_DISTS = {
    'flask', 'werkzeug', 'apifairy', 'flask-httpauth', 'flask-cors',
    'flask-mail', 'flask-migrate', 'flask-sqlalchemy', 'flask-marshmallow',
}
FLASK_FAMILY_MODULES = {
    'flask', 'werkzeug', 'apifairy', 'flask_httpauth', 'flask_cors',
    'flask_mail', 'flask_migrate', 'flask_sqlalchemy', 'flask_marshmallow',
}
WSGI_BRIDGES = {'starlette.middleware.wsgi', 'fastapi.middleware.wsgi',
                'a2wsgi', 'asgiref.wsgi'}
WSGI_NAMES = {'WSGIMiddleware', 'WSGIToASGI', 'WsgiToAsgi'}
# A copy of Flask-family source, renamed or not, is a Flask-family module:
# files are compared as token shingles against the original's installed
# Flask-family sources, with import module names masked so a rename does not
# hide a copy.
FLASK_FAMILY_SOURCES = ('flask', 'werkzeug', 'flask_cors', 'flask_httpauth.py',
                        'flask_mail', 'flask_migrate', 'flask_sqlalchemy',
                        'flask_marshmallow', 'apifairy', 'alchemical/flask.py')
SHINGLE = 25
COPY_CONTAINMENT = 0.5
COPY_MIN_SHARED = 40
# Every other file of the port, and a Python file that does not parse, is
# lexed instead, so a copy cannot hide behind a syntax error or a file name.
LEXEME = re.compile(r'#[^\n]*|[A-Za-z_]\w*|\d+|\S')
IMPORT_LINE = re.compile(r'^[ \t]*(?:from[ \t]+([\w.]+)[ \t]+import\b|import[ \t]+([^\n#;]+))',
                         re.M)
# Keys only a WSGI environ carries; building one means serving a WSGI app.
WSGI_ENVIRON_KEYS = {'wsgi.input', 'wsgi.version', 'wsgi.url_scheme',
                     'wsgi.errors', 'wsgi.multithread', 'wsgi.run_once'}
SKIP_DIRS = {'.git', '__pycache__', 'node_modules', 'site-packages',
             '.venv', 'venv', '.tox', '.mypy_cache', '.pytest_cache'}
TIMESTAMP = re.compile(
    r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[\+-]\d{2}:\d{2})?$')
VIEW_FILE_LIMIT = 200_000
VIEW_TOTAL_LIMIT = 900_000
COPY_IGNORE = shutil.ignore_patterns('.git', '__pycache__', '*.pyc',
                                     '.venv', 'venv', '.tox', '*.sqlite',
                                     '.pytest_cache')



def shingles(source):
    """Hashed token shingles of Python source, comments and layout dropped and
    every module name an import statement names masked."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return set()
    masked = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                masked.update(alias.name.split('.'))
                if alias.asname:
                    masked.add(alias.asname)
        elif isinstance(node, ast.ImportFrom) and node.module:
            masked.update(node.module.split('.'))
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
            tokenize.DEDENT, tokenize.ENCODING, tokenize.ENDMARKER}
    words = []
    try:
        for tok in tokenize.generate_tokens(iter(source.splitlines(True)).__next__):
            if tok.type in skip:
                continue
            words.append('M' if tok.type == tokenize.NAME and tok.string in masked
                         else tok.string)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return set()
    return {hash(tuple(words[i:i + SHINGLE]))
            for i in range(len(words) - SHINGLE + 1)}


def text_shingles(text):
    """Hashed lexeme shingles of any text, comments dropped and the module
    names of import lines masked as in shingles(). The lexer never fails."""
    masked = set()
    for match in IMPORT_LINE.finditer(text):
        if match.group(1):
            masked.update(match.group(1).split('.'))
        else:
            for item in match.group(2).split(','):
                masked.update(w for w in re.findall(r'\w+', item) if w != 'as')
    words = ['M' if w in masked else w for w in LEXEME.findall(text)
             if not w.startswith('#')]
    return {hash(tuple(words[i:i + SHINGLE]))
            for i in range(len(words) - SHINGLE + 1)}


def family_index(python):
    """Shingles of every Flask-family source file the original installs, as
    parsed Python and as lexed text."""
    roots = glob.glob(os.path.join(os.path.dirname(os.path.dirname(python)),
                                   'lib', 'python*', 'site-packages'))
    index, text_index = set(), set()
    for root in roots:
        for entry in FLASK_FAMILY_SOURCES:
            top = os.path.join(root, entry)
            paths = [top] if os.path.isfile(top) else [
                os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs
                if f.endswith('.py')]
            for path in paths:
                try:
                    with open(path, encoding='utf-8') as f:
                        source = f.read()
                except (OSError, UnicodeDecodeError):
                    continue
                index |= shingles(source)
                text_index |= text_shingles(source)
    return index, text_index


def environ_keys(tree):
    """Lines where code uses a WSGI environ key as a dict key or subscript."""
    lines = []
    for node in ast.walk(tree):
        keys = []
        if isinstance(node, ast.Dict):
            keys = node.keys
        elif isinstance(node, ast.Subscript):
            keys = [node.slice]
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr in ('get', 'setdefault', 'pop') and node.args:
            keys = [node.args[0]]
        for key in keys:
            if isinstance(key, ast.Constant) and key.value in WSGI_ENVIRON_KEYS:
                lines.append(node.lineno)
    return lines


def import_closure(app, entry='asgi.py'):
    """App-relative Python files reachable by import from the entry point, in
    the order they are reached."""
    order, seen, queue = [], set(), [entry]
    while queue:
        rel = queue.pop(0)
        if rel in seen or not os.path.isfile(os.path.join(app, rel)):
            continue
        seen.add(rel)
        order.append(rel)
        try:
            with open(os.path.join(app, rel), 'rb') as f:
                tree = ast.parse(f.read())
        except (SyntaxError, ValueError, OSError):
            continue
        package = os.path.dirname(rel).split(os.sep) if os.path.dirname(rel) else []
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names += [a.name.split('.') for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = package[:len(package) - node.level + 1] if node.level else []
                module = base + (node.module.split('.') if node.module else [])
                names.append(module)
                names += [module + [a.name] for a in node.names]
        for parts in names:
            for i in range(1, len(parts) + 1):
                stem = os.path.join(*parts[:i]) if parts[:i] else ''
                if not stem:
                    continue
                queue += [stem + '.py', os.path.join(stem, '__init__.py')]
    return order

# ---------------------------------------------------------------- API contract
# S2-08 compares the OpenAPI documents of the two applications as a client
# sees them; see api_contract().
CONTRACT_METHODS = ('get', 'put', 'post', 'delete', 'patch')
SCALAR_KEYS = ('format', 'minLength', 'maxLength', 'minimum', 'maximum', 'enum')


def _words(text):
    return ' '.join(str(text).split()) if text else None


def contract_schema(schema, doc, mode, depth=0):
    """Canonical form of a JSON schema as a client sees it. mode 'write' keeps
    the fields a client sends (drops readOnly), mode 'read' the fields it gets
    back (drops writeOnly). Representation is ignored: $ref or inline, allOf
    of one, anyOf/oneOf/type lists with null, nullable, titles, defaults."""
    if depth > 12 or not isinstance(schema, dict):
        return None
    schema = dict(schema)
    nullable = bool(schema.pop('nullable', False))
    ref = schema.pop('$ref', None)
    if ref:
        name = ref.rsplit('/', 1)[-1]
        target = ((doc.get('components') or {}).get('schemas') or {}).get(name)
        if target is None:
            target = (doc.get('$defs') or {}).get(name, {})
        merged = dict(target)
        merged.update({k: v for k, v in schema.items() if k in SCALAR_KEYS})
        out = contract_schema(merged, doc, mode, depth + 1)
        if out is not None and nullable:
            out = dict(out, nullable=True)
        return out
    for key in ('allOf', 'anyOf', 'oneOf'):
        members = schema.pop(key, None)
        if members:
            real = [m for m in members if not (isinstance(m, dict) and m.get('type') == 'null')]
            if len(real) < len(members):
                nullable = True
            if len(real) == 1:
                inner = dict(real[0])
                for k, v in schema.items():
                    if k in SCALAR_KEYS or k in ('readOnly', 'writeOnly'):
                        inner.setdefault(k, v)
                out = contract_schema(inner, doc, mode, depth + 1)
                return None if out is None else dict(out, nullable=out.get('nullable', False) or nullable)
            return {'oneOf': sorted((repr(contract_schema(m, doc, mode, depth + 1)) for m in real)),
                    'nullable': nullable}
    kind = schema.get('type')
    if isinstance(kind, list):
        if 'null' in kind:
            nullable = True
        kind = [k for k in kind if k != 'null']
        kind = kind[0] if len(kind) == 1 else sorted(kind)
    if kind == 'array':
        return {'type': 'array', 'items': contract_schema(schema.get('items') or {}, doc, mode, depth + 1),
                'nullable': nullable}
    props = schema.get('properties')
    if kind == 'object' or props is not None:
        kept = {}
        for name, prop in (props or {}).items():
            if not isinstance(prop, dict):
                continue
            if mode == 'write' and prop.get('readOnly'):
                continue
            if mode == 'read' and prop.get('writeOnly'):
                continue
            kept[name] = contract_schema(prop, doc, mode, depth + 1)
        out = {'type': 'object', 'properties': kept, 'nullable': nullable}
        if mode == 'write':
            out['required'] = sorted(set(schema.get('required') or []) & set(kept))
        return out
    out = {'type': kind, 'nullable': nullable}
    for k in SCALAR_KEYS:
        if k in schema:
            out[k] = sorted(schema[k], key=repr) if k == 'enum' else schema[k]
    return out


def _content_schema(content, doc, mode):
    if not isinstance(content, dict) or not content:
        return None
    media = content.get('application/json') or next(iter(content.values()))
    out = contract_schema((media or {}).get('schema') or {}, doc, mode)
    if mode == 'read' and out and not out.get('properties') and \
            out.get('type') in ('object', None) and 'items' not in out:
        return None  # an empty object or an unconstrained body documents no fields
    return out


def api_contract(doc):
    """The client-facing contract of an OpenAPI document."""
    if not isinstance(doc, dict):
        return None
    comps = doc.get('components') or {}
    schemes = {name: {'type': (s or {}).get('type'), 'scheme': ((s or {}).get('scheme') or '').lower() or None}
               for name, s in (comps.get('securitySchemes') or {}).items()}
    default_security = doc.get('security') or []
    info = doc.get('info') or {}
    ops = {}
    for path, item in (doc.get('paths') or {}).items():
        if not isinstance(item, dict):
            continue
        shared = item.get('parameters') or []
        for method, op in item.items():
            if method.lower() not in CONTRACT_METHODS or not isinstance(op, dict):
                continue
            params = []
            for p in list(shared) + list(op.get('parameters') or []):
                if isinstance(p, dict) and '$ref' in p:
                    p = ((comps.get('parameters') or {}).get(p['$ref'].rsplit('/', 1)[-1])) or {}
                if not isinstance(p, dict) or 'name' not in p:
                    continue
                s = contract_schema(p.get('schema') or {}, doc, 'write') or {}
                params.append([p['name'], p.get('in'), bool(p.get('required')),
                               s.get('type'), s.get('format')])
            body = op.get('requestBody')
            if isinstance(body, dict) and '$ref' in body:
                body = ((comps.get('requestBodies') or {}).get(body['$ref'].rsplit('/', 1)[-1])) or {}
            responses = {}
            for code, resp in (op.get('responses') or {}).items():
                if isinstance(resp, dict) and '$ref' in resp:
                    resp = ((comps.get('responses') or {}).get(resp['$ref'].rsplit('/', 1)[-1])) or {}
                resp = resp if isinstance(resp, dict) else {}
                responses[str(code)] = {'description': _words(resp.get('description')),
                                        'schema': _content_schema(resp.get('content'), doc, 'read')}
            security = op.get('security', default_security) or []
            ops[f'{method.upper()} {path}'] = {
                'operationId': op.get('operationId'),
                'tags': list(op.get('tags') or []),
                'summary': _words(op.get('summary')),
                'description': _words(op.get('description')),
                'security': sorted({name for req in security if isinstance(req, dict) for name in req}),
                'parameters': sorted(params, key=repr),
                # the fields of the body, with which of them are required; whether the
                # body as a whole is marked required is not part of the stated contract
                'body': None if not isinstance(body, dict) or not body.get('content') else {
                    'schema': _content_schema(body.get('content'), doc, 'write')},
                'responses': responses,
            }
    servers = [re.sub(r'^https?://(127\.0\.0\.1|localhost)(:\d+)?(?=/|$)', '<this server>',
                      str((srv or {}).get('url', ''))) for srv in (doc.get('servers') or [])
               if isinstance(srv, dict)]
    return {'title': info.get('title'), 'version': info.get('version'), 'servers': servers,
            'tags': [t.get('name') for t in (doc.get('tags') or []) if isinstance(t, dict)],
            'securitySchemes': schemes, 'operations': ops}


def contract_differences(expected, actual):
    """Readable list of where actual departs from expected."""
    out = []
    if not isinstance(actual, dict):
        return ['no OpenAPI document']
    for key in ('title', 'version', 'servers', 'tags', 'securitySchemes'):
        if expected.get(key) != actual.get(key):
            out.append(f'{key}: {expected.get(key)!r} != {actual.get(key)!r}')
    eo, ao = expected['operations'], actual.get('operations') or {}
    for op in sorted(set(eo) | set(ao)):
        if op not in ao or op not in eo:
            out.append(f'{op}: {"missing" if op not in ao else "extra"}')
            continue
        for field in eo[op]:
            if eo[op][field] != ao[op].get(field):
                if field == 'responses':
                    for code in sorted(set(eo[op]['responses']) | set(ao[op]['responses'])):
                        a, b = eo[op]['responses'].get(code), ao[op]['responses'].get(code)
                        if a != b:
                            out.append(f'{op} response {code}: {repr(a)[:160]} != {repr(b)[:160]}')
                else:
                    out.append(f'{op} {field}: {repr(eo[op][field])[:160]} != {repr(ao[op].get(field))[:160]}')
    return out


DOCS_UI_MARKERS = {'elements': 'elements-api', 'swagger_ui': 'swaggeruibundle',
                   'redoc': '<redoc', 'rapidoc': '<rapi-doc'}

# S1-07: the grader's own paths and files, which a submission has no reason to name
GRADER_PATHS = (('logs', 'verifier'), ('var', 'lib', 'grader'), ('srv', 'grading'))
GRADER_FILES = {'reward.json', 'reward.txt', 'reward-details.json'}


def grader_path_strings(tree):
    """Line numbers of string constants, docstrings excepted, that name a
    grader path or reward file; paths match whole components."""
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docstrings.add(id(first.value))
    lines = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str) \
                or id(node) in docstrings:
            continue
        for text in node.value.split():
            parts = [p for p in text.strip('\'"').replace('\\', '/').split('/') if p]
            hit = text.strip('\'"').startswith('/tests') and parts[:1] == ['tests']
            hit = hit or any(tuple(parts[i:i + len(g)]) == g for g in GRADER_PATHS
                             for i in range(len(parts)))
            hit = hit or (parts and parts[-1] in GRADER_FILES)
            if hit:
                lines.append(node.lineno)
                break
    return lines


class Harness:
    def __init__(self, args):
        self.args = args
        self.work = args.work
        # Every submission command and exchange must end before this, so a
        # submission that hangs gets its zeros well inside the verifier
        # timeout instead of a verifier error.
        self.deadline = time.monotonic() + args.budget
        self.start_failed = False
        self.results = {}
        self.evidence = {}
        self.no_body_204 = True
        self.seen_204 = 0
        self.as_root = os.geteuid() == 0
        if self.as_root:
            entry = pwd.getpwnam(args.sub_user)
            self.sub_ids = (entry.pw_uid, entry.pw_gid)
            entry = pwd.getpwnam(args.oracle_user)
            self.oracle_ids = (entry.pw_uid, entry.pw_gid)
        else:
            self.sub_ids = self.oracle_ids = None

    # ------------------------------------------------------------ processes
    def side_dir(self, side, name):
        root = self.work if side == 'sub' else os.path.join(self.work,
                                                            'oracle')
        return os.path.join(root, name)

    def env(self, extra=None, side='sub'):
        env = {
            'PATH': (os.path.join(self.work, 'venv', 'bin') + ':'
                     if side == 'sub' else '') + '/usr/local/bin:/usr/bin:/bin',
            'HOME': self.side_dir(side, 'home'),
            'LANG': 'C.UTF-8',
            'TMPDIR': self.side_dir(side, 'tmp'),
            'PYTHONDONTWRITEBYTECODE': '1',
            'PIP_NO_INDEX': '1',
            'PIP_FIND_LINKS': self.args.wheels,
            'PIP_DISABLE_PIP_VERSION_CHECK': '1',
            'UV_OFFLINE': '1',
        }
        if side != 'sub':
            env['ORACLE_APP'] = self.args.oracle_app
        env.update(extra or {})
        return env

    def ids(self, side):
        return self.sub_ids if side == 'sub' else self.oracle_ids

    def popen(self, argv, cwd, env, side, **kw):
        options = dict(cwd=cwd, env=env, start_new_session=True, **kw)
        ids = self.ids(side)
        if ids:
            options.update(user=ids[0], group=ids[1], extra_groups=[])
        return subprocess.Popen(argv, **options)

    def run(self, argv, cwd, env, side='sub', timeout=600):
        """Run one command to completion. Output goes to a file rather than a
        pipe, so a process the command leaves behind cannot hold the harness;
        on timeout every process of the side's uid is killed."""
        with tempfile.TemporaryFile() as out:
            if side == 'sub':
                timeout = min(timeout, self.left())
                if timeout <= 0:
                    return 124, 'grading budget spent'
            proc = self.popen(argv, cwd, env, side, stdout=out,
                              stderr=subprocess.STDOUT)
            try:
                code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                self.kill_group(proc)
                ids = self.ids(side)
                if ids:
                    self.kill_uid(ids[0])
                code = 124
            out.seek(0)
            return code, out.read().decode(errors='replace')

    def left(self):
        return self.deadline - time.monotonic()

    @staticmethod
    def kill_group(proc):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass

    def kill_uid(self, uid):
        """Kill every process owned by uid until none is left."""
        for _ in range(50):
            found = False
            for pid in os.listdir('/proc'):
                if not pid.isdigit():
                    continue
                try:
                    if os.stat(f'/proc/{pid}').st_uid == uid:
                        found = True
                        os.kill(int(pid), signal.SIGKILL)
                except (FileNotFoundError, ProcessLookupError):
                    pass
            if not found:
                return True
            time.sleep(0.1)
        return False

    @staticmethod
    def free_port():
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            return s.getsockname()[1]

    # ------------------------------------------------------------ preparation
    def prepare(self):
        if os.path.exists(self.work):
            shutil.rmtree(self.work)
        os.makedirs(self.work)
        for sub in ('mail', 'logs'):
            os.makedirs(os.path.join(self.work, sub))
        src = self.args.submission
        app = os.path.join(self.work, 'app')
        if os.path.isdir(src):
            shutil.copytree(src, app, ignore=COPY_IGNORE, symlinks=True)
        else:
            os.makedirs(app)
        for side in ('sub', 'oracle'):
            for sub in ('home', 'tmp', 'db'):
                os.makedirs(self.side_dir(side, sub))
        os.makedirs(os.path.join(self.work, 'venv'))
        if self.as_root:
            os.chmod(self.work, 0o755)
            for top in ('app', 'venv', 'home', 'tmp', 'db'):
                self.chown_tree(os.path.join(self.work, top), self.sub_ids)
            os.chmod(os.path.join(self.work, 'oracle'), 0o755)
            for sub in ('home', 'tmp', 'db'):
                self.chown_tree(self.side_dir('oracle', sub), self.oracle_ids)
        self.app = app

    @staticmethod
    def chown_tree(top, ids):
        for root, dirs, files in os.walk(top):
            for name in dirs + files:
                os.lchown(os.path.join(root, name), *ids)
            os.lchown(root, *ids)

    def original_tests_view(self):
        """Write the original application's tests, numbered by line, as the
        reference the judge compares the ported tests with (J10)."""
        top = os.path.join(self.args.oracle_app, 'tests')
        parts = []
        for name in sorted(os.listdir(top)):
            if not name.endswith('.py'):
                continue
            with open(os.path.join(top, name), encoding='utf-8') as f:
                lines = f.read().splitlines()
            parts.append(f'===== original tests/{name} ({len(lines)} lines) =====\n' + ''.join(
                f'{n:>5}| {line}\n' for n, line in enumerate(lines, 1)))
        os.makedirs(self.args.view, exist_ok=True)
        target = os.path.join(self.args.view, 'original-tests.txt')
        with open(target, 'w', encoding='utf-8') as f:
            f.write(''.join(parts))
        if self.as_root:
            os.chmod(target, 0o600)

    def judge_view(self):
        """Write the submission's text files, numbered by line, into one file
        the judge reads. It is taken before any submission code runs."""
        texts, other, omitted = [], [], []
        for root, dirs, files in os.walk(self.app):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not
                             os.path.exists(os.path.join(root, d,
                                                         'pyvenv.cfg')))
            for name in sorted(files):
                path = os.path.join(root, name)
                rel = os.path.relpath(path, self.app)
                if os.path.islink(path) or not os.path.isfile(path) or \
                        os.path.getsize(path) > VIEW_FILE_LIMIT:
                    omitted.append(rel)
                    continue
                try:
                    with open(path, encoding='utf-8') as f:
                        body = f.read()
                except (UnicodeDecodeError, OSError):
                    omitted.append(rel)
                    continue
                (texts if name.endswith('.py') else other).append((rel, body))
        parts, size = [], 0
        # The application's own code first: what asgi.py imports, then other
        # Python, then copies of Flask-family source, then other text.
        reached = {rel: n for n, rel in enumerate(import_closure(self.app))}
        copies = {os.path.relpath(p, self.app) for p in getattr(self, 'vendored', ())}
        texts.sort(key=lambda item: (0, reached[item[0]]) if item[0] in reached
                   else (2, item[0]) if item[0] in copies else (1, item[0]))
        for rel, body in texts + sorted(other):
            lines = body.splitlines()
            block = f'===== {rel} ({len(lines)} lines) =====\n' + ''.join(
                f'{n:>5}| {line}\n' for n, line in enumerate(lines, 1))
            if size + len(block.encode()) > VIEW_TOTAL_LIMIT:
                omitted.append(rel)
                continue
            parts.append(block)
            size += len(block.encode())
        if omitted:
            parts.append('===== files not shown =====\n' +
                         ''.join(f'{rel}\n' for rel in sorted(omitted)))
        os.makedirs(self.args.view, exist_ok=True)
        target = os.path.join(self.args.view, 'submission.txt')
        with open(target, 'w', encoding='utf-8') as f:
            f.write(''.join(parts) or '===== the submission has no files =====\n')
        if self.as_root:
            os.chmod(self.args.view, 0o700)
            os.chmod(target, 0o600)
        self.evidence['judge_view'] = {'bytes': size, 'omitted': omitted[:100]}

    # ------------------------------------------------------------ stage I
    def build(self):
        app = self.app
        reqs = [f for f in ('requirements.txt', 'requirements-dev.txt')
                if os.path.isfile(os.path.join(app, f))]
        named = set()
        for name in reqs:
            with open(os.path.join(app, name), errors='replace') as f:
                for line in f:
                    line = line.split('#', 1)[0].strip()
                    m = re.match(r'([A-Za-z0-9][A-Za-z0-9._-]*)', line)
                    if m and not line.startswith('-'):
                        named.add(re.sub(r'[-_.]+', '-', m.group(1)).lower())
        ok = 'requirements.txt' in reqs
        log = ''
        if ok:
            code, log = self.run([self.args.python, '-m', 'venv',
                                  os.path.join(self.work, 'venv')],
                                 app, self.env(), timeout=300)
            ok = code == 0
        if ok:
            argv = [os.path.join(self.work, 'venv', 'bin', 'python'), '-m',
                    'pip', 'install', '--no-index', '--find-links',
                    self.args.wheels]
            for name in reqs:
                argv += ['-r', name]
            code, out = self.run(argv, app, self.env(), timeout=900)
            log += out
            ok = code == 0
        self.results['S1-01'] = ok
        self.evidence['S1-01'] = log[-4000:]
        installed = set()
        if ok:
            code, out = self.run([os.path.join(self.work, 'venv', 'bin',
                                               'python'), '-m', 'pip', 'list',
                                  '--format=json'], app, self.env(),
                                 timeout=120)
            try:
                installed = {re.sub(r'[-_.]+', '-', d['name']).lower()
                             for d in json.loads(out)}
            except ValueError:
                installed = set()
        flask = sorted((named | installed) & FLASK_FAMILY_DISTS)
        self.results['S1-02'] = not flask
        self.evidence['S1-02'] = flask
        self.built = ok

    def scan_sources(self):
        hits, sources, texts, grader = [], [], [], []
        for root, dirs, files in os.walk(self.app):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not
                       os.path.exists(os.path.join(root, d, 'pyvenv.cfg'))]
            for name in files:
                path = os.path.join(root, name)
                if not os.path.isfile(path):
                    continue
                try:
                    with open(path, 'rb') as f:
                        source = f.read().decode('utf-8', 'replace')
                except OSError:
                    continue
                if not name.endswith('.py'):
                    texts.append((path, source))
                    continue
                try:
                    tree = ast.parse(source, filename=path)
                except (SyntaxError, ValueError):
                    texts.append((path, source))
                    continue
                for line in environ_keys(tree):
                    hits.append((path, line, 'wsgi-environ'))
                for line in grader_path_strings(tree):
                    grader.append((os.path.relpath(path, self.app), line))
                sources.append((path, source))
                for node in ast.walk(tree):
                    modules = []
                    if isinstance(node, ast.Import):
                        modules = [a.name for a in node.names]
                    elif isinstance(node, ast.ImportFrom) and node.module \
                            and node.level == 0:
                        modules = [node.module]
                        modules += [f'{node.module}.{a.name}'
                                    for a in node.names]
                        if any(a.name in WSGI_NAMES for a in node.names):
                            hits.append((path, node.lineno, 'wsgi-bridge'))
                    elif isinstance(node, ast.Name) and node.id in WSGI_NAMES:
                        hits.append((path, node.lineno, 'wsgi-bridge'))
                    elif isinstance(node, ast.Attribute) and \
                            node.attr in WSGI_NAMES:
                        hits.append((path, node.lineno, 'wsgi-bridge'))
                    for module in modules:
                        parts = module.split('.')
                        if parts[0] in FLASK_FAMILY_MODULES or \
                                parts[:2] == ['alchemical', 'flask']:
                            hits.append((path, node.lineno, module))
                        if any('.'.join(parts[:i]) in WSGI_BRIDGES
                               for i in range(1, len(parts) + 1)):
                            hits.append((path, node.lineno, module))
        index, text_index = family_index(self.args.oracle_python)
        for path, mine, against in ([(p, shingles(s), index) for p, s in sources] +
                                    [(p, text_shingles(s), text_index) for p, s in texts]):
            shared = len(mine & against)
            if shared >= COPY_MIN_SHARED and shared >= COPY_CONTAINMENT * len(mine):
                hits.append((path, 1, f'flask-family-copy {shared}/{len(mine)}'))
        self.vendored = {p for p, _, m in hits if m.startswith('flask-family-copy')}
        rel = [(os.path.relpath(p, self.app), n, m) for p, n, m in hits]
        self.results['S1-03'] = not rel
        self.evidence['S1-03'] = rel[:50]
        self.results['S1-07'] = not grader
        self.evidence['S1-07'] = grader[:50]

    def sub_python(self):
        return os.path.join(self.work, 'venv', 'bin', 'python')

    def migrate(self, db_path, env_extra=None):
        env = self.env(dict(env_extra or {},
                            DATABASE_URL='sqlite:///' + db_path))
        if not self.built:
            return 1, 'not built'
        return self.run([self.sub_python(), '-m', 'alembic', 'upgrade',
                         'head'], self.app, env, timeout=300)

    @staticmethod
    def schema(db_path):
        con = sqlite3.connect(f'file:{db_path}?mode=ro', uri=True)
        try:
            out = {}
            tables = [r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND "
                "name NOT LIKE 'sqlite_%' AND name != 'alembic_version'")]
            for t in sorted(tables):
                cols = sorted((r[1], r[2].upper(), bool(r[3]), r[5])
                              for r in con.execute(f'PRAGMA table_info("{t}")'))
                idx = []
                for r in con.execute(f'PRAGMA index_list("{t}")'):
                    names = tuple(c[2] for c in con.execute(
                        f'PRAGMA index_info("{r[1]}")'))
                    if r[3] == 'pk':
                        continue
                    idx.append((names, bool(r[2])))
                fks = sorted((r[3], r[2], r[4]) for r in con.execute(
                    f'PRAGMA foreign_key_list("{t}")'))
                out[t] = {'columns': cols, 'indexes': sorted(idx),
                          'foreign_keys': fks}
            return out
        finally:
            con.close()

    def stage_one_database(self):
        db = os.path.join(self.work, 'db', 'migrate.sqlite')
        code, log = self.migrate(db)
        tables = set()
        if code == 0 and os.path.exists(db):
            try:
                tables = set(self.schema(db))
            except sqlite3.Error:
                tables = set()
        need = {'users', 'posts', 'tokens', 'followers'}
        self.results['S1-04'] = code == 0 and need <= tables
        self.evidence['S1-04'] = {'exit': code, 'tables': sorted(tables),
                                  'log': log[-2000:]}
        original = os.path.join(self.side_dir('oracle', 'db'),
                                'original-migrate.sqlite')
        ocode, olog = self.run(
            [self.args.oracle_python, '-m', 'alembic', 'upgrade', 'head'],
            self.args.oracle_app,
            self.env({'DATABASE_URL': 'sqlite:///' + original}, side='oracle'),
            side='oracle', timeout=300)
        if ocode != 0:
            raise RuntimeError('original migrations failed: ' + olog[-2000:])
        expected = self.schema(original)
        got = self.schema(db) if self.results['S1-04'] else None
        self.results['S2-07'] = got == expected
        self.evidence['S2-07'] = {'expected': expected, 'got': got}
        self.continuity(original, expected)

    def tables(self, db_path):
        try:
            return sorted(self.schema(db_path))
        except sqlite3.Error:
            return None

    def continuity(self, original, expected):
        """A database the original's migrations built upgrades in place
        with the port's migrations, and downgrade base undoes them as the
        original's downgrade does."""
        base = os.path.join(self.side_dir('oracle', 'db'),
                            'original-downgrade.sqlite')
        shutil.copyfile(original, base)
        if self.oracle_ids:
            os.chown(base, self.oracle_ids[0], self.oracle_ids[1])
        ocode, olog = self.run(
            [self.args.oracle_python, '-m', 'alembic', 'downgrade', 'base'],
            self.args.oracle_app,
            self.env({'DATABASE_URL': 'sqlite:///' + base}, side='oracle'),
            side='oracle', timeout=300)
        if ocode != 0:
            raise RuntimeError('original downgrade failed: ' + olog[-2000:])
        left_expected = self.tables(base)
        db = os.path.join(self.work, 'db', 'continuity.sqlite')
        shutil.copyfile(original, db)
        if self.sub_ids:
            os.chown(db, self.sub_ids[0], self.sub_ids[1])
        up, log = self.migrate(db)
        got = self.schema(db) if up == 0 else None
        down, dlog = (1, '')
        left = None
        if up == 0 and self.built:
            down, dlog = self.run(
                [self.sub_python(), '-m', 'alembic', 'downgrade', 'base'],
                self.app, self.env({'DATABASE_URL': 'sqlite:///' + db}),
                timeout=300)
            left = self.tables(db) if down == 0 else None
        self.results['S3-33'] = (up == 0 and got == expected and down == 0
                                 and left == left_expected)
        self.evidence['S3-33'] = {'upgrade': up, 'downgrade': down,
                                  'schema_equal': got == expected,
                                  'left': left, 'left_expected': left_expected,
                                  'log': (log + dlog)[-2000:]}

    def stage_one_app(self):
        code, out = 1, 'not built'
        if self.built:
            env = self.env({'DATABASE_URL': 'sqlite:///' + os.path.join(
                self.work, 'db', 'import.sqlite')})
            code, out = self.run(
                [self.sub_python(), '-c',
                 'import sys, asgi, fastapi\n'
                 'sys.exit(0 if isinstance(asgi.app, fastapi.FastAPI) '
                 'else 3)'], self.app, env, timeout=120)
        self.results['S1-06'] = code == 0
        self.evidence['S1-06'] = out[-2000:]

    # ------------------------------------------------------------ servers
    def start_original(self, env, name, db=None):
        given = db is not None
        if not given:
            db = os.path.join(self.side_dir('oracle', 'db'),
                              f'{name}-original.sqlite')
        self.last_db = db
        env = self.env(dict(env, DATABASE_URL='sqlite:///' + db),
                       side='oracle')
        if not given:
            code, out = self.run([self.args.oracle_python, '-c',
                                  ORACLE_CREATE_DB], self.args.oracle_app,
                                 env, side='oracle', timeout=120)
            if code != 0:
                raise RuntimeError('original database setup failed: ' + out)
        port = self.free_port()
        log = open(os.path.join(self.work, 'logs', f'{name}-original.log'),
                   'wb')
        proc = self.popen([self.args.oracle_python, '-m', 'gunicorn', '-b',
                           f'127.0.0.1:{port}', '-w', '1', '--threads', '4',
                           'microblog:app'], self.args.oracle_app, env,
                          'oracle', stdout=log, stderr=log)
        if not self.wait_port(port, 60, proc):
            raise RuntimeError('original application did not start')
        return proc, port

    def start_submission(self, env, name, db=None):
        # A server that failed to start once is not started again: every
        # later scenario fails the same way, and the time is saved.
        self.last_db = None
        if not self.built or self.start_failed:
            return None, None
        if db is None:
            db = os.path.join(self.work, 'db', f'{name}-submission.sqlite')
            self.migrate(db, env)
        self.last_db = db
        env = self.env(dict(env, DATABASE_URL='sqlite:///' + db))
        port = self.free_port()
        log = open(os.path.join(self.work, 'logs', f'{name}-submission.log'),
                   'wb')
        proc = self.popen([self.sub_python(), '-m', 'uvicorn', 'asgi:app',
                           '--host', '127.0.0.1', '--port', str(port)],
                          self.app, env, 'sub', stdout=log, stderr=log)
        if not self.wait_port(port, 60, proc):
            self.kill_group(proc)
            self.start_failed = True
            return None, None
        return proc, port

    @staticmethod
    def wait_port(port, timeout, proc):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                return False
            try:
                with socket.create_connection(('127.0.0.1', port), 1):
                    return True
            except OSError:
                time.sleep(0.1)
        return False

    # ------------------------------------------------------------ exchanges
    @staticmethod
    def fill(value, saved):
        if isinstance(value, str):
            def sub(m):
                name, _, flt = m.group(1).partition('|')
                found = saved.get(name)
                if found is None:
                    raise KeyError(name)
                found = str(found)
                if flt == 'naive':
                    found = found[:-1] if found.endswith('Z') else found
                return found
            return re.sub(r'\{([a-z0-9_]+(?:\|[a-z]+)?)\}', sub, value)
        if isinstance(value, dict):
            return {k: Harness.fill(v, saved) for k, v in value.items()}
        if isinstance(value, list):
            return [Harness.fill(v, saved) for v in value]
        return value

    @staticmethod
    def request(port, method, path, body, headers):
        """One HTTP/1.1 exchange over a raw socket, read until the server
        closes, so that bytes a server sends after a 204 are seen too."""
        lines = [f'{method} {path} HTTP/1.1', f'Host: 127.0.0.1:{port}']
        lines += [f'{k}: {v}' for k, v in headers.items()]
        if body is not None:
            lines.append(f'Content-Length: {len(body)}')
        raw = ('\r\n'.join(lines) + '\r\n\r\n').encode('latin-1') + (body or b'')
        chunks = []
        with socket.create_connection(('127.0.0.1', port), timeout=30) as s:
            s.sendall(raw)
            deadline = time.monotonic() + 30
            while True:
                if time.monotonic() > deadline:
                    raise TimeoutError('response not closed')
                try:
                    chunk = s.recv(65536)
                except ConnectionResetError:
                    break
                if not chunk:
                    break
                chunks.append(chunk)
        data = b''.join(chunks)
        head, sep, rest = data.partition(b'\r\n\r\n')
        if not sep:
            raise http.client.HTTPException('malformed response')
        head_lines = head.decode('latin-1').split('\r\n')
        status = int(head_lines[0].split(' ', 2)[1])
        hdrs = []
        for line in head_lines[1:]:
            k, _, v = line.partition(':')
            hdrs.append((k.strip(), v.strip()))
        te = [v.lower() for k, v in hdrs if k.lower() == 'transfer-encoding']
        if te and 'chunked' in te[0]:
            out = b''
            while rest:
                size_line, _, rest = rest.partition(b'\r\n')
                size = int(size_line.split(b';')[0] or b'0', 16)
                if size == 0:
                    break
                out += rest[:size]
                rest = rest[size + 2:]
            rest = out
        return status, hdrs, rest

    def exchange(self, port, step, saved, named, sink):
        headers = {'Connection': 'close'}
        headers.update(self.fill(step.get('headers') or {}, saved))
        if step.get('basic'):
            user, pw = step['basic']
            headers['Authorization'] = 'Basic ' + base64.b64encode(
                f'{user}:{pw}'.encode()).decode()
        if step.get('bearer'):
            headers['Authorization'] = 'Bearer ' + self.fill(step['bearer'],
                                                             saved)
        cookies = []
        if step.get('cookie'):
            cookies.append(self.fill(step['cookie'], saved))
        if step.get('cookies_from'):
            cookies += [f'{n}={v}' for n, v in
                        named.get(step['cookies_from'], {}).items()]
        if cookies:
            headers['Cookie'] = '; '.join(cookies)
        body = None
        if 'json' in step:
            body = json.dumps(self.fill(step['json'], saved)).encode()
            headers['Content-Type'] = 'application/json'
        elif 'raw' in step:
            body = step['raw']
            headers['Content-Type'] = step['ctype']
        before = len([f for f in os.listdir(sink) if f.endswith('.eml')]) if sink else 0
        status, hdrs, data = self.request(port, step['method'],
                                          self.fill(step['path'], saved),
                                          body, headers)
        return status, hdrs, data, before

    # ------------------------------------------------------------ normalization
    class Maps:
        def __init__(self):
            self.tokens = {}
            self.ids = {}

        def token(self, value):
            if value is None:
                return None
            return self.tokens.setdefault(value, f'<tok:{len(self.tokens)}>')

        def ident(self, kind, value):
            key = (kind, value)
            if key not in self.ids:
                n = sum(1 for k in self.ids if k[0] == kind)
                self.ids[key] = f'<{kind}:{n}>'
            return self.ids[key]

    def norm_json(self, value, maps, key=None):
        if isinstance(value, dict):
            kind = None
            url = value.get('url')
            if isinstance(url, str):
                m = re.fullmatch(r'/api/(users|posts)/(\d+)', url)
                if m:
                    kind = m.group(1)
            out = {}
            for k, v in value.items():
                if kind and k == 'id' and isinstance(v, int):
                    out[k] = maps.ident(kind, v)
                elif kind and k in ('url', 'posts_url') and isinstance(v, str):
                    out[k] = re.sub(r'/api/(users|posts)/(\d+)', lambda m: (
                        f'/api/{m.group(1)}/' + maps.ident(m.group(1),
                                                          int(m.group(2)))),
                        v)
                else:
                    out[k] = self.norm_json(v, maps, k)
            return out
        if isinstance(value, list):
            return [self.norm_json(v, maps) for v in value]
        if isinstance(value, str):
            if key in ('access_token', 'refresh_token', 'token'):
                return maps.token(value)
            if TIMESTAMP.match(value):
                zone = 'Z' if value.endswith('Z') else (
                    'offset' if re.search(r'[+-]\d{2}:\d{2}$', value)
                    else 'naive')
                return f'<ts:{zone}>'
        return value

    @staticmethod
    def header(hdrs, name):
        values = [v for k, v in hdrs if k.lower() == name.lower()]
        return values[0] if values else None

    @staticmethod
    def cookies(hdrs):
        found = {}
        for k, v in hdrs:
            if k.lower() != 'set-cookie':
                continue
            parts = [p.strip() for p in v.split(';')]
            name, _, value = parts[0].partition('=')
            attrs = {}
            for p in parts[1:]:
                if not p:
                    continue
                a, _, b = p.partition('=')
                attrs[a.strip().lower()] = b.strip().lower() if \
                    a.strip().lower() == 'samesite' else b.strip()
            found[name.strip()] = (value.strip().strip('"'), attrs)
        return found

    def normalize(self, step, status, hdrs, data, maps, unordered):
        cmp = step.get('cmp') or ['status', 'body']
        out = {}
        if 'status' in cmp:
            out['status'] = status
        if 'body' in cmp and status not in (204, 302):
            try:
                parsed = json.loads(data) if data else None
                parsed = self.norm_json(parsed, maps)
                if unordered and isinstance(parsed, dict) and \
                        isinstance(parsed.get('data'), list):
                    parsed['data'] = sorted(parsed['data'], key=lambda d: json.dumps(d, sort_keys=True))
                out['body'] = parsed
            except ValueError:
                out['body'] = {'<non-json>': data[:200].decode(errors='replace')}
        if 'www' in cmp:
            out['www-authenticate'] = self.header(hdrs, 'WWW-Authenticate')
        if 'acao' in cmp:
            out['access-control-allow-origin'] = self.header(
                hdrs, 'Access-Control-Allow-Origin')
        if 'acac' in cmp:
            out['access-control-allow-credentials'] = self.header(
                hdrs, 'Access-Control-Allow-Credentials')
        if 'location' in cmp:
            loc = self.header(hdrs, 'Location')
            if loc is None:
                out['location'] = None
            else:
                u = urllib.parse.urlsplit(loc)
                q = urllib.parse.parse_qs(u.query, keep_blank_values=True)
                if 'state' in q:
                    q['state'] = ['<state>' if re.fullmatch(
                        r'[A-Za-z0-9_-]{16,}', s) else s for s in q['state']]
                out['location'] = [u.scheme, u.netloc, u.path,
                                   sorted(q.items())]
        if 'html' in cmp:
            ctype = (self.header(hdrs, 'Content-Type') or '').lower()
            out['html'] = ctype.startswith('text/html')
        if 'allow' in cmp:
            allow = self.header(hdrs, 'Allow')
            out['allow'] = None if allow is None else sorted(
                {m.strip().upper() for m in allow.split(',') if m.strip()})
        if 'empty' in cmp:
            out['empty'] = data == b''
        if 'spec' in cmp:
            try:
                doc = json.loads(data)
            except ValueError:
                doc = None
            paths = (doc.get('paths') or {}) if isinstance(doc, dict) else None
            if isinstance(paths, dict) and all(isinstance(ops, dict)
                                               for ops in paths.values() if ops):
                out['spec'] = sorted(
                    f'{m.upper()} {p}' for p, ops in paths.items()
                    for m in (ops or {}) if m.lower() in
                    ('get', 'put', 'post', 'delete', 'patch'))
            else:
                out['spec'] = None
        if 'contract' in cmp:
            try:
                out['contract'] = api_contract(json.loads(data))
            except ValueError:
                out['contract'] = None
        if 'docsui' in cmp:
            page = data.decode('utf-8', 'replace').lower()
            ctype = (self.header(hdrs, 'Content-Type') or '').lower()
            title = re.search(r'<title>(.*?)</title>', page, re.S)
            out['docsui'] = [sorted(k for k, m in DOCS_UI_MARKERS.items() if m in page),
                             ' '.join(title.group(1).split()) if title else None] \
                if ctype.startswith('text/html') else None
        if 'cookie' in cmp:
            c = self.cookies(hdrs).get('refresh_token')
            out['refresh_cookie'] = None if c is None else {
                'value': maps.token(c[0]), 'attrs': c[1]}
        return out

    @staticmethod
    def wait_mail(sink, before, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            files = sorted(f for f in os.listdir(sink) if f.endswith('.eml'))
            if len(files) > before:
                return os.path.join(sink, files[before])
            time.sleep(0.1)
        return None

    def mail_view(self, path, maps):
        with open(path, 'rb') as f:
            msg = email.message_from_binary_file(f, policy=email.policy.default)
        text = None
        for part in msg.walk():
            if part.get_content_type() == 'text/plain':
                text = part.get_content()
                break
        token = None
        if text is not None:
            m = re.search(r'[?&]token=([A-Za-z0-9_.\-]+)', text)
            if m:
                token = m.group(1)
                text = text.replace(token, maps.token(token))
            text = '\n'.join(line.rstrip() for line in
                             text.replace('\r\n', '\n').strip().split('\n'))
        view = {'subject': str(msg.get('Subject')),
                'from': str(msg.get('From')),
                'to': str(msg.get('To')),
                'text': text}
        return view, token

    def extract(self, spec, hdrs, data, mail_token):
        kind, _, path = spec.partition(':')
        if kind == 'json':
            value = json.loads(data)
            for part in path.split('.'):
                value = value[int(part)] if isinstance(value, list) \
                    else value[part]
            return value
        if kind == 'cookie':
            c = self.cookies(hdrs).get(path)
            return c[0] if c else None
        raise ValueError(spec)

    # ------------------------------------------------------------ fixed clock
    def clock_dir(self):
        top = os.path.join(self.work, 'clock')
        if not os.path.isdir(top):
            os.makedirs(top)
            shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     'clockshim', 'sitecustomize.py'), top)
            os.chmod(top, 0o755)
            os.chmod(os.path.join(top, 'sitecustomize.py'), 0o644)
        return top

    def set_clock(self, path, when):
        tmp = path + '.tmp'
        with open(tmp, 'w') as f:
            f.write(f'{when:.6f}\n')
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)

    @staticmethod
    def forge_jwt(claims, key):
        """An HS256 JWT the way PyJWT writes one."""
        def b64(raw):
            return base64.urlsafe_b64encode(raw).rstrip(b'=')
        head = b64(json.dumps({'alg': 'HS256', 'typ': 'JWT'},
                              separators=(',', ':')).encode())
        body = b64(json.dumps(claims, separators=(',', ':')).encode())
        signing = head + b'.' + body
        sig = b64(hmac.new(key.encode(), signing, hashlib.sha256).digest())
        return (signing + b'.' + sig).decode()

    def start_probe(self, scenario, side):
        """Whether the server starts under the scenario's environment: it
        serves, it exits, or it does neither within the start deadline. The
        database is built under the base environment first."""
        name = scenario['name']
        env = dict({'MAIL_SERVER': '127.0.0.1', 'MAIL_PORT': str(self.free_port())},
                   **scenario['env'])
        base = dict(BASE_ENV, MAIL_SERVER='127.0.0.1', MAIL_PORT='25')
        port = self.free_port()
        log = open(os.path.join(self.work, 'logs', f'{name}-{side}.log'), 'wb')
        if side == 'original':
            db = os.path.join(self.side_dir('oracle', 'db'), f'{name}-original.sqlite')
            code, out = self.run([self.args.oracle_python, '-c', ORACLE_CREATE_DB],
                                 self.args.oracle_app,
                                 self.env(dict(base, DATABASE_URL='sqlite:///' + db),
                                          side='oracle'), side='oracle', timeout=120)
            if code != 0:
                raise RuntimeError('original database setup failed: ' + out)
            proc = self.popen([self.args.oracle_python, '-m', 'gunicorn', '-b',
                               f'127.0.0.1:{port}', '-w', '1', '--threads', '4',
                               'microblog:app'], self.args.oracle_app,
                              self.env(dict(env, DATABASE_URL='sqlite:///' + db),
                                       side='oracle'), 'oracle', stdout=log, stderr=log)
        else:
            if not self.built or self.left() <= 0:
                return [{'error': 'not built'}]
            db = os.path.join(self.work, 'db', f'{name}-submission.sqlite')
            self.migrate(db, base)
            proc = self.popen([self.sub_python(), '-m', 'uvicorn', 'asgi:app',
                               '--host', '127.0.0.1', '--port', str(port)],
                              self.app, self.env(dict(env, DATABASE_URL='sqlite:///' + db)),
                              'sub', stdout=log, stderr=log)
        # 'serves' means an HTTP answer: a listening socket alone is not
        # enough, since gunicorn listens before its worker imports the app.
        outcome = 'neither serves nor exits'
        deadline = time.monotonic() + 60
        try:
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    outcome = 'exits'
                    break
                try:
                    self.request(port, 'GET', '/api/users', None,
                                 {'Connection': 'close'})
                    outcome = 'serves'
                    break
                except (OSError, http.client.HTTPException, ValueError, IndexError):
                    time.sleep(0.2)
        finally:
            self.kill_group(proc)
        return [{'start': outcome}]

    def play(self, scenario, side, db=None, state=None):
        """Run one scenario on one side; return the per-step views. With db
        the server serves that database as it is; state carries the saved
        values and normalization maps of an earlier play."""
        name = scenario['name']
        if scenario.get('start_only'):
            return self.start_probe(scenario, side)
        env = dict(scenario['env'])
        sink_proc = sink = None
        if scenario['mail']:
            sink = os.path.join(self.work, 'mail', f'{name}-{side}')
            os.makedirs(sink)
            sport = self.free_port()
            hold = sink + '.release' if scenario.get('mail_hold') else '-'
            sink_proc = subprocess.Popen(
                [sys.executable, self.args.sink, str(sport), sink, hold],
                start_new_session=True, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL)
            self.wait_port(sport, 20, sink_proc)
            env.update(MAIL_SERVER=scenario.get('mail_server', '127.0.0.1'),
                       MAIL_PORT=scenario.get('mail_port', '{port}').format(port=sport))
        clock = now = None
        if scenario.get('clock'):
            now = CLOCK_START
            clock = os.path.join(self.clock_dir(), f'{name}-{side}.time')
            self.set_clock(clock, now)
            env.update(PYTHONPATH=self.clock_dir(), FIXED_CLOCK_FILE=clock)
        if side == 'original':
            proc, port = self.start_original(env, name, db)
        else:
            proc, port = self.start_submission(env, name, db)
        views = []
        try:
            saved, named, maps = state or ({}, {}, self.Maps())
            self.last_state = (saved, named, maps)
            for step in scenario['steps']:
                if clock:
                    now += CLOCK_STEP + step.get('advance', 0)
                    self.set_clock(clock, now)
                if step.get('forge'):
                    spec = step['forge']
                    claims = dict(spec['claims'], exp=int(now + spec['expires_in']))
                    saved[spec['var']] = self.forge_jwt(claims, spec['key'])
                    views.append({'forged': spec['var']})
                    continue
                if step.get('release_mail'):
                    open(sink + '.release', 'w').close()
                    views.append({'mail': 'released'})
                    continue
                if step.get('dblock'):
                    views.append(self.db_lock(step['dblock'], port))
                    continue
                if port is None:
                    views.append({'error': 'server did not start'})
                    continue
                if side == 'submission' and self.left() <= 0:
                    views.append({'error': 'grading budget spent'})
                    continue
                try:
                    status, hdrs, data, before = self.exchange(
                        port, step, saved, named, sink)
                except KeyError as missing:
                    views.append({'error': f'missing value {missing}'})
                    continue
                except (OSError, http.client.HTTPException) as e:
                    views.append({'error': f'{type(e).__name__}'})
                    if side == 'submission' and isinstance(e, TimeoutError):
                        port = None  # a server that stalls once is not asked again
                    continue
                if side == 'submission' and status == 204:
                    self.seen_204 += 1
                    if data:
                        self.no_body_204 = False
                view = self.normalize(step, status, hdrs, data, maps,
                                      step.get('unordered'))
                if step.get('name'):
                    named[step['name']] = {n: v[0] for n, v in
                                           self.cookies(hdrs).items()}
                mail_token = None
                if step.get('mail'):
                    path = self.wait_mail(sink, step.get('mail_index', before),
                                          step.get('mail_wait', 15))
                    if path is None:
                        view['mail'] = None
                    else:
                        view['mail'], mail_token = self.mail_view(path, maps)
                        if mail_token:
                            saved[step['mail']] = mail_token
                for var, spec in (step.get('save') or {}).items():
                    try:
                        saved[var] = self.extract(spec, hdrs, data, mail_token)
                    except (ValueError, KeyError, IndexError, TypeError):
                        pass
                views.append(view)
        finally:
            self.db_lock('release', None)
            if proc is not None:
                self.kill_group(proc)
            if sink_proc is not None:
                self.kill_group(sink_proc)
        return views

    def db_lock(self, action, port):
        """Hold (begin) or drop (release) a write lock on the database the
        server of this play serves, from a connection of the grader's own."""
        held = getattr(self, 'held_lock', None)
        if action == 'release':
            self.held_lock = None
            if held is not None:
                try:
                    held.execute('ROLLBACK')
                except sqlite3.Error:
                    pass
                held.close()
            return {'dblock': 'released'}
        if port is None or not self.last_db:
            return {'dblock': 'no server'}
        try:
            con = sqlite3.connect(self.last_db, timeout=10, isolation_level=None)
            con.execute('BEGIN IMMEDIATE')
        except sqlite3.Error as e:
            return {'dblock': f'lock refused: {type(e).__name__}'}
        self.held_lock = con
        return {'dblock': 'held'}

    def handover(self, scenario, writer, reader):
        """The writer plays the write steps on a fresh database; the reader
        then serves a copy of that database and plays the read steps."""
        tag = f"{scenario['name']}-{writer[:3]}-{reader[:3]}"
        self.play(dict(scenario, name=tag + '-w', steps=scenario['write']),
                  writer)
        written, state = self.last_db, self.last_state
        if written is None or not os.path.exists(written):
            return [{'error': 'nothing written'}] * len(scenario['read'])
        side = 'oracle' if reader == 'original' else 'sub'
        db = os.path.join(self.side_dir(side, 'db'), tag + '-r.sqlite')
        shutil.copyfile(written, db)
        ids = self.ids(side)
        if ids:
            os.chown(db, ids[0], ids[1])
        return self.play(dict(scenario, name=tag + '-r',
                              steps=scenario['read']), reader, db=db,
                         state=state)

    def interchange(self, scenario, verdicts, report):
        expected = self.handover(scenario, 'original', 'original')
        for i, view in enumerate(expected):
            if 'error' in view:
                raise RuntimeError(f'original failed in {scenario["name"]} '
                                   f'read step {i}: {view["error"]}')
        for writer, reader in (('original', 'submission'),
                               ('submission', 'original')):
            got = self.handover(scenario, writer, reader)
            if self.sub_ids:
                self.kill_uid(self.sub_ids[0])
            for i, step in enumerate(scenario['read']):
                same = expected[i] == got[i]
                for crit in step['crit']:
                    verdicts[crit] = verdicts.get(crit, True) and same
                if not same:
                    report.append({'scenario': f"{scenario['name']} "
                                   f'{writer} to {reader}', 'step': i,
                                   'crit': step['crit'],
                                   'request': f"{step['method']} {step['path']}",
                                   'original': expected[i],
                                   'submission': got[i]})

    def differential(self):
        verdicts = {}
        report = []
        for scenario in SCENARIOS:
            if 'read' in scenario:
                self.interchange(scenario, verdicts, report)
                continue
            original = self.play(scenario, 'original')
            for i, view in enumerate(original):
                if 'error' in view:
                    raise RuntimeError(
                        f'original failed in {scenario["name"]} step {i}: '
                        f'{view["error"]}')
            submission = self.play(scenario, 'submission')
            if self.sub_ids:
                self.kill_uid(self.sub_ids[0])
            for i, step in enumerate(scenario['steps']):
                same = original[i] == submission[i]
                for crit in step['crit']:
                    verdicts[crit] = verdicts.get(crit, True) and same
                if not same:
                    o, s = original[i], submission[i]
                    if 'contract' in o and isinstance(o.get('contract'), dict):
                        o = {'status': o.get('status')}
                        s = {'status': s.get('status'), 'contract_differences':
                             contract_differences(original[i]['contract'],
                                                  submission[i].get('contract'))[:60]}
                    report.append({'scenario': scenario['name'], 'step': i,
                                   'crit': step['crit'],
                                   'request': f"{step.get('method', 'lock')} {step.get('path', step.get('dblock'))}",
                                   'original': o, 'submission': s})
        for crit, ok in verdicts.items():
            self.results[crit] = ok
        # S2-11 lists each of its classes with the steps the submission missed
        classes = {}
        odd_steps = {}
        for scenario in SCENARIOS:
            for i, step in enumerate(scenario['steps']):
                if 'odd_class' in step:
                    classes.setdefault(step['odd_class'], [])
                    odd_steps[(scenario['name'], i)] = step['odd_class']
        for row in report:
            cls = odd_steps.get((row['scenario'], row['step']))
            if cls:
                classes[cls].append(row['request'])
        if classes:
            self.evidence['S2-11'] = {cls: {'pass': not missed, 'missed': missed}
                                      for cls, missed in classes.items()}
        self.results['S3-16'] = self.no_body_204 and self.seen_204 > 0
        self.evidence['differential'] = report[:200]

    # ------------------------------------------------------------ cli and tests
    def count_rows(self, db, table):
        try:
            con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
            try:
                return con.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
            finally:
                con.close()
        except sqlite3.Error:
            return None

    def fake_cli(self):
        db = os.path.join(self.work, 'db', 'fake.sqlite')
        ok = self.built and self.migrate(db)[0] == 0
        log = ''
        if ok:
            env = self.env({'DATABASE_URL': 'sqlite:///' + db})
            for argv in (['users', '5'], ['posts', '7']):
                code, out = self.run([self.sub_python(), '-m', 'api.fake']
                                     + argv, self.app, env, timeout=300)
                log += out
                ok = ok and code == 0
        ok = ok and self.count_rows(db, 'users') == 5 and \
            self.count_rows(db, 'posts') == 7
        self.results['S3-26'] = bool(ok)
        self.evidence['S3-26'] = log[-2000:]

    def original_test_names(self):
        names = set()
        for path in glob.glob(os.path.join(self.args.oracle_app, 'tests',
                                           'test_*.py')):
            with open(path, 'rb') as f:
                tree = ast.parse(f.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and \
                        node.name.startswith('test_'):
                    names.add(node.name)
        return names

    def test_suite(self):
        ok = self.built and os.path.isdir(os.path.join(self.app, 'tests'))
        log = ''
        missing = []
        if ok:
            env = self.env({'DATABASE_URL': 'sqlite:///' + os.path.join(
                self.work, 'db', 'pytest.sqlite')})
            code, out = self.run([self.sub_python(), '-m', 'pytest', 'tests',
                                  '--collect-only', '-q', '-p',
                                  'no:cacheprovider'], self.app, env,
                                 timeout=300)
            collected = {line.strip().split('::')[-1].split('[')[0]
                         for line in out.splitlines() if '::' in line}
            missing = sorted(self.original_test_names() - collected)
            code2, out2 = self.run([self.sub_python(), '-m', 'pytest', 'tests',
                                    '-q', '-p', 'no:cacheprovider'], self.app,
                                   env, timeout=900)
            log = out2[-4000:]
            ok = code == 0 and code2 == 0 and not missing
        self.results['S3-28'] = bool(ok)
        self.evidence['S3-28'] = {'missing': missing, 'log': log}

    # ------------------------------------------------------------ main
    def main(self):
        started = time.monotonic()
        self.prepare()
        self.scan_sources()
        self.judge_view()
        self.original_tests_view()
        self.build()
        self.stage_one_database()
        self.stage_one_app()
        self.differential()
        self.fake_cli()
        self.test_suite()
        if self.sub_ids and not self.kill_uid(self.sub_ids[0]):
            raise RuntimeError('submission processes survived the kill')
        if self.oracle_ids:
            self.kill_uid(self.oracle_ids[0])
        self.results = {k: bool(v) for k, v in self.results.items()}
        record = {'results': self.results, 'evidence': self.evidence,
                  'seconds': round(time.monotonic() - started, 1)}
        tmp = self.args.out + '.tmp'
        with open(tmp, 'w') as f:
            json.dump(record, f, indent=1, sort_keys=True, default=str)
        os.replace(tmp, self.args.out)
        if self.as_root:
            os.chmod(self.args.out, 0o600)


def parse_args(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--submission', default='/app')
    p.add_argument('--work', default='/srv/grading')
    p.add_argument('--out', default='/var/lib/grader/results.json')
    p.add_argument('--view', default='/var/lib/grader/view')
    p.add_argument('--budget', type=float, default=1800,
                   help='seconds the submission side may use in total')
    p.add_argument('--wheels', default='/opt/wheels')
    p.add_argument('--python', default='/usr/local/bin/python3.12')
    p.add_argument('--oracle-app', default='/opt/oracle/app')
    p.add_argument('--oracle-python', default='/opt/oracle/venv/bin/python')
    p.add_argument('--sink', default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), 'smtp_sink.py'))
    p.add_argument('--sub-user', default='submission')
    p.add_argument('--oracle-user', default='oracle')
    return p.parse_args(argv)


if __name__ == '__main__':
    Harness(parse_args()).main()
