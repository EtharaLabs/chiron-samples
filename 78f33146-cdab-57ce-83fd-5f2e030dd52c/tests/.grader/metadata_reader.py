"""Trusted stdlib-only reader; invoke -I -S AFTER the install broker returned.

No installed interpreter, .pth, import hook or submitted Python is executed.
Read metadata into an anonymous broker recording, not a mutable application path.
"""
import json
import os
import stat
from contextlib import ExitStack


def main() -> None:
    with ExitStack() as stack:
        fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
        stack.callback(os.close, fd)
        for component in ("tmp", "datalab-build", "venv", "lib", "python3.11", "site-packages"):
            fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            stack.callback(os.close, fd)
        rows = []
        for name in sorted(os.listdir(fd)):
            if not name.endswith(".dist-info"):
                continue
            with ExitStack() as entry:
                directory = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                entry.callback(os.close, directory)
                row = {"directory": name}
                for part in ("METADATA", "RECORD"):
                    file = os.open(part, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
                    entry.callback(os.close, file)
                    info = os.fstat(file)
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 2 * 1024 * 1024:
                        raise PermissionError(name)
                    row[part] = os.read(file, 2 * 1024 * 1024 + 1).decode("utf-8")
                rows.append(row)
        print(json.dumps(rows, sort_keys=True))


if __name__ == "__main__":
    main()
