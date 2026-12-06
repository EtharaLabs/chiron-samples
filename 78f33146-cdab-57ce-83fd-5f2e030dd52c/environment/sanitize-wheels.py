import base64
import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path

wheelhouse, manifest = map(Path, sys.argv[1:3])
wheel = wheelhouse / "virtualenv-21.15.14-py3-none-any.whl"
original_hash = hashlib.sha256(wheel.read_bytes()).hexdigest()
removed = ("pip-26.0.1-py3-none-any.whl", "setuptools-82.0.1-py3-none-any.whl")
with zipfile.ZipFile(wheel) as source:
    contents = {info.filename: (info, source.read(info.filename)) for info in source.infolist() if not info.filename.endswith(removed)}
module = "virtualenv/seed/wheels/embed/__init__.py"
info, data = contents[module]
text, count = re.subn(r'    "3\.9": \{\n.*?    \},\n', "", data.decode(), count=1, flags=re.S)
assert count == 1
text = "\n".join(line for line in text.split("\n") if not any(filename in line for filename in removed))
contents[module] = info, text.encode()
record = next(name for name in contents if name.endswith(".dist-info/RECORD"))
rows = []
for name, (_, body) in contents.items():
    if name != record:
        digest = base64.urlsafe_b64encode(hashlib.sha256(body).digest()).rstrip(b"=").decode()
        rows.append([name, "sha256=" + digest, str(len(body))])
rows.append([record, "", ""])
buffer = io.StringIO(newline="")
csv.writer(buffer, lineterminator="\n").writerows(rows)
contents[record] = contents[record][0], buffer.getvalue().encode()
temporary = wheel.with_suffix(".tmp")
with zipfile.ZipFile(temporary, "w") as target:
    for info, body in contents.values():
        target.writestr(info, body)
temporary.replace(wheel)
updated_hash = hashlib.sha256(wheel.read_bytes()).hexdigest()
manifest.write_text(manifest.read_text().replace(original_hash, updated_hash))
if len(sys.argv) > 3:
    requirements = Path(sys.argv[3])
    requirements.write_text(requirements.read_text().replace(original_hash, updated_hash))
print(json.dumps({"wheel": wheel.name, "original_sha256": original_hash, "sanitized_sha256": updated_hash, "removed_unused_seed_wheels": removed}), flush=True)
