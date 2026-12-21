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
import wave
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


def isolate():
    # Use a fresh user profile with no Git, curl or GitHub configuration.
    profile = area / "profile"
    profile.mkdir()
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "SYSTEMROOT",
            "SYSTEMDRIVE",
            "WINDIR",
            "OS",
            "TEMP",
            "TMP",
            "TMPDIR",
            "COMSPEC",
            "PATHEXT",
            "PROGRAMFILES",
            "PROGRAMFILES(X86)",
            "PROGRAMDATA",
            "PROCESSOR_ARCHITECTURE",
            "NUMBER_OF_PROCESSORS",
            "LANG",
            "LC_ALL",
        }
    }
    env.update(HOME=str(profile), USERPROFILE=str(profile), GH_CONFIG_DIR=str(profile / "gh"))
    if win:
        system = Path(env["SYSTEMROOT"]) / "System32"
        env["PATH"] = os.pathsep.join(
            map(str, [system, system / "WindowsPowerShell/v1.0", system.parent])
        )
        for key in ("APPDATA", "LOCALAPPDATA"):
            path = profile / key
            path.mkdir()
            env[key] = str(path)
    else:
        env["PATH"] = "/usr/bin:/bin"
    os.environ.clear()
    os.environ.update(env)
    assert shutil.which("gh") is None
    assert not any(key.endswith("TOKEN") for key in os.environ)
    assert not (profile / ".netrc").exists() and not (profile / "gh").exists()


def fetch(ref, filename):
    base = "https://raw.githubusercontent.com/yuyou-dev/suva-video-editor"
    curl = Path(os.environ["SYSTEMROOT"]) / "System32/curl.exe" if win else "/usr/bin/curl"
    return call(
        [
            curl,
            "-q",
            "-fsSL",
            "--proto",
            "=https",
            "--retry",
            "2",
            "--max-time",
            "90",
            f"{base}/{ref}/{filename}",
        ]
    )


def documented_install():
    instructions = fetch("stable", "INSTALL.md")
    assert instructions == (root / "INSTALL.md").read_bytes(), (
        "stable instructions differ from checkout"
    )
    for name in ["LICENSE", "THIRD_PARTY.md", bootstrap[-1].name]:
        assert fetch("stable", name) == (root / name).read_bytes(), name
    language = "powershell" if win else "sh"
    snippet = instructions.decode().split("```" + language + "\n", 1)[1].split("```", 1)[0]
    launch = area / ("start.ps1" if win else "start.sh")
    launch.write_bytes(snippet.encode("ascii"))
    result = call(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", snippet]
        if win
        else ["/bin/sh", launch]
    )
    assert not list(project.glob(".suva-start.*"))
    return json.loads(result.splitlines()[-1])


def run_update(migrate=False):
    global python, ff
    result = (
        documented_install()
        if migrate
        else json.loads(call([*wrapper[:-1], "update"]).splitlines()[-1])
    )
    assert result["version"] == current, result
    loaded = json.loads((home / "installed.json").read_bytes())
    assert loaded["version"] == current
    assert loaded["source"] == ("github-stable" if public else str(root))
    # The new release can point to a different runtime even in an existing project.
    python, ff = binaries(loaded)
    for name, expected in manifest["files"].items():
        if name.startswith("kit/docs/") or name == "kit/ENTRY.md":
            continue
        if name.startswith("kit/skills/"):
            path = project / ".agents" / name[4:]
        else:
            path = home / name.removeprefix("kit/")
        assert sha(path) == expected, name
    return result


def binaries(receipt):
    runtime = project / receipt["runtime"]
    return (
        runtime / ("python/python.exe" if win else "python/bin/python3.12"),
        runtime / ("ffmpeg.exe" if win else "ffmpeg"),
    )


def finish(record):
    (area / "native.json").write_text(json.dumps(record, indent=2), encoding="utf8")
    print(json.dumps(record), flush=True)
    # Invalidate only this disposable project's server.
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


