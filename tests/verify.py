"""Run against an isolated copy of the sealed release. Dev Mac only."""

import hashlib
import json
import os
import shutil
import signal
import subprocess as sp
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

root = Path.cwd()
archive = root / "release.json"
(root / ".test").mkdir(exist_ok=True)
area = Path(tempfile.mkdtemp(prefix="SUVA 复测 ", dir=root / ".test"))
project = area / "本地 项目"
project.mkdir()
home = project / "视频工坊"
source = area / "稳定版 源码"
source.mkdir()
manifest = json.loads(archive.read_bytes())
for name in ["install.sh", "install.ps1", "install.py", "release.json", *manifest["files"]]:
    p = source / name
    p.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(root / name, p)
copy_manifest = source / "release.json"
guide = project / "AGENTS.md"
runtime = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def log(k, v=True):
    print(k, v, flush=True)
    with (area / "report.jsonl").open("a") as f:
        print(json.dumps([k, v], ensure_ascii=False), file=f)


def command(*args, cwd=project, success=True, data=b""):
    r = sp.run(args, cwd=cwd, input=data, capture_output=True, check=False, timeout=520)
    assert (r.returncode == 0) == success, (args, r.returncode, r.stderr[-1000:])
    return r.stdout if success else r.stderr


def install(**kw):
    return command("/bin/sh", source / "install.sh", **kw)


def ve(*args, recipe=None, success=True):
    b = command(
        "sh",
        "视频工坊/ve",
        *map(str, args),
        data=json.dumps(recipe).encode() if recipe else b"",
        success=success,
    )
    return json.loads(b) if success else b.decode()


def begin(*args):
    return ve("begin", *args)["id"]


def result(i, r=None):
    out = ve("run", i, recipe=r)
    movie = Path(out["dir"]) / out["files"][0]
    assert sha(movie) == out["hashes"][movie.name]
    command(
        "ffmpeg",
        "-v",
        "error",
        "-xerror",
        "-i",
        movie,
        "-map",
        "0:v",
        "-map",
        "0:a?",
        "-f",
        "null",
        "-",
    )
    return movie


def probe(p):
    return json.loads(
        command(
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_name,width,height,duration,nb_frames",
            "-of",
            "json",
            p,
        )
    )["streams"]


def raw(p, w=64, h=36):
    return (
        np.frombuffer(
            command(
                "ffmpeg",
                "-v",
                "error",
                "-i",
                p,
                "-vf",
                f"scale={w}:{h}",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-",
            ),
            dtype=np.uint8,
        )
        .reshape(-1, h, w, 3)
        .astype(float)
    )


def assert_http(url, status, **headers):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=3)
    except urllib.error.HTTPError as e:
        r = e
    assert r.status == status, (url, r.status)
    return r.read()


def wait_for(condition, timeout=60):
    until = time.time() + timeout
    while not condition():
        assert time.time() < until, "wait timed out"
        time.sleep(0.1)


log("path", str(area))
log("release", sha(archive))
assert sha(archive) == sha(copy_manifest)
assert all(sha(source / n) == h for n, h in manifest["files"].items())
log("manifest", sorted(manifest["files"]))
blank = area / "空白 项目"
blank.mkdir()
install(cwd=blank)
assert "视频工坊/GUIDE.md" in (blank / "AGENTS.md").read_text()
assert json.loads(command("sh", "视频工坊/ve", "status", cwd=blank))["current"] is None
log("empty project, real network bootstrap, independent runtime")
dep = next(blank.glob(".suva-mac-*"))
shutil.copytree(dep, project / dep.name, symlinks=True)
for file in (copy_manifest, source / "kit/ve.py", source / "install.py"):
    saved_bytes = file.read_bytes()
    file.write_bytes(saved_bytes + b"x")
    install(success=False)
    assert not home.exists() and not guide.exists()
    file.write_bytes(saved_bytes)
