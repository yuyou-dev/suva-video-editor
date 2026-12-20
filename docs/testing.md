# 2.0.0 复验和发布

## 状态

本地候选。Apple 芯片 Mac 上已测试联网取依赖、安装、重装、更新、剪辑、动效、导演台、批注、改片和导出。Intel 运行时用 Rosetta 执行。Windows x64 仅检查脚本与文件并在 macOS 上做 PowerShell 分段验证。未在 Windows 内核或独立 Intel 设备验收。没有向 GitHub 发布代码或实际运行托管 CI。没有用学员真实对话核实一句话触发、附件可读、当前对话交付和同项目新对话自动发现。项目进程与网页测试只能证明对应的技术环节。

## 可重复的开发检查

维护者在仓库根目录运行。以下命令只供开发者，安装脚本自己准备学员环境。

```sh
python -IB -X utf8 tests/build.py --check
python -IB -X utf8 tests/smoke.py
```

检查清单用 Python 3.12。修改源码或依赖后先运行不带 --check 的 build.py，重新生成 release.json 并将其摘要写入两个入口。清单列出 28 个源文件。更新依赖时核对官方来源、摘要、可执行文件架构及许可。不要把依赖二进制提交到仓库。入口脚本本身的信任来自经确认的仓库与分支，摘要只能检测不一致，不能替代上游身份校验。

- tests/smoke.py 在独立的中文空格路径首装、制作动画、生成独立素材、带原声剪辑、改版、读导演台、重装、更新、导出和制造程序冲突。Windows、Apple 芯片和 Intel 的任务见 [原生验证工作流](../.github/workflows/verify.yml)。测试使用本地检出的源码，不访问待发布的工具仓库。
- Mac 深度复验先用带 NumPy 的 Python 运行 tests/verify.py。需另备 ffmpeg、ffprobe、Codex 本地开发运行时中的 Node 和 Playwright、无头 Chrome。自动生成测试素材，另有系统测试片时检查 4K HEVC。无头测试只访问隔离的导演台。将脚本输出的复测目录作为参数传给 tests/review_flow.py，可用本机的 Golden Gate.mov 验证实景批注回路，每个空白项目只跑一次。
- tests/upgrade.py 接受本次复测目录下的“本地 项目”路径，后面可追加旧版测试项目路径。只在副本上进行跨版迁移和模拟新版本升级，包含任务执行期间保护、自检失败回退、拒绝降级和项目入口更新。不要传入学员工程。
- 暂存拟提交文件后，在 Mac 用 tests/transport.py 加已验证的 arm64 测试运行库目录，核对 Git 树归档、稳定分支和标签 URL、损坏清单与源码缺失。仅在本地替换网络响应，分段检查脚本与 Python 边界。
- tests/windows_payload.py 在 Mac 接受 PowerShell Core 可执行路径和开发缓存路径，后者含从 dependencies.json 下载的 win-x64.tar.gz、win-x64-pillow.whl 和 win-x64-ffmpeg.whl。解析原始脚本，在临时副本中替换系统路径、平台判断和最终执行步骤，测试 Python 包获取、摘要校验与复用，核对 PE x64 文件。此检查不能替代 Windows 执行。

## 公开前

1. 保持仅本地，未经明确授权不推送。核实拟用仓库和权利人、VideoCreator 界面和图标授权，复核 LICENSE、正式学员资格范围及第三方说明。按 [OSI 定义](https://opensource.org/osd) 使用“源码可见限制许可”表述。核对 [GitHub 公开仓库条款](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#5-license-grant-to-other-users) 中的站内查看与 Fork 权利。
2. 通过获准的原生测试环境完成 Windows x64 和 Intel Mac 复测。真实学员在目标 Codex 项目按 INSTALL.md 试装，发一段素材请求剪辑，再做十秒倒计时。观察创作开始后导演台进度和原对话 MP4。新对话继续修改标题、按帧批注、导出第二版。更新后核实新版程序与原工程均可用。
3. 得到正式发布授权后，复核 Git 树只含可发布源码。使已验收的 v加版本号标签与 stable 分支指向同一提交。先保证版本标签可读取，再推进稳定分支。保护分支和已发布标签。更新 README 和 INSTALL 中的候选状态，切勿复用已发标签。若仓库名或所有者变动，先同步所有入口和测试，再复验。
4. 独立空项目实测 raw、标签、codeload 和上游依赖，检查网络中断与重试。验证通过前不对外宣称联网入口可用。证据仅留内部，不能上传工程、用户素材、工作台令牌或带个人路径的日志。
