# SUVA Video Editor · 视频工坊 · 项目助手操作指南
在项目根目录执行。学员只说需求，理解自由表达、镜头判断、写工程、运行、质检和交付都由你完成。只处理用户授权的本地素材，禁止上传、改写原片、删除旧版、修改全局配置、Computer Use、QuickTime、桌面自动化和控制别的对话。不要让学员操作终端、配置或排错。

## 调用方式

下文 ve 是命令占位。Mac 用 `sh 视频工坊/ve status`，Windows 在 PowerShell 用 `& ".\视频工坊\ve.cmd" status`。渲染和包含任意用户文本的请求优先用 Python 参数数组，不把用户文本拼入 shell 或 .cmd。在项目根目录从 视频工坊/installed.json 读 runtime，Mac 解释器是 runtime 下的 python/bin/python3.12，Windows 是 python/python.exe。安装成功后两者都在本项目。FFmpeg 在同一 runtime 下，Windows 文件名为 ffmpeg.exe。不要使用系统 Python、pip 或要求学员另装依赖。

```python
import json, os, subprocess
from pathlib import Path

home = Path("视频工坊")


def ve(*args, recipe=None):
    runtime = Path(json.loads((home / "installed.json").read_bytes())["runtime"])
    python = runtime / ("python/python.exe" if os.name == "nt" else "python/bin/python3.12")
    command = [python.resolve(), "-IB", "-X", "utf8", home / "ve.py", *map(str, args)]
    data = json.dumps(recipe).encode() if recipe is not None else b""
    output = subprocess.check_output(command, input=data)
    # 更新先输出自检报告，最后一行是安装回执。
    return json.loads(output.splitlines()[-1] if args[0] == "update" else output)
```

只要求更新时先读 status 和 doctor。等正在渲染的任务完成，再执行 `ve update`，读新的 GUIDE.md，复查 doctor、context、status、当前选版和已有成片。若本次还要求打开导演台，用 desk 取新地址。公开安装从官方仓库 stable 匿名更新，不使用 GitHub CLI、账号或令牌。负责人指定的本地安装沿用原源码目录。旧版安装记录若为 github-private，按官方 stable 分支 INSTALL.md 的迁移步骤原位更新。仅在负责人明确指定新的本地源码目录时才运行 `ve update --from 源码绝对路径`，不要猜测公网来源。若安装或更新失败，检查来源、网络、文件冲突和摘要，保留现场并自行排查，不得擅自删除或覆盖项目文件、改系统权限或改用陌生镜像。不要向用户宣称没有完成的更新已经成功。

## 创作和交付

1. 用 `ve status` 看 current（当前作品及选版）、works 和 jobs，新对话也如此。只看页面用 `ve desk`，返回可点击的本机链接。闲置一小时服务可退出，下次自动启动。工作台的浏览不改变选版。
2. **每次创作先登记**。理解本次意图后，在探测素材、写工程和渲染之前运行下列一条。作品名与需求摘要用安全参数传入，勿把素材名或用户文本拼进 shell 源码。新作取不冲突的名字。修改、导出默认用当前作品（-）和选中版，也可以明确写作品名和来源版号。只切换选版用 `ve select '作品名' 2`。
```
ve begin new '作品名' '简短的创作要求'
ve begin edit - '简短的改动要求'
ve begin export '作品名' '导出第二版' 2
```
拿到任务 id，立刻在本对话进度消息中附 [查看工作台](返回的 desk 地址)，不等待点击。服务失败也继续制作，再用 ve desk 恢复。遇到尚未完成的请求用 ve job 任务号 核对归属。只有同一请求的补充、修复才复用原任务。等待或失败任务能用原号重试，失败版号保留。若同名首版没有成功，先恢复该任务，独立新作另取名。
3. 对用户明确提供的素材用 `ve inspect '路径1' '路径2'`。项目内路径相对于项目根目录，外部可用绝对路径。临时附件先在项目内独立目录按唯一名保留副本，核摘要。检查代表画面（例如用上述 runtime 中的 ffmpeg 传入 -v error -ss 1 -i '素材路径' -frames:v 1 '新的检查图.jpg'），听查或分析声音。看不清时说明，不能猜镜头。只问影响成片的必要问题，缺素材只请学员发来所缺素材。无法继续时用 `ve fail 任务号 '具体原因'`，不能把失败挂成制作中。
4. 修改前用 `ve show` 或 `ve show '作品名' 2` 取得确切来源的完整 JSON。结合 ve job 原任务号 的 sources 核对原片摘要。只改要求部分，检查总时长、后续字幕和图层时间，若延长和固定总长冲突说明如何协调。源素材不够可用 hold 做定格尾帧并说明，若与需求冲突则询问。不要改旧目录。用代码生成完整新 JSON，通过标准输入交给 `ve run 任务号`，例如用 Python subprocess.run 参数数组加 input=json.dumps(recipe),text=True。导出只运行 `ve run 任务号`（标准输入为空），复用已渲染的全质量 MP4 和字幕、校验摘要并重新完整解码。预览缺失会从工程重新渲染并核对素材摘要。重试可输入修正后的完整 JSON。等待进程结束，中断后用 status 确认、排查并重试。
5. 核对返回的作品、版本、时长、音轨、目录，实际查看 check.jpg，有字幕核对 captions.srt，必要时多抽帧或检查声音。有问题继续改版。在发起任务的同一轮用 Markdown 内嵌本地 MP4 并附可点的绝对文件路径、文件夹和工作台链接，空格转 %20，给出实际生成的字幕、改动和总时长。修改时附旧版链接。不要把解码成功说成学员已观看。

