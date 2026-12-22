"""Let a lock made against either platform's wheelhouse install on this one.

The task image carries one wheelhouse per platform with the same 151 releases. For 27 of them the
file, and so its hash, differs between linux/amd64 and linux/arm64. An offline `uv lock` records
only the hashes of the wheelhouse it ran against, so the graded `--require-hashes` install of a lock
made on one platform failed on the other although both pin the same releases. To every exported
requirement whose hashes name the other platform's file of one of these releases, this adds this
platform's file of the same release. Every other requirement is left as it is: a hash that names no
wheelhouse file of either platform still fails the install.

usage: platform_hashes.py REQUIREMENTS    (rewritten in place)
"""
import platform
import re
import sys
from pathlib import Path

# (name, version): (linux/amd64 sha256, linux/arm64 sha256) of every release whose file differs between
# the two platforms, from /opt/wheelhouse/LISTING.txt of the task image
# public.ecr.aws/d4u1d3p6/chiron@sha256:3f43f21c74a958cb2cc09f8c56aa5a5a9892540b7efb17d0bfa148559847d7d3
# (LISTING.txt sha256 def013ee0b0233c85529dbb838d1ed935dd87d1b402fec87af112a1af929a915 on amd64,
# 3af370c54b7f8780557e1455f7b2aa64de7ec669f60af0652259bd81f1cdd712 on arm64).
FILES = {
    ("backports-zstd", "1.6.0"): (
        "7293fefe15f0e5852bdb4ad1e0e26f3cbd4d3e61c19f751ecc4ff34bc1eb237d",
        "0308990ffc998df3c7ed35276bde049728b5c3956203cae40d80893576a41459"),
    ("brotli", "1.2.1"): (
        "6b3c3d5794212a54434b4856f808f7bdf7ad48eacadaadb5b2346fc9a639365a",
        "b0faa0b9af9367748388345d5b12f6add2a9cf896481e72910e88fbfe14ecd54"),
    ("brotlicffi", "1.2.1.0"): (
        "0a7281a39de91432e90c27ab9c4f9feb3a9cf33fda3873534c2a88270d9f60a2",
        "ed7c8311209853c9d78e2f6cff1f57e4df2541e4d67e3677dc1f4c88539db907"),
    ("cachebox", "5.2.3"): (
        "ae5bf8755bc66bcf42e7ca5c42d703a041a7aaad58f9a0c3be54d5b1cefd2641",
        "79c63ee1589364caa04c018405e625d2e44e0bf9994f2715b2f322075d8c45b6"),
    ("cffi", "2.1.0"): (
        "aa7a1b53a2a4452ada2d1b5dade9960b2522f1e61293a811a077439e39029565",
        "88023dfe18799507b73f1dbb0d14326a17465de1bc9c9c7655c22845e9ddc3a2"),
    ("charset-normalizer", "3.4.9"): (
        "04ce310cb89c15df659582aee80a0603788732a5e017d5bd5c81158106ce249c",
        "2a441ea71902098ffe78c5abe6c494f44160b4af614ed16c3d9a3b1d17fd8ee2"),
    ("contourpy", "1.3.3"): (
        "51e79c1f7470158e838808d4a996fa9bac72c498e93d8ebe5119bc1e6becb0db",
        "929ddf8c4c7f348e4c0a5a3a714b5c8542ffaa8c22954862a46ca1813b667ee7"),
    ("coverage", "7.15.3"): (
        "718d366251b060c10731c7dd359de6caea72250036eb94576aa56dacbf830a11",
        "fa1bbaa502a6e877f3ee67cbac3eba2bb637f623e454e6c37b81b38896dbd48f"),
    ("fonttools", "4.63.0"): (
        "d76ac49f929aecaf82d83250b8347e099d7aecba0f4726c1d9b6df3b8bb5fe18",
        "2c14b4fd138c4bafcca294765c547914e1aa431ae1ca94ab99d8db08c958bd3b"),
    ("kiwisolver", "1.5.0"): (
        "2517e24d7315eb51c10664cdb865195df38ab74456c677df67bb47f12d088a27",
        "ff710414307fefa903e0d9bdf300972f892c23477829f49504e59834f4195398"),
    ("markupsafe", "3.0.3"): (
        "0bf2a864d67e76e5c9a34dc26ec616a66b9888e25e7b9460e1c76d3293bd9dbf",
        "6b5420a1d9450023228968e7e6a9ce57f65d148ab56d2313fcd589eee96a7a50"),
    ("matplotlib", "3.11.1"): (
        "aee55e9041211bf84302ab55ec3965df18dd90ae19f8b58332a7feaf208bfe83",
        "96f4bdeea33a8d15a071dbfe6d119451b1d719c733ac666d65357082901a9099"),
    ("memray", "1.19.3"): (
        "96de36ae809eaf8484bdbd937ce890b3b206269f66a7e1dea004fd115a712d24",
        "003bf98ffa7b022ddbac8b832a2c4e63e2a7f67d0c69d38b1712bc3347e7066b"),
    ("numpy", "1.26.4"): (
        "666dbfb6ec68962c033a450943ded891bed2d54e6755e35e5835d63f4f6931d5",
        "7ab55401287bfec946ced39700c053796e7cc0e3acbef09993a9ad2adba6ca6e"),
    ("pandas", "2.3.3"): (
        "b98560e98cb334799c0b07ca7967ac361a47326e9b4e5a7dfb5ab2b1c9d35a1b",
        "b468d3dad6ff947df92dcb32ede5b7bd41a9b3cceef0a30ed925f6d01fb8fa66"),
    ("pillow", "13.0.0"): (
        "a625df9a2a5597fa5e5266e01aefc82604bb85d291e3547981e863560d75da6c",
        "7c88c10dd432f3b39ccdafc9ed81d0c21b8fd634502574da76d1bfa4fe2c76d0"),
    ("pyarrow", "23.0.1"): (
        "26d50dee49d741ac0e82185033488d28d35be4d763ae6f321f97d1140eb7a0e9",
        "fed7020203e9ef273360b9e45be52a2a47d3103caf156a30ace5247ffb51bdbd"),
    ("pydantic", "1.10.26"): (
        "0e4451951a9a93bf9a90576f3e25240b47ee49ab5236adccb8eff6ac943adf0f",
        "c43ad70dc3ce7787543d563792426a16fd7895e14be4b194b5665e36459dd917"),
    ("pydantic-core", "2.46.4"): (
        "f9fa868638bf362d3d138ea55829cefb3d5f4b0d7f142234382a15e2485dbec4",
        "7bfb192b3f4b9e8a89b6277b6ce787564f62cfd272055f6e685726b111dc7826"),
    ("pymongo", "4.20.2"): (
        "713a79e8be76fc3edb7c765a6770adbc83f1b6f7c7a6450ede15b4db1382531e",
        "f1e0609b442999461eb786fb35aee96b43ddb8ef55080fae3472e00eb0dbf328"),
    ("python-calamine", "0.8.2"): (
        "819c86fbfc638eca46b7c06134632959a2ce8ae20aeb580d89b4b6f6cfc5fb94",
        "6dd67cf7806e2b29b04d32453a1c6c4b304b2e86120813f3a96696245a8ed461"),
    ("pyyaml", "6.0.3"): (
        "b8bb0864c5a28024fac8a632c443c87c5aa6f215c0b126c449ae1a150412f31d",
        "10892704fc220243f5305762e276552a0395f7beb4dbf9b14ec8fd43b57f126c"),
    ("scipy", "1.17.1"): (
        "43af8d1f3bea642559019edfe64e9b11192a8978efbd1539d7bc2aaa23d92de4",
        "744b2bf3640d907b79f3fd7874efe432d1cf171ee721243e350f55234b4cec4c"),
    ("spglib", "2.7.0"): (
        "f892ecce2dd1bc636b14a4e5bc13aabb73b008bd37a4d23636882c8971c432a0",
        "a7b29d2cfca6ac53e927686ca0b91257126e47f6abfa26451723a5cd40070352"),
    ("tomli", "2.4.1"): (
        "5a881ab208c0baf688221f8cecc5401bd291d67e38a1ac884d6736cbcd8247e9",
        "96481a5786729fd470164b47cdb3e0e58062a496f455ee41b4403be77cb5a076"),
    ("tornado", "6.6.1"): (
        "1b6ff57cc69b339f8feb9e7b567b0e0eacb16bfaf234159496623ef7a67ba640",
        "da6ce2da215810d56539fa6cac77d9e27f4d8139c6868c53436b2fe933f43c79"),
    ("watchdog", "6.0.0"): (
        "20ffe5b202af80ab4266dcd3e91aae72bf2da48c0d33bdb15c66658e685e94e2",
        "7607498efa04a3542ae3e05e64da8202e58159aa1fa4acddf7678d34a35d4f13"),
}
COLUMN = {"x86_64": 0, "aarch64": 1}[platform.machine()]
REQUIREMENT = re.compile(r"([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?==([^\s;\\]+)")
HASH = re.compile(r"--hash=sha256:([0-9a-f]{64})")


def translate(lines: list[str]) -> list[str]:
    """Each requirement is its first line and the indented lines after it (hashes, comments)."""
    out: list[str] = []
    start = 0
    while start < len(lines):
        end = start + 1
        while end < len(lines) and lines[end][:1].isspace():
            end += 1
        block = lines[start:end]
        found = REQUIREMENT.match(block[0])
        pair = FILES.get((re.sub(r"[-_.]+", "-", found[1]).lower(), found[2])) if found else None
        hashes = {value for line in block for value in HASH.findall(line)}
        if pair and hashes & set(pair) and pair[COLUMN] not in hashes:
            last = max(index for index, line in enumerate(block) if HASH.search(line))
            text = block[last].rstrip()
            tail = " \\" if text.endswith("\\") else ""
            body = text.removesuffix("\\").rstrip()
            block[last] = f"{body} --hash=sha256:{pair[COLUMN]}{tail}"
        out += block
        start = end
    return out


def main(path: Path) -> None:
    path.write_text("\n".join(translate(path.read_text().splitlines())) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
