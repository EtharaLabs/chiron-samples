"""Password hashing.

The hashes are stored in the ``method$salt$hash`` format that the original
application used, so that password hashes written by either version of the
application can be verified by the other.
"""

import hashlib
import hmac
import secrets
import string

SALT_CHARS = string.ascii_lowercase + string.ascii_uppercase + string.digits
DEFAULT_METHOD = 'scrypt'
DEFAULT_PBKDF2_ITERATIONS = 600000


def gen_salt(length=16):
    if length <= 0:
        raise ValueError('Salt length must be at least 1.')
    return ''.join(secrets.choice(SALT_CHARS) for _ in range(length))


def _hash_internal(method, salt, password):
    """Return the hex digest for a password, and the canonical name of the
    method that was used to compute it."""
    name, *args = method.split(':')
    salt_bytes = salt.encode()
    password_bytes = password.encode()

    if name == 'scrypt':
        if not args:
            n, r, p = 2 ** 15, 8, 1
        else:
            try:
                n, r, p = (int(arg) for arg in args)
            except ValueError:
                raise ValueError("'scrypt' takes 3 arguments.") from None
        # scrypt needs a little more memory than the 128 * n * r * p that the
        # algorithm nominally requires
        maxmem = 132 * n * r * p
        digest = hashlib.scrypt(password_bytes, salt=salt_bytes, n=n, r=r,
                                p=p, maxmem=maxmem, dklen=64)
        return digest.hex(), f'scrypt:{n}:{r}:{p}'

    if name == 'pbkdf2':
        digest_name = args[0] if args else 'sha256'
        if len(args) > 1:
            try:
                iterations = int(args[1])
            except ValueError:
                raise ValueError("'pbkdf2' iterations must be an "
                                 'integer.') from None
        else:
            iterations = DEFAULT_PBKDF2_ITERATIONS
        digest = hashlib.pbkdf2_hmac(digest_name, password_bytes, salt_bytes,
                                     iterations)
        return digest.hex(), f'pbkdf2:{digest_name}:{iterations}'

    raise ValueError(f'Invalid hash method {name!r}.')


def generate_password_hash(password, method=DEFAULT_METHOD, salt_length=16):
    salt = gen_salt(salt_length)
    digest, actual_method = _hash_internal(method, salt, password)
    return f'{actual_method}${salt}${digest}'


def check_password_hash(pwhash, password):
    try:
        method, salt, hashval = pwhash.split('$', 2)
    except ValueError:
        return False
    try:
        digest = _hash_internal(method, salt, password)[0]
    except ValueError:
        return False
    return hmac.compare_digest(digest, hashval)