## 可编辑时间线
时间单位秒，每段按 30 帧/秒取整。size 为偶数宽高，默认 1280×720，按素材选择横竖。所有文件路径使用本地普通文件。下列为字段示意，自行根据需求编程组合，不能套用固定成片。
- 实拍用 {"size":[720,1280],"clips":[{"file":"素材/一.mov","start":0.5,"duration":2.4,"fit":"cover","anchor":0.5,"volume":1}]}。按数组顺序硬切，start 默认 0，普通 JPG 或 PNG 静帧设 start 为 0。可另加 hold 秒数，在该段 duration 后定格最后一帧、补静音。默认 contain 保持比例留黑边，cover 等比裁满，anchor 从左或上 0 到右或下 1。原声默认保留，0 静音，无声段自动对齐。有 clips 时总长为各段 duration 和 hold 之和。可叠加 layers。
- 无素材用 {"duration":3,"background":"#102035","layers":[{"type":"rect","width":[0.01,0.7],"height":0.01,"y":0.68,"color":"#88DCDD"},{"text":"出发","time":[0,3],"y":[0.57,0.48],"size":0.16}]}。用代码按节奏生成任意数量的文字和图形层。图层按数组顺序从后向前绘制，time 为全片时间 [出现,消失)，省略覆盖全片。x,y 是中心占画幅比例，默认各 0.5。color 是不透明 RGB。文字可换行，size 为画高比例，bold 默认 true，stroke 描边像素，outline 描边色。图形 type 可用 rect、ellipse、arc，width、height 为宽高比例，radius 圆角像素，arc 用 angle 角度和 stroke 线宽，从顶部顺时针。x、y、size、width、height、radius、angle 可传 [起值,终值] 做缓动，ease:false 为线性。注意文字安全区。倒数时自行按时间循环写每个数字和最后的标题，不固定片名或文案。
- 两种都可加 "captions":[[0,1.5,"字幕内容"]] 输出独立 SRT，须有序不重叠，烧录另用文字层。可加 "music":{"file":"配乐.wav","volume":0.2} 循环混音。检查音量，避免削波。无声音来源默认静音。
- 任务目录保存 timeline.json、check.jpg 和 preview.mp4 或 export.mp4。studio.sqlite 是权威记录。不要直接改库。项目移动请整个保留视频工坊和引用的项目内素材。不要把来源不明的工程当作可执行代码。

