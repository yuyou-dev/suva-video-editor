"""One SQLite journal shared by the assistant and the local director desk."""

import contextlib
import json
import os
import re
import shutil
import sqlite3
import stat
import sys
import tempfile
import time
from pathlib import Path

import media
from platform_support import HOME, RECEIPT, RUNTIME, alive

DB = HOME / "studio.sqlite"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


@contextlib.contextmanager
def database():
    for suffix in ("", "-journal", "-wal", "-shm"):
        path = Path(str(DB) + suffix)
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "记录路径异常")
    with contextlib.closing(sqlite3.connect(DB, timeout=10)) as db:
        db.row_factory = sqlite3.Row
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db


def initialize():
    with database() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS works (name TEXT PRIMARY KEY, selected INTEGER, touched INTEGER)"
        )
        db.execute("""CREATE TABLE IF NOT EXISTS jobs (
          id INTEGER PRIMARY KEY, work TEXT, kind TEXT, request TEXT, base INTEGER, version INTEGER,
          status TEXT, stage TEXT, progress INTEGER, error TEXT, pid INTEGER, created INTEGER,
          recipe TEXT, result TEXT, events TEXT)""")

        db.execute("""CREATE TABLE IF NOT EXISTS notes (
          id INTEGER PRIMARY KEY, task INTEGER NOT NULL,frame INTEGER NOT NULL,
          kind TEXT,text TEXT,status TEXT,reply TEXT)""")


def one(db, sql, *args):
    row = db.execute(sql, args).fetchone()
    require(row, "找不到对应作品、任务或版本")
    return dict(row)


def job(db, i):
    return one(db, "SELECT * FROM jobs WHERE id=?", i)


def version(db, name, v):
    return one(
        db,
        "SELECT * FROM jobs WHERE work=? AND version=? AND status='done' AND kind!='export'",
        name,
        int(v),
    )


def update(db, i, **values):
    if "stage" in values:
        events = json.loads(job(db, i)["events"])
        if events[-1][1] != values["stage"]:
            events.append([time.time(), values["stage"]])
            values["events"] = dump(events)
    db.execute(
        "UPDATE jobs SET " + ",".join(k + "=?" for k in values) + " WHERE id=?",
        (*values.values(), i),
    )


def recover(db):
    for row in db.execute("SELECT * FROM jobs WHERE status='running'").fetchall():
        if not alive(row["pid"]):
            update(
                db,
                row["id"],
                status="failed",
                error="处理在「" + row["stage"] + "」时中断",
                pid=None,
            )


def selected(db, name=None):
    if name is None:
        return one(db, "SELECT * FROM works ORDER BY touched DESC LIMIT 1")
    return one(db, "SELECT * FROM works WHERE name=?", name)


def choose(db, name, v):
    version(db, name, v)
    db.execute(
        "UPDATE works SET selected=?, touched=? WHERE name=?",
        (int(v), time.time_ns(), name),
    )


def begin(kind, name, request, base=None):
    require(
        kind in ("new", "edit", "export") and name.strip() and request.strip(),
        "需提供操作、作品和需求",
    )
    with database() as db:
        recover(db)
        if kind == "new":
            require(
                not db.execute("SELECT 1 FROM works WHERE name=?", (name,)).fetchone(),
                "已有同名作品，请续作或另取名",
            )
            db.execute("INSERT INTO works VALUES (?,NULL,0)", (name,))
            require(base is None, "新作品没有来源版本")
        else:
            work = selected(db, None if name == "-" else name)
            name = work["name"]
            base = int(base or work["selected"] or 0)
            version(db, name, base)
        v = (
            base
            if kind == "export"
            else db.execute(
                "SELECT coalesce(max(version),0)+1 FROM jobs WHERE work=?", (name,)
            ).fetchone()[0]
        )
        now = time.time()
        i = db.execute(
            """INSERT INTO jobs(work,kind,request,base,version,status,stage,progress,created,events)
          VALUES(?,?,?,?,?,'waiting','编排中',0,?,?)""",
            (name, kind, request, base, v, now, dump([[now, "编排中"]])),
        ).lastrowid
        return job(db, i)


def output(i):
    folder = HOME / f"任务-{int(i):04d}"
    require(not folder.is_symlink() and not folder.is_junction(), "作品目录异常")
    return folder


def asset(i, name):
    require(
        name in ("preview.mp4", "export.mp4", "captions.srt", "check.jpg", "timeline.json"),
        "未知文件",
    )
    p = output(i) / name
    require(
        p.is_file() and not p.is_symlink() and p.stat().st_nlink == 1,
        "产物缺失或路径异常",
    )
    return p


