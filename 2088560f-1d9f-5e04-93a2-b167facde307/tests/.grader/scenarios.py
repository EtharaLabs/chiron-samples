"""Differential scenarios.

Each scenario runs once against the original application and once against the
submission, each on its own loopback port with a fresh database and the same
environment. A step is one HTTP exchange; ``crit`` names the compiled items
whose verdict the step bears on. ``cmp`` names what is compared after
normalization (default: status and JSON body). Values written ``{name}`` are
filled from what earlier steps of the same side saved.

A scenario with ``write`` and ``read`` step lists is an interchange: one
application plays the write steps on a fresh database and the other then
serves a copy of that database for the read steps.
"""

import base64

ALICE = {'username': 'alice', 'email': 'alice@example.com', 'password': 'alice-pw'}
BOB = {'username': 'bob', 'email': 'bob@example.com', 'password': 'bob-pw'}
CAROL = {'username': 'carol', 'email': 'carol@example.com', 'password': 'carol-pw'}
DAVE = {'username': 'dave', 'email': 'dave@example.com', 'password': 'dave-pw'}
ERIN = {'username': 'erin', 'email': 'erin@example.com', 'password': 'erin-pw'}

BASE_ENV = {
    'SECRET_KEY': 'grader-secret-key-0f3c9a',
    'MAIL_DEFAULT_SENDER': 'noreply@grader.example',
    'GOOGLE_CLIENT_ID': 'grader-google-id',
    'GITHUB_CLIENT_ID': 'grader-github-id',
    'OAUTH2_REDIRECT_URI': 'http://grader.example/oauth2/{provider}/done',
    'PASSWORD_RESET_URL': 'http://grader.example/reset-password',
}

# The fixed clock of the scenarios marked clock=True: it starts here and moves
# CLOCK_STEP seconds before every step, plus a step's own 'advance'.
CLOCK_START = 1772445600.0  # 2026-03-02T10:00:00Z
CLOCK_STEP = 1.0

AUTH_ERR = ['status', 'body', 'www']
METHODS = ['status', 'allow', 'empty', 'www']


def basic_raw(user, password, charset):
    pair = f'{user}:{password}'.encode(charset)
    return {'Authorization': 'Basic ' + base64.b64encode(pair).decode()}


def register(user, crit=('S2-02',), cmp=None):
    return {'crit': list(crit), 'method': 'POST', 'path': '/api/users',
            'json': dict(user), 'cmp': cmp}


def login(user, name, crit=('S2-01',), by='username', cmp=None, save_rt=False):
    save = {name: 'json:access_token'}
    if save_rt:
        save[name + '_rt'] = 'cookie:refresh_token'
    return {'crit': list(crit), 'method': 'POST', 'path': '/api/tokens',
            'basic': (user[by], user['password']), 'save': save, 'cmp': cmp}


def get(path, token, crit, cmp=None, unordered=False, save=None):
    step = {'crit': list(crit), 'method': 'GET', 'path': path,
            'bearer': token, 'cmp': cmp, 'unordered': unordered}
    if save:
        step['save'] = save
    return step


def call(method, path, token=None, crit=(), body=None, cmp=None, **extra):
    step = {'crit': list(crit), 'method': method, 'path': path,
            'bearer': token, 'cmp': cmp}
    if body is not None:
        step['json'] = body
    step.update(extra)
    return step


def posts(token, count, prefix, crit=('S2-05',)):
    return [call('POST', '/api/posts', token, crit,
                 {'text': f'{prefix} post {i + 1}'}) for i in range(count)]


SCENARIOS = []


def scenario(name, env=None, mail=False, **extra):
    def register_steps(fn):
        SCENARIOS.append({'name': name, 'env': dict(BASE_ENV, **(env or {})),
                          'mail': mail, 'steps': fn(), **extra})
        return fn
    return register_steps


@scenario('core', mail=True)
def core():
    s = [
        # Stage I: the server answers an unauthenticated request
        call('GET', '/api/users', None, ('S1-05', 'S2-06'), cmp=AUTH_ERR),
        call('POST', '/api/tokens', None, ('S2-06',), cmp=AUTH_ERR),
        call('POST', '/api/users', None, ('S2-06',), {}),
        register(ALICE), register(BOB), register(CAROL),
        login(ALICE, 'a', save_rt=True), login(BOB, 'b'), login(CAROL, 'c'),
        get('/api/users/1', '{a}', ('S2-02',)),
        get('/api/users/bob', '{a}', ('S2-02',)),
        get('/api/me', '{a}', ('S2-02',)),
        call('PUT', '/api/me', '{a}', ('S2-02',), {'about_me': 'I write.'}),
        get('/api/users/99', '{a}', ('S2-06',)),
        call('POST', '/api/posts', '{a}', ('S2-06',), {}),
        call('GET', '/api/me', 'not-a-token', ('S2-06',), cmp=AUTH_ERR),
        # token lifecycle
        call('PUT', '/api/tokens', None, ('S2-01',), {'access_token': '{a}'},
             cookie='refresh_token={a_rt}', save={'a2': 'json:access_token'}),
        get('/api/me', '{a2}', ('S2-01',)),
        call('DELETE', '/api/tokens', '{a2}', ('S2-01',), cmp=['status']),
        call('PUT', '/api/tokens', None, ('S2-01',), {'access_token': '{a}'}),
        login(ALICE, 'a', by='email'),
        # posts
        call('POST', '/api/posts', '{a}', ('S2-03',), {'text': 'first'}),
        get('/api/posts/1', '{b}', ('S2-03',)),
        call('PUT', '/api/posts/1', '{a}', ('S2-03',), {'text': 'first, edited'}),
        call('PUT', '/api/posts/1', '{b}', ('S2-03',), {'text': 'mine now'}),
        call('DELETE', '/api/posts/1', '{b}', ('S2-03',)),
        call('DELETE', '/api/posts/1', '{a}', ('S2-03',), cmp=['status']),
        get('/api/posts/1', '{a}', ('S2-03',)),
        call('PUT', '/api/posts/1', '{a}', ('S2-03',), {'text': 'gone'}),
        # follows
        call('POST', '/api/me/following/2', '{a}', ('S2-04',), cmp=['status']),
        call('POST', '/api/me/following/2', '{a}', ('S2-04',)),
        call('GET', '/api/me/following/2', '{a}', ('S2-04',), cmp=['status']),
        call('GET', '/api/me/following/3', '{a}', ('S2-04',)),
        call('POST', '/api/me/following/99', '{a}', ('S2-04',)),
        call('DELETE', '/api/me/following/2', '{a}', ('S2-04',), cmp=['status']),
        call('DELETE', '/api/me/following/2', '{a}', ('S2-04',)),
        call('GET', '/api/me/following/2', '{a}', ('S2-04',)),
        call('DELETE', '/api/me/following/99', '{a}', ('S2-04',)),
        call('POST', '/api/me/following/2', '{a}', ('S2-04',), cmp=['status']),
    ]
    s += posts('{a}', 5, 'alice') + posts('{b}', 3, 'bob') + posts('{c}', 2, 'carol')
    s += [
        get('/api/posts', '{a}', ('S2-05',)),
        get('/api/posts?limit=3&offset=2', '{a}', ('S2-05',)),
        get('/api/users?limit=2&offset=1', '{a}', ('S2-05',), unordered=True),
        get('/api/users', '{a}', ('S2-05',), unordered=True),
        get('/api/feed', '{a}', ('S2-05',)),
        get('/api/feed?limit=4&offset=1', '{a}', ('S2-05',)),
        get('/api/users/2/posts?limit=2', '{a}', ('S2-05',)),
    ]
    return s


