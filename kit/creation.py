"""Expand short project recipes, then create their local editable source assets."""

from itertools import accumulate

import media
import rings
import score
import turntable
from media import check, frames
from rings import number

PALETTE = ["#1D46EF", "#FF521B", "#FFDF14"]


def ink(background):
    r, g, b = media.color(background)
    return "#131E39" if 0.24 * r + 0.67 * g + 0.09 * b > 150 else "#FFF9E7"


def product_options(raw):
    keys = {
        "rings",
        "lighting",
        "light",
        "palette",
        "title",
        "word",
        "samples",
        "opening",
    }
    check(isinstance(raw, dict) and not raw.keys() - keys, "核对产品配置字段")
    design = {
        "rings": rings.normalize(raw.get("rings", [{}, {}, {}])),
        "lighting": raw.get("lighting", "studio"),
        "light": number(raw.get("light", 0.76), -30, 30, "灯位"),
        "palette": raw.get("palette", PALETTE),
        "samples": number(raw.get("samples", 1.25), 1, 1.6, "采样倍率"),
        "opening": raw.get("opening", "auto"),
    }
    check(design["lighting"] in ("studio", "soft"), "未知布光")
    check(design["opening"] in ("auto", "group", "single"), "请选择开场方式")
    colors = design["palette"]
    check(
        isinstance(colors, list)
        and 1 <= len(colors) <= 8
        and all(isinstance(c, str) and len(c) <= 24 and media.color(c) for c in colors),
        "核对背景色",
    )
    single = len(design["rings"]) == 1
    design["title"] = raw.get("title", design["rings"][0]["label"] if single else "叠 戴 系 列")
    design["word"] = raw.get("word", "" if single else "STACK")
    for key, limit in [("title", 22), ("word", 10)]:
        text = design[key]
        check(
            isinstance(text, str) and len(text) <= limit and text.isprintable(),
            "请缩短标题并去掉换行",
        )
    return design


def camera(view, count):
    check(isinstance(view, dict), "镜头参数异常")
    defaults = {
        "kind": "spin",
        "ring": 0,
        "start": [-30, 24, 22, 3.22],
        "end": [40, 62, -14, 3.34],
        "spread": 0,
        "center": 0.5,
        "background": PALETTE[0],
        "text": "",
        "ease": "smooth",
        "sweep": 1.24,
    }
    check(not view.keys() - defaults.keys() - {"ink"}, "未知镜头参数")
    c = {**defaults, **view}
    check(type(c["ring"]) is int and 0 <= c["ring"] < count, "镜头引用了不存在的戒指")
    check(
        c["kind"] in ("group", "spin", "detail") and c["ease"] in ("snap", "smooth"),
        "镜头类型或速度未知",
    )
    check(
        isinstance(c["text"], str) and len(c["text"]) <= 10 and c["text"].isprintable(),
        "背景字最多 10 字",
    )
    c.setdefault("ink", ink(c["background"]))
    media.color(c["ink"])
    number(c["spread"], 0, 1, "组合间距")
    number(c["center"], 0.1, 0.9, "主体位置")
    number(c["sweep"], -12, 12, "灯光转角")
    for pose in [c["start"], c["end"]]:
        check(isinstance(pose, list) and len(pose) == 4, "镜头需要四个参数")
        for angle in pose[:3]:
            number(angle, -1080, 1080, "镜头角度")
        number(pose[3], 0.6, 12, "视野")
    return c


def storyboard(product, total, bpm, size):
    items = product["rings"]
    colors = product["palette"]
    count = len(items)
    focus = product["opening"] == "group" or (product["opening"] == "auto" and total < 225)
    views = []

    def add(beats, kind, i, idx, begin, end, text="", spread=0):
        views.append(
            (
                beats,
                {
                    "kind": kind,
                    "ring": i,
                    "start": begin,
                    "end": end,
                    "text": text,
                    "spread": spread,
                    "background": colors[idx % len(colors)],
                    "ease": "smooth" if kind == "detail" else "snap",
                },
            )
        )

    if focus and count > 1:
        add(2, "group", 0, 1, [-56, 26, 44, 3.44], [20, 46, -18, 3.18], "", 0.38)
    for i in range(count):
        sign = (-1) ** i
        add(
            2 if count > 1 else 4,
            "spin",
            i,
            i,
            [-59, 12, sign * 58, 3.97],
            [32, 54, -sign * 22, 3.35],
            f"{i + 1:02d}" if count > 1 else "",
        )
    if not focus or count == 1:
        for i in range(count):
            sign = (-1) ** i
            add(
                1 if count > 1 else 3,
                "detail",
                i,
                i,
                [-26, 31, -sign * 31, 1.68],
                [21, 13, -sign * 18, 1.45],
            )
        if count > 1:
            add(
                3,
                "group",
                0,
                0,
                [18, 8, 49, 3.67],
                [-50, 54, 17, 3.27],
                product["word"],
                0.48,
            )
            add(2, "group", 0, 1, [52, 29, -42, 3.16], [-33, 17, 14, 3.11])
    add(
        4 if focus else 6,
        "group",
        0,
        0,
        [-43, 13, 38, 3.25],
        [31, 44, -19, 3.41],
        product["word"],
    )
    # Stretch successive cuts onto the closest beat when there is enough time.
    nominal = sum(b for b, _ in views)
    beat = 1800 / bpm
    cuts = [0]
    for t in list(accumulate(b for b, _ in views))[:-1]:
        target = total * t / nominal
        candidate = round(round(target / beat) * beat)
        if total / beat < nominal * 0.93 or abs(target - candidate) > 0.34 * beat:
            candidate = round(target)
        cuts.append(max(cuts[-1] + 1, min(candidate, total - 1)))
    cuts.append(total)
    clips, layers, captions = [], [], []
    w, h = size
    for idx, (_, v) in enumerate(views):
        start, end = cuts[idx : idx + 2]
        check(end > start, "当前时长太短，减少款数或镜头")
        clips.append({"duration": (end - start) / 30, "view": v})
        label = ""
        if v["kind"] == "spin" and count > 1:
            label = items[v["ring"]]["label"]
        elif idx == len(views) - 1:
            label = product["title"]
            start += round((end - start) / 6) if end - start >= 75 else 0
        if label:
            color = ink(v["background"])
            interval = [start / 30, end / 30]
            fontsize = min(0.034, 0.068 * w / h, 0.76 * w / h / max(1, len(label)))
            display = "  ".join(label) if len(label) == 2 else label
            layers.append(
                {
                    "text": display,
                    "color": color,
                    "time": interval,
                    "size": fontsize,
                    "y": [0.85, 0.833],
                }
            )
            captions.append([*interval, (v["text"] + "  " + label).strip()])
            if idx == len(views) - 1:
                layers.append(
                    {
                        "type": "rect",
                        "width": [0.005, 0.38],
                        "height": 0.002,
                        "color": color,
                        "time": interval,
                        "y": 0.874,
                    }
                )
    return {"clips": clips, "layers": layers, "captions": captions}


