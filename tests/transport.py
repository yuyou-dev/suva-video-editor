"""Offline integration of stable bootstrap and tagged source. No remote is contacted."""

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from unittest.mock import patch


def load(path):
    spec = importlib.util.spec_from_file_location("fixture", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


if sys.argv[1] != "--child":
    root = Path.cwd()
    cache = Path(sys.argv[1]).resolve()
    area = Path(tempfile.mkdtemp(prefix="SUVA 来源 ", dir=root / ".test"))
    print(area, flush=True)
    project = area / "项目"
    project.mkdir()
    shutil.copytree(cache, project / cache.name, symlinks=True)
    tree = subprocess.check_output(["git", "write-tree"], text=True).strip()
    # export-ignore affects archives only. Check the actual index tree too.
    paths = subprocess.check_output(["git", "ls-tree", "-rz", "--name-only", tree]).split(b"\0")
    assert not any(p.startswith((b"local/", b"output/", b".test/", b".history/")) for p in paths)
    archive = area / "repo.tar.gz"
    subprocess.run(
        [
            "git",
            "archive",
            "--prefix=suva-video-editor-" + (root / "VERSION").read_text().strip() + "/",
            "--format=tar.gz",
            "-o",
            archive,
            tree,
        ],
        check=True,
    )
    with tarfile.open(archive) as t:
        names = [m.name.split("/", 1)[-1] for m in t if m.isfile()]
        assert not any(
            p.startswith(
                (".test/", ".history/", "local/", "output/", "dist/", "视频工坊/", ".agents/")
            )
            for p in names
        )
        assert all(
            p.endswith(
                (
                    ".md",
                    ".py",
                    ".cjs",
                    ".json",
                    ".jsonl",
                    ".js",
                    ".html",
                    ".css",
                    ".yml",
                    ".ps1",
                    ".sh",
                )
            )
            or p in ["LICENSE", "VERSION", ".gitattributes", ".gitignore"]
            for p in names
        )
        for m in t:
            if m.isfile():
                b = t.extractfile(m).read()
                assert (root / m.name.split("/", 1)[1]).read_bytes() == b
                assert not any(
                    token in b
                    for token in (
                        b"/Users/" + Path.home().name.encode(),
                        b"sk-proj-" + b"a" * 8,
                        b"-----BEGIN " + b"PRIVATE KEY-----",
                    )
                )
    subprocess.run(
        [
            project / cache.name / "python/bin/python3.12",
            "-IB",
            "-X",
            "utf8",
            Path(__file__).resolve(),
            "--child",
            root,
            archive,
            tree,
            str(len(names)),
        ],
        cwd=project,
        check=True,
    )
    shutil.rmtree(project)
    sys.exit()

root, archive = map(Path, sys.argv[2:4])
area = archive.parent
project = Path.cwd()
source = area / "tag"
source.mkdir()
for n in ["install.py", "release.json"]:
    shutil.copyfile(root / n, source / n)
installer = load(source / "install.py")
spec = json.loads((source / "release.json").read_bytes())
hits = []
url = "https://codeload.github.com/yuyou-dev/suva-video-editor/tar.gz/refs/tags/v" + spec["version"]


def download(address, dest):
    assert address == url
    hits.append(address)
    shutil.copyfile(archive, dest)


with patch.object(installer, "download", download):
    with tempfile.TemporaryDirectory(dir=project, prefix=".suva-setup.") as tmp:
        installer.install("mac-arm64", "install", tmp)
    home = project / "视频工坊"
    for name, h in spec["files"].items():
        if name == "kit/ENTRY.md":
            p = project / "AGENTS.md"
        elif name.startswith("kit/skills/"):
            p = project / ".agents" / name[4:]
        else:
            p = home / name.removeprefix("kit/")
        assert sha(p) == h, name
    json_file = home / "installed.json"
    before = json_file.read_bytes()
    assert json.loads(before)["source"] == "github-stable"
    ve = load(home / "ve.py")
    raw = "https://raw.githubusercontent.com/yuyou-dev/suva-video-editor/stable/install.sh"
    real = subprocess.run

    def replay(args, **kwargs):
        if args[0] == Path("/usr/bin/curl"):
            assert args[-3] == raw
            hits.append(raw)
            shutil.copyfile(root / "install.sh", args[-1])
            return
        assert args[0] == "/bin/sh" and args[-1] == "update" and kwargs["cwd"] == project
        assert sha(args[1]) == sha(root / "install.sh")
        # Use the real shell's URL selection and digest gate, with a deliberately damaged manifest.
        stub = """curl() {
          while [ "$#" -gt 3 ]; do shift; done
          case "$1" in
          "$TEST_RAW/release.json") printf 'bad' > "$3" ;;
          "$TEST_RAW/install.py") printf 'bad' > "$3" ;;
          *) exit 88 ;;
          esac
        }
        . "$0"
        """
        env = dict(os.environ, TEST_RAW=raw.rsplit("/", 2)[0] + "/v" + spec["version"])
        bad = real(["/bin/sh", "-c", stub, args[1], "update"], capture_output=True, env=env)
        assert bad.returncode == 1 and b"integrity check failed" in bad.stderr, bad.stderr
        assert json_file.read_bytes() == before
        # Resume at the verified Python boundary using the exact local tag fixture.
        with (
            patch.object(subprocess, "run", real),
            tempfile.TemporaryDirectory(dir=project, prefix=".suva-setup.") as tmp,
        ):
            installer.install("mac-arm64", "update", tmp)

    with patch.object(subprocess, "run", replay):
        ve.update()
    assert hits == [url, raw, url] and json_file.read_bytes() == before
    with tarfile.open(area / "bad.tar.gz", "w:gz") as tar:
        tar.add(root / "README.md", arcname="repo/../../escape")
    archive = area / "bad.tar.gz"
    try:
        with tempfile.TemporaryDirectory(dir=project, prefix=".suva-setup.") as tmp:
            installer.install("mac-arm64", "update", tmp)
    except ValueError as e:
        assert "摘要不一致" in str(e)
    else:
        raise AssertionError("incomplete archive accepted")
    assert not (project / "escape").exists() and not (area / "escape").exists()
    assert json_file.read_bytes() == before
record = {
    "release": sha(source / "release.json"),
    "git_tree": sys.argv[4],
    "tracked_files": int(sys.argv[5]),
    "install_hashes": len(spec["files"]),
    "offline": True,
    "stable_request": raw,
    "tag_request": url,
    "broken_manifest_rejected": True,
    "incomplete_archive_rejected": True,
    "live_github": False,
}
(area / "transport.json").write_text(json.dumps(record, indent=2))
print(record)