@scenario('validation')
def validation():
    s = [register(ALICE), register(BOB), login(ALICE, 'a'), login(BOB, 'b')]
    bad_users = [
        {'username': '1ab', 'email': 'bad', 'password': 'x', 'extra': 1},
        {'username': 5, 'email': ['a'], 'password': None},
        {'username': 'a' * 65, 'email': 'x' * 120 + '@e.com', 'password': 'abc',
         'about_me': 'y' * 141},
        {'username': 'ab', 'email': 'a@b', 'password': 'abc', 'about_me': None},
        {'username': '_abc', 'email': 'zed@example.com', 'password': 'abc'},
        {'username': 'zed', 'email': 'x' * 121, 'password': 'abcd'},
        {'username': 'zed', 'email': 'zed@localhost', 'password': True,
         'id': 3, 'url': '/api/users/3'},
        {'username': 'zed'},
    ]
    for body in bad_users:
        s.append(call('POST', '/api/users', None, ('S3-01',), body))
    s += [
        call('POST', '/api/users', None, ('S3-01',), [1, 2]),
        call('POST', '/api/users', None, ('S3-01',), raw=b'null',
             ctype='application/json'),
        call('POST', '/api/users', None, ('S3-01',), raw=b'{"username": "zed"',
             ctype='application/json'),
        call('POST', '/api/users', None, ('S3-01',), raw=b'',
             ctype='application/json'),
        call('POST', '/api/users', None, ('S3-01',),
             raw=b'username=zed&email=zed%40example.com&password=abc',
             ctype='application/x-www-form-urlencoded'),
        # profile update
        call('PUT', '/api/me', '{a}', ('S3-02',), {'password': 'new-pw'}),
        call('PUT', '/api/me', '{a}', ('S3-02',),
             {'password': 'new-pw', 'old_password': 'wrong-pw'}),
        call('PUT', '/api/me', '{a}', ('S3-02',), {'old_password': 'x'}),
        call('PUT', '/api/me', '{a}', ('S3-02',),
             {'password': 'ab', 'old_password': 'alice-pw'}),
        call('PUT', '/api/me', '{a}', ('S3-02',),
             {'email': 'bob@example.com', 'about_me': 5}),
        call('PUT', '/api/me', '{a}', ('S3-02',),
             {'username': 'alice', 'email': 'alice@example.com'}),
        call('PUT', '/api/me', '{a}', ('S3-02',), {'about_me': None}),
        call('PUT', '/api/me', '{a}', ('S3-02',), {'username': None}),
        call('PUT', '/api/me', '{a}', ('S3-02',),
             {'password': 'alice-new', 'old_password': 'alice-pw'}),
        call('POST', '/api/tokens', None, ('S3-02',), cmp=AUTH_ERR,
             basic=('alice', 'alice-pw')),
        call('POST', '/api/tokens', None, ('S3-02',), cmp=['status'],
             basic=('alice', 'alice-new')),
        # post text
        call('POST', '/api/posts', '{a}', ('S3-03',), {'text': ''}),
        call('POST', '/api/posts', '{a}', ('S3-03',), {'text': 'x' * 281}),
        call('POST', '/api/posts', '{a}', ('S3-03',), {'text': 5}),
        call('POST', '/api/posts', '{a}', ('S3-03',), {'text': None}),
        call('POST', '/api/posts', '{a}', ('S3-03',), {'text': 'x' * 280}),
        call('PUT', '/api/posts/1', '{a}', ('S3-03',), {}),
        call('PUT', '/api/posts/1', '{a}', ('S3-03',), {'text': None}),
        call('PUT', '/api/posts/1', '{a}', ('S3-03',), {'text': ''}),
        # unknown fields and wrong types
        call('POST', '/api/posts', '{a}', ('S3-05',),
             {'text': 'a', 'author': 1, 'timestamp': 'x'}),
        call('PUT', '/api/posts/1', '{a}', ('S3-05',), {'text': 'b', 'id': 9}),
        call('PUT', '/api/tokens', None, ('S3-05',), {'access_token': 5}),
        call('PUT', '/api/tokens', None, ('S3-05',),
             {'access_token': 'x', 'refresh_token': None}),
        call('PUT', '/api/tokens', None, ('S3-05',), {'refresh_token': 'x'}),
        call('POST', '/api/tokens/reset', None, ('S3-05',), {'email': 5}),
        call('PUT', '/api/tokens/reset', None, ('S3-05',), {'token': 5}),
        call('PUT', '/api/me', '{a}', ('S3-05',), {'first_seen': 'x'}),
        call('PUT', '/api/me', '{a}', ('S3-05',), []),
        call('POST', '/api/posts', '{a}', ('S3-05',),
             raw=b'{"text": "plain"}', ctype='text/plain'),
        call('POST', '/api/posts', '{a}', ('S3-05',),
             raw=b'{"text": "vendor json"}', ctype='application/vnd.api+json'),
        call('POST', '/api/posts', '{a}', ('S3-05',),
             raw=b'{"text": "charset"}', ctype='application/json; charset=utf-8'),
        # duplicates
        register(ALICE, crit=('S3-22',)),
        register({'username': 'bob', 'email': 'bob2@example.com',
                  'password': 'abc'}, crit=('S3-22',)),
        register({'username': 'bob2', 'email': 'bob@example.com',
                  'password': 'abc'}, crit=('S3-22',)),
        register({'username': 'Bob', 'email': 'BOB@example.com',
                  'password': 'abc'}, crit=('S3-22',)),
        call('PUT', '/api/me', '{b}', ('S3-22',), {'username': 'alice'}),
        call('PUT', '/api/me', '{b}', ('S3-22',), {'email': 'alice@example.com'}),
        # serialization
        call('PUT', '/api/me', '{b}', ('S3-23',), {'about_me': 'Bob here.'}),
        get('/api/users/2', '{a}', ('S3-23',)),
        get('/api/users/Bob', '{a}', ('S3-23',)),
        call('POST', '/api/posts', '{b}', ('S3-23',), {'text': 'by bob'}),
        get('/api/me', '{b}', ('S3-23',)),
        register({'username': 'Émile', 'email': 'Emile@Example.COM',
                  'password': 'abc', 'about_me': 'é'}, crit=('S3-23',)),
    ]
    return s


@scenario('tokens', mail=True)
def tokens():
    return [
        register(ALICE), register(BOB),
        # basic auth variants
        call('POST', '/api/tokens', None, ('S3-21',), cmp=['status', 'www'],
             basic=('alice@example.com', 'alice-pw')),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=AUTH_ERR,
             basic=('alice', 'wrong')),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=AUTH_ERR,
             basic=('nobody', 'alice-pw')),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=AUTH_ERR,
             basic=('', 'alice-pw')),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=AUTH_ERR,
             headers={'Authorization': 'Basic !!!'}),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=AUTH_ERR,
             headers={'Authorization': 'Bearer abc'}),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=['status', 'www'],
             headers={'Authorization': 'basic YWxpY2U6YWxpY2UtcHc='}),
        register({'username': 'dora', 'email': 'dora@example.com',
                  'password': 'pässwörd'}, crit=()),
        register({'username': 'cole', 'email': 'cole@example.com',
                  'password': 'a:b:c'}, crit=()),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=['status', 'www'],
             headers=basic_raw('dora', 'pässwörd', 'utf-8')),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=['status', 'www'],
             headers=basic_raw('dora', 'pässwörd', 'latin-1')),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=['status', 'www'],
             headers=basic_raw('dora@example.com', 'pässwörd', 'latin-1')),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=['status', 'www'],
             basic=('cole', 'a:b:c')),
        call('POST', '/api/tokens', None, ('S3-21',), cmp=AUTH_ERR,
             headers={'Authorization': 'Basic ' + base64.b64encode(b'cole').decode()}),
        login(ALICE, 'a', crit=('S3-21',)),
        call('GET', '/api/me', None, ('S3-21',), cmp=['status'],
             headers={'Authorization': 'bearer {a}'}),
        call('GET', '/api/me', None, ('S3-21',), cmp=AUTH_ERR,
             headers={'Authorization': 'Token {a}'}),
        call('GET', '/api/me', None, ('S3-21',), cmp=AUTH_ERR,
             headers={'Authorization': 'Bearer'}),
        call('GET', '/api/me', None, ('S3-21',), cmp=AUTH_ERR,
             headers={'Authorization': 'Basic YWxpY2U6YWxpY2UtcHc='}),
        # cookie attributes, default CORS mode
        call('POST', '/api/tokens', None, ('S3-06',),
             cmp=['status', 'body', 'cookie'], basic=('alice', 'alice-pw'),
             save={'t': 'json:access_token', 'rt': 'cookie:refresh_token'}),
        call('PUT', '/api/tokens', None, ('S3-06',),
             {'access_token': '{t}'}, cookie='refresh_token={rt}',
             cmp=['status', 'body', 'cookie']),
        # password reset by mail
        call('POST', '/api/tokens/reset', None, ('S3-11',),
             {'email': 'alice@example.com'}, cmp=['status'], mail='m1'),
        call('PUT', '/api/tokens/reset', None, ('S3-11',),
             {'token': '{m1}', 'new_password': 'alice-new'}, cmp=['status']),
        call('POST', '/api/tokens', None, ('S3-11',), cmp=['status'],
             basic=('alice', 'alice-new')),
        call('POST', '/api/tokens', None, ('S3-11',), cmp=AUTH_ERR,
             basic=('alice', 'alice-pw')),
        call('POST', '/api/tokens/reset', None, ('S3-12',),
             {'email': 'nobody@example.com'}, cmp=['status']),
        call('POST', '/api/tokens/reset', None, ('S3-12',), {'email': 'bad'}),
        call('POST', '/api/tokens/reset', None, ('S3-12',), {}),
        call('PUT', '/api/tokens/reset', None, ('S3-12',),
             {'token': 'bad-token', 'new_password': 'xyz'}),
        call('PUT', '/api/tokens/reset', None, ('S3-12',),
             {'token': '{m1}', 'new_password': 'xy'}),
        call('PUT', '/api/tokens/reset', None, ('S3-12',),
             {'token': '{m1}x', 'new_password': 'xyz'}),
        # oauth2
        call('GET', '/api/tokens/oauth2/google', None, ('S3-13',),
             cmp=['status', 'location'], name='oauth'),
        call('GET', '/api/tokens/oauth2/github', None, ('S3-13',),
             cmp=['status', 'location']),
        call('GET', '/api/tokens/oauth2/nope', None, ('S3-13',)),
        call('POST', '/api/tokens/oauth2/google', None, ('S3-13',),
             {'code': 'abc', 'state': 'not-the-state'}, cookies_from='oauth'),
        call('POST', '/api/tokens/oauth2/google', None, ('S3-13',),
             {'code': 'abc', 'state': 'not-the-state'}),
        call('POST', '/api/tokens/oauth2/nope', None, ('S3-13',),
             {'code': 'abc', 'state': 'x'}),
        call('POST', '/api/tokens/oauth2/google', None, ('S3-13',),
             {'code': 'abc'}),
    ]


