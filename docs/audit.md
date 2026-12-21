# SUVA Video Editor · VideoCreator 抽离审查

## 边界

检查了 VideoCreator 的根目录、项目技能、Git 跟踪的插件清单、desk、依赖声明和知识目录。只取项目内可复制的导演台界面及本地工作方法。没有读取 .env 内容，没有携带创作素材、用户成片、外部账号、浏览器会话、个人设置、缓存插件和其他项目目录。

| 原组件 | 在视频工坊里的处理 |
|---|---|
| desk/ui/index.html、style.css、app.js | 从原文件抽离。保留图标、三栏布局、色板、片库搜索、版本页签、时间线、缩放、逐帧键盘、变速、批注、制作进度和代理动态。增加窄窗适配。 |
| films.json、project.mjs、timeline.mjs、server.mjs | 用 director.py、studio.py 和 desk.py 从同一库提供任务、片库、时间线和批注。按 500 ms 查询变化，制作不依赖页面。素材表只回看已剪入的画面。 |
| 实时合成、选口播候选、质检 | 当前播放已渲染的 MP4，文稿按字幕和文字层时间关联镜头。质检来自实际完整解码、帧数、编码和音轨检查。未集成 Remotion Player、语音识别候选或原版的响度和静止段分析。 |
| 批注、对话钩子 | 保留按帧批注、撤回、回复、重新打开及时间线标记。Codex 通过项目记录读取。无需 Claude 钩子，不向任何对话自动发送消息。 |
| docs/knowledge、docs/playbooks | 创建可写、可续用的项目知识库，含偏好、参考索引、经验记录、交付检查及 4 份本地手册。案例、历史退回记录和个人偏好不随工具安装。 |
| 注册入口 | 根目录 AGENTS.md 引导当前项目，.agents/skills/ 下安装 8 个本地技能。无需安装全局插件。没有可据此承诺自动注册的独立 Codex 插件清单。 |

## 原项目 6 个技能的适用范围

| 原项目技能 | 安装后实际能力 |
|---|---|
| opc-course-film | 本地课程片分镜、成果展示和检查方法。使用已有素材，不代操作已登录工作台，不包含个人案例库或 SeedAudio。 |
| pop-gem-film | 竖屏安全区、波普图文与节奏方法。由本地文字和图形图层实现，未移植原 Remotion 工程。 |
| sound-library | 本地原声、循环音乐和按时间点放置拟音。未连接 Freesound、即梦或外部账号。 |
| gem-fire-render | 未装 Blender 及宝石光学渲染环境。已有渲染视频和图片可以直接剪辑。 |
| colab-blender-relay | 未装云端中继、GPU 运行环境或 Drive 连接，不向云端传素材。 |
| flow-omni | 未接入 Google Flow 或浏览器操作。 |

## 项目技能

| 技能 | 对应工作 |
| --- | --- |
| suva-video-director | 理解创作和续作要求，建任务，查看工作台、批注，执行更新 |
| suva-footage-editing | 核对和编排素材、裁切、定格、时长 |
| suva-motion-design | 中文片头、课程和竖屏图文动效 |
| suva-sound-design | 本地原声、配乐、音效的编排与核对 |
| suva-ring-modeling | 参数化戒指造型、材质、OBJ 模型输出 |
| suva-product-animation | 本地 CPU 三维光照、转台、微距与组合镜头 |
| suva-original-score | 按帧长和剪点合成原创双声道 WAV |
| suva-video-quality-check | 审片、核对版本和导出，按帧处理批注 |

这些技能是本项目重新编写的工作指引。执行能力来自本机工具和当前对话。8 个文件通过格式检查不代表宿主已在新对话自动触发技能。未提供独立全局插件、账户权限或云端接口。实际安装和更新流程见 [INSTALL](../INSTALL.md)。

## 知识库

首次安装建立 docs/knowledge 下的 taste.md、benchmarks.json、ledger.jsonl、preflight-validation.md 和使用说明。偏好按项目或作品区分，参考和经验默认为空。只有明确认可的资料才沉淀。context 读取已保存内容。docs/playbooks 含本地课程、实拍、波普和声音四份手册。更新只补缺，不覆盖已有知识和手册。旧技能只在摘要与指定旧版一致时移入备份。
