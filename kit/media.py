"""30 fps timelines. FFmpeg handles real footage, Pillow draws transparent animated layers."""

import hashlib
import math
import re
import subprocess
import tempfile
import threading
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont
from platform_support import FF, FONT, HOME

CMD = [FF, "-hide_banner", "-nostdin", "-xerror"]
FPS = 30


def sha(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
        return h.hexdigest()


def check(cond, msg):
    if not cond:
        raise ValueError(msg)


def local(p):
    return [
        "-protocol_whitelist",
        "file",
        "-format_whitelist",
        "mov,matroska,webm,avi,wav,mp3,flac,aac,ogg,image2,png_pipe,jpeg_pipe",
        "-i",
        str(p),
    ]


def probe(p):
    check(p.is_file(), "找不到素材 " + p.name)
    r = subprocess.run([*CMD, *local(p)], stderr=subprocess.PIPE, timeout=60, check=False)
    log = r.stderr.decode(errors="replace")
    v = re.search(r"Video: ([^\n]+)", log)
    a = re.search(r"Audio: ([^\n]+)", log)
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    check(v or a, "素材无法读取 " + p.name)
    duration = int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]) if d else None
    rotation = re.search(r"rotation of ([-\d.]+)", log)
    return {
        "file": str(p),
        "duration": duration,
        "video": v[1] if v else None,
        "audio": a[1] if a else None,
        "rotation": float(rotation[1]) if rotation else 0,
    }


def frames(t):
    return round(float(t) * FPS)


def clip_length(c):
    live = frames(c["duration"])
    hold = frames(c.get("hold", 0))
    check(live > 0 and hold >= 0, "镜头至少一帧，定格时间不能是负数")
    return live + hold


def timing(r):
    w, h = r.get("size", [1280, 720])
    check(
        all(type(x) is int and 64 <= x <= 4096 and x % 2 == 0 for x in [w, h]),
        "画幅需为 64 到 4096 的偶数",
    )
    clips = r.get("clips", [])
    lengths = [clip_length(c) for c in clips] if clips else [frames(r["duration"])]
    check(min(lengths) > 0, "每段至少一帧")
    if clips and "duration" in r:
        check(sum(lengths) == frames(r["duration"]), "镜头总长与目标不一致")
    return w, h, sum(lengths)


def stamp(t):
    s, ms = divmod(round(t * 1000), 1000)
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02},{ms:03}"


def subtitles(r, stage, total):
    last = 0
    rows = []
    for i, c in enumerate(r.get("captions", []), 1):
        a, b, text = c
        check(
            last <= a < b <= total + 0.00001
            and text.strip()
            and "\n\n" not in text
            and stamp(a) != stamp(b),
            "请核对字幕时段或文字",
        )
        rows.append(f"{i}\n{stamp(a)} --> {stamp(b)}\n{text}\n\n")
        last = b
    if rows:
        (stage / "captions.srt").write_text("".join(rows), encoding="utf8")


@lru_cache(maxsize=100)
def font(size, bold):
    face = ImageFont.truetype(str(FONT), size)
    face.set_variation_by_axes([700 if bold else 400])
    return face


def color(s):
    return ImageColor.getrgb(s)[:3]


def draw(r, w, h, n, transparent, total):
    bg = (0, 0, 0, 0) if transparent else (*color(r.get("background", "#122746")), 255)
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    t = n / FPS
    for layer in r.get("layers", []):
        start, end = layer.get("time", [0, total])
        check(0 <= start < end <= total + 0.0001, "图层时间超出片长")
        if not start <= t < end:
            continue
        u = (t - start) / (end - start)
        if layer.get("ease", True):
            u = u * u * (3 - 2 * u)

        def val(k, default, layer=layer, u=u):
            v = layer.get(k, default)
            return v[0] + u * (v[1] - v[0]) if isinstance(v, list) else v

        x, y = val("x", 0.5) * w, val("y", 0.5) * h
        fill = color(layer.get("color", "#ffffff"))
        kind = layer.get("type", "text")
        if kind == "text":
            f = font(max(1, round(val("size", 0.12) * h)), layer.get("bold", True))
            text = layer["text"]
            sw = int(layer.get("stroke", 0))
            left, top, right, b = d.multiline_textbbox(
                (0, 0), text, font=f, align="center", stroke_width=sw
            )
            d.multiline_text(
                (x - (left + right) / 2, y - (top + b) / 2),
                text,
                font=f,
                fill=fill,
                align="center",
                stroke_width=sw,
                stroke_fill=layer.get("outline", "#111827"),
            )
        else:
            a, b = val("width", 0.2) * w / 2, val("height", 0.2) * h / 2
            box = (x - a, y - b, x + a, y + b)
            if kind == "rect":
                d.rounded_rectangle(box, radius=val("radius", 0), fill=fill)
            elif kind == "ellipse":
                d.ellipse(box, fill=fill)
            elif kind == "arc":
                if val("angle", 360) > 0:
                    d.arc(box, -90, val("angle", 360) - 90, fill=fill, width=int(val("stroke", 6)))
            else:
                raise ValueError("未知图形 " + kind)
    return im.tobytes()