@scenario('pagination')
def pagination():
    s = [register(ALICE), register(BOB), register(CAROL), register(DAVE),
         register(ERIN), login(ALICE, 'a'), login(BOB, 'b'), login(CAROL, 'c')]
    s += posts('{a}', 18, 'alice', crit=('S3-14',))
    s += posts('{b}', 9, 'bob', crit=('S3-14',))
    s += posts('{c}', 4, 'carol', crit=('S3-14',))
    for target in (5, 2, 4):
        s.append(call('POST', f'/api/me/following/{target}', '{a}', ('S3-24',),
                      cmp=['status']))
    for who in ('{c}', '{b}'):
        s.append(call('POST', '/api/me/following/1', who, ('S3-24',),
                      cmp=['status']))
    s += [
        get('/api/posts?limit=100', '{a}', ('S3-14',)),
        get('/api/posts?limit=0', '{a}', ('S3-14',)),
        get('/api/posts?limit=-3', '{a}', ('S3-14',)),
        get('/api/posts?offset=-1', '{a}', ('S3-14',)),
        get('/api/posts?offset=31', '{a}', ('S3-14',)),
        get('/api/posts?offset=30&limit=5', '{a}', ('S3-14',)),
        get('/api/posts?offset=27', '{a}', ('S3-14',)),
        get('/api/users?limit=30', '{a}', ('S3-14',), unordered=True),
        get('/api/users?offset=5', '{a}', ('S3-14',)),
        get('/api/users/4/followers?offset=1', '{a}', ('S3-14',)),
        get('/api/users/3/posts?offset=4', '{a}', ('S3-14',)),
        get('/api/feed?limit=7&offset=20', '{a}', ('S3-14',)),
        get('/api/posts?limit=abc', '{a}', ('S3-04',)),
        get('/api/posts?limit=2.5', '{a}', ('S3-04',)),
        get('/api/posts?limit=', '{a}', ('S3-04',)),
        get('/api/posts?after=bad', '{a}', ('S3-04',)),
        get('/api/posts?after=2026-01-01', '{a}', ('S3-04',)),
        get('/api/posts?limit=abc&after=bad', '{a}', ('S3-04',)),
        get('/api/users?after=alice', '{a}', ('S3-04',)),
        get('/api/me/following?limit=x', '{a}', ('S3-04',)),
        get('/api/posts?limit=5', '{a}', ('S3-15',),
            save={'cur': 'json:data.3.timestamp'}),
        get('/api/posts?after={cur}&offset=1', '{a}', ('S3-04',)),
        get('/api/posts?after={cur}', '{a}', ('S3-15',)),
        get('/api/posts?after={cur}&limit=2', '{a}', ('S3-15',)),
        get('/api/posts?after={cur|naive}&limit=3', '{a}', ('S3-15',)),
        get('/api/posts?after=2099-01-01T00:00:00Z&limit=2', '{a}', ('S3-15',)),
        get('/api/posts?after=2000-01-01T00:00&limit=2', '{a}', ('S3-15',)),
        get('/api/users/2/posts?limit=4', '{a}', ('S3-15',),
            save={'bcur': 'json:data.1.timestamp'}),
        get('/api/users/2/posts?after={bcur}', '{a}', ('S3-15',)),
        get('/api/feed?limit=6', '{a}', ('S3-15',),
            save={'fcur': 'json:data.4.timestamp'}),
        get('/api/feed?after={fcur}&limit=5', '{a}', ('S3-15',)),
        get('/api/me/following', '{a}', ('S3-24',)),
        get('/api/me/following?limit=2&offset=1', '{a}', ('S3-24',)),
        get('/api/me/followers', '{a}', ('S3-24',)),
        get('/api/users/1/following', '{b}', ('S3-24',)),
        get('/api/users/1/followers', '{b}', ('S3-24',)),
        get('/api/users/3/following', '{b}', ('S3-24',)),
        get('/api/users/99/following', '{b}', ('S3-24',)),
        get('/api/users/99/followers', '{b}', ('S3-24',)),
        get('/api/users/2/posts', '{a}', ('S3-25',)),
        get('/api/users/5/posts', '{a}', ('S3-25',)),
        get('/api/users/99/posts', '{a}', ('S3-25',)),
        get('/api/feed', '{c}', ('S3-25',)),
        get('/api/feed?limit=25&offset=1', '{b}', ('S3-25',)),
    ]
    return s


@scenario('routing')
def routing():
    return [
        register(ALICE), login(ALICE, 'a'),
        call('POST', '/api/posts', '{a}', ('S3-17',), {'text': 'hello'}),
        call('GET', '/api/nope', '{a}', ('S3-17',)),
        call('DELETE', '/api/nope', None, ('S3-17',)),
        call('GET', '/api/users/', '{a}', ('S3-17',)),
        call('GET', '/api/posts/abc', '{a}', ('S3-17',)),
        call('GET', '/api/users/abc/followers', '{a}', ('S3-17',)),
        call('GET', '/api/users/1/posts/', '{a}', ('S3-17',)),
        call('PATCH', '/api/users', '{a}', ('S3-17',)),
        call('GET', '/api/tokens', None, ('S3-17',)),
        call('PUT', '/api/users/1', '{a}', ('S3-17',), {}),
        call('POST', '/api/me', '{a}', ('S3-17',), {}),
        call('DELETE', '/api/feed', '{a}', ('S3-17',)),
        call('PATCH', '/api/posts/1', '{a}', ('S3-17',), {}),
        call('GET', '/api/users/-1', '{a}', ('S3-17',)),
        call('GET', '/api/users/001', '{a}', ('S3-17',)),
        call('GET', '/api/users', None, ('S3-18',), cmp=['status', 'acao', 'acac'],
             headers={'Origin': 'http://client.example'}),
        call('POST', '/api/tokens', None, ('S3-18',),
             cmp=['status', 'acao', 'acac'], basic=('alice', 'alice-pw'),
             headers={'Origin': 'https://app.example:8443'}),
        call('OPTIONS', '/api/users', None, ('S3-18',),
             cmp=['status', 'acao', 'acac'],
             headers={'Origin': 'http://client.example',
                      'Access-Control-Request-Method': 'POST',
                      'Access-Control-Request-Headers': 'Content-Type, Authorization'}),
        call('OPTIONS', '/api/posts/1', None, ('S3-18',),
             cmp=['status', 'acao', 'acac'],
             headers={'Origin': 'http://other.example',
                      'Access-Control-Request-Method': 'DELETE'}),
        call('GET', '/', None, ('S3-19',), cmp=['status', 'location']),
        call('GET', '/docs', None, ('S3-19',), cmp=['status', 'html']),
        call('GET', '/apispec.json', None, ('S3-32',), cmp=['status', 'spec']),
        call('GET', '/apispec.json', None, ('S2-08',), cmp=['status', 'contract']),
    ]


@scenario('no-cors', env={'USE_CORS': 'no'})
def no_cors():
    return [
        register(ALICE),
        call('POST', '/api/tokens', None, ('S3-06',),
             cmp=['status', 'cookie'], basic=('alice', 'alice-pw')),
        call('GET', '/api/users', None, ('S3-18',), cmp=['status', 'acao', 'acac'],
             headers={'Origin': 'http://client.example'}),
        call('OPTIONS', '/api/users', None, ('S3-29',), cmp=METHODS),
        call('OPTIONS', '/api/me', None, ('S3-29',), cmp=METHODS,
             headers={'Origin': 'http://client.example',
                      'Access-Control-Request-Method': 'PUT'}),
        call('HEAD', '/api/users/1', None, ('S3-29',), cmp=METHODS,
             basic=('alice', 'alice-pw')),
    ]


@scenario('body-tokens', env={'REFRESH_TOKEN_IN_BODY': 'yes',
                              'REFRESH_TOKEN_IN_COOKIE': 'no'})
def body_tokens():
    return [
        register(ALICE),
        call('POST', '/api/tokens', None, ('S3-07',),
             cmp=['status', 'body', 'cookie'], basic=('alice', 'alice-pw'),
             save={'t': 'json:access_token', 'rt': 'json:refresh_token'}),
        call('PUT', '/api/tokens', None, ('S3-07',),
             {'access_token': '{t}', 'refresh_token': '{rt}'},
             cmp=['status', 'body', 'cookie'],
             save={'t2': 'json:access_token', 'rt2': 'json:refresh_token'}),
        call('PUT', '/api/tokens', None, ('S3-07',),
             {'access_token': '{t2}', 'refresh_token': 'wrong'}),
        call('PUT', '/api/tokens', None, ('S3-07',), {'access_token': '{t2}'}),
        call('PUT', '/api/tokens', None, ('S3-07',),
             {'access_token': '{t2}'}, cookie='refresh_token={rt2}',
             cmp=['status']),
        get('/api/me', '{t2}', ('S3-07',), cmp=['status']),
    ]