home.mkdir()
(home / "ve").write_text("原件")
install(success=False)
assert (home / "ve").read_text() == "原件" and not guide.exists()
home.rename(area / "冲突保留")
guide.symlink_to(area / "未授权")
install(success=False)
assert not home.exists() and not (area / "未授权").exists()
guide.unlink()
other = area / "原说明"
other.write_text("已有内容")
os.link(other, guide)
install(success=False)
assert not home.exists() and other.read_text() == "已有内容"
guide.unlink()
log("manifest corruption, installer and payload changes, collision, symlink, hardlink")
guide.write_bytes("原有说明\r\n".encode())
install()
assert guide.read_bytes().startswith("原有说明\r\n".encode()) and (home / "GUIDE.md").is_file()
assert not ve("status")["jobs"]
assert ve("status")["current"] is None
log("installer", sha(project / dep.name / "ffmpeg"))
doctor = ve("doctor")
assert doctor["knowledge"] and doctor["database"] == "ok" and len(doctor["skills"]) == 8
log("doctor", doctor)
skill = project / ".agents/skills/suva-video-director/SKILL.md"
assert (
    skill.is_file() and sha(skill) == manifest["files"]["kit/skills/suva-video-director/SKILL.md"]
)
assert (home / "素材").is_dir() and len(ve("context")["playbooks"]) == 4
kb = home / "docs/knowledge"
(kb / "taste.md").write_text("课程片结尾留白 1 秒")
(kb / "ledger.jsonl").write_text(json.dumps({"work": "海边日记", "decision": "保留原声"}) + "\n")
install()
ctx = ve("context")
assert "留白" in ctx["taste"] and ctx["ledger"][0]["decision"] == "保留原声"
log("project skill, knowledge read after reinstall", ctx["playbooks"])
# Independent fixtures. Distinct tones, colored center, white outside crop and time reference band.
sources = []
for k, (color, hz) in enumerate([("0xd83240", 440), ("0x29c879", 660), ("0x3068dc", 880)]):
    p = project / f"素材 {k}.mp4"
    command(
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=white:s=480x360:r=30:d=10,drawbox=x=0:y=45:w=480:h=270:c={color}:t=fill,drawbox=x=0:y=45:w=120:h=50:c=black:t=fill:enable='lt(t,1)'",
        "-f",
        "lavfi",
        "-i",
        f"sine=f={hz}:sample_rate=48000:duration=10",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        p,
    )
    sources.append(p)
hashes = list(map(sha, sources))
job = ve(
    "begin", "new", "海边日记", "三段剪成二十秒，蓝色在前，红色在最后。保留原声，加片名和字幕。"
)
url = job["desk"]
assert job["id"] == 1 and url
inspect = ve("inspect", sources[0].name, str(sources[1]))
assert (
    inspect[0]["file"] == str(sources[0]) and inspect[1]["audio"] and inspect[0]["duration"] == 10
)
log("relative and absolute inspect", inspect)
env = dict(os.environ, NODE_PATH=str(runtime / "node/node_modules"))
browser = sp.Popen([runtime / "node/bin/node", root / "tests/page.cjs", url, area], env=env)
wait_for(lambda: (area / "ready").exists() or browser.poll() is not None)
assert browser.poll() is None
r = {
    "size": [1280, 720],
    "clips": [
        {"file": sources[k].name, "start": 1, "duration": d, "fit": "cover"}
        for k, d in [(2, 6), (1, 7), (0, 7)]
    ],
    "captions": [[0, 2, "出发"], [13, 20, "回家"]],
    "layers": [{"text": "海边日记", "time": [0, 2], "y": [0.58, 0.5], "size": 0.12}],
}
movie = result(1, r)
assert browser.wait(timeout=120) == 0
log("browser", json.loads((area / "browser.json").read_text()))
note = ve("status")["notes"][0]
assert note["task"] == 1 and note["frame"] == 180 and "保留原声" in note["text"]
assert ve("reply", note["id"], "测试回复")["status"] == "done"
assert json.loads(assert_http(url + "state", 200))["notes"][0]["reply"] == "测试回复"
assert str(Path.home()) not in assert_http(url + "review/1", 200).decode()
log("frame note, persistence, reply, media and dialogue view", note)
old = sha(movie)
streams = probe(movie)
assert (
    streams[0]["nb_frames"] == "600"
    and streams[1]["codec_name"] == "aac"
    and abs(float(streams[1]["duration"]) - 20) < 0.04
)
log("independent decode", streams)
rgb = raw(movie)
assert len(rgb) == 600
for first, last, k in [(0, 180, 2), (180, 390, 1), (390, 600, 0)]:
    assert np.all(rgb[first:last, 2:6, 3:10].mean(axis=(1, 2)).argmax(axis=1) == k)
    assert np.all(rgb[first:last, 0].mean(axis=1).argmax(axis=1) == k)
