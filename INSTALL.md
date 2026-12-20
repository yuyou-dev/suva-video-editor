# SUVA Video Editor 安装与更新

本页供执行任务的 Codex 读取。学员只发一句自然语言。以学员选定的本地项目根目录作为工作目录，全程由助手执行。只用用户授权的来源，安装前阅读 LICENSE 和 THIRD_PARTY.md，简要说明用途限制和范围。无需全局插件、改系统配置或桌面操作。只安装时不要主动做片。

## 私有仓库安装

当前使用此入口。仅限本机已有 GitHub CLI 且账号获准读取 `yuyou-dev/suva-video-editor`。在用户选择的项目目录执行。先通过 `gh api --hostname github.com repos/yuyou-dev/suva-video-editor --jq '[.full_name,.private]'` 核对仓库全名和私有状态。用同一账号读取 stable 分支的本页、许可和对应平台脚本。访问受限时说明缺少的仓库读取权限，不向用户索取密钥、不写入凭据、不切换到其他来源。

入口按固定版本标签读取清单、安装器和源码，按清单校验内容，联网准备本项目的依赖。下列命令只供助手执行。临时文件使用唯一目录，保留原有项目文件，不把网络响应直接传给解释器。

### Mac 私有入口

```sh
set -eu
stage=$(/usr/bin/mktemp -d "$PWD/.suva-start.XXXXXXXX")
gh api --hostname github.com -H 'Accept: application/vnd.github.raw+json' 'repos/yuyou-dev/suva-video-editor/contents/install.sh?ref=stable' > "$stage/install.sh"
/bin/sh "$stage/install.sh" install private
/bin/unlink "$stage/install.sh"
/bin/rmdir "$stage"
```

### Windows x64 私有入口

按 [Microsoft 的执行策略说明](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_execution_policies?view=powershell-5.1) 核对 Windows PowerShell。仅所有范围均未配置时为这次子进程指定 RemoteSigned。不写注册表，不变更当前用户、系统或组织策略。若已有策略阻止运行，请保留原件并说明限制。

```powershell
$ErrorActionPreference = 'Stop'
$stage = Join-Path (Get-Location).ProviderPath ('.suva-start.' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $stage
$file = Join-Path $stage 'install.ps1'
$lines = & gh.exe api --hostname github.com 'repos/yuyou-dev/suva-video-editor/contents/install.ps1?ref=stable' --jq '.content'
if ($LASTEXITCODE -ne 0) { throw 'Private GitHub source unavailable' }
[IO.File]::WriteAllBytes($file, [Convert]::FromBase64String(($lines -join '')))
$policy = @()
$mode = powershell.exe -NoProfile -NonInteractive -Command '$p = @(Get-ExecutionPolicy -List -ErrorAction Stop); if ($p.Count -gt 0 -and !($p | Where-Object ExecutionPolicy -ne Undefined)) { Write-Output default }'
if ($LASTEXITCODE -eq 0 -and $mode -eq 'default') { $policy = @('-ExecutionPolicy', 'RemoteSigned') }
powershell.exe -NoProfile -NonInteractive @policy -File $file install private
if ($LASTEXITCODE -ne 0) { throw 'SUVA installation failed' }
Remove-Item -LiteralPath $file
Remove-Item -LiteralPath $stage
```

## 负责人指定的本地源码

目前未公开。负责人可以在另一个本地项目里说“请从本机的 SUVA Video Editor 源码目录（附绝对路径）按 INSTALL.md 安装到当前项目，并完成自检。”请核实该目录同时有 release.json、kit 和入口脚本。保持工作目录为目标项目，直接运行该源码目录下的 install.sh 或 install.ps1。源目录与学员项目应分开。不要把源码、测试项目或开发记录整份复制进学员项目。此模式的 update 自动沿用本地来源，保留该源码目录。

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

## 未来公开入口（当前停用）

仅限负责人确认并开放官方仓库后使用。核对用户指定的仓库为 `https://github.com/yuyou-dev/suva-video-editor`，阅读 stable 分支的本页和入口脚本。从该分支将当前系统的入口暂存到项目内新建的唯一目录，核实来源与内容后执行。入口固定标签及清单摘要，清单固定安装器、程序文件和依赖摘要。不要用未知镜像、关闭 TLS 校验，或把网络内容直接管道给解释器。若来源或平台不符应停止。以下为助手命令。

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

确认退出码为 0，安装器的 doctor 报告含 5 个技能、4 份手册、数据库 ok、正确平台和版本。立即读当前项目的 `视频工坊/GUIDE.md`。Mac 以 `sh 视频工坊/ve`、Windows 以 `& ".\视频工坊\ve.cmd"` 为前缀，分别运行 doctor、status、context。核对根 AGENTS.md 指向本项目指南，已有素材和任务保持不变。当前对话直接遵循指南，无需等待宿主重新扫描技能。

成功后可回复“SUVA Video Editor 已装在这个项目里。发素材说‘剪成 20 秒旅行短片’，或直接说‘做十秒开课倒计时’就能开始。”同时有创作需求时立即登记并执行，完成后在当前对话交付。询问上一版时以项目记录为准。

## 更新与排障

已装 2.x 时先核对 installed.json 的 source。github-private 沿用私有授权，github-stable 使用公开入口，绝对路径沿用指定的本地源码。先运行 status，待渲染结束，执行指南里的 ve update，再做同样的验收。副本从旧平台迁移后，应在新平台重新运行入口以准备新平台的依赖。1.0.0、1.1.0 用新安装入口原位升级。知识库与已有手册按用户资料保留。若有同名冲突、文件被修改、运行中任务、下载或摘要异常，排查并保留原件，不要绕过检查、修改系统权限或向学员转交排错。自检失败时核实之前版本是否恢复。断电或强制中断后先查实是否仍有安装进程，核对备份、暂存文件和清单，禁止盲目清理。不要声称未完成的步骤已通过。
