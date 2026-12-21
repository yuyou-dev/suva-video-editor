# 公开版安装和更新复验

## 验证边界

核对 [工作流](https://github.com/yuyou-dev/suva-video-editor/actions/workflows/verify.yml) 的 stable 提交、实际平台和步骤结论。三种 GitHub 托管环境为 Windows Server x64、Apple 芯片 Mac 和 Intel Mac。仅在一次性托管机移除预装的 GitHub CLI，核对无账号配置。工作流不传入 GitHub 令牌，按提交匿名下载测试文件。每次测试用全新用户目录、受限的系统 PATH 和空白凭据环境。测试驱动器使用机器上的 Python，学员入口只用系统工具并自动下载自有依赖。不得向托管机上传学员数据。

每种平台分别完成以下检查，测试用例见 [smoke.py](../tests/smoke.py)。

| 场景 | 验证 |
| --- | --- |
| --public stable | 匿名读取 stable 安装说明，核实与测试提交一致，原样执行对应平台入口，空项目首装、重复安装与同版更新 |
| --public v2.0.2 | 以旧标签匿名安装，在原有项目指引与作品上执行 ve 或 ve.cmd 的 update，验证真实跨版升级、备份、拒绝降级和再次更新 |
| --public migrate | 以旧标签安装，用旧私有版来源字段模拟原始安装记录，执行公开说明中的原位迁移，检查后续匿名更新 |
| 本地源码 | 在受控副本中注入自检故障，验证失败回退和正在制作时的保护 |

每组用独立的中文空格路径和本机生成的测试素材。核实 FFmpeg、字体、5 个技能、4 份手册、数据库、动效、带原声剪辑、帧批注、知识库、选版和导出。检查原片和旧版哈希、MP4 和字幕，拒绝损坏清单和改动过的程序。

## 可重复的开发检查

维护者在仓库根目录运行。以下命令只供开发者，安装脚本自己准备学员环境。

```sh
python -IB -X utf8 tests/build.py --check
python -IB -X utf8 tests/smoke.py
```

开发时建议用 Python 3.12。修改源码或依赖后先运行不带 --check 的 build.py，重新生成 release.json 并将其摘要写入两个入口。清单列出 28 个源文件。更新依赖时核对官方来源、摘要、可执行文件架构及许可。不要把依赖二进制提交到仓库。入口脚本本身的信任来自经确认的仓库与分支，摘要只能检测不一致，不能替代上游身份校验。

- Mac 深度复验先用带 NumPy 的 Python 运行 tests/verify.py。需另备 ffmpeg、ffprobe、Codex 本地开发运行时中的 Node 和 Playwright、无头 Chrome。自动生成测试素材，另有系统测试片时检查 4K HEVC。无头测试只访问隔离的导演台。将脚本输出的复测目录作为参数传给 tests/review_flow.py，可用本机的 Golden Gate.mov 验证实景批注回路，每个空白项目只跑一次。
- tests/upgrade.py 接受本次复测目录下的“本地 项目”路径，后面可追加旧版测试项目路径。只在副本上进行跨版迁移和模拟新版本升级，包含任务执行期间保护、自检失败回退、拒绝降级和项目入口更新。不要传入学员工程。
- 暂存拟提交文件后，在 Mac 用 tests/transport.py 加已验证的 arm64 测试运行库目录，核对 Git 树归档、稳定分支和标签 URL、损坏清单与源码缺失。仅在本地替换网络响应，分段检查脚本与 Python 边界。
- tests/windows_payload.py 在 Mac 接受 PowerShell Core 可执行路径和开发缓存路径，后者含从 dependencies.json 下载的 win-x64.tar.gz、win-x64-pillow.whl 和 win-x64-ffmpeg.whl。解析原始脚本，在临时副本中替换系统路径、平台判断和最终执行步骤，测试 Python 包获取、摘要校验与复用，核对 PE x64 文件。此检查不能替代 Windows 执行。

## 发布和验收

只发布已核对的源码和文档。更新 VERSION 并重建清单，审查 Git 树和提交历史，先推送新标签，再推进 stable。旧标签不得移动。核对匿名获取的脚本、标签清单和源文件摘要，确认三平台全部步骤通过。若安装文件改变则提升版本重新验证。仅本地 .test 保留开发证据。不得上传用户素材、工作台访问地址、凭据或本机路径。

Windows Server 不能代替 Windows 10/11 学员电脑。实际学员还应在 Codex 中试装、发片、改片和导出，核对原对话收到成片与同项目新对话续作。进程和网页自动化不能代替真人验收。