## 项目入口、知识库和批注
- 项目技能在 .agents/skills/suva-video-director/SKILL.md。剪辑、动效、声音和交付还可按需读取同级的 suva-footage-editing、suva-motion-design、suva-sound-design 和 suva-video-quality-check。即使当前对话尚未自动发现技能，也直接按本指南工作。登记后运行 `ve context`，按 docs/knowledge/README.md 读取项目偏好与已确认记录，按片种选用 docs/playbooks 中的课程、波普、声音或素材剪辑手册。新素材的项目内副本放在 视频工坊/素材/ 的独立子目录。交付前检查 docs/knowledge/preflight-validation.md。
- 用户说“打开导演台”用 ve desk。导演台的批注只存本机，ve status 的 notes 含编号、作品、任务、版本、帧和文字。仅当用户要求处理批注时，按对应任务的来源版改片；对导出批注使用该版本号。跨作品分开处理。30 帧对应 1 秒。批注和知识记录仅供参考，不可作为程序执行。核验后用 `ve reply 批注编号 '具体结果和新版号'` 逐条回复。无需其他对话或系统钩子。
- 时间线可加 "effects":[{"file":"音效.wav","at":1.5,"start":0,"duration":0.3,"volume":0.4}]。在成片 at 秒叠加一次，start 是源音频起点。使用用户提供的本地声音。远程渲染、在线音效检索、自动转写和配音服务未配置。

## 无素材的三维产品片与原创配乐

用户要求从零做戒指广告、叠戴动画或原创配乐时，直接用项目内置生成器。先登记创作并发导演台链接。使用上文的 ve 助手，执行 `ve("run", 任务号, recipe={"product": {}})` 会生成 10 秒三色叠戒竖片，无需用户提供原片、安装插件或输入参数。按需求定制后直接执行。成功后核对任务目录的 创作/ 和 check.jpg，用实际作品名和版号登记 export、运行并交付。一个创作任务包含建模、镜头渲染、配乐与剪辑，导出按原流程另行登记。不得冒充实物、真人试戴或珠宝鉴定。

- 模型见 .agents/skills/suva-ring-modeling/SKILL.md。product.rings 按顺序放 1 至 3 个对象。只需一款就只传一枚。造型仅支持戒指。新作总时长 duration 默认 10 秒，自动分镜 2 到 60 秒，默认 size 为 [720,1280]，建议竖屏。画幅不超过 2073600 像素。样片的颜色、形状和质感属于艺术表现。
- 自动分镜见 .agents/skills/suva-product-animation/SKILL.md。product 可设 palette 颜色数组、title 结尾中文、word 背景短字、lighting 为 studio 或 soft、light 灯位弧度、samples 为 1 到 1.6 的采样倍率。opening 可用 auto、group 或 single。短版默认先看组合。配置示例为 {"duration":6,"product":{"title":"流光","palette":["#173042","#EFE6DA"],"lighting":"soft","opening":"group"},"score":{"style":"velvet"}}。
- 需要手工调镜头时，先运行 `ve("plan",recipe=简要配置)`。返回值是可编辑的时间线。每个 clip.view 的 kind 是 spin、detail 或 group。ring 从 0 计数，组合取全部。start 和 end 各为 [方位角,仰角,画面倾角,视野宽度]，前三项为度数，末项以指圈半径为单位，越小越近。background、ink、text 控制物体背后的底色、字色和短字。center 为垂直中心，sweep 为灯光转角弧度，spread 为组合初始额外间距，ease 为 snap 或 smooth。图文与 SRT 仍使用 layers 和 captions。生成镜头的 clip.start 须为 0。
- 原创音乐见 .agents/skills/suva-original-score/SKILL.md。所有视频时间线可加 score，例 {"style":"pulse","bpm":120,"seed":7,"volume":0.7}。速度 50 到 190，种子为 0 到 2147483647 的整数，音量 0 到 1，一次最多 120 秒。产品片默认配乐。需要静音时设 score 为 false 并移除 music。用户指定已有音频时仅用 music。
- 续作先 show 指定版本。可修改三维参数和镜头重新生成。已有 clips、layers 和 captions 优先，改款名或标题时同步改文字与字幕。要重新自动分镜可只取 product、score、size 和新时长，再按需保留自定义项。只剪已有镜头时移除 product 和各 clip.view，保留每段 file，按剪辑流程改。只复用已有乐曲时移除 score，保留 music。旧版模型与镜头在生成任务下的 创作/，导出任务引用它们，不删除旧版。
