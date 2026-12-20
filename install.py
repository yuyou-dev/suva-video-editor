"""Project-only installation and in-place updates. Executed by the pinned Python."""

import contextlib
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
ROOT = Path.cwd()
HOME = ROOT / "视频工坊"
SKILLS = ROOT / ".agents/skills"
GUIDE = ROOT / "AGENTS.md"
WIN = os.name == "nt"
CURL = Path(os.environ["SystemRoot"]) / "System32/curl.exe" if WIN else "/usr/bin/curl"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def safe(path, directory=False):
    rel = path.relative_to(ROOT)
    check(".." not in rel.parts, "路径越界")
    for p in [*(ROOT / d for d in reversed(rel.parents)), path]:
        check(not p.is_symlink() and not p.is_junction(), f"安装位置存在链接，保留原件 {p}")
        if p == path and not directory:
            check(not p.exists() or (p.is_file() and p.stat().st_nlink == 1), f"文件冲突 {p}")
        else:
            check(not p.exists() or p.is_dir(), f"目录冲突 {p}")


def download(url, dest, expected=None):
    subprocess.run(
        [
            CURL,
            "-q",
            "-fsSL",
            "--proto",
            "=https",
            "--retry",
            "2",
            "--connect-timeout",
            "30",
            "--max-time",
            "300",
            url,
            "-o",
            dest,
        ],
        check=True,
    )
    if expected:
        check(sha(dest) == expected, "下载摘要不一致 " + dest.name)


def get_sources(spec, tmp, client=None):
    wanted = spec["files"]
    data = {}
    if (SOURCE / "kit").is_dir():
        for name in wanted:
            path = SOURCE / name
            check(path.is_file() and not path.is_symlink(), "源文件异常 " + name)
            data[name] = path.read_bytes()
    else:
        archive = tmp / "source.tgz"
        if client:
            check(Path(client).is_absolute(), "请使用本机已授权的 GitHub CLI")
            endpoint = "repos/yuyou-dev/suva-video-editor/tarball/v" + spec["version"]
            with archive.open("xb") as stream:
                subprocess.run(
                    [client, "api", "--hostname", "github.com", endpoint],
                    stdout=stream,
                    check=True,
                    timeout=150,
                )
        else:
            download(
                "https://codeload.github.com/yuyou-dev/suva-video-editor/tar.gz/refs/tags/v"
                + spec["version"],
                archive,
            )
        with tarfile.open(archive, "r:gz") as tar:
            for item in tar:
                name = item.name.partition("/")[2]
                if name in wanted:
                    check(
                        name not in data and item.isfile() and item.size < 2_000_000, "源码条目异常"
                    )
                    data[name] = tar.extractfile(item).read()
    check({n: digest(b) for n, b in data.items()} == wanted, "版本文件不全或摘要不一致")
    return {k.removeprefix("kit/"): v for k, v in data.items()}