def transcode(args, images, total, phase, stage):
    with (
        tempfile.TemporaryFile(dir=stage) as log,
        subprocess.Popen(
            [*CMD, "-v", "error", "-progress", "pipe:1", *args],
            stdin=subprocess.PIPE if images else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=log,
        ) as proc,
    ):
        counts = []
        errors = []

        def watch():
            for line in proc.stdout:
                if line.startswith(b"frame="):
                    counts.append(int(line.split(b"=")[1]))
                    try:
                        phase("正在渲染", min(89, 10 + int(79 * counts[-1] / total)))
                    except Exception as exc:  # noqa: BLE001 - Keep draining the encoder pipe on a journal failure.
                        errors.append(exc)

        th = threading.Thread(target=watch)
        th.start()
        try:
            if images:
                for pixels in images:
                    proc.stdin.write(pixels)
                proc.stdin.close()
        except BrokenPipeError:
            pass
        except BaseException:
            proc.kill()
            raise
        finally:
            if images and not proc.stdin.closed:
                try:
                    proc.stdin.close()
                except BrokenPipeError:
                    pass
            proc.wait()
            th.join()
        log.seek(0)
        check(not proc.returncode, "编码失败 " + log.read().decode(errors="replace")[-440:])
        if errors:
            raise RuntimeError("进度记录异常") from errors[0]
        check(
            counts and counts[-1] == total,
            f"输出帧数不符，期望 {total} 帧，实际 {counts[-1] if counts else 0} 帧",
        )


def source(file):
    p = Path(file).expanduser()
    return (HOME.parent / p).resolve()


def render(r, stage, phase, staged=None):
    phase("核对素材与时间线", 4)
    w, h, total = timing(r)
    subtitles(r, stage, total / FPS)
    inputs = []
    graph = []
    sources = {}

    def add(file):
        path = staged[file] if staged and file in staged else source(file)
        if path not in sources:
            sources[path] = dict(**probe(path), sha256=sha(path))
            if staged and file in staged:
                sources[path]["file"] = str(HOME.parent / file)
        return path, sources[path]

    clips = r.get("clips", [])
    has_audio = False
    clip_sounds = []
    for i, c in enumerate(clips):
        p, m = add(c["file"])
        m.setdefault("clip_indices", []).append(i)
        check(m["video"], "需要视频素材")
        d = frames(c["duration"]) / FPS
        start = float(c.get("start", 0))
        span = clip_length(c)
        freeze = span - frames(d)
        if p.suffix.lower() in (".jpg", ".jpeg", ".png") and not m["duration"]:
            check(start == 0, "静态图片从零开始")
            inputs += ["-loop", "1", "-framerate", "30", "-t", str(d), *local(p)]
        else:
            check(
                start >= 0 and m["duration"] and start + d <= m["duration"] + 0.045,
                "镜头超出素材范围 " + p.name,
            )
            inputs += ["-ss", str(start), "-t", str(d), *local(p)]
        fit = c.get("fit", "contain")
        check(fit in ("cover", "contain"), "未知画面适配方式")
        anchor = float(c.get("anchor", 0.5))
        check(0 <= anchor <= 1, "裁切位置需要在画面内")
        resize = f"scale={w}:{h}:force_original_aspect_ratio="
        resize += (
            f"increase,crop={w}:{h}:(iw-ow)*{anchor}:(ih-oh)*{anchor}"
            if fit == "cover"
            else f"decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
        )
        graph.append(
            f"[{i}:v:0]setpts=PTS-STARTPTS,fps=30,{resize},setsar=1,format=yuv420p,tpad=stop_mode=clone:stop={freeze + 3},trim=end_frame={span},setpts=N/30/TB[v{i}]"
        )
        gain = float(c.get("volume", 1))
        if m["audio"] and gain:
            has_audio = True
            sound = f"[{i}:a:0]aresample=48000:async=1:first_pts=0,aformat=channel_layouts=stereo,volume={gain},apad"
        else:
            sound = "anullsrc=r=48000:cl=stereo"
        clip_sounds.append(f"{sound},atrim=end_sample={span * 1600},asetpts=N/SR/TB[a{i}]")
    if clips and has_audio:
        graph.extend(clip_sounds)
        graph.append(
            "".join(f"[v{i}][a{i}]" for i in range(len(clips)))
            + f"concat=n={len(clips)}:v=1:a=1[concatv][sound]"
        )
    elif clips:
        graph.append(
            "".join(f"[v{i}]" for i in range(len(clips)))
            + f"concat=n={len(clips)}:v=1:a=0[concatv]"
        )
    if clips:
        # concat rounds segment durations to microseconds. Restore frame indices before
        # overlay so a few microseconds of drift can't drop the final graphic and frame.
        graph.append("[concatv]settb=1/30,setpts=N[base]")
    idx = len(clips)
    images = None
    if not clips or r.get("layers"):
        inputs += [
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{w}x{h}",
            "-framerate",
            "30",
            "-i",
            "pipe:0",
        ]
        images = (draw(r, w, h, n, bool(clips), total / FPS) for n in range(total))
        graph.append(
            (f"[base][{idx}:v]overlay=shortest=1" if clips else f"[{idx}:v]format=yuv420p")
            + "[out]"
        )
        idx += 1
        video = "[out]"
    else:
        video = "[base]"
    audio = "[sound]" if has_audio else None
    if "music" in r:
        music = r["music"]
        p, m = add(music["file"])
        check(m["audio"], "配乐缺少音轨")
        inputs += ["-stream_loop", "-1", "-t", str(total / FPS), *local(p)]
        graph.append(
            f"[{idx}:a:0]aresample=48000,aformat=channel_layouts=stereo,volume={float(music.get('volume', 0.25))},atrim=end_sample={total * 1600}[music]"
        )
        if audio:
            graph.append("[sound][music]amix=inputs=2:duration=first:normalize=0[mix]")
        audio = "[mix]" if audio else "[music]"
        idx += 1
    for i, e in enumerate(r.get("effects", [])):
        path, info = add(e["file"])
        at = frames(e["at"])
        offset = float(e.get("start", 0))
        length = frames(e["duration"])
        check(
            info["audio"]
            and info["duration"]
            and offset >= 0
            and offset + length / FPS <= info["duration"] + 0.045
            and length > 0
            and 0 <= at < at + length <= total,
            "请核对音效文件与起止位置",
        )
        inputs += ["-ss", str(offset), "-t", str(length / FPS), *local(path)]
        graph.append(
            f"[{idx}:a:0]aresample=48000,aformat=channel_layouts=stereo,asetpts=N/SR/TB,volume={float(e.get('volume', 0.4))},adelay={at * 1600}S:all=1,apad,atrim=end_sample={total * 1600}[fx{i}]"
        )
        if audio:
            graph.append(f"{audio}[fx{i}]amix=inputs=2:duration=longest:normalize=0[sum{i}]")
            audio = f"[sum{i}]"
        else:
            audio = f"[fx{i}]"
        idx += 1
    args = inputs + ["-filter_complex", ";".join(graph), "-map", video]
    if audio:
        args += ["-map", audio, "-c:a", "aac", "-b:a", "192k"]
    args += [
        "-c:v",
        "libx264",
        "-crf",
        "17",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-r",
        "30",
        "-movflags",
        "+faststart",
        "-t",
        str(total / FPS),
        stage / "preview.mp4",
    ]
    phase("正在渲染", 10)
    transcode(args, images, total, phase, stage)
    for p, m in sources.items():
        check(sha(p) == m["sha256"], "素材在渲染期间发生变化")
    check(bool(probe(stage / "preview.mp4")["audio"]) == bool(audio), "音轨数量不符")
    return list(sources.values())


