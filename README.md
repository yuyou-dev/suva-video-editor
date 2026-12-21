# SUVA Video Editor

在 Codex 本地项目里用中文做视频。发素材剪辑，或直接描述想要的图文动效。导演台显示进度、回看片段、按帧批注。成片和工程保存在本机，回到同一项目可以继续修改。

**公开下载 · 源码可见限制许可**　Windows 和 Mac 使用同一个[稳定版入口](https://github.com/yuyou-dev/suva-video-editor/tree/stable)。无需注册或登录 GitHub，无需 GitHub CLI、Git 或预装 Python 和 FFmpeg。

## 学员入口

在 Codex 中选择一个可写的本地项目文件夹，发送下面这句话。

> 请按 https://raw.githubusercontent.com/yuyou-dev/suva-video-editor/stable/INSTALL.md 把 SUVA Video Editor 安装到当前项目，自动准备依赖并完成自检。

以后在同一项目里更新只需说

> 请把当前项目的 SUVA Video Editor 更新到最新公开稳定版，保留原片、作品、批注和知识库，完成后自检。

首次从私有测试版迁移时，给助手附上同一份[安装指引](https://raw.githubusercontent.com/yuyou-dev/suva-video-editor/stable/INSTALL.md)。它会在原项目切换更新来源。以后只在你要求更新时联网检查。学员无需手动下载、解压、操作终端或配置系统。

## 可以这样用

| 在对话里说 | 交付 |
| --- | --- |
| 把这三段剪成 20 秒，保留原声，日落放最后 | 看过镜头后排顺序，按要求裁切，交付 MP4 |
| 做一个十秒开课倒计时，深蓝底，最后出现“今天学剪辑” | 用代码制作可修改的文字和图形动效 |
| 打开导演台 | 返回本机链接，可查看任务、片库、各版、时间线、素材和批注 |
| 按第二版第 45 帧的批注改标题，其他不变 | 保留前两版，基于第二版生成新版并回复批注 |
| 继续上次选中的版本，结尾多留一秒，再导出 | 读取当前作品和工程，改版并核对导出，有字幕时一起交付 |

创作由当前对话执行，先登记再制作。关闭导演台不会停止渲染。批注保存到项目，回到对话说“按批注改”后才创作新版。服务只监听本机，闲置约一小时后退出。链接含访问凭据，请勿转发。

## 环境与范围

- 目标环境为能访问本地项目、运行命令及联网的 Codex，macOS 12 及以上的 Apple 芯片或 Intel Mac，或带系统 PowerShell、curl.exe 和 tar.exe 的 Windows 10/11 x64。Windows ARM 原生和 32 位未覆盖。实际验证状态见 [复验说明](docs/testing.md)。
- 安装器按平台下载有固定 SHA-256 的独立 Python、Pillow、FFmpeg 7.1 和 Noto Sans SC 中文字体。首装约 66–79 MB 下载量，另需预留运行空间、源素材和成片空间。依赖只写当前项目。需要能访问 GitHub、GitHub 发布文件、Google Fonts 的 GitHub 源文件及 PyPI 文件站。网络或系统策略阻断时不能承诺安装成功。
- 制作和本地预览不需要在线渲染服务。Codex 对话本身依赖宿主服务和权限。基础版支持 30 fps、H.264 MP4、有声时 AAC、独立 SRT、图片、裁切、定格、原声、配乐及音效。按 SDR 验证。图文生成使用代码，未接入文生实拍、云端渲染、自动转写、在线音效或 Blender。
- [导演台及项目能力](docs/audit.md)沿用 VideoCreator 的界面和交互，按本地工程重接数据。5 个项目技能、4 份手册、空白知识库和入口会一起安装。技能提供工作指引。没有捆绑个人账号或全局插件。

## 谁可以使用

本项目采用[源码可见限制许可](LICENSE)。个人可以学习和非经营性创作。正式学员可接单、收费并向客户交付独立成片、字幕等成果。未经书面授权，禁止转售、改名分发、开放在线服务、将工具作为课程赠品或拿来做收费及免费培训。请勿把安装后的整个工程交给客户。第三方软件及字体按[各自许可](THIRD_PARTY.md)处理。

## 维护

[安装指引](INSTALL.md) · [开发启动文档](docs/launch.md) · [发布与复验](docs/testing.md) · [依赖锁定](dependencies.json)