def snapshot(public=False):
    with database() as db:
        recover(db)
        works = list(map(dict, db.execute("SELECT * FROM works ORDER BY touched DESC")))
        jobs = list(
            map(
                dict,
                db.execute(
                    "SELECT id,work,kind,request,base,version,status,stage,progress,error,created,result,events FROM jobs ORDER BY id DESC"
                ),
            )
        )
        for j in jobs:
            j["events"] = json.loads(j["events"])
            result = json.loads(j.pop("result") or "{}")
            if public and j["error"]:
                j["error"] = re.sub(r"(?:[A-Za-z]:)?[\\/][^\n]+", "（本地文件）", j["error"])
            if result:
                j["files"] = []
                for n in result["files"]:
                    try:
                        asset(j["id"], n)
                        j["files"].append(n)
                    except (ValueError, OSError):
                        j.setdefault("missing", []).append(n)
                if result["files"][0] not in j["files"]:
                    j["files"] = []
                    j["error"] = "视频文件缺失，在对话中说“重新导出这个版本”可从工程恢复。"
                j["seconds"] = result["seconds"]
                j["size"] = result["size"]
                for key in ("models", "score"):
                    if key in result:
                        j[key] = result[key]
                if not public:
                    j["dir"] = str(HOME / f"任务-{j['id']:04d}")
        from director import note_rows

        notes = note_rows(db)
        return {
            "notes": notes,
            "current": works[0] if works and works[0]["touched"] else None,
            "works": works,
            "jobs": jobs,
        }


def desk():
    try:
        import desk

        return desk.launch()
    except Exception as e:  # noqa: BLE001 - Preview availability must never block a render.
        print("工作台暂不可用，可用 desk 重试。", str(e), file=sys.stderr)


def run(i):
    with database() as db:
        recover(db)
        j = job(db, i)
        require(j["status"] in ("waiting", "failed"), "任务已完成或正在执行")
        update(
            db,
            i,
            status="running",
            pid=os.getpid(),
            stage="准备工程",
            error=None,
            progress=1,
        )

    def phase(stage, pct):
        with database() as db:
            update(db, i, stage=stage, progress=max(pct, job(db, i)["progress"]))

    try:
        folder = output(i)
        exporting = j["kind"] == "export"
        if exporting:
            with database() as db:
                source = version(db, j["work"], j["base"])
            recipe = json.loads(source["recipe"])
        else:
            raw = sys.stdin.read().strip() if not sys.stdin.isatty() else ""
            recipe = json.loads(raw or j["recipe"] or "null")
            require(isinstance(recipe, dict), "需要时间线 JSON")
        with database() as db:
            update(db, i, recipe=dump(recipe))
        require(not os.path.lexists(folder), "任务目录已经存在，保留原件")
        with tempfile.TemporaryDirectory(dir=HOME, prefix=f".render-{i}-") as tmp:
            stage = Path(tmp)
            if exporting:
                phase("核对来源版本", 5)
                original = json.loads(source["result"])
                meta = original["sources"]
                try:
                    for n in ("preview.mp4", "captions.srt"):
                        if n in original["files"]:
                            path = asset(source["id"], n)
                            target = stage / ("export.mp4" if n.endswith("mp4") else n)
                            shutil.copyfile(path, target)
                            require(
                                media.sha(target) == original["hashes"][n],
                                "来源文件已变化",
                            )
                except (ValueError, FileNotFoundError):
                    phase("从工程恢复", 5)
                    meta = media.render(recipe, stage, phase)
                    require(
                        [m["sha256"] for m in meta] == [m["sha256"] for m in original["sources"]],
                        "原片与工程摘要不同，已停止恢复",
                    )
                    (stage / "preview.mp4").replace(stage / "export.mp4")
            elif "product" in recipe or "score" in recipe:
                import creation

                creation.plan(recipe)
                staged = creation.generate(recipe, stage, folder, phase)
                start = 72 if "product" in recipe else 12

                def assemble(label, pct):
                    phase(
                        "剪辑与混音" if label == "正在渲染" else label,
                        start + int((90 - start) * pct / 90),
                    )

                meta = media.render(recipe, stage, assemble, staged)
            else:
                meta = media.render(recipe, stage, phase)
            (stage / "timeline.json").write_text(json.dumps(recipe, ensure_ascii=False, indent=2))
            movie = "export.mp4" if exporting else "preview.mp4"
            result = media.verify(stage / movie, recipe, phase)
            result.update(
                sources=meta,
                files=[
                    n
                    for n in [movie, "captions.srt", "check.jpg", "timeline.json"]
                    if (stage / n).exists()
                ],
            )
            result["hashes"] = {n: media.sha(stage / n) for n in result["files"]}
            if (stage / "创作").is_dir():
                result["generated"] = {
                    f.name: media.sha(f) for f in sorted((stage / "创作").iterdir())
                }
            if "product" in recipe:
                result["models"] = len(recipe["product"]["rings"])
            if recipe.get("score"):
                result["score"] = recipe["score"]
            require(not os.path.lexists(folder), "任务目录出现冲突，保留原件")
            stage.rename(folder)
        with database() as db:
            update(
                db,
                i,
                status="done",
                pid=None,
                stage="已导出" if exporting else "已完成",
                progress=100,
                recipe=dump(recipe),
                result=dump(result),
            )
            if not exporting:
                choose(db, j["work"], j["version"])
        return dict(id=i, work=j["work"], version=j["version"], dir=str(folder), **result)
    except BaseException as e:
        with database() as db:
            update(db, i, status="failed", pid=None, error=str(e)[:600] or "任务中断")
        raise