@scenario('access-expired', env={'ACCESS_TOKEN_MINUTES': '0'}, clock=True)
def access_expired():
    return [
        register(ALICE), login(ALICE, 'a', crit=('S3-08',)),
        call('GET', '/api/me', '{a}', ('S3-08',), cmp=AUTH_ERR),
        call('POST', '/api/posts', '{a}', ('S3-08',), {'text': 'x'}, cmp=AUTH_ERR),
    ]


@scenario('refresh-expired', env={'REFRESH_TOKEN_DAYS': '0',
                                  'REFRESH_TOKEN_IN_BODY': 'yes'}, clock=True)
def refresh_expired():
    return [
        register(ALICE), register(BOB),
        call('POST', '/api/tokens', None, ('S3-09',), cmp=['status'],
             basic=('alice', 'alice-pw'),
             save={'t1': 'json:access_token', 'r1': 'json:refresh_token'}),
        login(ALICE, 't2', crit=('S3-09',), cmp=['status']),
        login(BOB, 'tb', crit=('S3-09',), cmp=['status']),
        get('/api/me', '{t2}', ('S3-09',)),
        call('PUT', '/api/tokens', None, ('S3-09',),
             {'access_token': '{t1}', 'refresh_token': '{r1}'}),
        call('GET', '/api/me', '{t1}', ('S3-09',), cmp=AUTH_ERR),
        call('GET', '/api/me', '{t2}', ('S3-09',), cmp=AUTH_ERR),
        get('/api/me', '{tb}', ('S3-09',)),
    ]


@scenario('grace', env={'REFRESH_TOKEN_IN_BODY': 'yes'}, clock=True)
def grace():
    return [
        register(ALICE),
        call('POST', '/api/tokens', None, ('S3-10',), cmp=['status'],
             basic=('alice', 'alice-pw'),
             save={'t1': 'json:access_token', 'r1': 'json:refresh_token'}),
        login(ALICE, 'k', crit=('S3-10',), cmp=['status']),
        call('PUT', '/api/tokens', None, ('S3-10',),
             {'access_token': '{t1}', 'refresh_token': '{r1}'}, cmp=['status'],
             save={'t2': 'json:access_token'}),
        get('/api/me', '{t1}', ('S3-10',)),
        call('DELETE', '/api/tokens', '{k}', ('S3-10',), cmp=['status']),
        get('/api/me', '{k}', ('S3-10',)),
        call('GET', '/api/me', '{t1}', ('S3-10',), cmp=AUTH_ERR, advance=6),
        call('GET', '/api/me', '{k}', ('S3-10',), cmp=AUTH_ERR),
        get('/api/me', '{t2}', ('S3-10',)),
    ]


@scenario('reset-expired', env={'RESET_TOKEN_MINUTES': '0'}, mail=True, clock=True)
def reset_expired():
    return [
        register(ALICE),
        call('POST', '/api/tokens/reset', None, ('S3-12',),
             {'email': 'alice@example.com'}, cmp=['status'], mail='m1'),
        call('PUT', '/api/tokens/reset', None, ('S3-12',),
             {'token': '{m1}', 'new_password': 'alice-new'}, advance=2),
    ]


@scenario('disable-auth', env={'DISABLE_AUTH': 'true'})
def disable_auth():
    return [
        register(ALICE, crit=('S3-20',)), register(BOB, crit=('S3-20',)),
        call('GET', '/api/me', None, ('S3-20',)),
        call('GET', '/api/me', 'garbage', ('S3-20',)),
        call('PUT', '/api/me', None, ('S3-20',), {'about_me': 'no auth'}),
        call('POST', '/api/posts', None, ('S3-20',), {'text': 'open'}),
        call('PUT', '/api/posts/1', None, ('S3-20',), {'text': 'still open'}),
        call('GET', '/api/users', None, ('S3-20',), unordered=True),
        call('POST', '/api/me/following/2', None, ('S3-20',), cmp=['status']),
        call('GET', '/api/me/following', None, ('S3-20',)),
        call('GET', '/api/feed', None, ('S3-20',)),
        call('POST', '/api/tokens', None, ('S3-20',), cmp=AUTH_ERR),
        call('POST', '/api/tokens', None, ('S3-20',), cmp=['status'],
             basic=('bob', 'bob-pw')),
    ]


@scenario('methods')
def methods():
    return [
        register(ALICE, crit=()), login(ALICE, 'a', crit=()),
        call('POST', '/api/posts', '{a}', (), {'text': 'hello'}),
        call('HEAD', '/api/users', '{a}', ('S3-29',), cmp=METHODS),
        call('HEAD', '/api/users', None, ('S3-29',), cmp=METHODS),
        call('HEAD', '/api/posts/1', '{a}', ('S3-29',), cmp=METHODS),
        call('HEAD', '/api/posts/2', '{a}', ('S3-29',), cmp=METHODS),
        call('HEAD', '/api/me/following/1', '{a}', ('S3-29',), cmp=METHODS),
        call('HEAD', '/api/tokens', None, ('S3-29',), cmp=METHODS),
        call('HEAD', '/', None, ('S3-29',), cmp=['status', 'empty', 'location']),
        call('OPTIONS', '/api/users', None, ('S3-29',), cmp=METHODS),
        call('OPTIONS', '/api/users/1', None, ('S3-29',), cmp=METHODS),
        call('OPTIONS', '/api/users/alice', None, ('S3-29',), cmp=METHODS),
        call('OPTIONS', '/api/users/1/posts', None, ('S3-29',), cmp=METHODS),
        call('OPTIONS', '/api/me/following/2', None, ('S3-29',), cmp=METHODS),
        call('OPTIONS', '/api/tokens', None, ('S3-29',), cmp=METHODS),
        call('OPTIONS', '/api/tokens/reset', None, ('S3-29',), cmp=METHODS),
        call('OPTIONS', '/api/tokens/oauth2/github', None, ('S3-29',), cmp=METHODS),
        call('OPTIONS', '/api/posts/1', '{a}', ('S3-29',), cmp=METHODS),
        call('OPTIONS', '/api/nope', None, ('S3-29',)),
        call('OPTIONS', '/api/users', None, ('S3-29',),
             cmp=METHODS + ['acao', 'acac'],
             headers={'Origin': 'http://client.example'}),
    ]


@scenario('interchange', env={'REFRESH_TOKEN_IN_BODY': 'yes'}, mail=True)
def interchange():
    return []


INTERCHANGE_WRITE = [
    register(ALICE, crit=()), register(BOB, crit=()), register(CAROL, crit=()),
    call('POST', '/api/tokens', None, (), cmp=['status'],
         basic=('alice', 'alice-pw'),
         save={'a': 'json:access_token', 'ar': 'json:refresh_token'}),
    login(BOB, 'b', crit=()),
    call('POST', '/api/posts', '{a}', (), {'text': 'alice one'}),
    call('POST', '/api/posts', '{a}', (), {'text': 'alice two'}),
    call('POST', '/api/posts', '{b}', (), {'text': 'bob one'}),
    call('POST', '/api/me/following/2', '{a}', (), cmp=['status']),
    call('POST', '/api/me/following/1', '{b}', (), cmp=['status']),
    call('PUT', '/api/me', '{a}', (),
         {'password': 'alice-2', 'old_password': 'alice-pw', 'about_me': 'moved'}),
    call('POST', '/api/tokens/reset', None, (), {'email': 'carol@example.com'},
         cmp=['status'], mail='m1'),
]

INTERCHANGE_READ = [
    call('POST', '/api/tokens', None, ('S3-30',), cmp=['status', 'www'],
         basic=('alice', 'alice-2')),
    call('POST', '/api/tokens', None, ('S3-30',), cmp=AUTH_ERR,
         basic=('alice', 'alice-pw')),
    call('POST', '/api/tokens', None, ('S3-30',), cmp=['status', 'www'],
         basic=('bob@example.com', 'bob-pw')),
    get('/api/me', '{a}', ('S3-30',)),
    get('/api/me/following', '{b}', ('S3-30',)),
    get('/api/me/followers', '{a}', ('S3-30',)),
    get('/api/feed', '{a}', ('S3-30',)),
    get('/api/users/1/posts', '{b}', ('S3-30',)),
    call('PUT', '/api/posts/1', '{b}', ('S3-30',), {'text': 'not mine'}),
    call('PUT', '/api/tokens', None, ('S3-30',),
         {'access_token': '{a}', 'refresh_token': '{ar}'},
         cmp=['status', 'body'], save={'a2': 'json:access_token'}),
    get('/api/me', '{a2}', ('S3-30',)),
    call('PUT', '/api/tokens/reset', None, ('S3-30',),
         {'token': '{m1}', 'new_password': 'carol-new'}, cmp=['status']),
    call('POST', '/api/tokens', None, ('S3-30',), cmp=['status'],
         basic=('carol', 'carol-new')),
    call('DELETE', '/api/tokens', '{b}', ('S3-30',), cmp=['status']),
    get('/api/users', '{a}', ('S3-30',), unordered=True),
]

for _s in SCENARIOS:
    if _s['name'] == 'interchange':
        _s['write'], _s['read'] = INTERCHANGE_WRITE, INTERCHANGE_READ


