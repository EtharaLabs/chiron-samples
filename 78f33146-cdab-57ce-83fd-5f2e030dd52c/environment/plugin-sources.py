"""Point State A's two app-plugins-git plugins at their release archives under /opt/plugins.

Usage: plugin-sources.py <pydatalab tree>

Upstream State A sources the two plugins of the app-plugins-git extra from git tags. The image carries
no repository, so each locked tag ships as a release archive (git archive of the tag's commit, gzip -n)
and State A's pyproject.toml and uv.lock name that archive by path, in the form uv 0.9.30 itself writes
for a path source. Every replaced line is asserted first, so an unexpected tree fails the build.
"""

import sys
from pathlib import Path

INSITU = "datalab-app-plugin-insitu"
XPS = "datalab-app-plugin-xps"
ARCHIVE = {INSITU: "/opt/plugins/datalab-app-plugin-insitu-0.4.1.tar.gz", XPS: "/opt/plugins/datalab-app-plugin-xps-0.2.0.tar.gz"}
SHA256 = {
    INSITU: "49cd258ad9ac296e703e0d6513b659f70195ceabba9c542aa2e264ce2f460849",
    XPS: "0be4d865c759662c01e7f0ebd2a497a920827c3907d245eb38314a2739fda4ab",
}
GIT = {
    INSITU: "https://github.com/datalab-org/datalab-app-plugin-insitu.git",
    XPS: "https://github.com/datalab-industries/datalab-app-plugin-xps.git",
}
REV = {INSITU: ("v0.4.1", "853840a211a3891cf900dd40d2ce0283366adad1"), XPS: ("v0.2.0", "57a719f6da2eba406cd5ddb2acb1b50c46bf77f0")}
LOCK_PATH = {name: "../.." + path for name, path in ARCHIVE.items()}
METADATA = {
    INSITU: """
[package.metadata]
requires-dist = [
    { name = "datalab-api", marker = "extra == 'local'", specifier = "~=0.3" },
    { name = "datalab-server", extras = ["apps"], marker = "extra == 'local'", specifier = ">=0.6" },
    { name = "lmfit", specifier = ">=1.3.2" },
    { name = "matplotlib", specifier = ">=3.9.2" },
    { name = "navani", specifier = ">=0.1.16" },
    { name = "nmrglue", specifier = ">=0.11" },
    { name = "numpy", specifier = ">=1.26.4,<2" },
    { name = "pandas", specifier = ">=2.2.3" },
    { name = "scipy", specifier = ">=1.14.1" },
]
provides-extras = ["local"]
""",
    XPS: """
[package.metadata]
requires-dist = [
    { name = "lmfit", specifier = ">=1.3" },
    { name = "numpy", specifier = "~=1.26.4" },
    { name = "vgd-reader" },
]
""",
}
LAST_DEPENDENCY = {INSITU: '    { name = "scipy" },\n]\n', XPS: '    { name = "vgd-reader" },\n]\n'}


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"expected exactly one occurrence of {old!r}")
    return text.replace(old, new)


def main() -> None:
    tree = Path(sys.argv[1])
    pyproject = (tree / "pyproject.toml").read_text(encoding="utf-8")
    lock = (tree / "uv.lock").read_text(encoding="utf-8")
    for name in (INSITU, XPS):
        tag, commit = REV[name]
        pyproject = replace_once(
            pyproject,
            f'{name} = {{ git = "{GIT[name]}", rev = "{tag}" }}\n',
            f'{name} = {{ path = "{ARCHIVE[name]}" }}\n',
        )
        head = f'[[package]]\nname = "{name}"\n'
        start = lock.index(head)
        end = lock.index("\n[[package]]\n", start)
        entry = lock[start:end]
        entry = replace_once(entry, f'source = {{ git = "{GIT[name]}?rev={tag}#{commit}" }}\n', f'source = {{ path = "{LOCK_PATH[name]}" }}\n')
        entry = replace_once(entry, LAST_DEPENDENCY[name], LAST_DEPENDENCY[name] + f'sdist = {{ hash = "sha256:{SHA256[name]}" }}\n' + METADATA[name])
        lock = lock[:start] + entry + lock[end:]
        lock = replace_once(
            lock,
            f'{{ name = "{name}", marker = "extra == \'app-plugins-git\'", git = "{GIT[name]}?rev={tag}" }},\n',
            f'{{ name = "{name}", marker = "extra == \'app-plugins-git\'", path = "{LOCK_PATH[name]}" }},\n',
        )
    (tree / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    (tree / "uv.lock").write_text(lock, encoding="utf-8")


if __name__ == "__main__":
    main()