def check_full(label):
    # No source media, project files or sample timelines. Only a short text label.
    assert not any((home / "素材").iterdir())
    assert ve("doctor")["version"] == current and len(ve("doctor")["skills"]) == 8
    assert ve("context")["playbooks"]
    job = ve("begin", "new", label, "生成测试")
    desk = job["desk"]
    assert json.loads(get(desk + "state"))["jobs"][0]["status"] == "waiting"
    start = time.monotonic()
    result = ve("run", job["id"], recipe={"product": {"title": label}})
    folder = Path(result["dir"])
    assert result["frames"] == 300 and result["size"] == [720, 1280]
    assert result["models"] == 3 and result["score"]["style"] == "pulse"
    assert "aac" in result["audio"] and "stereo" in result["audio"]
    assert len(result["generated"]) == 14
    assets = folder / "创作"
    assert all(Path(s["file"]).parent == assets for s in result["sources"])
    assert all(sha(assets / n) == h for n, h in result["generated"].items())
    with wave.open(str(assets / "score.wav")) as song:
        assert (song.getnchannels(), song.getframerate(), song.getnframes()) == (
            2,
            48000,
            480000,
        )
        assert any(song.readframes(song.getnframes()))
    saved = ve("show", label, 1)
    assert saved["product"]["title"] == label
    assert len(saved["clips"]) == 9
    assert {c["view"]["kind"] for c in saved["clips"]} == {"detail", "spin", "group"}
    tracks = json.loads(get(desk + "review/" + str(job["id"])))["tracks"]
    assert len(tracks[0]["items"]) == 9 and any(t["id"] == "music" for t in tracks)
    events = [e[1] for e in ve("job", job["id"])["events"]]
    assert all(
        s in events for s in ["构建三维模型", "三维渲染 9/9", "合成原创配乐", "剪辑与混音"]
    )
    export = ve("run", ve("begin", "export", label, "导出", 1)["id"])
    movie = Path(export["dir"]) / "export.mp4"
    assert export["frames"] == 300 and export["audio"]
    assert sha(movie) == sha(folder / "preview.mp4") == export["hashes"]["export.mp4"]
    assert get(desk + str(export["id"]) + "/export.mp4") == movie.read_bytes()
    srt = movie.with_name("captions.srt")
    assert label in srt.read_text(encoding="utf8") and sha(srt) == sha(folder / srt.name)
    pcm = call([ff, "-v", "error", "-xerror", "-i", movie, "-vn", "-f", "s16le", "-"])
    assert len(pcm) >= 480000 * 4 and any(pcm)
    elapsed = round(time.monotonic() - start, 2)
    snapshot = ve("status")
    assert all(j["status"] == "done" for j in snapshot["jobs"])
    assert run_update()["previous"] == current
    assert ve("status") == snapshot and ve("show", label, 1) == saved
    assert sha(movie) == export["hashes"]["export.mp4"]
    assert all(sha(assets / n) == h for n, h in result["generated"].items())
    return desk, {
        "source": ref,
        "initial": doctor["version"],
        "release": sha(root / "release.json"),
        "platform": platform.platform(),
        "target": ve("doctor")["platform"],
        "label_sha256": hashlib.sha256(label.encode()).hexdigest(),
        "frames": result["frames"],
        "size": result["size"],
        "models": result["models"],
        "shots": len(saved["clips"]),
        "music": result["score"]["style"],
        "audio": result["audio"],
        "srt": sha(srt),
        "export": sha(movie),
        "elapsed_seconds": elapsed,
        "updated": True,
        "channel": json.loads((home / "installed.json").read_bytes())["source"],
        "github_cli": shutil.which("gh"),
        "token_present": any(key.endswith("TOKEN") for key in os.environ),
    }


manifest = json.loads((root / "release.json").read_bytes())
current = manifest["version"]
public = "--public" in sys.argv
ref = sys.argv[sys.argv.index("--public") + 1] if public else "checkout"
assert ref in ("stable", "v2.0.2", "v2.1.1", "migrate", "checkout")
migrate = ref == "migrate"
upgrade = migrate or ref.startswith("v")
full = "--full" in sys.argv
label = os.environ.get("SUVA_TEST_LABEL", "测试")
if full and os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
    inputs = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes()).get("inputs") or {}
    label = inputs.get("label") or label
assert 1 <= len(label) <= 10 and label.isalnum()
isolate()
if public:
    assert "--cache" not in sys.argv
    script = area / bootstrap[-1].name
    script.write_bytes(fetch("v2.0.2" if migrate else ref, script.name))
    if ref == "stable":
        assert sha(script) == sha(bootstrap[-1]), "stable entry differs from checkout"
    bootstrap[-1] = script
