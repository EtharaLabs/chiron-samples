"""Linux worker isolation: protect the supervisor and restrict the launch child's writes."""

from __future__ import annotations

import ctypes
import os
import platform
from pathlib import Path
from struct import pack
from typing import Final

_CREATE_RULESET: Final = 444
_ADD_RULE: Final = 445
_RESTRICT_SELF: Final = 446
_PR_SET_DUMPABLE: Final = 4
_PR_SET_NO_NEW_PRIVS: Final = 38
_RULE_PATH_BENEATH: Final = 1
_QUERY_ABI: Final = 1
_MIN_ABI: Final = 6
_SCOPED: Final = (1 << 0) | (1 << 1)  # Abstract Unix sockets and signals.
_WRITE_FILE: Final = 1 << 1
_TRUNCATE: Final = 1 << 14
_HANDLED_WRITES: Final = _WRITE_FILE | _TRUNCATE | sum(1 << bit for bit in range(4, 14))
_WORKSPACE_WRITES: Final = _HANDLED_WRITES & ~((1 << 6) | (1 << 11))


class GuardError(Exception):
    def __init__(self, operation: str, error_number: int = 0) -> None:
        super().__init__(f"worker isolation unavailable: {operation} (errno={error_number})")


def _check(result: int, operation: str) -> int:
    if result < 0:
        raise GuardError(operation, ctypes.get_errno())
    return result


def protect_supervisor() -> None:
    """Prevent the same-UID child from inspecting the trusted process's descriptors."""
    libc = ctypes.CDLL(None, use_errno=True)
    _check(libc.prctl(_PR_SET_DUMPABLE, 0, 0, 0, 0), "protect supervisor descriptors")


def restrict_child(workspace: Path, runtime: tuple[Path, ...] = ()) -> None:
    """Apply before exec, after closing every descriptor not intended for the child."""
    if platform.machine() not in {"x86_64", "aarch64"}:
        raise GuardError("unsupported syscall architecture")
    if not workspace.is_absolute() or workspace.is_symlink() or not workspace.is_dir():
        raise GuardError("workspace must be an absolute, real directory")
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    abi = _check(libc.syscall(_CREATE_RULESET, 0, 0, _QUERY_ABI), "query Landlock ABI")
    if abi < _MIN_ABI:
        raise GuardError(f"Landlock ABI {abi} cannot isolate signals")
    create = pack("=QQQ", _HANDLED_WRITES, 0, _SCOPED)
    ruleset = _check(
        libc.syscall(_CREATE_RULESET, ctypes.c_char_p(create), len(create), 0), "create ruleset"
    )
    try:
        locations = ((workspace, _WORKSPACE_WRITES),
                     *((path, _WORKSPACE_WRITES) for path in runtime),
                     (Path("/dev/null"), _WRITE_FILE))
        for location, access in locations:
            fd = os.open(location, os.O_PATH | os.O_CLOEXEC | os.O_NOFOLLOW)
            try:
                rule = pack("=Qi", access, fd)
                _check(
                    libc.syscall(_ADD_RULE, ruleset, _RULE_PATH_BENEATH, ctypes.c_char_p(rule), 0),
                    f"restrict {location}",
                )
            finally:
                os.close(fd)
        _check(libc.prctl(_PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0), "set no-new-privileges")
        _check(libc.syscall(_RESTRICT_SELF, ruleset, 0), "restrict launch child")
    finally:
        os.close(ruleset)
