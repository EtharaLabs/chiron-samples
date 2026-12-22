"""A fixed wall clock for one server under grading.

The grader sets FIXED_CLOCK_FILE for the scenarios whose answers depend on the
time (token and reset-link lifetimes, the refresh grace period). The file holds
one number, seconds since the epoch, that the grader moves between requests.
time.time and the current-time constructors of datetime and date read it; the
classes themselves stay the same objects, so nothing else changes. Monotonic
clocks, sleeps and timeouts are untouched, so the server runs normally.
"""
import ctypes as _ctypes
import datetime as _datetime
import gc as _gc
import os as _os
import time as _time

_FILE = _os.environ.get('FIXED_CLOCK_FILE')

if _FILE:
    _real_time = _time.time
    _real_gmtime, _real_localtime = _time.gmtime, _time.localtime
    _real_ctime, _real_strftime = _time.ctime, _time.strftime
    _seen = [None, None]

    def _now():
        try:
            st = _os.stat(_FILE)
            key = (st.st_ino, st.st_mtime_ns, st.st_size)
            if key != _seen[0]:
                with open(_FILE) as f:
                    _seen[1] = float(f.read().strip())
                _seen[0] = key
        except (OSError, ValueError):
            pass
        return _seen[1] if _seen[1] is not None else _real_time()

    _time.time = _now
    _time.time_ns = lambda: int(_now() * 1_000_000_000)
    _time.gmtime = lambda secs=None: _real_gmtime(_now() if secs is None else secs)
    _time.localtime = lambda secs=None: _real_localtime(_now() if secs is None else secs)
    _time.ctime = lambda secs=None: _real_ctime(_now() if secs is None else secs)
    _time.strftime = lambda fmt, t=None: _real_strftime(
        fmt, _real_localtime(_now()) if t is None else t)

    def _set(cls, name, value):
        """Replace a method on a built-in class in place (its type dict)."""
        _gc.get_referents(cls.__dict__)[0][name] = value
        _ctypes.pythonapi.PyType_Modified(_ctypes.py_object(cls))

    _utc = _datetime.timezone.utc
    _set(_datetime.datetime, 'now',
         classmethod(lambda cls, tz=None: cls.fromtimestamp(_now(), tz)))
    _set(_datetime.datetime, 'utcnow',
         classmethod(lambda cls: cls.fromtimestamp(_now(), _utc).replace(tzinfo=None)))
    _set(_datetime.datetime, 'today',
         classmethod(lambda cls: cls.fromtimestamp(_now())))
    _set(_datetime.date, 'today',
         classmethod(lambda cls: cls.fromtimestamp(_now())))
