"""Entry point for the project runtime. Keep Python isolated from user packages."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HOME = Path(__file__).resolve().parent
INSTALL = json.loads((HOME / "installed.json").read_bytes())
WIN = os.name == "nt"


def update(local=None):
    # The official stable branch is the trust root. The bootstrap pins the release manifest.
    if not local and INSTALL.get("source") not in ("github-stable", "github-private"):
        local = INSTALL.get("source")
        if not local or not (Path(local) / "release.json").is_file():
            sys.exit("原本地源码不可用，请核对负责人指定的更新源")
    name = "install.ps1" if WIN else "install.sh"
    url = "https://raw.githubusercontent.com/yuyou-dev/suva-video-editor/stable/" + name
    system = Path(os.environ["SystemRoot"]) / "System32" if WIN else Path("/usr/bin")
    with tempfile.TemporaryDirectory(dir=HOME.parent, prefix=".suva-update.") as tmp:
        if local:
            if not Path(local).is_absolute():
                sys.exit("需要授权源码的绝对路径")
            script = Path(local) / name
        else:
            script = Path(tmp) / name
            subprocess.run(
                [
                    system / ("curl.exe" if WIN else "curl"),
                    "-q",
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--retry",
                    "2",
                    "--max-time",
                    "90",
                    url,
                    "-o",
                    script,
                ],
                check=True,
            )
        command = (
            [
                system / "WindowsPowerShell/v1.0/powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-File",
            ]
            if WIN
            else ["/bin/sh"]
        )
        if WIN:
            # A new Windows client can have every scope undefined. Only in that
            # case request RemoteSigned for this child. Honor configured policies.
            probe = subprocess.run(
                [
                    *command[:-1],
                    "-Command",
                    (
                        "$p = @(Get-ExecutionPolicy -List -ErrorAction Stop); "
                        "if ($p.Count -gt 0 -and !($p | Where-Object ExecutionPolicy -ne Undefined)) "
                        "{ 'default' }"
                    ),
                ],
                cwd=HOME.parent,
                check=False,
                capture_output=True,
                timeout=30,
            )
            if probe.returncode == 0 and probe.stdout.strip() == b"default":
                command[-1:-1] = ["-ExecutionPolicy", "RemoteSigned"]
        subprocess.run([*command, script, "update"], cwd=HOME.parent, check=True)


if __name__ == "__main__":
    if sys.argv[1:3] == ["update", "--from"] and len(sys.argv) == 4:
        update(sys.argv[3])
    elif sys.argv[1:] == ["update"]:
        update()
    else:
        sys.path[:0] = [str(HOME.parent / INSTALL["runtime"] / "vendor"), str(HOME)]
        import studio

        studio.main()
