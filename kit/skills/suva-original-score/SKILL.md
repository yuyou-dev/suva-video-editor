---
name: suva-original-score
description: 在 SUVA 项目中按视频时长和剪点原创合成立体声配乐，调整电子节拍、电钢琴或氛围音乐的速度、音量和旋律。可配已有实拍、图文或三维动画。
---

读项目里的 视频工坊/GUIDE.md，在已登记任务的时间线加 score，无须另找音乐素材。脉冲电子选 pulse，柔和电钢琴选 velvet，缓慢的合成器和泛音选 air。可设 bpm、volume 和 seed。没有指定节拍时使用风格默认值。调整音量时保留种子和节奏。换一段旋律可改 seed。

- 例 {"score":{"style":"velvet","bpm":88,"volume":0.35,"seed":17}} 作为时间线字段，与现有 clips 或 duration 和图层组合。程序根据总帧数写入 创作/score.wav。检查声音与切点，实拍有对白时适当降低音量。
- 明确指定已有歌曲时用 music。换掉已有曲目须按用户意图处理，别同时提供外部 music 与 score。仅混音或音效剪辑参照 suva-sound-design。新版本保留旧工程。