def project_context():
    docs = HOME / "docs"
    knowledge = docs / "knowledge"
    require(
        not docs.is_symlink()
        and not knowledge.is_symlink()
        and not (docs / "playbooks").is_symlink(),
        "知识库目录异常",
    )

    def read(name):
        path = knowledge / name
        require(path.is_file() and not path.is_symlink(), "请核对知识库文件 " + name)
        return path.read_text()

    return {
        "instructions": read("README.md"),
        "taste": read("taste.md"),
        "benchmarks": json.loads(read("benchmarks.json")),
        "ledger": [json.loads(line) for line in read("ledger.jsonl").splitlines() if line.strip()],
        "playbooks": sorted(
            f.name for f in (docs / "playbooks").glob("*.md") if f.is_file() and not f.is_symlink()
        ),
    }


def main():
    try:
        cmd, *args = sys.argv[1:]
        if cmd in ("doctor", "check-code"):
            import creation
            import desk as server

            require(callable(server.launch), "工作台模块缺失")
            receipt = RECEIPT
            for name, h in receipt["program"].items():
                file = HOME / name
                require(
                    file.parent == HOME and not file.is_symlink() and media.sha(file) == h,
                    "程序文件异常 " + name,
                )
            if cmd == "check-code":
                return
            root = HOME.parent
            for skill, expected in receipt["skills"].items():
                path = root / ".agents/skills" / skill / "SKILL.md"
                require(
                    not path.is_symlink() and media.sha(path) == expected,
                    "项目技能校验失败 " + skill,
                )
            require(
                receipt["entry"].encode() in (root / "AGENTS.md").read_bytes(),
                "缺少项目入口",
            )
            for name, h in json.loads((RUNTIME / ".ready").read_bytes()).items():
                path = RUNTIME / name
                require(
                    path.resolve().is_relative_to(RUNTIME) and media.sha(path) == h,
                    "运行库校验失败 " + name,
                )
            require(media.sha(media.FF) == receipt["engine"], "FFmpeg 校验失败")
            for bold in (False, True):
                require(media.font(48, bold).getmask("中文").getbbox(), "中文字体加载失败")
            check_plan = creation.plan({"product": {}, "duration": 3})
            require(media.timing(check_plan)[2] == 90, "三维镜头规划异常")
            require(
                creation.rings.model(check_plan["product"]["rings"][0])[0][1].size,
                "建模异常",
            )
            context = project_context()
            require(
                len(context["playbooks"]) >= 4
                and (HOME / "素材").is_dir()
                and (HOME / "docs/knowledge/preflight-validation.md").is_file(),
                "手册或素材目录缺失",
            )
            initialize()
            with database() as db:
                require(
                    db.execute("PRAGMA quick_check").fetchone()[0] == "ok",
                    "工程记录检查失败",
                )
            print(
                dump(
                    {
                        "version": receipt["version"],
                        "program": len(receipt["program"]),
                        "engine": "FFmpeg 7.1",
                        "creation": {
                            "renderer": "CPU",
                            "models": list(creation.rings.STYLES),
                            "scores": list(creation.score.TEMPOS),
                        },
                        "skills": sorted(receipt["skills"]),
                        "platform": receipt["target"],
                        "knowledge": True,
                        "playbooks": context["playbooks"],
                        "database": "ok",
                    }
                )
            )
            return
        initialize()
        if cmd == "serve":
            from desk import serve

            return serve()
        if cmd == "begin":
            out = begin(*args)
            out["desk"] = desk()
        elif cmd == "context":
            out = project_context()
        elif cmd == "desk":
            out = desk()
        elif cmd == "status":
            out = snapshot()
        elif cmd == "plan":
            import creation

            out = creation.plan(json.load(sys.stdin))
        elif cmd == "run":
            out = run(int(args[0]))
        elif cmd == "inspect":
            out = [media.probe(media.source(a)) for a in args]
        else:
            with database() as db:
                recover(db)
                if cmd == "reply":
                    number, reply = args
                    require(
                        reply.strip()
                        and db.execute(
                            "UPDATE notes SET status='done',reply=? WHERE id=? AND status='open'",
                            (reply, int(number)),
                        ).rowcount
                        == 1,
                        "批注不可回复",
                    )
                    out = one(db, "SELECT * FROM notes WHERE id=?", number)
                elif cmd == "select":
                    choose(db, *args)
                    out = selected(db)
                elif cmd == "show":
                    w = selected(db, args[0] if args else None)
                    out = json.loads(
                        version(db, w["name"], args[1] if len(args) > 1 else w["selected"])[
                            "recipe"
                        ]
                    )
                elif cmd == "job":
                    out = job(db, int(args[0]))
                    for k in ("recipe", "result", "events"):
                        out[k] = json.loads(out[k] or "null")
                elif cmd == "fail":
                    i, reason = args
                    require(job(db, i)["status"] == "waiting", "只能终止编排中的任务")
                    update(db, i, status="failed", error=reason)
                    out = job(db, i)
                else:
                    raise ValueError("请读 GUIDE.md")
        print(dump(out))
    except (ValueError, KeyError, OSError, sqlite3.Error, RuntimeError, TypeError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