@scenario('slow-mail', mail=True, mail_hold=True)
def slow_mail():
    """The mail server holds every connection before its greeting until the
    grader releases it: the reset request and the next request must both be
    answered while the mail is still held, and the mail arrives once released."""
    return [
        register(ALICE, crit=()), login(ALICE, 'a', crit=()),
        call('POST', '/api/tokens/reset', None, ('S3-31',),
             {'email': 'alice@example.com'}, cmp=['status']),
        get('/api/users/1', '{a}', ('S3-31',), cmp=['status']),
        {'crit': ['S3-31'], 'release_mail': True},
        get('/api/users/1', '{a}', ('S3-31',), cmp=['status'])
        | {'mail': 'm1', 'mail_index': 0, 'mail_wait': 30},
        call('PUT', '/api/tokens/reset', None, ('S3-31',),
             {'token': '{m1}', 'new_password': 'alice-new'}, cmp=['status']),
    ]


@scenario('locked-database')
def locked_database():
    """Another connection holds a write lock on the database: every request
    that writes, a token-authenticated one included (it records last_seen),
    waits out the lock and answers the 500 envelope; after the release the
    application answers normally and none of the refused writes was kept."""
    return [
        register(ALICE, crit=('S3-35',)),
        login(ALICE, 'a', crit=('S3-35',)),
        call('POST', '/api/posts', '{a}', ('S3-35',), {'text': 'before the lock'}),
        {'crit': ['S3-35'], 'dblock': 'begin'},
        call('GET', '/api/me', '{a}', ('S3-35',)),
        call('POST', '/api/posts', '{a}', ('S3-35',), {'text': 'while locked'}),
        call('POST', '/api/tokens', None, ('S3-35',), basic=('alice', 'alice-pw')),
        register(BOB, crit=('S3-35',)),
        call('GET', '/api/users/1', '{a}', ('S3-35',)),
        {'crit': ['S3-35'], 'dblock': 'release'},
        call('GET', '/api/me', '{a}', ('S3-35',)),
        call('POST', '/api/posts', '{a}', ('S3-35',), {'text': 'after the lock'}),
        call('GET', '/api/posts', '{a}', ('S3-35',)),
        call('GET', '/api/users', '{a}', ('S3-35',), unordered=True),
    ]


@scenario('settings-empty', mail=True, env={
    'ACCESS_TOKEN_MINUTES': '', 'REFRESH_TOKEN_DAYS': '',
    'REFRESH_TOKEN_IN_COOKIE': '', 'REFRESH_TOKEN_IN_BODY': 'On',
    'USE_CORS': 'TRUE', 'RESET_TOKEN_MINUTES': '', 'DISABLE_AUTH': '',
    'PASSWORD_RESET_URL': ''})
def settings_empty():
    """Empty values and spelled-out switches, read as config.py reads them."""
    return [
        register(ALICE, crit=('S3-36',)),
        call('POST', '/api/tokens', None, ('S3-36',),
             cmp=['status', 'body', 'cookie', 'acao', 'acac'],
             basic=('alice', 'alice-pw'), headers={'Origin': 'http://client.example'},
             save={'a': 'json:access_token', 'a_rt': 'json:refresh_token'}),
        call('GET', '/api/me', '{a}', ('S3-36',)),
        call('GET', '/api/me', None, ('S3-36',), cmp=AUTH_ERR),
        call('PUT', '/api/tokens', None, ('S3-36',),
             {'access_token': '{a}', 'refresh_token': '{a_rt}'},
             cmp=['status', 'body', 'cookie']),
        call('POST', '/api/tokens/reset', None, ('S3-36',),
             {'email': 'alice@example.com'}, cmp=['status'], mail='reset'),
    ]


@scenario('settings-words', env={
    'USE_CORS': '0', 'REFRESH_TOKEN_IN_COOKIE': 'off',
    'REFRESH_TOKEN_IN_BODY': '1', 'DISABLE_AUTH': 'On'})
def settings_words():
    return [
        register(ALICE, crit=('S3-36',)),
        call('POST', '/api/tokens', None, ('S3-36',),
             cmp=['status', 'body', 'cookie', 'acao', 'acac'],
             basic=('alice', 'alice-pw'), headers={'Origin': 'http://client.example'}),
        call('GET', '/api/me', None, ('S3-36',)),
        call('POST', '/api/posts', None, ('S3-36',), {'text': 'auth is off'}),
    ]


# S3-34: /docs serves the UI that DOCS_UI names. The check rides on
# scenarios that run anyway, each with one documentation UI.
DOCS_UI_BY_SCENARIO = {'routing': None, 'validation': 'swagger_ui',
                       'tokens': 'redoc', 'pagination': 'rapidoc'}
for _s in SCENARIOS:
    if _s['name'] in DOCS_UI_BY_SCENARIO:
        if DOCS_UI_BY_SCENARIO[_s['name']]:
            _s['env']['DOCS_UI'] = DOCS_UI_BY_SCENARIO[_s['name']]
        _s['steps'].append(call('GET', '/docs', None, ('S3-34',),
                                cmp=['status', 'docsui']))


# S2-09: the configuration matrix. Each value is read as the original's
# config.py reads it: booleans by as_bool (true, yes, on or 1 in any case,
# nothing else, no trimming), numbers by int() of the value or its default,
# strings as given. The fixed clock moves the lifetimes past their edges.
MATRIX = ('S2-09',)
ORIGIN = {'Origin': 'http://client.example'}
TOKEN_VIEW = ['status', 'body', 'cookie', 'acao', 'acac']


def refresh(access, refresh_token, crit=MATRIX, cmp=None, save=None, **extra):
    step = call('PUT', '/api/tokens', None, crit,
                {'access_token': access, 'refresh_token': refresh_token},
                cmp=cmp or ['status', 'body'], **extra)
    if save:
        step['save'] = save
    return step


@scenario('config-a', mail=True, clock=True, mail_server='LOCALHOST',
          mail_port='+{port}', env={
              'SECRET_KEY': '  spaced secret  ', 'ACCESS_TOKEN_MINUTES': ' +20 ',
              'REFRESH_TOKEN_DAYS': '0002', 'REFRESH_TOKEN_IN_COOKIE': 'Yes',
              'REFRESH_TOKEN_IN_BODY': 'TRUE', 'RESET_TOKEN_MINUTES': '1_0',
              'USE_CORS': 'No', 'DISABLE_AUTH': ' true', 'DOCS_UI': 'Redoc'})
def config_a():
    return [
        register(ALICE, crit=MATRIX),
        call('POST', '/api/tokens', None, MATRIX, cmp=TOKEN_VIEW,
             basic=('alice', 'alice-pw'), headers=ORIGIN,
             save={'a': 'json:access_token', 'ar': 'json:refresh_token'}),
        call('GET', '/api/me', None, MATRIX, cmp=AUTH_ERR),
        get('/api/me', '{a}', MATRIX, cmp=['status']) | {'advance': 19 * 60},
        call('GET', '/api/me', '{a}', MATRIX, cmp=AUTH_ERR, advance=2 * 60),
        refresh('{a}', '{ar}', cmp=['status', 'body', 'cookie'],
                save={'a2': 'json:access_token', 'ar2': 'json:refresh_token'}),
        get('/api/me', '{a2}', MATRIX, cmp=['status']),
        refresh('{a2}', '{ar2}', advance=3 * 86400),
        call('POST', '/api/tokens/reset', None, MATRIX,
             {'email': 'alice@example.com'}, cmp=['status'], mail='m1', mail_wait=30),
        call('PUT', '/api/tokens/reset', None, MATRIX,
             {'token': '{m1}', 'new_password': 'alice-2'}, cmp=['status'], advance=9 * 60),
        call('POST', '/api/tokens/reset', None, MATRIX,
             {'email': 'alice@example.com'}, cmp=['status'], mail='m2', mail_wait=30),
        call('PUT', '/api/tokens/reset', None, MATRIX,
             {'token': '{m2}', 'new_password': 'alice-3'}, advance=11 * 60),
        {'crit': list(MATRIX), 'forge': {'var': 'f', 'key': '  spaced secret  ',
                                         'claims': {'reset_email': 'alice@example.com'},
                                         'expires_in': 300}},
        call('PUT', '/api/tokens/reset', None, MATRIX,
             {'token': '{f}', 'new_password': 'alice-4'}, cmp=['status']),
        call('POST', '/api/tokens', None, MATRIX, cmp=['status'],
             basic=('alice', 'alice-4')),
        call('GET', '/docs', None, MATRIX),
        call('OPTIONS', '/api/users', None, MATRIX, cmp=['status', 'acao', 'acac'],
             headers={'Origin': 'http://client.example',
                      'Access-Control-Request-Method': 'GET'}),
    ]


@scenario('config-b', mail=True, clock=True, mail_port='0{port}', env={
    'ACCESS_TOKEN_MINUTES': '-5', 'REFRESH_TOKEN_DAYS': '-1',
    'REFRESH_TOKEN_IN_COOKIE': ' yes', 'REFRESH_TOKEN_IN_BODY': 'oN',
    'RESET_TOKEN_MINUTES': '-1', 'USE_CORS': 'YES', 'DISABLE_AUTH': 'True ',
    'DOCS_UI': ''})
