"""Native, no preinstalled student dependencies. CI driver uses Python only to orchestrate."""

import hashlib
import json
import os
import platform
import shutil
import sqlite3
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
    return r.stdout if ok else r.stderr


def ve(*args, recipe=None, ok=True):
    result = call(
        [python, "-IB", "-X", "utf8", home / "ve.py", *map(str, args)],
        ok,
        json.dumps(recipe).encode() if recipe else b"",
    )
    return json.loads(result.splitlines()[-1]) if ok else result


def get(url):
    return urllib.request.urlopen(url, timeout=10).read()


def render(job, r=None):
    out = ve("run", job["id"], recipe=r)
    movie = Path(out["dir"]) / out["files"][0]
    assert sha(movie) == out["hashes"][movie.name]
    assert out["frames"] == 60
    return movie


def bootstrap_args(action):
    return [*bootstrap, action, *(["private"] if private else [])]


def run_update():
    result = json.loads(call([*wrapper[:-1], "update"]).splitlines()[-1])
    assert result["version"] == current, result
    loaded = json.loads((home / "installed.json").read_bytes())
    assert loaded["version"] == current
    assert loaded["source"] == ("github-private" if private else str(root))
    for name, expected in manifest["files"].items():
        if name.startswith("kit/docs/") or name == "kit/ENTRY.md":
            continue
        if name.startswith("kit/skills/"):
            path = project / ".agents" / name[4:]
        else:
            path = home / name.removeprefix("kit/")
        assert sha(path) == expected, name
    return result


manifest = json.loads((root / "release.json").read_bytes())
current = manifest["version"]
private = "--private" in sys.argv
ref = sys.argv[sys.argv.index("--private") + 1] if private else "checkout"
if private:
    assert ref in ("stable", "v2.0.1")
    script = area / bootstrap[-1].name
    endpoint = f"repos/yuyou-dev/suva-video-editor/contents/{script.name}?ref={ref}"
    script.write_bytes(
        call(
            [
                "gh",
                "api",
                "--hostname",
                "github.com",
                "-H",
                "Accept: application/vnd.github.raw+json",
                endpoint,
            ]
        )
    )
    if ref == "stable":
        assert sha(script) == sha(bootstrap[-1]), "stable entry differs from checkout"
    bootstrap[-1] = script
print("Testing", ref, platform.platform(), platform.machine(), flush=True)
guide = project / "AGENTS.md"
prefix = b"" if ref == "stable" else "自有指引\r\n".encode()
if prefix:
    guide.write_bytes(prefix)
if ref == "stable":
    # Execute the documented bootstrap unchanged, including byte-preserving
    # Windows downloads. Only the trusted checked-out instructions are used.
    instructions = (root / "INSTALL.md").read_text(encoding="utf8")
    language = "powershell" if win else "sh"
    snippet = instructions.split("```" + language + "\n", 1)[1].split("```", 1)[0]
    launch = area / ("start.ps1" if win else "start.sh")
    launch.write_bytes(snippet.encode("ascii"))
    call(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", snippet]
        if win
        else ["/bin/sh", launch]
    )
    assert not list(project.glob(".suva-start.*"))
else:
    call(bootstrap_args("install"))
