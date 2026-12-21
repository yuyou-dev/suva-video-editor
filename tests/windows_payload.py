"""Foreign-host staging only. Does NOT execute Windows binaries or certify Windows."""

import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

root = Path.cwd()
area = Path(tempfile.mkdtemp(dir=root / ".test", prefix="Windows 静态 "))
project = area / "中文 项目"
project.mkdir()
print(area, flush=True)
pwsh = Path(sys.argv[1]).resolve()
cached = Path(sys.argv[2]).resolve()
spec = json.loads((root / "release.json").read_bytes())
config = spec["dependencies"]["win-x64"]


def digest(b):
    return hashlib.sha256(b).hexdigest()


def pe(b):
    assert b[:2] == b"MZ"
    p = struct.unpack_from("<I", b, 60)[0]
    assert b[p : p + 4] == b"PE\0\0" and struct.unpack_from("<H", b, p + 4)[0] == 0x8664


def check(path, expected):
    assert digest(path.read_bytes()) == expected


check(cached / "win-x64.tar.gz", config["python"]["sha256"])
with tarfile.open(cached / "win-x64.tar.gz") as t:
    for name in (
        "python.exe",
        "python312.dll",
        "DLLs/sqlite3.dll",
        "DLLs/_sqlite3.pyd",
        "vcruntime140.dll",
    ):
        pe(t.extractfile("python/" + name).read())
for name in ("pillow", "ffmpeg", "numpy"):
    pkg = cached / ("win-x64-" + name + ".whl")
    check(pkg, config[name]["sha256"])
    with zipfile.ZipFile(pkg) as w:
        assert w.testzip() is None
        if name == "ffmpeg":
            b = w.read(config[name]["member"])
            assert digest(b) == config[name]["binary"]
            pe(b)
        elif name == "numpy":
            modules = [entry for entry in w.namelist() if entry.endswith((".pyd", ".dll"))]
            assert any("_multiarray_umath" in n for n in modules)
            assert any("openblas" in n.lower() for n in modules)
            for entry in modules:
                pe(w.read(entry))
        else:
            for module in ("_imaging.", "_imagingft."):
                pe(
                    w.read(
                        next(
                            n
                            for n in w.namelist()
                            if n.startswith("PIL/" + module) and n.endswith(".pyd")
                        )
                    )
                )
# Parse the original. In a temporary copy substitute platform paths and the final EXE call.
path = root / "install.ps1"
subprocess.run(
    [
        pwsh,
        "-NoProfile",
        "-Command",
        """$e=$null
$null=[System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path './install.ps1'),[ref]$null,[ref]$e)
if($e){throw $e}""",
    ],
    check=True,
)
s = path.read_text()
s = s.replace("$system = [Environment]::SystemDirectory", "$system = '/usr/bin'")
s = s.replace("$env:OS -ne 'Windows_NT'", "$false")
s = s.replace("'tar.exe'", "'tar'").replace("'curl.exe'", "'curl'")
s = s.replace(
    "& $exe -IB -X utf8 $installer $target $Action $tmp",
    "Set-Content -LiteralPath $ready -Value 'staging check only'\n    $LASTEXITCODE=0",
)
(area / "install.ps1").write_text(s)
for name in ("install.py", "release.json"):
    shutil.copyfile(root / name, area / name)


def run(ok=True):
    p = subprocess.run(
        [pwsh, "-NoProfile", "-File", area / "install.ps1"],
        cwd=project,
        capture_output=True,
        check=False,
        timeout=380,
    )
    assert (p.returncode == 0) == ok, p.stderr.decode()
    return p.stderr


run()
exe = next(project.glob(".suva-win-x64-*/python/python.exe"))
check(exe, config["python"]["binary"])
run()
(area / "install.py").write_bytes(b"broken")
assert b"integrity check failed" in run(False)
check(exe, config["python"]["binary"])
result = {
    "release": digest((root / "release.json").read_bytes()),
    "pe_x64": ["CPython", "sqlite", "Pillow", "FreeType", "NumPy", "FFmpeg"],
    "host": "macOS PowerShell Core",
    "parse": True,
    "adapted_bootstrap_download": True,
    "cache": True,
    "corruption": True,
    "windows_execution": False,
}
(area / "stage.json").write_text(json.dumps(result, indent=2))
print(result)
shutil.rmtree(project)