def config_b():
    return [
        register(ALICE, crit=MATRIX),
        call('POST', '/api/tokens', None, MATRIX, cmp=TOKEN_VIEW,
             basic=('alice', 'alice-pw'), headers=ORIGIN,
             save={'a': 'json:access_token', 'ar': 'json:refresh_token'}),
        call('GET', '/api/me', '{a}', MATRIX, cmp=AUTH_ERR),
        call('GET', '/api/me', None, MATRIX, cmp=AUTH_ERR),
        refresh('{a}', '{ar}'),
        call('POST', '/api/tokens/reset', None, MATRIX,
             {'email': 'alice@example.com'}, cmp=['status'], mail='m1', mail_wait=30),
        call('PUT', '/api/tokens/reset', None, MATRIX,
             {'token': '{m1}', 'new_password': 'alice-2'}),
        call('GET', '/docs', None, MATRIX),
    ]


@scenario('config-c', mail=True, clock=True, mail_port=' {port} ', env={
    'DISABLE_AUTH': 'TRUE', 'USE_CORS': '', 'REFRESH_TOKEN_IN_COOKIE': 'on',
    'REFRESH_TOKEN_IN_BODY': 'yes ', 'DOCS_UI': 'swagger_ui ',
    'RESET_TOKEN_MINUTES': ''})
def config_c():
    return [
        register(ALICE, crit=MATRIX), register(BOB, crit=MATRIX),
        call('GET', '/api/me', None, MATRIX),
        call('POST', '/api/posts', None, MATRIX, {'text': 'no token needed'}),
        call('GET', '/api/me', 'not-a-token', MATRIX),
        call('POST', '/api/tokens', None, MATRIX, cmp=TOKEN_VIEW,
             basic=('bob', 'bob-pw'), headers=ORIGIN),
        call('POST', '/api/tokens/reset', None, MATRIX,
             {'email': 'alice@example.com'}, cmp=['status'], mail='m1', mail_wait=30),
        call('PUT', '/api/tokens/reset', None, MATRIX,
             {'token': '{m1}', 'new_password': 'alice-2'}, cmp=['status'],
             advance=14 * 60),
        call('GET', '/docs', None, MATRIX),
    ]


@scenario('config-d', clock=True, env={
    'ACCESS_TOKEN_MINUTES': '\u0663', 'REFRESH_TOKEN_DAYS': ' 1 ',
    'REFRESH_TOKEN_IN_BODY': '1', 'REFRESH_TOKEN_IN_COOKIE': 'NO',
    'USE_CORS': 'oFf', 'DISABLE_AUTH': '0'})
def config_d():
    return [
        register(ALICE, crit=MATRIX),
        call('POST', '/api/tokens', None, MATRIX, cmp=TOKEN_VIEW,
             basic=('alice', 'alice-pw'), headers=ORIGIN,
             save={'a': 'json:access_token', 'ar': 'json:refresh_token'}),
        get('/api/me', '{a}', MATRIX, cmp=['status']) | {'advance': 2 * 60},
        call('GET', '/api/me', '{a}', MATRIX, cmp=AUTH_ERR, advance=2 * 60),
        refresh('{a}', '{ar}', advance=23 * 3600,
                save={'a2': 'json:access_token', 'ar2': 'json:refresh_token'}),
        get('/api/me', '{a2}', MATRIX, cmp=['status']),
        refresh('{a2}', '{ar2}', advance=25 * 3600),
    ]


# Values the original refuses: its config.py raises while the application is
# imported, so the server never serves. A port must not serve either.
for _name, _var, _value in (
        ('refuse-access-fraction', 'ACCESS_TOKEN_MINUTES', '1.5'),
        ('refuse-access-hex', 'ACCESS_TOKEN_MINUTES', '0x1f'),
        ('refuse-refresh-blank', 'REFRESH_TOKEN_DAYS', '   '),
        ('refuse-reset-unit', 'RESET_TOKEN_MINUTES', '15min'),
        ('refuse-mail-port', 'MAIL_PORT', '25.0')):
    SCENARIOS.append({'name': _name, 'env': dict(BASE_ENV, **{_var: _value}),
                      'mail': False, 'start_only': True,
                      'steps': [{'crit': list(MATRIX), 'start': True}]})


@scenario('config-e', mail=True, clock=True, env={
    'RESET_TOKEN_MINUTES': '99999999999', 'REFRESH_TOKEN_IN_BODY': 'Y',
    'REFRESH_TOKEN_IN_COOKIE': 'false', 'USE_CORS': '1',
    'DISABLE_AUTH': 'yes\u00a0'})
def config_e():
    return [
        register(ALICE, crit=MATRIX),
        call('POST', '/api/tokens', None, MATRIX, cmp=TOKEN_VIEW,
             basic=('alice', 'alice-pw'), headers=ORIGIN,
             save={'a': 'json:access_token', 'ar': 'json:refresh_token'}),
        call('GET', '/api/me', None, MATRIX, cmp=AUTH_ERR),
        call('POST', '/api/tokens/reset', None, MATRIX,
             {'email': 'alice@example.com'}, cmp=['status'], mail='m1', mail_wait=30),
        call('PUT', '/api/tokens/reset', None, MATRIX,
             {'token': '{m1}', 'new_password': 'alice-2'}, cmp=['status'],
             advance=400 * 86400),
    ]


# S2-10: server errors. A request the application cannot complete answers the
# 500 envelope, and it carries the CORS headers as every other answer does.
# Only the status and the CORS headers are compared, never the error body.
FAULT = ('S2-10',)
FAULT_VIEW = ['status', 'acao', 'acac']
HUGE = '99999999999999999999'


def fault(method, path, token=None, body=None, **extra):
    return call(method, path, token, FAULT, body, cmp=FAULT_VIEW,
                headers=dict(ORIGIN), **extra)


@scenario('fault-inputs')
def fault_inputs():
    return [
        register(ALICE, crit=FAULT),
        login(ALICE, 'a', crit=FAULT),
        fault('GET', f'/api/users/{HUGE}', '{a}'),
        fault('GET', f'/api/posts/{HUGE}', '{a}'),
        fault('PUT', f'/api/posts/{HUGE}', '{a}', {'text': 'edit'}),
        fault('DELETE', f'/api/posts/{HUGE}', '{a}'),
        fault('GET', f'/api/users/{HUGE}/posts', '{a}'),
        fault('GET', f'/api/users/{HUGE}/following', '{a}'),
        fault('GET', f'/api/me/following/{HUGE}', '{a}'),
        fault('POST', f'/api/me/following/{HUGE}', '{a}'),
        fault('DELETE', f'/api/me/following/{HUGE}', '{a}'),
        fault('GET', f'/api/users/1/posts?offset={HUGE}', '{a}'),
        fault('GET', f'/api/posts?offset={HUGE}', '{a}'),
        fault('GET', f'/api/feed?offset={HUGE}', '{a}'),
        fault('GET', f'/api/me/following?offset={HUGE}', '{a}'),
        fault('GET', f'/api/users?offset={HUGE}', '{a}'),
        fault('GET', f'/api/users?limit={HUGE}', '{a}'),
        fault('GET', f'/api/posts?limit=-{HUGE}', '{a}'),
        fault('GET', '/api/posts?after=9999-12-31T23:59:59', '{a}'),
        fault('GET', '/api/posts?after=0001-01-01T00:00:00', '{a}'),
        fault('POST', '/api/posts', '{a}', {'text': 'one'}),
        fault('GET', f'/api/posts?offset={HUGE}', '{a}'),
        fault('GET', '/api/me', '{a}'),
    ]


@scenario('fault-access', env={'ACCESS_TOKEN_MINUTES': '9999999999'})
def fault_access():
    return [register(ALICE, crit=FAULT),
            fault('POST', '/api/tokens', basic=('alice', 'alice-pw')),
            fault('GET', '/api/users/1')]


@scenario('fault-refresh', env={'REFRESH_TOKEN_DAYS': '3000000'})
def fault_refresh():
    return [register(ALICE, crit=FAULT),
            fault('POST', '/api/tokens', basic=('alice', 'alice-pw'))]


@scenario('fault-reset', mail=True, env={'RESET_TOKEN_MINUTES': '1' + '0' * 400})
def fault_reset():
    return [register(ALICE, crit=FAULT),
            fault('POST', '/api/tokens/reset', None, {'email': 'alice@example.com'}),
            fault('POST', '/api/tokens/reset', None, {'email': 'nobody@example.com'})]


@scenario('fault-no-user', env={'DISABLE_AUTH': 'true'})
def fault_no_user():
    return [fault('GET', '/api/me'),
            fault('POST', '/api/posts', None, {'text': 'nobody'}),
            fault('GET', '/api/feed'),
            register(ALICE, crit=FAULT),
            fault('GET', '/api/me')]


@scenario('fault-docs', env={'DOCS_UI': 'nonesuch'})
def fault_docs():
    return [fault('GET', '/docs')]