def plan(r):
    if "product" in r:
        p = r["product"] = product_options(r["product"])
        size = r.setdefault("size", [720, 1280])
        if "music" not in r:
            r.setdefault("score", {})
        if not r.get("clips"):
            total = frames(number(r.setdefault("duration", 10), 2, 60, "时长"))
            bpm = score.options(r["score"])["bpm"] if r.get("score") is not False else 120
            auto = storyboard(p, total, bpm, size)
            r["clips"] = auto.pop("clips")
            for k, v in auto.items():
                r.setdefault(k, v)
        for clip in r["clips"]:
            if "view" in clip:
                clip["view"] = camera(clip["view"], len(p["rings"]))
                check(
                    clip.get("start", 0) == 0,
                    "生成镜头从 0 开始，裁切已生成片段时去掉 view",
                )
                clip.setdefault("volume", 0)
        check(any("view" in c for c in r["clips"]), "产品时间线需至少一个三维镜头")
    if r.get("score") is False:
        if r.get("music", {}).get("generated"):
            r.pop("music")
    elif "score" in r:
        check("music" not in r or r["music"].get("generated"), "请选择原创配乐或已有音乐")
        r["score"] = score.options(r["score"])
    width, height, total = media.timing(r)
    if "product" in r:
        check(
            total <= 1800 and len(r["clips"]) <= 60 and width * height <= 2073600,
            "三维作品最长 60 秒、60 镜，每帧最多 2073600 像素",
        )
    if r.get("score"):
        check(total <= 3600, "自动作曲一次最多 120 秒")
    return r


def render_view(path, size, count, models, product, view, phase):
    scene = turntable.Stage(models, product, view, size)

    def pixels():
        for frame in range(count):
            yield scene.draw(frame / max(1, count - 1)).tobytes()

    media.transcode(
        [
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{size[0]}x{size[1]}",
            "-framerate",
            "30",
            "-i",
            "pipe:0",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "13",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            path,
        ],
        pixels(),
        count,
        phase,
        path.parent,
    )


def generate(r, stage, folder, phase):
    """Never publish partial files. Translate final project references into staging paths."""
    width, height, total = media.timing(r)
    dest = stage / "创作"
    dest.mkdir()
    staged = {}

    def publish(name):
        key = (folder / dest.name / name).relative_to(media.HOME.parent).as_posix()
        staged[key] = dest / name
        return key

    if "product" in r:
        phase("构建三维模型", 4)
        settings = r["product"]
        models = [rings.model(spec) for spec in settings["rings"]]
        rings.save(models, dest)
        shots = [c for c in r["clips"] if "view" in c]
        expected = sum(frames(c["duration"]) for c in shots)
        done = 0
        for i, c in enumerate(shots, 1):
            count = frames(c["duration"])
            name = f"shot-{i:02d}.mp4"
            c["file"] = publish(name)

            def report(_, pct, i=i, done=done, count=count):
                phase(
                    f"三维渲染 {i}/{len(shots)}",
                    8 + int(59 * (done + count * max(0, pct - 10) / 79) / expected),
                )

            report("", 10)
            render_view(dest / name, (width, height), count, models, settings, c["view"], report)
            done += count
    if r.get("score"):
        phase("合成原创配乐", 69 if "product" in r else 6)
        cuts = list(accumulate(media.clip_length(c) for c in r.get("clips", [])))[:-1]
        score.synthesize(dest / "score.wav", r["score"], total, cuts)
        r["music"] = {
            "file": publish("score.wav"),
            "volume": r["score"]["volume"],
            "generated": True,
        }
    return staged