def dependency_files(runtime, spec, target, tmp):
    deps = spec["dependencies"]
    config = deps[target]
    ff = config["ffmpeg"]
    engine = "ffmpeg.exe" if WIN else "ffmpeg"
    expected = {
        engine: ff["binary"],
        "NotoSansSC.ttf": deps["font"]["ttf"]["sha256"],
        "OFL.txt": deps["font"]["license"]["sha256"],
    }
    ready = runtime / ".ready"
    safe(ready)
    if not ready.exists():
        for key in ("pillow", "ffmpeg"):
            wheel = tmp / (key + ".whl")
            download(config[key]["url"], wheel, config[key]["sha256"])
            with zipfile.ZipFile(wheel) as z:
                if key == "pillow":
                    z.extractall(runtime / "vendor")
                else:
                    (runtime / engine).write_bytes(z.read(ff["member"]))
                    (runtime / engine).chmod(0o755)
                    for name in z.namelist():
                        if "LICENSE" in name.upper():
                            (runtime / "imageio-ffmpeg-LICENSE").write_bytes(z.read(name))
        for key, name in (("ttf", "NotoSansSC.ttf"), ("license", "OFL.txt")):
            download(deps["font"][key]["url"], runtime / name, expected[name])
    for name, h in expected.items():
        safe(runtime / name)
        check(sha(runtime / name) == h, "依赖校验失败 " + name)
    safe(runtime / "vendor", True)
    vendor = {
        p.relative_to(runtime).as_posix(): sha(p)
        for p in sorted((runtime / "vendor").rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }
    check("vendor/PIL/Image.py" in vendor, "缺少 Pillow")
    expected.update(vendor)
    if ready.exists():
        check(json.loads(ready.read_bytes()) == expected, "运行库已变化，保留原文件")
    subprocess.run(
        [
            runtime / engine,
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=s=64x64:d=0.1",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=d=0.1",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-f",
            "null",
            "-",
        ],
        check=True,
        timeout=45,
    )
    return expected


def existing(spec):
    """Check prior installation without trusting arbitrary paths in its receipt."""
    safe(HOME, True)
    if not HOME.exists():
        return None, {}
    safe(HOME / "VERSION")
    check((HOME / "VERSION").is_file(), "同名视频工坊目录，保留原件")
    old = (HOME / "VERSION").read_text().strip()
    check(re.fullmatch(r"\d+\.\d+\.\d+", old), "未知版本")
    check(
        tuple(map(int, old.split("."))) <= tuple(map(int, spec["version"].split("."))), "拒绝降级"
    )
    legacy = spec["legacy"]
    if old in ("1.0.0", "1.1.0"):
        files = {HOME / n: h for n, h in legacy[old].items()}
        files[HOME / "ffmpeg"] = legacy["engine"]
        if old == "1.1.0":
            files[SKILLS / "videoedit-director/SKILL.md"] = legacy["skill"]
    else:
        path = HOME / "installed.json"
        safe(path)
        receipt = json.loads(path.read_bytes())
        check(
            receipt["version"] == old and receipt["product"] == "SUVA Video Editor", "安装记录异常"
        )
        files = {path: sha(path)}
        for name, h in receipt["program"].items():
            check(name in spec["managed"], "未知程序文件 " + name)
            files[HOME / name] = h
        for name, h in receipt["skills"].items():
            check(re.fullmatch("suva-[a-z-]+", name), "技能名称异常")
            files[SKILLS / name / "SKILL.md"] = h
    for path, h in files.items():
        safe(path)
        check(path.is_file() and sha(path) == h, "本地程序有改动或缺失，已保留 " + str(path))
    return old, files


def guide_content(spec, entry):
    safe(GUIDE)
    check(not os.path.lexists(ROOT / "AGENTS.override.md"), "项目有更高优先级指引，请先核对")
    raw = GUIDE.read_bytes() if GUIDE.exists() else b""
    text = raw.decode("utf8")
    previous = spec["legacy"]["entry"]
    if previous in text:
        text = text.replace(previous, "", 1).replace(spec["legacy"]["extra"], "", 1)
    check("<!-- VideoEdit" not in text, "已有旧入口被改动，保留原件")
    record = HOME / "installed.json"
    if record.is_file() and entry not in text:
        prior = json.loads(record.read_bytes()).get("entry")
        if prior and prior in text:
            check(
                prior.startswith("\n<!-- SUVA Video Editor start -->")
                and prior.endswith("<!-- SUVA Video Editor end -->\n"),
                "旧入口校验失败",
            )
            text = text.replace(prior, entry, 1)
    if entry not in text:
        check("<!-- SUVA Video Editor" not in text, "已有入口需核对")
        text += entry
    check(
        text.count("<!-- SUVA Video Editor start -->") == 1 and len(text.encode()) < 32000,
        "项目指引过长或入口重复",
    )
    return text.encode()


def layout(spec, data, runtime, target, client=None):
    entry = data.pop("ENTRY.md").decode()
    skills = {}
    content = {GUIDE: guide_content(spec, entry)}
    for name in list(data):
        if name.startswith("skills/"):
            skill = name.split("/")[1]
            body = data.pop(name)
            skills[skill] = digest(body)
            content[SKILLS / skill / "SKILL.md"] = body
    data["VERSION"] = spec["version"].encode()
    data["ve"] = (
        '#!/bin/sh\nset -eu\ncd "$(dirname "$0")"\nexec "../'
        + runtime.name
        + '/python/bin/python3.12" -IB -X utf8 ve.py "$@"\n'
    ).encode()
    data["ve.cmd"] = (
        '@"%~dp0..\\' + runtime.name + r'\python\python.exe" -IB -X utf8 "%~dp0ve.py" %*' + "\r\n"
    ).encode()
    config = spec["dependencies"][target]
    receipt = {
        "product": "SUVA Video Editor",
        "version": spec["version"],
        "target": target,
        "runtime": runtime.name,
        "entry": entry,
        "source": "github-private"
        if client
        else (str(SOURCE) if (SOURCE / "kit").is_dir() else "github-stable"),
        "engine": config["ffmpeg"]["binary"],
        "skills": skills,
        "program": {k: digest(v) for k, v in data.items() if not k.startswith("docs/")},
    }
    check(set(receipt["program"]) == set(spec["managed"]), "程序清单异常")
    data["installed.json"] = json.dumps(receipt, sort_keys=True).encode()
    content.update({HOME / name: b for name, b in data.items()})
    return content


@contextlib.contextmanager
def idle():
    database = HOME / "studio.sqlite"
    for suffix in ("", "-journal", "-shm", "-wal"):
        safe(Path(str(database) + suffix))
    if not database.exists():
        yield
        return
    with contextlib.closing(sqlite3.connect(database, timeout=5)) as db:
        db.execute("BEGIN IMMEDIATE")
        check(db.execute("PRAGMA quick_check").fetchone()[0] == "ok", "旧工程记录异常")
        check(
            not db.execute("SELECT 1 FROM jobs WHERE status='running'").fetchone(),
            "任务正在执行，请在原版本运行 status 确认任务结束后重试",
        )
        yield


def publish(content, previous, old, runtime, hashes):
    backup = Path(tempfile.mkdtemp(prefix=".suva-backup-" + (old or "new") + "-", dir=ROOT))
    saved, added, directories = [], [], []

    def mkdir(folder):
        missing = []
        while folder != ROOT and not folder.exists():
            missing.append(folder)
            folder = folder.parent
        for item in reversed(missing):
            item.mkdir()
            directories.append(item)

    try:
        with idle():
            for p in list(previous) + ([GUIDE] if GUIDE.exists() else []):
                if p in content and p.read_bytes() == content[p]:
                    continue
                safe(p)
                if p in previous:
                    check(sha(p) == previous[p], "文件在更新时发生变化")
                q = backup / p.relative_to(ROOT)
                q.parent.mkdir(parents=True, exist_ok=True)
                p.rename(q)
                saved.append((p, q))
            mkdir(HOME / "素材")
            for p, b in content.items():
                if p.exists():
                    check(
                        p.is_relative_to(HOME / "docs") or p.read_bytes() == b, "同名冲突 " + str(p)
                    )
                    continue
                mkdir(p.parent)
                with p.open("xb") as out:
                    added.append(p)
                    out.write(b)
        ready = runtime / ".ready"
        if not ready.exists():
            with ready.open("x", encoding="utf8") as out:
                added.append(ready)
                json.dump(hashes, out, sort_keys=True)
        subprocess.run([sys.executable, "-IB", "-X", "utf8", HOME / "ve.py", "doctor"], check=True)
    except BaseException:
        for p in reversed(added):
            p.unlink(missing_ok=True)
        for p, q in reversed(saved):
            q.rename(p)
        for folder in reversed(directories):
            with contextlib.suppress(OSError):
                folder.rmdir()
        raise
    finally:
        # A failed update can leave empty parent directories in the backup.
        for directory in sorted((p for p in backup.rglob("*") if p.is_dir()), reverse=True):
            with contextlib.suppress(OSError):
                directory.rmdir()
        if not any(backup.iterdir()):
            backup.rmdir()
    return backup if saved else None


def install(target, action, directory, client=None):
    tmp = Path(directory).resolve()
    check(tmp.parent == ROOT and tmp.name.startswith(".suva-setup."), "暂存目录异常")
    spec = json.loads((SOURCE / "release.json").read_bytes())
    check(sha(Path(__file__)) == spec["installer"], "安装器校验失败")
    check(action in ("install", "update") and (target == "win-x64") == WIN, "平台或操作异常")
    runtime = ROOT / (".suva-" + target + "-" + spec["runtime"])
    safe(runtime, True)
    check(Path(sys.executable).resolve().is_relative_to(runtime), "必须使用本项目 Python")
    with (ROOT / ".suva-install.lock").open("x") as lock:
        try:
            old, previous = existing(spec)
            check(old or action == "install", "当前项目尚未安装")
            safe(HOME / "素材", True)
            with idle():
                pass
            safe(GUIDE)
            data = get_sources(spec, tmp, client)
            guide_before = (
                GUIDE.read_bytes() if GUIDE.is_file() and not GUIDE.is_symlink() else None
            )
            content = layout(spec, data, runtime, target, client)
            for p, b in content.items():
                safe(p)
                if (
                    p.exists()
                    and p not in previous
                    and p != GUIDE
                    and not p.is_relative_to(HOME / "docs")
                ):
                    check(p.read_bytes() == b, "发现同名文件，已保留 " + str(p))
            hashes = dependency_files(runtime, spec, target, tmp)
            check(
                (GUIDE.read_bytes() if GUIDE.exists() else None) == guide_before, "项目指引已变化"
            )
            backup = publish(content, previous, old, runtime, hashes)
            print(
                json.dumps(
                    {
                        "product": "SUVA Video Editor",
                        "previous": old,
                        "version": spec["version"],
                        "platform": target,
                        "backup": backup.name if backup else None,
                        "guide": "视频工坊/GUIDE.md",
                    },
                    ensure_ascii=False,
                )
            )
        finally:
            lock.close()
            (ROOT / ".suva-install.lock").unlink()


if __name__ == "__main__":
    try:
        install(*sys.argv[1:])
    except (
        ValueError,
        OSError,
        sqlite3.Error,
        subprocess.SubprocessError,
        tarfile.TarError,
        zipfile.BadZipFile,
    ) as e:
        sys.exit("SUVA 安装未完成 · " + str(e))