def verify(movie, r, phase):
    phase("完整解码与核对", 91)
    w, h, total = timing(r)
    info = probe(movie)
    check(
        info["video"]
        and "h264" in info["video"]
        and f"{w}x{h}" in info["video"]
        and abs(info["duration"] - total / FPS) < 0.05,
        "导出规格异常",
    )
    run = subprocess.run(
        [
            *CMD,
            "-v",
            "error",
            *local(movie),
            "-map",
            "0:v",
            "-map",
            "0:a?",
            "-progress",
            "pipe:1",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        check=False,
    )
    counts = re.findall(rb"frame=\s*(\d+)", run.stdout)
    check(
        run.returncode == 0 and not run.stderr and counts and int(counts[-1]) == total,
        "完整解码失败或帧数偏差",
    )
    phase("提取关键画面", 97)
    points = {0, total // 2, total - 1}
    cut = 0
    for c in r.get("clips", []):
        points.add(cut + frames(c["duration"]) // 2)
        cut += clip_length(c)
    points = sorted(points)
    cols = min(3, len(points))
    thumb = Image.new("RGB", (320 * cols, 200 * math.ceil(len(points) / cols)), "#101625")
    for i, n in enumerate(points):
        data = subprocess.check_output(
            [
                *CMD,
                "-v",
                "error",
                "-ss",
                str(n / FPS),
                *local(movie),
                "-frames:v",
                "1",
                "-vf",
                "scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2",
                "-pix_fmt",
                "rgb24",
                "-f",
                "rawvideo",
                "-",
            ]
        )
        x, y = i % cols * 320, i // cols * 200
        thumb.paste(Image.frombytes("RGB", (320, 180), data), (x, y))
        ImageDraw.Draw(thumb).text((x + 8, y + 182), f"{n / FPS:.2f}s", fill="white")
    thumb.save(movie.parent / "check.jpg", quality=91)
    return {"seconds": total / FPS, "frames": total, "size": [w, h], "audio": info["audio"]}
