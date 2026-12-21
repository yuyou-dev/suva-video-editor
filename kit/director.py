"""Translate SUVA Video Editor jobs into VideoCreator tracks; only approved renders are served."""

import json
from pathlib import Path

from media import clip_length, frames
from studio import database, job, one, require


def review(j):
    r = json.loads(j["recipe"])
    result = json.loads(j["result"])
    duration = result["frames"]
    tracks = []

    def track(key, name, items):
        if items:
            tracks.append({"id": key, "label": name, "items": items})

    def item(label, start, end, text=""):
        return {"label": label, "from": start, "to": end, "text": text}

    clips = []
    sounds = []
    offset = 0
    sources = result["sources"]
    for index, c in enumerate(r.get("clips", [])):
        end = offset + clip_length(c)
        name = Path(c["file"]).name
        if "product" in r and c.get("view"):
            view = c["view"]
            label = r["product"]["rings"][view["ring"]]["label"]
            name = {
                "spin": label + " · 环绕",
                "detail": label + " · 微距",
                "group": "组合展示" if len(r["product"]["rings"]) > 1 else "全貌",
            }[view["kind"]]
        shot = item(name, offset, end)
        shot.update(start=c.get("start", 0), fit=c.get("fit", "contain"), hold=c.get("hold", 0))
        clips.append(shot)
        # 1.0.0 kept only the original resolved file name. Disambiguate by path suffix.
        linked = [m for m in sources if index in m.get("clip_indices", [])]
        if not linked:
            ref = Path(c["file"])
            linked = [
                m
                for m in sources
                if Path(m["file"]) == ref
                or (not ref.is_absolute() and Path(m["file"]).parts[-len(ref.parts) :] == ref.parts)
            ]
        if float(c.get("volume", 1)) and len(linked) == 1 and linked[0].get("audio"):
            sounds.append(item(name, offset, offset + frames(c["duration"])))
        offset = end
    track(
        "segments",
        "镜头" if clips else "背景",
        clips or [item(r.get("background", "#122746"), 0, duration)],
    )
    # Partition overlapping graphic layers into lanes without hiding any segment.
    layers = []
    for layer in r.get("layers", []):
        start, end = layer.get("time", [0, duration / 30])
        kind = layer.get("type", "text")
        it = item(
            {"text": "文字", "arc": "圆弧", "ellipse": "椭圆", "rect": "矩形"}.get(kind, kind),
            frames(start),
            frames(end),
            layer.get("text", ""),
        )
        layers.append(it)
    lanes = []
    for it in sorted(layers, key=lambda x: x["from"]):
        lane = next((row for row in lanes if row[-1]["to"] <= it["from"]), None)
        if lane is None:
            lane = []
            lanes.append(lane)
        lane.append(it)
    for n, lane in enumerate(lanes, 1):
        track("layer" + str(n), "图文 " + str(n), lane)
    track(
        "lines",
        "字幕",
        [item("字幕", frames(a), frames(b), t) for a, b, t in r.get("captions", [])],
    )
    track("sound", "原声", sounds)
    if r.get("music"):
        label = Path(r["music"]["file"]).name
        if r.get("score"):
            label = f"原创 · {r['score']['bpm']} BPM"
        track("music", "配乐", [item(label, 0, duration)])
    for i, e in enumerate(r.get("effects", []), 1):
        at = frames(e["at"])
        track(
            "effect" + str(i),
            "音效 " + str(i),
            [item(Path(e["file"]).name, at, at + frames(e["duration"]))],
        )
    for t in tracks:
        for number, part in enumerate(t["items"], 1):
            part["id"] = str(number)
    return {
        "duration": duration,
        "fps": 30,
        "tracks": tracks,
        "audio": bool(result["audio"]),
        "hasClips": bool(clips),
    }


def note_rows(db):
    return list(
        map(
            dict,
            db.execute("""SELECT n.id,n.task,n.frame,n.kind,n.text,n.status,n.reply,
        j.work,j.version,j.kind AS source_kind FROM notes n JOIN jobs j ON j.id=n.task
        WHERE n.status!='withdrawn' ORDER BY n.id"""),
        )
    )


def annotate(note_id, data):
    require(isinstance(data, dict), "批注格式有误")
    with database() as db:
        if note_id:
            status = data.get("status")
            note = one(db, "SELECT * FROM notes WHERE id=?", int(note_id))
            require(
                (note["status"], status) in [("done", "open"), ("open", "withdrawn")],
                "批注已变化，请刷新",
            )
            db.execute(
                "UPDATE notes SET status=?,reply=NULL WHERE id=?",
                (status, int(note_id)),
            )
        else:
            frame, kind, text = data.get("frame"), data.get("kind"), data.get("text")
            require(type(data.get("task")) is int, "缺少任务")
            j = job(db, data["task"])
            require(
                j["status"] == "done"
                and type(frame) is int
                and 0 <= frame < json.loads(j["result"])["frames"],
                "请选择有效帧",
            )
            require(
                kind in ("note", "edit", "render")
                and isinstance(text, str)
                and 0 < len(text.strip()) <= 3000,
                "请填写 1 到 3000 字的批注",
            )
            db.execute(
                "INSERT INTO notes(task,frame,kind,text,status) VALUES(?,?,?,?,'open')",
                (j["id"], frame, kind, text.strip()),
            )
        return note_rows(db)