audio = np.frombuffer(
    command("ffmpeg", "-v", "error", "-i", movie, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"),
    dtype="<f4",
)
freq = [int(abs(np.fft.rfft(audio[n * 48000 : (n + 1) * 48000])).argmax()) for n in range(20)]
assert freq == [880] * 6 + [660] * 7 + [440] * 7
assert (
    (movie.parent / "captions.srt").read_text()
    == "1\n00:00:00,000 --> 00:00:02,000\n出发\n\n2\n00:00:13,000 --> 00:00:20,000\n回家\n\n"
)
log("cut frames, crop, source offset, SRT, tone per second", [180, 390, freq])
assert assert_http(url + "1/preview.mp4", 206, Range="bytes=10-19") == movie.read_bytes()[10:20]
assert_http(url + "1/preview.mp4", 416, Range="bytes=999999999-")
for path in ["1/timeline.json", "1/../../studio.sqlite", "1/%2e%2e", "AGENTS.md", "1/ffmpeg"]:
    assert_http(url + path, 404)
assert_http(url, 404, Host="other.invalid")
assert_http(url.rsplit("/", 2)[0] + "/state", 404)
log("loopback restrictions and byte ranges")
i = begin("edit", "-", "只把最后一段多留一秒")
r2 = ve("show")
r2["clips"][-1]["duration"] += 1
v2 = result(i, r2)
assert probe(v2)[0]["nb_frames"] == "630" and sha(movie) == old and ve("show") == r2
assert np.mean(abs(raw(v2)[:390] - rgb[:390])) < 0.5
log("v2 +1s", probe(v2))
# A separate, silent 10s graphic timeline. No special case in the kit.
i = begin("new", "开场", "深蓝底倒数十秒，最后出现今天学剪辑")
design = {
    "size": [720, 1280],
    "duration": 10,
    "background": "#0b1e38",
    "layers": [
        {
            "type": "arc",
            "width": 0.72,
            "height": 0.405,
            "stroke": 9,
            "color": "#58e4bd",
            "angle": [360, 1],
            "time": [0, 9],
            "ease": False,
        },
        *[{"text": str(9 - n), "size": [0.14, 0.18], "time": [n, n + 1]} for n in range(9)],
        {"text": "今天学剪辑", "size": 0.085, "y": [0.58, 0.5], "time": [9, 10]},
    ],
}
gen = result(i, design)
g = raw(gen, 90, 160)
assert (
    len(g) == 300
    and len(probe(gen)) == 1
    and np.mean(abs(g[15] - g[45])) > 1
    and np.mean(abs(g[15] - g[-1])) > 2
)
log("silent portrait countdown", probe(gen))
saved = guide.read_bytes()
install()
command("sh", "视频工坊/ve", "update", "--from", source)
assert guide.read_bytes() == saved and sha(movie) == old
# Independent discovery from the selected folder, without passing a tool or work name.
cold = json.loads(
    command(
        sys.executable,
        "-IB",
        "-c",
        r"""
import json,re,subprocess
from pathlib import Path
guide=Path(re.search(r"`([^`]+/GUIDE.md)`",Path("AGENTS.md").read_text())[1])
tool=re.search(r"`sh (.+?) status`",guide.read_text())[1]
def read(action):
    return json.loads(subprocess.check_output(["sh",tool,action]))
print(json.dumps(dict(tool=tool,current=read("status")["current"],recipe=read("show"))))
""",
    )
)
assert (
    cold["current"]["name"] == "开场"
    and cold["current"]["selected"] == 1
    and cold["recipe"] == design
)
log("cold discovery via AGENTS and guide", cold["tool"])
i = begin("edit", "-", "标题改成周末出发，背景换成墨绿，倒计时加快")
change = ve("show")
change["background"] = "#104234"
for layer in change["layers"]:
    layer["time"] = [t * 0.8 for t in layer["time"]]
change["duration"] = 8
change["layers"][-1]["text"] = "周末出发"
edited = result(i, change)
g2 = raw(edited, 90, 160)
assert len(g2) == 240 and np.mean(abs(g[0, 0] - g2[0, 0])) > 15 and ve("show", "开场", 1) == design
assert ve("show", "海边日记", 1) == r
log("reinstall, fresh processes, revised copy, background and timing")
ve("select", "海边日记", 1)
i = begin("export", "-", "导出第二版", 2)
export = result(i)
assert (
    sha(export) == sha(v2)
    and ve("show") == r
    and (export.parent / "captions.srt").read_bytes() == (v2.parent / "captions.srt").read_bytes()
)
assert ve("job", i)["base"] == 2
log("selected v1, exported v2", sha(export))
i = begin("edit", "-", "中断测试")
assert "找不到素材" in ve(
    "run", i, recipe={"clips": [{"file": "缺失.mov", "duration": 2}]}, success=False
)
assert ve("show") == r and ve("job", i)["status"] == "failed"
failure = json.loads(assert_http(url + "state", 200))
assert failure["jobs"][0]["status"] == "failed" and failure["current"]["selected"] == 1
assert "找不到素材" in failure["jobs"][0]["error"]
(area / "failure.json").write_text(json.dumps(failure, ensure_ascii=False, indent=2))
proc = sp.Popen(
    ["sh", "视频工坊/ve", "run", str(i)], cwd=project, stdin=sp.PIPE, start_new_session=True
)
proc.stdin.write(json.dumps(design).encode())
proc.stdin.close()
wait_for(lambda: ve("job", i)["stage"] == "正在渲染")
os.killpg(proc.pid, signal.SIGKILL)
proc.wait()
assert ve("job", i)["status"] == "failed" and ve("show") == r
result(i, {"duration": 1, "size": [640, 360], "layers": [{"text": "恢复"}]})
assert ve("job", i)["status"] == "done"
log("missing file, kill during render, rollback, retry")
assert (
    hashes == list(map(sha, sources)) and sha(movie) == old and sha(archive) == sha(copy_manifest)
)
log("originals", hashes)


def stop_server(location):
    # Match both the test directory and endpoint before terminating our temporary server.
    port = (location / ".desk").read_text().split()[0]
    pid = int(command("lsof", "-nP", "-t", f"-iTCP:{port}", "-sTCP:LISTEN").strip())
    assert str(location.resolve()).encode() in command(
        "lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"
    )
    os.kill(pid, signal.SIGTERM)


i = begin("edit", "开场", "用绿色版继续制作，加入循环配乐", 2)
stop_server(home)
command(
    "ffmpeg",
    "-v",
    "error",
    "-f",
    "lavfi",
    "-i",
    "sine=frequency=220:duration=0.6",
    "-ar",
    "44100",
    "音乐.wav",
)
mixed = dict(change, music={"file": "音乐.wav", "volume": 0.3})
out = result(i, mixed)
assert probe(out)[1]["codec_name"] == "aac"
after = ve("desk")
assert json.loads(assert_http(after + "state", 200))["jobs"][0]["status"] == "done"
log("server killed, render while offline, music, reconnect", {"sameLink": url == after})
# Test a missing preview by moving only our own generated fixture, then restore it.
hold = area / "暂存.mp4"
out.rename(hold)
try:
    assert ve("status")["jobs"][0]["missing"] == ["preview.mp4"]
    expid = begin("export", "开场", "从工程恢复第三版", 3)
    restored = result(expid)
    assert len(raw(restored)) == 240 and any(
        e[1] == "从工程恢复" for e in ve("job", expid)["events"]
    )
    log("rebuilt export without preview", probe(restored))
finally:
    hold.rename(out)
# Content isolation even when .desk and project database were copied along with a live project.
copy = area / "工程副本"
shutil.copytree(project, copy, symlinks=True)
copyhome = copy / "视频工坊"
copied = json.loads(command("sh", "视频工坊/ve", "begin", "new", "仅副本", "不能串用", cwd=copy))
assert copied["desk"] != after
assert json.loads(assert_http(copied["desk"] + "state", 200))["jobs"][0]["work"] == "仅副本"
assert "仅副本" not in assert_http(after + "state", 200).decode()
stop_server(copyhome)
log("copied project isolated")
# Independent real local media, no user assets and no media in archive.
bridge = Path("/System/Library/Wallpapers/.default/Golden Gate.mov")
if bridge.is_file():
    original = sha(bridge)
    i = begin("new", "晨光", "从第1秒开始取两秒实景，横屏居中裁切，叠加中文标题")
    sample = result(
        i,
        {
            "size": [1280, 720],
            "clips": [{"file": str(bridge), "start": 1, "duration": 2, "fit": "cover"}],
            "layers": [{"text": "晨 光", "size": 0.16, "y": [0.55, 0.5], "stroke": 2}],
        },
    )
    assert sha(bridge) == original and len(raw(sample)) == 60
    log(
        "4K HEVC local sample",
        {"hash": original, "frames": 60, "check": str(sample.parent / "check.jpg")},
    )
# Portrait, black bars, VFR-friendly conversion and an audio gap between two audible shots.
j = begin("new", "混剪检验", "异帧率与无声素材衔接")
command(
    "ffmpeg",
    "-v",
    "error",
    "-f",
    "lavfi",
    "-i",
    "testsrc2=s=320x180:r=24000/1001:d=3",
    "-c:v",
    "libx264",
    "静音.mp4",
)
combo = result(
    j,
    {
        "size": [360, 640],
        "clips": [
            {"file": f, "duration": 1.5, "start": 0.25}
            for f in ["素材 0.mp4", "静音.mp4", "素材 1.mp4"]
        ],
    },
)
a = np.frombuffer(
    command("ffmpeg", "-v", "error", "-i", combo, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"),
    dtype="<f4",
)
assert (
    max(abs(a[90000:130000])) < 0.0001
    and max(abs(a[:48000])) > 0.01
    and max(abs(a[-48000:])) > 0.01
)
assert raw(combo)[:, 0].max() < 8
log("mixed frame rates, contain and silence", probe(combo))
assert ve("run", j, recipe=design, success=False)
assert ve("select", "开场", 5, success=False)
assert list(map(sha, sources)) == hashes
command(
    "ffmpeg",
    "-v",
    "error",
    "-f",
    "lavfi",
    "-i",
    "color=orange:s=360x240",
    "-frames:v",
    "1",
    "相片.png",
)
k = begin("new", "定格", "一秒相片，一秒视频，尾帧停一秒")
freeze = result(
    k,
    {
        "size": [360, 240],
        "clips": [
            {"file": "相片.png", "duration": 1},
            {"file": "静音.mp4", "duration": 1, "hold": 1},
        ],
    },
)
px = raw(freeze)
assert len(px) == 90 and np.mean(abs(px[-1] - px[59])) < 1 and np.mean(abs(px[-1] - px[32])) > 4
log("photo, freeze frame", probe(freeze))
subprocess_env = dict(os.environ, NODE_PATH=str(runtime / "node/node_modules"))
sp.run(
    [runtime / "node/bin/node", root / "tests/page.cjs", after, area, "history"],
    env=subprocess_env,
    check=True,
    timeout=120,
)
assert (area / "history.png").exists()
log("history: source preview, export, decoded frames, no implicit selection")
assert ve("status")["current"]["name"] == "定格"
fx = begin("new", "音效对齐", "在半秒叠加本地音效")
fxmovie = result(
    fx,
    {
        "size": [360, 640],
        "duration": 2,
        "effects": [{"file": "音乐.wav", "at": 0.5, "duration": 0.4, "volume": 0.8}],
    },
)
wave = np.frombuffer(
    command("ffmpeg", "-v", "error", "-i", fxmovie, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"),
    dtype="<f4",
)
assert (
    max(abs(wave[:20000])) < 0.001
    and max(abs(wave[25000:41000])) > 0.02
    and max(abs(wave[48000:])) < 0.001
)
log("effect placed at 0.5s", probe(fxmovie))
same = begin("new", "同名素材", "核对同名视频的原声轨")
for n, source in [("一", sources[0]), ("二", project / "静音.mp4")]:
    (project / n).mkdir()
    shutil.copyfile(source, project / n / "同名.mp4")
result(
    same,
    {
        "size": [320, 180],
        "clips": [{"file": n + "/同名.mp4", "duration": 1} for n in ["一", "二", "一"]],
    },
)
tracks = json.loads(assert_http(after + "review/" + str(same), 200))["tracks"]
assert [part["from"] for part in next(t for t in tracks if t["id"] == "sound")["items"]] == [0, 60]
log("duplicate basenames, correct audio lanes")
stop_server(home)
assert sha(copy_manifest) == sha(archive)
log("verified release", sha(archive))
