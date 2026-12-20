"""Test upgrading copies only. Parked local test projects are optional and never distributed."""

import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path.cwd()
area = Path(tempfile.mkdtemp(dir=root / ".test", prefix="SUVA 升级 "))
print(area, flush=True)
current = Path(sys.argv[1]).resolve()
runtime = next(current.glob(".suva-mac-*"))
fixtures = [Path(d).resolve() for d in sys.argv[2:]]
report = []
version = (root / "VERSION").read_text().strip()
major, minor, patch = version.split(".")
next_version = f"{major}.{minor}.{int(patch) + 1}"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def call(args, ok=True):
    r = subprocess.run(args, cwd=project, capture_output=True, timeout=120, check=False)
    assert (r.returncode == 0) == ok, (r.stdout, r.stderr)
    return r.stdout


def ve(*args):
    return json.loads(call(["sh", "视频工坊/ve", *args]).splitlines()[-1])


def update(source=root, ok=True):
    return call(["/bin/sh", source / "install.sh", "update"], ok)


def file_hashes():
    return {
        p.relative_to(project): sha(p)
        for p in project.rglob("*")
        if p.is_file()
        and not str(p.relative_to(project)).startswith(".suva-")
        and (
            "任务-" in str(p.name)
            or "任务-" in p.parent.name
            or p.suffix in (".mp4", ".wav", ".png")
            or "docs" in p.parts
        )
    }


for src in fixtures + [current]:
    old = (src / "视频工坊/VERSION").read_text().strip()
    project = area / old
    shutil.copytree(src, project, symlinks=True)
    if not (project / runtime.name).exists():
        shutil.copytree(runtime, project / runtime.name, symlinks=True)
    home = project / "视频工坊"
    guide = project / "AGENTS.md"
    before = ve("status")
    files = file_hashes()
    original = guide.read_bytes()
    assert before["jobs"]
    if old.startswith("1."):
        name = project / ".agents/skills/suva-video-director/SKILL.md"
        name.parent.mkdir(parents=True, exist_ok=True)
        name.write_bytes(b"original")
        update(ok=False)
        assert name.read_bytes() == b"original" and guide.read_bytes() == original
        name.unlink()
        update()
        assert (home / "VERSION").read_text() == version
        backup = next(project.glob(".suva-backup-" + old + "-*"))
        assert (backup / "视频工坊/VERSION").read_text() == old
        assert (backup / "AGENTS.md").read_bytes() == original
        assert not (project / ".agents/skills/videoedit-director/SKILL.md").exists()
        assert not (home / "ffmpeg").exists()
    else:
        source = area / "new"
        source.mkdir()
        for name in (
            "dependencies.json",
            "legacy.json",
            "install.sh",
            "install.ps1",
            "install.py",
            "LICENSE",
            "THIRD_PARTY.md",
        ):
            shutil.copyfile(root / name, source / name)
        shutil.copytree(root / "kit", source / "kit")
        (source / "VERSION").write_text(next_version)

        def seal(source=source):
            subprocess.run([sys.executable, "-IB", root / "tests/build.py"], cwd=source, check=True)

        bad = source / "kit/desk.py"
        clean = bad.read_bytes()
        bad.write_bytes(clean + b'\nraise RuntimeError("rollback-test")\n')
        seal()
        prior = (home / "installed.json").read_bytes()
        assert (
            b"rollback-test"
            in subprocess.run(
                ["sh", source / "install.sh", "update"],
                cwd=project,
                capture_output=True,
                check=False,
            ).stderr
        )
        assert (home / "installed.json").read_bytes() == prior and ve("status") == before
        assert (home / "desk.py").read_bytes() == clean and guide.read_bytes() == original
        bad.write_bytes(clean + b"\n# Version transition fixture\n")
        entry = source / "kit/ENTRY.md"
        entry.write_text(entry.read_text().replace("## SUVA", "## 新版 SUVA"))
        seal()
        with sqlite3.connect(home / "studio.sqlite") as db:
            db.execute("UPDATE jobs SET status='running' WHERE id=1")
        update(source, False)
        with sqlite3.connect(home / "studio.sqlite") as db:
            db.execute("UPDATE jobs SET status='done' WHERE id=1")
        assert (home / "VERSION").read_text() == old
        assert ve("update", "--from", source)["version"] == next_version
        assert ve("doctor")["version"] == next_version and "## 新版 SUVA" in guide.read_text()
        update(root, False)
        assert (home / "VERSION").read_text() == next_version
    update(source if old.startswith("2.") else root)
    after = ve("status")
    assert before["current"] == after["current"] and before["works"] == after["works"]
    assert before.get("notes", []) == after["notes"]
    assert len(before["jobs"]) == len(after["jobs"])
    assert all(sha(project / p) == h for p, h in files.items())
    assert guide.read_text().count("<!-- SUVA Video Editor start -->") == 1
    result = {
        "previous": old,
        "new": ve("doctor")["version"],
        "selection": after["current"],
        "jobs": len(after["jobs"]),
        "files": len(files),
        "notes": len(after["notes"]),
        "reinstall": True,
    }
    if old.startswith("2."):
        result.update(
            rollback=True, running_refused=True, downgrade_blocked=True, simulated_release=True
        )
    report.append(result)
    print(result, flush=True)
    shutil.rmtree(project)
(area / "upgrade.json").write_text(
    json.dumps(
        {"release": sha(root / "release.json"), "checks": report}, ensure_ascii=False, indent=2
    )
)
