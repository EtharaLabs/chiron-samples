"""Field validators.

The messages that these validators produce are the ones that the original
application returned, so that clients see the same validation errors.
"""

import re
from datetime import datetime, timedelta, timezone


class ValidationMessages(ValueError):
    """A validation failure with one or more messages.

    A single field can fail more than one of its validators, and the
    original application reported all of the failures.
    """

    def __init__(self, messages):
        self.messages = list(messages)
        super().__init__('; '.join(self.messages))


def validators(*checks):
    """Combine field validators into a single callable that reports every
    failure, in the order in which the validators are given."""
    def run(value):
        if value is None:
            # a field that accepts null values does not run its validators
            # against the null value
            return value
        messages = []
        for check in checks:
            try:
                check(value)
            except ValueError as error:
                messages.extend(getattr(error, 'messages', None) or
                                [str(error)])
        if messages:
            raise ValidationMessages(messages)
        return value
    return run


def length(min=None, max=None):
    """Validate the length of a string."""
    def check(value):
        size = len(value)
        if min is not None and max is not None:
            if size < min or size > max:
                raise ValueError(
                    f'Length must be between {min} and {max}.')
        elif min is not None:
            if size < min:
                raise ValueError(f'Shorter than minimum length {min}.')
        elif max is not None:  # pragma: no branch
            if size > max:
                raise ValueError(f'Longer than maximum length {max}.')
    return check


# The email address syntax that the original application accepted.
_EMAIL_USER_RE = re.compile(
    # dot-atom
    r"(^[-!#$%&'*+/=?^`{}|~\w]+(\.[-!#$%&'*+/=?^`{}|~\w]+)*\Z"
    # quoted-string
    r'|^"([\001-\010\013\014\016-\037!#-\[\]-\177]'
    r'|\\[\001-\011\013\014\016-\177])*"\Z)',
    re.IGNORECASE,
)
_EMAIL_DOMAIN_RE = re.compile(
    # domain
    r'(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+'
    r'(?:[A-Z]{2,63}|[A-Z0-9-]{2,}(?<!-))\Z'
    # literal form, ipv4 address
    r'|^\[(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)'
    r'(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}\]\Z',
    re.IGNORECASE,
)
_EMAIL_DOMAIN_WHITELIST = ('localhost',)


def email(value):
    """Validate an email address."""
    message = 'Not a valid email address.'
    if not value or '@' not in value:
        raise ValueError(message)
    user_part, domain_part = value.rsplit('@', 1)
    if not _EMAIL_USER_RE.match(user_part):
        raise ValueError(message)
    if domain_part not in _EMAIL_DOMAIN_WHITELIST:
        if not _EMAIL_DOMAIN_RE.match(domain_part):
            try:
                domain_part = domain_part.encode('idna').decode('ascii')
            except UnicodeError:
                pass
            else:
                if _EMAIL_DOMAIN_RE.match(domain_part):
                    return value
            raise ValueError(message)
    return value


def to_integer(value):
    """Convert a value to an integer the way the original application did."""
    if value is None or isinstance(value, int) and not isinstance(value, bool):
        return value
    if value is True or value is False:
        raise ValidationMessages(['Not a valid integer.'])
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValidationMessages(['Not a valid integer.']) from None


_ISO_DATETIME_RE = re.compile(
    r'(?P<year>\d{4})-(?P<month>\d{1,2})-(?P<day>\d{1,2})'
    r'[T ](?P<hour>\d{1,2}):(?P<minute>\d{1,2})'
    r'(?::(?P<second>\d{1,2})(?:\.(?P<microsecond>\d{1,6})\d{0,6})?)?'
    r'(?P<tzinfo>Z|[+-]\d{2}(?::?\d{2})?)?$'
)


def to_datetime(value):
    """Parse an ISO 8601 date and time the way the original application did."""
    if value is None or isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        raise ValidationMessages(['Not a valid datetime.'])
    match = _ISO_DATETIME_RE.match(value)
    if not match:
        raise ValidationMessages(['Not a valid datetime.'])
    parts = match.groupdict()
    tzinfo = parts.pop('tzinfo')
    if parts['microsecond']:
        parts['microsecond'] = parts['microsecond'].ljust(6, '0')
    numbers = {name: int(part) for name, part in parts.items()
               if part is not None}
    if tzinfo == 'Z':
        offset = timezone.utc
    elif tzinfo is not None:
        sign = -1 if tzinfo[0] == '-' else 1
        hours = int(tzinfo[1:3])
        minutes = int(tzinfo[-2:]) if len(tzinfo) > 3 else 0
        offset = timezone(sign * timedelta(hours=hours, minutes=minutes))
    else:
        offset = None
    try:
        return datetime(tzinfo=offset, **numbers)
    except ValueError:
        raise ValidationMessages(['Not a valid datetime.']) from None
