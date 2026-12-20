"""Native, no preinstalled student dependencies. CI driver uses Python only to orchestrate."""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

root = Path.cwd()
data = root / ".test"
data.mkdir(exist_ok=True)
area = Path(tempfile.mkdtemp(dir=data, prefix="native "))
project = area / "学员 项目"
project.mkdir()
print(area, flush=True)
home = project / "视频工坊"
win = os.name == "nt"
bootstrap = (
    ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", root / "install.ps1"]
    if win
    else ["/bin/sh", root / "install.sh"]
)
if "--x64" in sys.argv:
    bootstrap = ["/usr/bin/arch", "-x86_64", *bootstrap]
if "--cache" in sys.argv:
    cached = Path(sys.argv[sys.argv.index("--cache") + 1]).resolve()
    shutil.copytree(cached, project / cached.name, symlinks=True)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def call(args, ok=True, payload=b""):
    r = subprocess.run(
        args, cwd=project, capture_output=True, check=False, input=payload, timeout=1000
    )
    assert (r.returncode == 0) == ok, (
        r.returncode,
        r.stdout[-400:],
        r.stderr[-2800:].decode("utf8", "replace"),
    )
    return r.stdout


def ve(*args, recipe=None, ok=True):
    result = call(
        [python, "-IB", "-X", "utf8", home / "ve.py", *map(str, args)],
        ok,
        json.dumps(recipe).encode() if recipe else b"",
    )
    return json.loads(result.splitlines()[-1]) if ok else None


def get(url):
    return urllib.request.urlopen(url, timeout=10).read()


def render(job, r=None):
    out = ve("run", job["id"], recipe=r)
    movie = Path(out["dir"]) / out["files"][0]
    assert sha(movie) == out["hashes"][movie.name]
    assert out["frames"] == 60
    return movie


guide = project / "AGENTS.md"
guide.write_bytes("自有指引\r\n".encode())
call(bootstrap)
receipt = json.loads((home / "installed.json").read_bytes())
runtime = project / receipt["runtime"]
python = runtime / ("python/python.exe" if win else "python/bin/python3.12")
ff = runtime / ("ffmpeg.exe" if win else "ffmpeg")
assert "自有指引" in guide.read_text(encoding="utf8")
doctor = ve("doctor")
assert len(doctor["skills"]) == 5 and doctor["database"] == "ok"
assert (home / "LICENSE").read_bytes() == (root / "LICENSE").read_bytes()
wrapper = (
    ["cmd.exe", "/d", "/c", r"视频工坊\ve.cmd", "status"]
    if win
    else ["sh", "视频工坊/ve", "status"]
)
assert json.loads(call(wrapper))["jobs"] == []
task = ve("begin", "new", "周末 • 春日", "做一段动画，再改成实拍")
url = task["desk"]
assert url and "SUVA Video Editor" in get(url).decode()
assert json.loads(get(url + "state"))["jobs"][0]["status"] == "waiting"
movie = render(
    task, {"duration": 2, "size": [480, 270], "layers": [{"text": "春日", "x": [0.3, 0.7]}]}
)
old = sha(movie)
kb = home / "docs/knowledge/taste.md"
kb.write_text("偏好自然光", encoding="utf8")
src = home / "素材/原始 片段.mp4"
call(
    [
        ff,
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=360x640:r=30:d=3",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=660:duration=3",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        src,
    ]
)
srcsha = sha(src)
second = ve("begin", "edit", "-", "保留原声，加中文标题和字幕")
edited = render(
    second,
    {
        "size": [360, 640],
        "clips": [{"file": src.relative_to(project).as_posix(), "start": 0.5, "duration": 2}],
        "layers": [{"text": "周末出发"}],
        "captions": [[0, 2, "春日"]],
    },
)
assert ve("job", second["id"])["result"]["audio"]
assert json.loads(get(url + "state"))["current"]["selected"] == 2
assert get(url + str(second["id"]) + "/preview.mp4") == edited.read_bytes()
snapshot = ve("status")
call(bootstrap)
assert ve("update")["version"] == doctor["version"]
assert ve("status") == snapshot and "自然光" in ve("context")["taste"]
export = render(ve("begin", "export", "-", "导出第 2 版", 2))
assert sha(export) == sha(edited) and sha(movie) == old and sha(src) == srcsha
assert not list(project.glob(".suva-install.lock"))
tamper = home / "app.js"
saved = tamper.read_bytes()
tamper.write_bytes(saved + b"changed")
call([*bootstrap, "update"], ok=False)
assert tamper.read_bytes() == saved + b"changed" and sha(export) == sha(edited)
tamper.write_bytes(saved)
assert ve("doctor") == doctor
record = {
    "platform": platform.platform(),
    "release": sha(root / "release.json"),
    "doctor": doctor,
    "original": srcsha,
    "first": old,
    "second": sha(edited),
    "export": sha(export),
    "jobs": len(ve("status")["jobs"]),
    "repeat_install": True,
    "local_update": True,
    "modified_file_protected": True,
}
(area / "native.json").write_text(json.dumps(record, indent=2), encoding="utf8")
print(json.dumps(record), flush=True)
# Invalidate this test server's identity without closing another project's process.
version = home / "VERSION"
saved = version.read_bytes()
version.write_bytes(b"test-complete")
try:
    time.sleep(3.5)
    try:
        get(url + "ping")
    except OSError:
        pass
    else:
        raise AssertionError("test server should have exited")
finally:
    version.write_bytes(saved)
