# 私有版复验与发布

## 验证边界

以 [GitHub Actions 每次运行](https://github.com/yuyou-dev/suva-video-editor/actions/workflows/verify.yml) 的提交、平台、步骤和结论为准。仅 stable 分支在私有仓库运行联网安装与跨版更新。手动选择 main 运行只覆盖本地源码安装。工作流不上传学员文件、工程、令牌或本地日志。Windows 托管环境为 Windows Server x64，不能代替 Windows 10/11 学员电脑。两个 Mac 任务分别检查 Apple 芯片和 Intel 架构。进程和网页测试不能代替学员在 Codex 里的真实对话验收。

## 可重复的开发检查

维护者在仓库根目录运行。以下命令只供开发者，安装脚本自己准备学员环境。

```sh
python -IB -X utf8 tests/build.py --check
python -IB -X utf8 tests/smoke.py
```

检查清单用 Python 3.12。修改源码或依赖后先运行不带 --check 的 build.py，重新生成 release.json 并将其摘要写入两个入口。清单列出 28 个源文件。更新依赖时核对官方来源、摘要、可执行文件架构及许可。不要把依赖二进制提交到仓库。入口脚本本身的信任来自经确认的仓库与分支，摘要只能检测不一致，不能替代上游身份校验。

- tests/smoke.py 在独立的中文空格路径首装、制作动画、生成独立素材、带原声剪辑、改版、读导演台、重装、更新、导出和制造程序冲突。Windows、Apple 芯片和 Intel 的任务见 [原生验证工作流](../.github/workflows/verify.yml)。本地模式另模拟运行中任务和自检失败，验证拒绝更新与回退。
- 私有版的 stable 工作流再独立运行 `tests/smoke.py --private stable` 和 `tests/smoke.py --private v2.0.1`。两者均通过只读授权获取真实入口、标签和依赖，在干净项目安装并执行项目内的更新命令。前者检查空白目录和同版更新，后者从旧版带作品、用户指引、选版、知识库与逐帧批注升级，并核对更新备份和拒绝降级。每个场景核验摘要和导出字幕。
- 合入新版前提升 VERSION，确保本地检查通过并检查分发文件清单。在获准的私有仓库先推送 main 和新标签，核对标签内容后再快进 stable。不得移动旧标签。三个任务均通过后在本地 .test 记录工作流链接和摘要。
- Mac 深度复验先用带 NumPy 的 Python 运行 tests/verify.py。需另备 ffmpeg、ffprobe、Codex 本地开发运行时中的 Node 和 Playwright、无头 Chrome。自动生成测试素材，另有系统测试片时检查 4K HEVC。无头测试只访问隔离的导演台。将脚本输出的复测目录作为参数传给 tests/review_flow.py，可用本机的 Golden Gate.mov 验证实景批注回路，每个空白项目只跑一次。
- tests/upgrade.py 接受本次复测目录下的“本地 项目”路径，后面可追加旧版测试项目路径。只在副本上进行跨版迁移和模拟新版本升级，包含任务执行期间保护、自检失败回退、拒绝降级和项目入口更新。不要传入学员工程。
- 暂存拟提交文件后，在 Mac 用 tests/transport.py 加已验证的 arm64 测试运行库目录，核对 Git 树归档、稳定分支和标签 URL、损坏清单与源码缺失。仅在本地替换网络响应，分段检查脚本与 Python 边界。
- tests/windows_payload.py 在 Mac 接受 PowerShell Core 可执行路径和开发缓存路径，后者含从 dependencies.json 下载的 win-x64.tar.gz、win-x64-pillow.whl 和 win-x64-ffmpeg.whl。解析原始脚本，在临时副本中替换系统路径、平台判断和最终执行步骤，测试 Python 包获取、摘要校验与复用，核对 PE x64 文件。此检查不能替代 Windows 执行。

## 公开前

1. 保持私有，未经明确授权不公开。核实仓库和权利人、VideoCreator 界面和图标授权，复核 LICENSE、正式学员资格范围及第三方说明。按 [OSI 定义](https://opensource.org/osd) 使用“源码可见限制许可”表述。核对 [GitHub 公开仓库条款](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#5-license-grant-to-other-users) 中的站内查看与 Fork 权利。
2. 补做 Windows 10/11 和实际 Mac 学员设备测试。真实学员在目标 Codex 项目按 INSTALL.md 试装，发一段素材请求剪辑，再做十秒倒计时。观察创作开始后导演台进度和原对话 MP4。新对话继续修改标题、按帧批注、导出第二版。更新后核实新版程序与原工程均可用。
3. 得到正式发布授权后，复核 Git 树只含可发布源码。使已验收的 v加版本号标签与 stable 分支指向同一提交。先保证版本标签可读取，再推进稳定分支。保护分支和已发布标签。更新 README 和 INSTALL 中的候选状态，切勿复用已发标签。若仓库名或所有者变动，先同步所有入口和测试，再复验。
4. 独立空项目实测 raw、标签、codeload 和上游依赖，检查网络中断与重试。验证通过前不对外宣称联网入口可用。证据仅留内部，不能上传工程、用户素材、工作台令牌或带个人路径的日志。