receipt = json.loads((home / "installed.json").read_bytes())
runtime = project / receipt["runtime"]
python = runtime / ("python/python.exe" if win else "python/bin/python3.12")
ff = runtime / ("ffmpeg.exe" if win else "ffmpeg")
assert guide.read_bytes() == prefix + (root / "kit/ENTRY.md").read_bytes()
doctor = ve("doctor")
assert doctor["version"] == (ref[1:] if ref.startswith("v") else current)
assert receipt["source"] == ("github-private" if private else str(root))
assert len(doctor["skills"]) == 5 and doctor["database"] == "ok"
assert len(doctor["playbooks"]) == 4 and doctor["knowledge"]
assert doctor["platform"] == (
    "win-x64"
    if win
    else "mac-arm64"
    if platform.machine() == "arm64" and "--x64" not in sys.argv
    else "mac-x64"
)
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
note = {"task": second["id"], "frame": 15, "kind": "edit", "text": "保留字幕"}
request = urllib.request.Request(
    url + "notes",
    data=json.dumps(note).encode(),
    headers={
        "Origin": url.split("/", 3)[0] + "//" + url.split("/")[2],
        "Content-Type": "application/json",
    },
)
assert json.loads(get(request))[0]["frame"] == 15
snapshot = ve("status")
assert snapshot["notes"][0]["text"] == note["text"] and snapshot["current"]["selected"] == 2
guide_hash = sha(guide)
app_hash = sha(home / "installed.json")
# Force a post-replacement doctor failure in an isolated copy of the source.
# The original files, database and working release must all survive.
if not private:
    with tempfile.TemporaryDirectory(dir=area) as fixture:
        fixture = Path(fixture)
        for name in (
            "dependencies.json",
            "legacy.json",
            "install.sh",
            "install.ps1",
            "install.py",
            "LICENSE",
            "THIRD_PARTY.md",
        ):
            shutil.copyfile(root / name, fixture / name)
        shutil.copytree(root / "kit", fixture / "kit")
        series, patch = current.rsplit(".", 1)
        (fixture / "VERSION").write_text(f"{series}.{int(patch) + 1}")
        with (fixture / "kit/desk.py").open("ab") as script_file:
            script_file.write(b'\nraise RuntimeError("rollback-test")\n')
        subprocess.run(
            [sys.executable, "-IB", "-X", "utf8", root / "tests/build.py"], cwd=fixture, check=True
        )
        saved = sha(home / "desk.py")
        assert b"rollback-test" in ve("update", "--from", fixture, ok=False)
        assert sha(home / "desk.py") == saved
        assert sha(home / "installed.json") == app_hash and ve("status") == snapshot
        assert ve("doctor") == doctor
    # Simulate the state of an active renderer in this disposable test project.
    db = sqlite3.connect(home / "studio.sqlite")
    try:
        with db:
            db.execute("UPDATE jobs SET status='running' WHERE id=1")
        assert "任务正在执行".encode() in ve("update", ok=False)
        with db:
            db.execute("UPDATE jobs SET status='done' WHERE id=1")
    finally:
        db.close()
# A rejected update must preserve the journal, original guide and program.
with tempfile.TemporaryDirectory(dir=area) as bad:
    bad = Path(bad)
    for filename in ["install.sh", "install.ps1", "release.json", "install.py"]:
        shutil.copyfile(root / filename, bad / filename)
    (bad / "release.json").write_bytes(b"incomplete")
    assert b"integrity check failed" in ve("update", "--from", bad, ok=False)
assert (
    sha(guide) == guide_hash
    and sha(home / "installed.json") == app_hash
    and ve("status") == snapshot
)
call(bootstrap_args("install"))
change = run_update()
assert change["previous"] == doctor["version"]
if ref.startswith("v"):
    assert (
        change["backup"]
        and (project / change["backup"] / "视频工坊/VERSION").read_text().strip()
        == doctor["version"]
    )
    assert "拒绝降级".encode() in call(bootstrap_args("update"), ok=False)
    assert ve("doctor")["version"] == current
    assert run_update()["previous"] == current
assert guide.read_bytes().startswith(prefix)
assert guide.read_bytes().count(b"<!-- SUVA Video Editor start -->") == 1
assert ve("show")["layers"][0]["text"] == "周末出发"
url = ve("desk")
assert json.loads(get(url + "state"))["notes"][0]["frame"] == 15
assert ve("status") == snapshot and "自然光" in ve("context")["taste"]
export = render(ve("begin", "export", "-", "导出第 2 版", 2))
assert sha(export) == sha(edited) and sha(movie) == old and sha(src) == srcsha
assert not list(project.glob(".suva-install.lock"))
tamper = home / "app.js"
saved = tamper.read_bytes()
tamper.write_bytes(saved + b"changed")
assert "本地程序有改动".encode() in ve("update", ok=False)
assert tamper.read_bytes() == saved + b"changed" and sha(export) == sha(edited)
tamper.write_bytes(saved)
after = ve("doctor")
assert after["version"] == current and len(after["skills"]) == 5
assert json.loads(get(url + "state"))["current"]["selected"] == 2
assert len(ve("status")["jobs"]) == 3
assert (export.parent / "captions.srt").read_bytes() == (
    edited.parent / "captions.srt"
).read_bytes()
assert "春日" in (export.parent / "captions.srt").read_text(encoding="utf8")
record = {
    "platform": platform.platform(),
    "release": sha(root / "release.json"),
    "doctor": after,
    "initial": doctor["version"],
    "source": ref,
    "arch": platform.machine(),
    "backup": bool(change["backup"]),
    "note_preserved": True,
    "bad_manifest_rejected": True,
    "running_refused": True if not private else None,
    "rollback": True if not private else None,
    "empty_project": not prefix,
    "channel": receipt["source"] if private else "checkout",
    "downgrade_rejected": ref.startswith("v"),
    "original": srcsha,
    "first": old,
    "second": sha(edited),
    "export": sha(export),
    "jobs": len(ve("status")["jobs"]),
    "repeat_install": True,
    "updated": True,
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
