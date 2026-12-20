"""Follow a frame note through revision and export in the installed blank test project.
The editing decision is scripted. There is no call to a chat or desktop client.
"""

import hashlib
import json
import os
import signal
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

folder = Path(sys.argv[1]).resolve()
project = folder / "空白 项目"
home = project / "视频工坊"
assert project.is_relative_to(Path(".test").resolve())


def ve(*args, recipe=None):
    call = ["sh", "视频工坊/ve", *map(str, args)]
    return json.loads(
        subprocess.check_output(
            call, cwd=project, input=json.dumps(recipe).encode() if recipe else b""
        )
    )


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def post(path, body, origin):
    req = urllib.request.Request(
        url + path,
        data=json.dumps(body).encode(),
        headers={"Origin": origin, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code


assert not ve("status")["jobs"]
skill = project / ".agents/skills/suva-video-director/SKILL.md"
original = skill.read_bytes()
try:
    skill.write_bytes(original + b"changed")
    assert (
        subprocess.run(
            ["sh", "视频工坊/ve", "doctor"], cwd=project, capture_output=True, check=False
        ).returncode
        != 0
    )
finally:
    skill.write_bytes(original)
assert "suva-video-director" in ve("doctor")["skills"]
j = ve("begin", "new", "海岸手记", "横屏旅行片头，风景全幅保留，配双语片名和两段字幕。")
url = j["desk"]
origin = url.split("/", 3)[0] + "//" + url.split("/", 3)[2]
src = Path("/System/Library/Wallpapers/.default/Golden Gate.mov")
assert src.exists()
srcsha = sha(src)
r = {
    "size": [1280, 720],
    "clips": [
        {"file": str(src), "start": 1, "duration": 4},
        {"file": str(src), "start": 14, "duration": 4},
    ],
    "layers": [
        {
            "text": "海 岸 手 记",
            "x": 0.22,
            "y": [0.30, 0.25],
            "size": 0.098,
            "stroke": 1,
            "time": [0, 3.5],
        },
        {
            "text": "PACIFIC    /    01",
            "x": 0.22,
            "y": 0.36,
            "size": 0.031,
            "stroke": 1,
            "time": [0, 3.5],
        },
        {
            "type": "rect",
            "x": 0.22,
            "y": 0.407,
            "width": [0.01, 0.12],
            "height": 0.005,
            "color": "#FEE6B7",
            "time": [0, 3.5],
        },
    ],
    "captions": [[0, 3.5, "海岸手记"], [4, 8, "旧金山 · 金门大桥"]],
}
first = ve("run", j["id"], recipe=r)
p = Path(first["dir"]) / "preview.mp4"
h = sha(p)
note = {"task": j["id"], "frame": 45, "kind": "edit", "text": "片名改成海湾来信，其余不变。"}
assert post("notes", note, "https://foreign.invalid") == 403
assert post("notes", dict(note, frame=240), origin).get("error")
assert post("notes", note, origin)[0]["frame"] == 45
entry = ve("status")["notes"][0]
e = ve("begin", "edit", entry["work"], entry["text"], entry["version"])
rev = ve("show", entry["work"], entry["version"])
rev["layers"][0]["text"] = "海 湾 来 信"
rev["captions"][0][2] = "海湾来信"
second = ve("run", e["id"], recipe=rev)
ve("reply", entry["id"], "第二版已更新片名和对应字幕，保留原镜头与时长。")
assert ve("status")["notes"][0]["status"] == "done"
export = ve("begin", "export", "-", "导出修改后的第二版", 2)
final = ve("run", export["id"])
out = Path(final["dir"]) / "export.mp4"
assert sha(out) == sha(Path(second["dir"]) / "preview.mp4") and sha(out) != h and sha(p) == h
assert sha(src) == srcsha and ve("show", entry["work"], 1) == r and ve("show") == rev
env = dict(
    os.environ,
    NODE_PATH=str(
        Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
    ),
)
subprocess.run(
    [
        Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node",
        "tests/review_flow.cjs",
        url,
        folder,
    ],
    check=True,
    env=env,
    timeout=100,
)
port = (home / ".desk").read_text().split()[0]
pid = int(subprocess.check_output(["lsof", "-nP", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"]))
assert str(home).encode() in subprocess.check_output(
    ["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"]
)
os.kill(pid, signal.SIGTERM)
record = {
    "release": sha(folder / "稳定版 源码/release.json"),
    "source": srcsha,
    "first": h,
    "note": entry,
    "second": sha(out),
    "frames": final["frames"],
    "skill_change_detected": True,
    "bad_origin_blocked": True,
}
(folder / "flow.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
print(record)
