"""Extract release media, including images inside the two known project archives."""
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

source, target = map(Path, sys.argv[1:])
target.mkdir(parents=True, exist_ok=True)
manifest = []
def extract(archive, prefix=""):
    for member in archive.infolist():
        path = Path(member.filename)
        if not prefix and path.name in {"compressos(8).zip", "pilot-01_compressos_bundle.zip"}:
            with zipfile.ZipFile(io.BytesIO(archive.read(member))) as nested:
                extract(nested, member.filename + "/")
        if path.suffix.lower() not in {".png", ".mp3", ".jpg", ".jpeg"}:
            continue
        data = archive.read(member)
        digest = hashlib.sha256(data).hexdigest()
        dest = target / path.name
        if dest.exists() and dest.read_bytes() != data:
            raise ValueError("Conflicting media names: " + path.name)
        dest.write_bytes(data)
        manifest.append(dict(source=prefix+member.filename, name=path.name, sha256=digest))
with zipfile.ZipFile(source) as archive:
    extract(archive)
if not any(x['name'].endswith('.mp3') for x in manifest):
    raise ValueError("Missing MP3")
(target/'manifest.json').write_text(json.dumps(manifest, indent=2))
