---
name: suva-ring-modeling
description: 在 SUVA 视频项目里从零设计一至三枚概念戒指，修改戒面、金属色、纹样数量或宽度，并随产品片输出 OBJ 和材质文件。
---

读项目内 视频工坊/GUIDE.md。用同一个已登记的视频任务完成建模、动画、配乐。无素材的原创戒指片可用 product 直接建模。学员说“三色叠戒”时默认三枚，单款明确给一个 rings 条目。只改一枚时保留其他枚的参数和顺序，按原版 show 另存新版本。

- 每一枚用 style 指定 fluted 波纹、pave 密镶、index 刻度或 plain 素圈，metal 指定 rose、silver、gold 或 black。width 指圈宽度按半径计，0.22 到 0.52。count 是纹样数，8 到 48，素圈省略。label 是短款名。
- 例如 {"product":{"rings":[{"style":"fluted","metal":"gold","count":24,"label":"金色波纹"}]}}。交给 ve run，成功后核对生成任务下 创作/ring-1.obj 和 metals.mtl。材质与石位为造型示意。OBJ 含基础材质引用，灯光由渲染器计算。
- 有真实商品要求时先核对来源，禁止将概念模型描述为原物、等比例复刻或可生产的 CAD。其他首饰类型不套用戒指模型。
