"""Seal the installer and the exact, text-only runtime payload. No binary distribution."""

import hashlib
import json
import re
import sys
from pathlib import Path


def digest(b):
    return hashlib.sha256(b).hexdigest()


def sha(p):
    return digest(Path(p).read_bytes())


version = Path("VERSION").read_text().strip()
assert re.fullmatch(r"\d+\.\d+\.\d+", version)
program = [
    "GUIDE.md",
    "README.md",
    "app.js",
    "creation.py",
    "rings.py",
    "turntable.py",
    "score.py",
    "desk.py",
    "director.py",
    "index.html",
    "media.py",
    "platform_support.py",
    "studio.py",
    "style.css",
    "ve.py",
]
names = ["LICENSE", "THIRD_PARTY.md", "kit/ENTRY.md", *("kit/" + n for n in program)]
names += [
    "kit/docs/knowledge/" + n
    for n in ("README.md", "taste.md", "preflight-validation.md", "ledger.jsonl", "benchmarks.json")
]
names += ["kit/docs/playbooks/" + n + ".md" for n in ("course", "footage-cut", "pop", "sound")]
names += [
    "kit/skills/suva-" + n + "/SKILL.md"
    for n in (
        "ring-modeling",
        "product-animation",
        "original-score",
        "video-director",
        "footage-editing",
        "motion-design",
        "sound-design",
        "video-quality-check",
    )
]
for name in names + ["install.py"]:
    p = Path(name)
    assert p.is_file() and not p.is_symlink()
    b = p.read_bytes()
    assert not any(
        s in b for s in (b"/Users/", b"PRIVATE KEY", b"sk-proj-", b"Bearer ", b".history/")
    )
    if name.endswith(".py"):
        compile(b, name, "exec")
spec = {
    "version": version,
    "installer": sha("install.py"),
    "files": {n: sha(n) for n in sorted(names)},
    "managed": sorted(program + ["VERSION", "LICENSE", "THIRD_PARTY.md", "ve", "ve.cmd"]),
    "runtime": sha("dependencies.json")[:12],
    "dependencies": json.loads(Path("dependencies.json").read_bytes()),
    "legacy": json.loads(Path("legacy.json").read_bytes()),
}
manifest = (json.dumps(spec, indent=2, sort_keys=True) + "\n").encode()
h = digest(manifest)


def output(path, data):
    p = Path(path)
    if "--check" in sys.argv:
        assert p.read_bytes() == data, "unsealed change: " + path
    else:
        p.write_bytes(data)


output("release.json", manifest)
for file, v, d in [
    ("install.sh", "version=" + version, "manifest_sha=" + h),
    ("install.ps1", "$version = '" + version + "'", "$manifestSha = '" + h + "'"),
]:
    s = Path(file).read_text()
    s = re.sub(r"^(?:version=|\$version = ).*$", v, s, flags=re.MULTILINE)
    s = re.sub(r"^(?:manifest_sha=|\$manifestSha = ).*$", d, s, flags=re.MULTILINE)
    output(file, s.encode())
print(version, h, len(names), "files")