print("Testing", ref, platform.platform(), platform.machine(), flush=True)
guide = project / "AGENTS.md"
prefix = b"" if ref == "stable" else "自有指引\r\n".encode()
if prefix:
    guide.write_bytes(prefix)
if ref == "stable":
    assert documented_install()["version"] == current
else:
    call([*bootstrap, "install"])
receipt = json.loads((home / "installed.json").read_bytes())
python, ff = binaries(receipt)
assert guide.read_bytes() == prefix + (
    receipt["entry"].encode() if upgrade else (root / "kit/ENTRY.md").read_bytes()
)
doctor = ve("doctor")
expected_initial = "2.0.2" if migrate else ref[1:] if upgrade else current
assert doctor["version"] == expected_initial
assert receipt["source"] == ("github-stable" if public else str(root))
assert len(doctor["skills"]) == (5 if upgrade else 8) and doctor["database"] == "ok"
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
if full:
    if upgrade:
        before = render(
            ve("begin", "new", "旧版", "兼容性"), {"duration": 2, "size": [160, 90]}
        )
        digest = sha(before)
        assert run_update()["previous"] == doctor["version"]
        assert sha(before) == digest
    url, record = check_full(label)
    finish(record)
    sys.exit(0)
task = ve("begin", "new", "周末 • 春日", "做一段动画，再改成实拍")
url = task["desk"]
assert url and "SUVA Video Editor" in get(url).decode()
assert json.loads(get(url + "state"))["jobs"][0]["status"] == "waiting"
movie = render(
    task,
    {"duration": 2, "size": [480, 270], "layers": [{"text": "春日", "x": [0.3, 0.7]}]},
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
if not public:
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
            [sys.executable, "-IB", "-X", "utf8", root / "tests/build.py"],
            cwd=fixture,
            check=True,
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
call([*bootstrap, "install"])
if migrate:
    # Old private and public installs differ in the recorded source only.
    # Use an actual v2.0.2 payload and simulate just this one receipt field.
    original = home / "installed.json"
    prior = json.loads(original.read_bytes())
    prior["source"] = "github-private"
    original.write_text(json.dumps(prior, sort_keys=True), encoding="utf8")
    assert ve("doctor") == doctor
change = run_update(migrate)
assert change["previous"] == doctor["version"]
if upgrade:
    assert (
        change["backup"]
        and (project / change["backup"] / "视频工坊/VERSION").read_text().strip()
        == doctor["version"]
    )
    assert "拒绝降级".encode() in call([*bootstrap, "update"], ok=False)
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
assert after["version"] == current and len(after["skills"]) == 8
assert not list(project.glob(".suva-setup.*")) and not list(project.glob(".suva-update.*"))
assert shutil.which("gh") is None and not Path(os.environ["GH_CONFIG_DIR"]).exists()
assert json.loads(get(url + "state"))["current"]["selected"] == 2
assert len(ve("status")["jobs"]) == 3
assert (export.parent / "captions.srt").read_bytes() == (
    edited.parent / "captions.srt"
).read_bytes()
assert "春日" in (export.parent / "captions.srt").read_text(encoding="utf8")
# Exercise the installed project interpreter, not the development machine's packages.
assert {"suva-ring-modeling", "suva-product-animation", "suva-original-score"} <= set(
    after["skills"]
)
assert after["creation"]["renderer"] == "CPU"
assert {"pulse", "air", "velvet"} == set(after["creation"]["scores"])
test = ve("begin", "new", "指圈测试", "验证无素材创作")
assert "金属".encode() in ve(
    "run", test["id"], recipe={"product": {"rings": [{"metal": "other"}]}}, ok=False
)
assert ve("job", test["id"])["status"] == "failed"
auto = ve("plan", recipe={"product": {}})
assert len(auto["clips"]) == 9 and sum(c["duration"] for c in auto["clips"]) == 10
assert auto["clips"][3]["view"]["kind"] == "detail"
sample = {"size": [180, 320], "duration": 2, "product": {"samples": 1, "opening": "single"}}
product = ve("run", test["id"], recipe=sample)
assert product["frames"] == 60 and product["models"] == 3 and product["audio"]
earlier = Path(product["dir"])
assert len(product["generated"]) == 14
for name, digest in product["generated"].items():
    assert sha(earlier / "创作" / name) == digest
for part in product["sources"]:
    assert sha(Path(part["file"])) == part["sha256"]
original_recipe = ve("show", test["work"], 1)
assert all(not Path(c["file"]).is_absolute() for c in original_recipe["clips"])
assert not any(".render-" in s["file"] for s in product["sources"])
with wave.open(str(earlier / "创作/score.wav")) as music:
    assert music.getnframes() == 96000 and music.getnchannels() == 2
    assert any(music.readframes(96000))
for index in range(1, 4):
    lines = (earlier / f"创作/ring-{index}.obj").read_text(encoding="ascii").splitlines()
    assert sum(line.startswith("v ") for line in lines) > 1000
    assert sum(line.startswith("f ") for line in lines) > 2000
motion = call(
    [
        ff,
        "-v",
        "error",
        "-i",
        earlier / "preview.mp4",
        "-vf",
        "scale=36:64",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "-",
    ]
)
assert len(motion) == 60 * 36 * 64
assert sum(abs(a - b) for a, b in zip(motion[:2304], motion[2304 * 4 : 2304 * 5])) > 5000
events = [e[1] for e in ve("job", test["id"])["events"]]
assert "构建三维模型" in events and "三维渲染 9/9" in events and "合成原创配乐" in events
tracks = json.loads(get(url + "review/" + str(test["id"])))["tracks"]
assert len(tracks[0]["items"]) == 9 and any(t["id"] == "music" for t in tracks)
revised = ve("show", test["work"], 1)
revised["product"]["rings"][0]["metal"] = "black"
revised["score"]["seed"] = 17
variant = ve("run", ve("begin", "edit", "-", "改色与换旋律", 1)["id"], recipe=revised)
assert variant["generated"]["shot-01.mp4"] != product["generated"]["shot-01.mp4"]
assert variant["generated"]["shot-02.mp4"] == product["generated"]["shot-02.mp4"]
assert variant["generated"]["score.wav"] != product["generated"]["score.wav"]
assert ve("show", test["work"], 1) == original_recipe
# Simulate a lost preview in the disposable test directory and reconstruct from the project.
(earlier / "preview.mp4").unlink()
recovered = ve("run", ve("begin", "export", "-", "从分镜恢复首版", 1)["id"])
assert recovered["frames"] == 60 and recovered["audio"]
assert sha(Path(recovered["dir"]) / "captions.srt") == product["hashes"]["captions.srt"]
assert ve("status")["current"]["selected"] == 2
audio_only = ve(
    "run",
    ve("begin", "new", "音乐测试", "用原有镜头配乐")["id"],
    recipe={
        "size": [180, 320],
        "clips": [{"file": original_recipe["clips"][0]["file"], "duration": 0.2}],
        "score": {"style": "velvet", "bpm": 92},
    },
)
assert audio_only["audio"] and list(audio_only["generated"]) == ["score.wav"]
with wave.open(str(Path(audio_only["dir"]) / "创作/score.wav")) as music:
    assert any(music.readframes(music.getnframes()))
assert ve("update")["version"] == current
assert ve("show", test["work"], 2)["score"]["seed"] == 17
assert all(sha(earlier / "创作" / n) == h for n, h in product["generated"].items())
record = {
    "creation": {"shots": 9, "models": 3, "audio": True, "recovery": True, "edit": True},
    "platform": platform.platform(),
    "release": sha(root / "release.json"),
    "doctor": after,
    "initial": doctor["version"],
    "source": ref,
    "arch": platform.machine(),
    "backup": bool(change["backup"]),
    "note_preserved": True,
    "bad_manifest_rejected": True,
    "running_refused": True if not public else None,
    "rollback": True if not public else None,
    "empty_project": not prefix,
    "channel": json.loads((home / "installed.json").read_bytes())["source"]
    if public
    else "checkout",
    "github_cli": shutil.which("gh"),
    "fresh_profile": True,
    "token_present": any(key.endswith("TOKEN") for key in os.environ),
    "migration_fixture": migrate,
    "downgrade_rejected": upgrade,
    "original": srcsha,
    "first": old,
    "second": sha(edited),
    "export": sha(export),
    "jobs": len(ve("status")["jobs"]),
    "repeat_install": True,
    "updated": True,
    "modified_file_protected": True,
}
finish(record)
