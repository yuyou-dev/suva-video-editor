# SUVA Video Editor 安装与更新

本页供执行任务的 Codex 读取。学员只发一句自然语言。以学员选定的本地项目根目录作为工作目录，全程由助手执行。只用用户授权的来源，安装前阅读 LICENSE 和 THIRD_PARTY.md，简要说明用途限制和范围。无需全局插件、改系统配置或桌面操作。只安装时不要主动做片。

## 安装或更新公开稳定版

本页的官方地址为 https://raw.githubusercontent.com/yuyou-dev/suva-video-editor/stable/INSTALL.md 。使用系统自带的 curl 匿名下载。无需 Git、GitHub CLI、GitHub 账号、令牌或连接器。不能访问时检查网络、域名、证书和系统策略，不要引导学员登录。依赖来自公开的 GitHub 文件和 PyPI 文件站。

- **首次安装**　直接按下方对应平台入口操作。不要在源码仓库本身安装。
- **普通更新**　检查项目内 视频工坊/installed.json。若 source 为 github-stable，先读项目 GUIDE.md，运行 status 和 doctor，等待制作结束。Mac 执行 `/bin/sh 视频工坊/ve update`，Windows 执行 `& ".\视频工坊\ve.cmd" update`。确认进程成功后执行本页验收。无需重新下载整个工程。
- **从私有版迁移**　若 source 为 github-private，旧更新命令会要求登录。直接按下方公开安装入口在项目原位运行一次。确认 source 已变为 github-stable 后执行验收。不要直接修改回执。旧的本地源码版只在用户要求切换到公开稳定版时这样迁移，保留原目录。
- **已有项目**　先核实当前作品、选版、任务和批注，等待正在制作的任务结束。原位升级会保留工程，在本机备份被替换的程序文件，并拒绝降级。1.0.0、1.1.0 也走公开安装入口。

核对官方仓库为 `https://github.com/yuyou-dev/suva-video-editor`。阅读 stable 分支的入口脚本与许可。从该分支将当前系统的入口暂存到项目内新建的唯一目录。入口固定版本标签及清单摘要，清单固定程序文件和依赖摘要。不要用未知镜像、关闭 TLS 校验，或把网络内容直接管道给解释器。以下命令只供助手执行。

### Mac

```sh
set -eu
stage=$(/usr/bin/mktemp -d "$PWD/.suva-start.XXXXXXXX")
/usr/bin/curl -q -fsSL --proto '=https' --retry 2 --max-time 90 https://raw.githubusercontent.com/yuyou-dev/suva-video-editor/stable/install.sh -o "$stage/install.sh"
/bin/sh "$stage/install.sh"
/bin/unlink "$stage/install.sh"
/bin/rmdir "$stage"
```

### Windows x64

仅当 [Windows PowerShell 执行策略](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_execution_policies?view=powershell-5.1) 在所有范围均未配置时，为本次子进程指定 RemoteSigned。保留已有用户、系统和组织策略。

```powershell
$ErrorActionPreference = 'Stop'
$stage = Join-Path (Get-Location).ProviderPath ('.suva-start.' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $stage
$file = Join-Path $stage 'install.ps1'
& "$env:SystemRoot\System32\curl.exe" -q -fsSL --proto '=https' --retry 2 --max-time 90 'https://raw.githubusercontent.com/yuyou-dev/suva-video-editor/stable/install.ps1' -o $file
if ($LASTEXITCODE -ne 0) { throw 'SUVA download failed' }
$policy = @()
$mode = powershell.exe -NoProfile -NonInteractive -Command '$p = @(Get-ExecutionPolicy -List -ErrorAction Stop); if ($p.Count -gt 0 -and !($p | Where-Object ExecutionPolicy -ne Undefined)) { Write-Output default }'
if ($LASTEXITCODE -eq 0 -and $mode -eq 'default') { $policy = @('-ExecutionPolicy', 'RemoteSigned') }
powershell.exe -NoProfile -NonInteractive @policy -File $file
if ($LASTEXITCODE -ne 0) { throw 'SUVA installation failed' }
Remove-Item -LiteralPath $file
Remove-Item -LiteralPath $stage
```

## 验收后再回复

确认退出码为 0，确认公开安装的 source 为 github-stable，安装器的 doctor 报告含 5 个技能、4 份手册、数据库 ok、正确平台和版本。立即读当前项目的 `视频工坊/GUIDE.md`。Mac 以 `sh 视频工坊/ve`、Windows 以 `& ".\视频工坊\ve.cmd"` 为前缀，分别运行 doctor、status、context。核对根 AGENTS.md 指向本项目指南，已有素材和任务保持不变。当前对话直接遵循指南，无需等待宿主重新扫描技能。

成功后可回复“SUVA Video Editor 已装在这个项目里。发素材说‘剪成 20 秒旅行短片’，或直接说‘做十秒开课倒计时’就能开始。”同时有创作需求时立即登记并执行，完成后在当前对话交付。询问上一版时以项目记录为准。

## 迁移与排障

副本从旧平台迁移后，应在新平台重新运行入口以准备新平台的依赖。知识库与已有手册按用户资料保留。若有同名冲突、文件被修改、运行中任务、下载或摘要异常，排查并保留原件，不要绕过检查、修改系统权限或向学员转交排错。自检失败时核实之前版本是否恢复。断电或强制中断后先查实是否仍有安装进程，核对备份、暂存文件和清单，禁止盲目清理。不要声称未完成的步骤已通过。

## 负责人指定的本地源码

仅限用户明确指定本地源码时采用。负责人可以在另一个本地项目里说“请从本机的 SUVA Video Editor 源码目录（附绝对路径）按 INSTALL.md 安装到当前项目，并完成自检。”请核实该目录同时有 release.json、kit 和入口脚本。保持工作目录为目标项目，直接运行该源码目录下的 install.sh 或 install.ps1。源目录与学员项目应分开。不要把源码、测试项目或开发记录整份复制进学员项目。此模式的 update 自动沿用本地来源，保留该源码目录。

```sh
/bin/sh "/已确认的源码绝对路径/install.sh"
```

```powershell
$policy = @()
$mode = powershell.exe -NoProfile -NonInteractive -Command '$p = @(Get-ExecutionPolicy -List -ErrorAction Stop); if ($p.Count -gt 0 -and !($p | Where-Object ExecutionPolicy -ne Undefined)) { Write-Output default }'
if ($LASTEXITCODE -eq 0 -and $mode -eq 'default') { $policy = @('-ExecutionPolicy', 'RemoteSigned') }
powershell.exe -NoProfile -NonInteractive @policy -File "D:\已确认的源码路径\install.ps1"
if ($LASTEXITCODE -ne 0) { throw 'SUVA installation failed' }
```