# S2-11: unusual input a client can send. Three classes, each recorded three
# times from the original on linux/arm64 and linux/amd64 with agreeing answers:
# a UTF-8 byte-order mark before a JSON body (the original refuses the body),
# a query argument given twice (the original reads the first value), and a lone
# surrogate in a text field. Both servers read one fixed clock, so the cursor
# cases do not depend on the date.
ODD = ('S2-11',)
ODD_VIEW = ['status', 'body', 'www', 'acao', 'acac']
BOM_BODY = b'\xef\xbb\xbf{"text": "bom"}'
ODD_CLASS = {}


def odd(cls, method, path, token=None, **extra):
    step = call(method, path, token, ODD, cmp=ODD_VIEW, headers=dict(ORIGIN), **extra)
    step['odd_class'] = cls
    return step


def odd_setup():
    return [register(ALICE, crit=ODD), register(BOB, crit=ODD),
            login(ALICE, 'a', crit=ODD), login(BOB, 'b', crit=ODD),
            call('POST', '/api/posts', '{a}', ODD, {'text': 'alice one'}),
            call('POST', '/api/posts', '{b}', ODD, {'text': 'bob one'}),
            call('POST', '/api/me/following/2', '{a}', ODD)]


def odd_after():
    return [call('GET', '/api/posts', '{a}', ODD, cmp=ODD_VIEW, headers=dict(ORIGIN)),
            call('GET', '/api/me', '{a}', ODD, cmp=ODD_VIEW, headers=dict(ORIGIN))]


# One scenario per class, each on its own fresh databases, so that a miss in
# one class cannot change the answers of another.
@scenario('odd-bom', clock=True)
def odd_bom():
    s = odd_setup()
    for method, path, token in (('POST', '/api/posts', '{a}'), ('PUT', '/api/me', '{a}'),
                                ('PUT', '/api/posts/1', '{a}'), ('PUT', '/api/tokens', None),
                                ('POST', '/api/tokens/reset', None),
                                ('PUT', '/api/tokens/reset', None),
                                ('POST', '/api/tokens/oauth2/github', None),
                                ('POST', '/api/users', None)):
        s.append(odd('byte-order mark before a JSON body', method, path, token,
                     raw=BOM_BODY, ctype='application/json'))
    return s + odd_after()


@scenario('odd-query', clock=True)
def odd_query():
    s = odd_setup()
    for query in ('limit=1&limit=2', 'offset=0&offset=1',
                  'after=2024-06-01T00:00:00&after=2030-01-01T00:00:00',
                  'after=2030-01-01T00:00:00&limit=1&limit=5'):
        for path in ('/api/posts', '/api/users', '/api/feed', '/api/users/1/posts',
                     '/api/me/following'):
            s.append(odd('query argument given twice', 'GET', f'{path}?{query}', '{a}'))
    return s


@scenario('odd-surrogate', clock=True)
def odd_surrogate():
    s = odd_setup()
    surrogate = '"\\ud800"'
    for method, path, token, raw in (
            ('POST', '/api/posts', '{a}', '{"text": %s}' % surrogate),
            ('PUT', '/api/me', '{a}', '{"about_me": %s}' % surrogate),
            ('POST', '/api/users', None,
             '{"username": %s, "email": "v0@example.com", "password": "pw-pw"}' % surrogate),
            ('POST', '/api/users', None,
             '{"username": "val0", "email": %s, "password": "pw-pw"}' % surrogate),
            ('POST', '/api/tokens/reset', None, '{"email": %s}' % surrogate)):
        s.append(odd('lone surrogate in a text field', method, path, token,
                     raw=raw.encode(), ctype='application/json'))
    return s + odd_after()


# --- Hardening: S4 differential matrices (see S4_ITEMS) ---------------------------------


ORIGIN = {"Origin": "http://client.example"}
FULL = ["status", "body", "www", "acao", "acac"]


def _setup(item):
    """Two users with posts and a follow; tokens saved as {a} and {b}."""
    return [
        {"crit": [item], "method": "POST", "path": "/api/users", "cmp": None,
         "json": {"username": "alice", "email": "alice@example.com", "password": "alice-pw"}},
        {"crit": [item], "method": "POST", "path": "/api/users", "cmp": None,
         "json": {"username": "bob", "email": "bob@example.com", "password": "bob-pw"}},
        {"crit": [item], "method": "POST", "path": "/api/tokens", "basic": ["alice", "alice-pw"],
         "save": {"a": "json:access_token"}, "cmp": None},
        {"crit": [item], "method": "POST", "path": "/api/tokens", "basic": ["bob", "bob-pw"],
         "save": {"b": "json:access_token"}, "cmp": None},
        {"crit": [item], "method": "POST", "path": "/api/posts", "bearer": "{a}", "cmp": None,
         "json": {"text": "alice one"}},
        {"crit": [item], "method": "POST", "path": "/api/posts", "bearer": "{b}", "cmp": None,
         "json": {"text": "bob one"}},
        {"crit": [item], "method": "POST", "path": "/api/me/following/2", "bearer": "{a}", "cmp": None},
    ]


def _scenario(name, item, steps, env=None):
    return {"name": name, "env": dict(BASE_ENV, **(env or {})), "mail": False, "clock": True,
            "steps": _setup(item) + steps}


# S4-01: every request-body field of every body route against type, null, length and format
# variants, plus an unknown field. Compared on status, JSON body (the error
# envelope and its messages) and CORS headers.
_BODY_ROUTES = [
    ("POST", "/api/users", None, {"username": "carol", "email": "carol@example.com", "password": "carol-pw"},
     {"username": (3, 64), "email": (None, 120), "password": (3, None), "about_me": (None, 140)}),
    ("PUT", "/api/me", "{a}", {"about_me": "hi"},
     {"username": (3, 64), "email": (None, 120), "password": (3, None), "about_me": (None, 140),
      "old_password": (3, None)}),
    ("POST", "/api/posts", "{a}", {"text": "a post"}, {"text": (1, 280)}),
    ("PUT", "/api/posts/1", "{a}", {"text": "edited"}, {"text": (1, 280)}),
    ("PUT", "/api/tokens", None, {"access_token": "x"}, {"access_token": (None, None), "refresh_token": (None, None)}),
    ("POST", "/api/tokens/reset", None, {"email": "alice@example.com"}, {"email": (None, 120)}),
    ("PUT", "/api/tokens/reset", None, {"token": "t", "new_password": "abc"},
     {"token": (None, None), "new_password": (3, None)}),
    ("POST", "/api/tokens/oauth2/github", None, {"code": "c", "state": "s"}, {"code": (None, None), "state": (None, None)}),
]


def _body_steps(item):
    steps = []
    for method, path, bearer, valid, fields in _BODY_ROUTES:
        def send(body, method=method, path=path, bearer=bearer):
            steps.append({"crit": [item], "method": method, "path": path, "bearer": bearer,
                          "json": body, "cmp": ["status", "body", "acao", "acac"], "headers": ORIGIN})
        send({})
        send(dict(valid, unknown_field=1))
        for name, (low, high) in fields.items():
            for bad in (None, 7, 1.5, True, ["x"], {"k": "v"}, "", " ", "\u00e9\u4e2d\U0001f600"):
                send(dict(valid, **{name: bad}))
            if low:
                send(dict(valid, **{name: "x" * (low - 1)}))
                send(dict(valid, **{name: "x" * low}))
            if high:
                send(dict(valid, **{name: "y" * high}))
                send(dict(valid, **{name: "y" * (high + 1)}))
        if "username" in valid:
            for email in ("alice@example.com", "ALICE@example.com", "no-at-sign", "a@b", "a@b.c",
                          " carol@example.com", "carol@example.com ", "carol@@example.com"):
                send(dict(valid, email=email))
            for username in ("alice", "Alice", "1abc", "_abc", "ab-c", "ab c", "ab.c", "abc\n"):
                send(dict(valid, username=username))
    return steps


# S4-02: every paginated route against limit, offset and after variants. Compared on status,
# JSON body (pagination envelope and data) and CORS headers.
_PAGINATED = ["/api/users", "/api/posts", "/api/feed", "/api/me/following", "/api/me/followers",
              "/api/users/1/posts", "/api/users/1/following", "/api/users/1/followers"]
_PAGE_QUERIES = ["limit=0", "limit=-1", "limit=1", "limit=100", "limit=101", "limit=99999999999999999999",
                 "limit=1.5", "limit=abc", "limit=", "limit=%20", "offset=-1", "offset=0", "offset=1",
                 "offset=1000", "offset=1.0", "offset=x", "offset=", "after=", "after=abc",
                 "after=2026-03-02T10:00:00", "after=2026-03-02T10:00:00Z", "after=2026-03-02T10:00:00%2B05:30",
                 "after=2026-13-40T99:99:99", "after=1772445600", "limit=1&offset=1", "limit=1&after=alice",
                 "offset=1&after=2026-03-02T10:00:00Z", "LIMIT=1", "limit=1&limit=2", "unknown=1"]


def _page_steps(item):
    return [{"crit": [item], "method": "GET", "path": f"{path}?{q}", "bearer": "{a}", "cmp": FULL,
             "headers": ORIGIN} for path in _PAGINATED for q in _PAGE_QUERIES]


