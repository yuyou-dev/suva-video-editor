---
name: suva-product-animation
description: 在 SUVA 项目中无需素材制作三维戒指产品片，自动布光、转台运镜、微距、叠戴、背景大字、卡点剪辑和交付。也可调整已有三维镜头。
---

按项目 视频工坊/GUIDE.md 执行。先用 begin 登记并发导演台链接，已登记者沿用任务号。基本请求直接用 {"product":{}} 交给 ve run。按用户指定调整 duration、product、score。程序会生成模型、分镜视频、图文和配乐。默认三款，单款或改造型时读同级 suva-ring-modeling/SKILL.md。配乐参数见 suva-original-score。

- 为产品选 palette 色值数组、lighting 灯光和 title 落款。短片可用 opening 为 group 先展示组合。可用空 word 去掉背景英文。需要逐镜定制时先把简要 JSON 交给 ve plan 取得 clips、layers、captions，再按指南编辑。别把计划当成渲染结果。
- 用 ve show 读取已有版本。只改一个角度就改对应 view。需要重排时仅保留 product、score、size 和目标 duration，重新规划并检查要保留的文字。查看微距、内壁、叠戴间距与落款。导出后在发起对话交付文件、导演台链接和原工程位置。