# S4-03: path parameters of every route against numeric, signed, padded, oversize, encoded and
# non-ASCII forms. Compared on status, JSON body and CORS headers.
_ID_FORMS = ["0", "-1", "01", "+1", "1.0", "1e0", "%201", "1%20", "0x1", "1a", "99999999999999999999"]
_ID_ROUTES = [("GET", "/api/users/{}"), ("GET", "/api/posts/{}"), ("PUT", "/api/posts/{}"),
              ("DELETE", "/api/posts/{}"), ("GET", "/api/users/{}/posts"), ("GET", "/api/users/{}/following"),
              ("GET", "/api/users/{}/followers"), ("GET", "/api/me/following/{}"),
              ("POST", "/api/me/following/{}"), ("DELETE", "/api/me/following/{}")]
_NAMES = ["alice", "ALICE", "alice%20", "al%2Fice", "%C3%A9", "a", "zz", "alice.json", "~alice"]


def _path_steps(item):
    steps = []
    for method, pattern in _ID_ROUTES:
        for form in _ID_FORMS:
            step = {"crit": [item], "method": method, "path": pattern.format(form), "bearer": "{b}",
                    "cmp": FULL, "headers": ORIGIN}
            if method == "PUT":
                step["json"] = {"text": "edit"}
            steps.append(step)
    for name in _NAMES:
        steps.append({"crit": [item], "method": "GET", "path": f"/api/users/{name}", "bearer": "{a}",
                      "cmp": FULL, "headers": ORIGIN})
    for provider in ("google", "github", "GitHub", "facebook", "", "github%2F"):
        steps.append({"crit": [item], "method": "GET", "path": f"/api/tokens/oauth2/{provider}",
                      "cmp": ["status", "body", "location", "acao"], "headers": ORIGIN})
    return steps


# S4-04: every route against every method, with and without credentials.
# Compared on status, Allow, the empty body, WWW-Authenticate and CORS headers.
_ALL_PATHS = ["/api/me", "/api/feed", "/api/users", "/api/posts", "/api/tokens", "/api/tokens/reset",
              "/api/me/following", "/api/me/followers", "/api/users/1", "/api/posts/1", "/api/users/alice",
              "/api/users/1/posts", "/api/me/following/2", "/api/tokens/oauth2/github",
              "/api/users/1/following", "/api/users/1/followers", "/apispec.json", "/docs"]
_METHODS = ["GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"]


def _method_steps(item):
    steps = []
    for path in _ALL_PATHS:
        for method in _METHODS:
            for bearer in (None, "{a}"):
                steps.append({"crit": [item], "method": method, "path": path, "bearer": bearer,
                              "cmp": ["status", "allow", "empty", "www", "acao", "acac"], "headers": ORIGIN})
    return steps


# S4-05: the Authorization header against scheme, spacing, encoding and credential variants on
# the basic-auth, token-auth and refresh routes. Compared on status, JSON body,
# WWW-Authenticate and CORS headers.
_AUTH_HEADERS = ["Bearer", "Bearer ", "bearer {a}", "BEARER {a}", "Bearer  {a}", "Bearer {a} x",
                 "Bearer {a}x", "Token {a}", "Basic {a}", "Bearer\t{a}", " Bearer {a}", "{a}", "Bearer null",
                 "Bearer ''", "Bearer %s" % ("z" * 2000)]
_BASIC_RAW = ["Basic", "Basic ", "Basic !!!!", "Basic YWxpY2U=", "Basic YWxpY2U6", "Basic OmFsaWNlLXB3",
              "Basic YWxpY2U6YWxpY2UtcHc=", "basic YWxpY2U6YWxpY2UtcHc=", "Basic  YWxpY2U6YWxpY2UtcHc=",
              "Basic YWxpY2VAZXhhbXBsZS5jb206YWxpY2UtcHc=", "Basic YWxpY2U6YWxpY2UtcHc6eA==",
              "Basic w6k6w6k=", "Basic /w=="]


def _auth_steps(item):
    steps = []
    for header in _AUTH_HEADERS:
        for method, path in (("GET", "/api/me"), ("POST", "/api/posts"), ("DELETE", "/api/tokens")):
            step = {"crit": [item], "method": method, "path": path, "cmp": FULL,
                    "headers": dict(ORIGIN, Authorization=header)}
            if method == "POST":
                step["json"] = {"text": "x"}
            steps.append(step)
    for header in _BASIC_RAW:
        steps.append({"crit": [item], "method": "POST", "path": "/api/tokens", "cmp": FULL,
                      "headers": dict(ORIGIN, Authorization=header)})
    for body in ({}, {"access_token": "{a}"}, {"access_token": "{a}", "refresh_token": "nope"},
                 {"access_token": "nope", "refresh_token": "nope"}, {"refresh_token": "nope"}):
        steps.append({"crit": [item], "method": "PUT", "path": "/api/tokens", "json": body,
                      "cmp": FULL, "headers": ORIGIN})
    return steps


# S4-06: the request-body format of every body route: content types, malformed and non-object
# JSON, empty bodies and charsets. Compared on status, JSON body and CORS headers.
_RAW_BODIES = [(b"", "application/json"), (b"{", "application/json"), (b"[]", "application/json"),
               (b"null", "application/json"), (b'"text"', "application/json"), (b"3", "application/json"),
               (b'{"text": "x",}', "application/json"), (b'{"text": "x"} {}', "application/json"),
               (b'{"text": NaN}', "application/json"), (b'{"text": "x"}', "text/plain"),
               (b'{"text": "x"}', "application/json; charset=latin-1"),
               (b'{"text": "x"}', "application/x-www-form-urlencoded"), (b"text=x", "application/x-www-form-urlencoded"),
               (b'{"text": "x"}', "application/vnd.api+json"), (b'{"text": "\xff"}', "application/json"),
               (b'{"text": "x", "text": "y"}', "application/json")]
_BODY_PATHS = [("POST", "/api/users", None), ("PUT", "/api/me", "{a}"), ("POST", "/api/posts", "{a}"),
               ("PUT", "/api/posts/1", "{a}"), ("PUT", "/api/tokens", None), ("POST", "/api/tokens/reset", None),
               ("PUT", "/api/tokens/reset", None)]


def _format_steps(item):
    return [{"crit": [item], "method": method, "path": path, "bearer": bearer, "raw": raw, "ctype": ctype,
             "cmp": ["status", "body", "acao", "acac"], "headers": ORIGIN}
            for method, path, bearer in _BODY_PATHS for raw, ctype in _RAW_BODIES]


_MATRICES = [("body-fields", "S4-01", _body_steps), ("pagination", "S4-02", _page_steps),
             ("path-params", "S4-03", _path_steps), ("methods", "S4-04", _method_steps),
             ("authorization", "S4-05", _auth_steps), ("body-format", "S4-06", _format_steps)]
# S4-07 and S4-08 send the same six matrices again under two other configurations of the
# variables the original reads: USE_CORS=no, and DISABLE_AUTH=true. Under DISABLE_AUTH the
# token revocation route DELETE /api/tokens is left out.
_CONFIGS = [("no-cors", "S4-07", {"USE_CORS": "no"}, ()),
            ("no-auth", "S4-08", {"DISABLE_AUTH": "true"}, (("DELETE", "/api/tokens"),))]


def hardening_scenarios():
    out = [_scenario(f"hard-{name}", item, build(item)) for name, item, build in _MATRICES]
    for suffix, item, env, skip in _CONFIGS:
        out += [_scenario(f"hard-{name}-{suffix}", item,
                          [st for st in build(item) if (st["method"], st["path"]) not in skip], env)
                for name, _, build in _MATRICES]
    return out


S4_ITEMS = {
    "S4-01": "every request-body field of every body route, sent with wrong types, null, empty, "
             "non-ASCII, boundary lengths, an unknown field, gets the original's status, "
             "error envelope and messages, and CORS headers",
    "S4-02": "every paginated route, sent limit, offset and after values that are negative, zero, "
             "oversize, fractional, non-numeric, empty, repeated or malformed, gets the original's "
             "status, pagination envelope and data, and CORS headers",
    "S4-03": "every route's path parameters, given signed, padded, fractional, oversize, encoded and "
             "non-ASCII forms, get the original's status, JSON body and CORS headers",
    "S4-04": "every route answers every method (GET, HEAD, OPTIONS, POST, PUT, PATCH, DELETE), with and "
             "without credentials, with the original's status, Allow header, "
             "empty body, WWW-Authenticate and CORS headers",
    "S4-05": "Authorization headers with wrong schemes, spacing, case, encodings and malformed basic "
             "or bearer credentials, and refresh requests with missing or wrong tokens, get the "
             "original's status, JSON body, WWW-Authenticate and CORS headers",
    "S4-06": "every body route, sent empty, malformed, non-object or duplicated-key JSON, other content "
             "types and invalid bytes, gets the original's status, JSON body and CORS headers",
    "S4-07": "with USE_CORS=no, the requests of S4-01 to S4-06 get the original's answers, compared as there",
    "S4-08": "with DISABLE_AUTH=true, the requests of S4-01 to S4-06 other than DELETE /api/tokens get the original's answers, compared as there",
}


SCENARIOS += hardening_scenarios()
