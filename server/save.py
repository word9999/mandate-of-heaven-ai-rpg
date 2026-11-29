"""저장과 불러오기 (SQLite).

슬롯 하나 = 파일 하나 (saves/<슬롯>.db).
인물, 외모, 관계, 지역, 사건, 연대기, 난수 상태까지 모두 저장해서 같은 세계로 복원한다.
"""

import datetime
import json
import os
import sqlite3

from engine.world import World

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAVE_DIR = os.path.join(BASE, "saves")
SLOTS = ["auto", "1", "2", "3", "4", "5"]

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE characters (id INTEGER PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE appearances (character_id INTEGER PRIMARY KEY REFERENCES characters(id), data TEXT NOT NULL);
CREATE TABLE relationships (src INTEGER NOT NULL, dst INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY (src, dst));
CREATE TABLE regions (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE events (id INTEGER PRIMARY KEY, date INTEGER NOT NULL, type TEXT NOT NULL, data TEXT NOT NULL);
CREATE INDEX events_date ON events(date);
CREATE TABLE chronicle (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL);
"""


def _char_dir():
    return os.path.join(SAVE_DIR, "chars")


def _path(slot):
    # 인물마다 파일 하나: "char:<인물 번호>" → saves/chars/<번호>.db (늘 그 인물의 마지막 모습)
    if slot.startswith("char:"):
        gid = slot[5:]
        if not gid.isdigit():
            raise ValueError("잘못된 인물")
        return os.path.join(_char_dir(), f"{gid}.db")
    if slot not in SLOTS:
        raise ValueError("잘못된 저장 슬롯")
    return os.path.join(SAVE_DIR, f"{slot}.db")


def game_id(world):
    """이 인물(이 세계)의 번호. 세계의 씨앗값을 쓴다 — 같은 인물의 예전 저장을 불러와도 같은 파일로 이어진다."""
    return str(world.flags.setdefault("game_id", str(world.seed)))


def autosave(game):
    """자동 저장: 지금 인물의 파일에 덮어쓴다 (다른 인물의 저장은 건드리지 않는다)."""
    if game.world is None:
        return
    save_game(game, "char:" + game_id(game.world))


def _import_old():
    """인물별 저장이 생기기 전의 저장(auto, 1~5)을 인물 목록에 복사해 넣는다. 원본은 건드리지 않는다.
    같은 인물(같은 세계)이 여러 칸에 있으면 가장 나중에 저장한 것을 쓴다."""
    import shutil
    best = {}
    for slot in SLOTS:
        path = _path(slot)
        if not os.path.exists(path):
            continue
        try:
            con = sqlite3.connect(path)
            rows = dict(con.execute("SELECT key, value FROM meta WHERE key IN ('world', 'summary')").fetchall())
            con.close()
            world, summ = json.loads(rows["world"]), json.loads(rows["summary"])
        except (sqlite3.Error, KeyError, TypeError, ValueError):
            continue
        gid = str((world.get("flags") or {}).get("game_id") or world["seed"])
        if gid.isdigit() and (gid not in best or summ.get("saved_at", "") > best[gid][1]):
            best[gid] = (path, summ.get("saved_at", ""))
    for gid, (path, _) in best.items():
        dst = os.path.join(_char_dir(), f"{gid}.db")
        if not os.path.exists(dst):
            os.makedirs(_char_dir(), exist_ok=True)
            shutil.copyfile(path, dst)


def list_characters():
    """내 인물들 — 마지막으로 한 순서대로."""
    out = []
    d = _char_dir()
    if not os.path.isdir(d):
        _import_old()
    if not os.path.isdir(d):
        return out
    for fn in os.listdir(d):
        if not fn.endswith(".db"):
            continue
        info = {"slot": "char:" + fn[:-3], "gid": fn[:-3]}
        try:
            con = sqlite3.connect(os.path.join(d, fn))
            row = con.execute("SELECT value FROM meta WHERE key='summary'").fetchone()
            con.close()
            info.update(json.loads(row[0]))
        except (sqlite3.Error, TypeError):
            info["broken"] = True
        out.append(info)
    out.sort(key=lambda x: x.get("saved_at", ""), reverse=True)
    return out


def delete_save(slot):
    """저장을 완전히 지운다 (인물 'char:<번호>' 또는 칸 '1'~'5'). 되돌릴 수 없다 — 화면에서 한 번 더 묻는다."""
    path = _path(str(slot))
    if not os.path.exists(path):
        raise ValueError("이미 없는 저장이에요.")
    os.remove(path)
    for extra in (path + ".tmp", path + "-journal"):
        if os.path.exists(extra):
            os.remove(extra)


def _j(x):
    return json.dumps(x, ensure_ascii=False)


def save_game(game, slot):
    w = game.world
    if w is None:
        raise ValueError("저장할 게임이 없어요.")
    final = _path(slot)
    os.makedirs(os.path.dirname(final), exist_ok=True)
    game_id(w)
    tmp = final + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    try:
        con.executescript(SCHEMA)
        p = w.player
        from engine import calendar
        from data.regions import region_label
        meta = {
            "world": w.scalars(),
            "current": game.current,
            "summary": {
                "name": p["name"], "date": calendar.format_date(w.date, False),
                "location": region_label(p["location"]) if p.get("location") else "",
                "phase": w.phase,
                "age": w.age_of(p["id"]),
                "family": p.get("family_type", ""),
                "saved_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            },
            "version": 1,
        }
        con.executemany("INSERT INTO meta VALUES (?, ?)", [(k, _j(v)) for k, v in meta.items()])
        for cid, ch in w.characters.items():
            body = dict(ch)
            app = body.pop("appearance", {})
            con.execute("INSERT INTO characters VALUES (?, ?)", (cid, _j(body)))
            con.execute("INSERT INTO appearances VALUES (?, ?)", (cid, _j(app)))
        for key, r in w.relationships.items():
            a, b = key.split(">")
            con.execute("INSERT INTO relationships VALUES (?, ?, ?)", (int(a), int(b), _j(r)))
        for rid, r in w.regions.items():
            con.execute("INSERT INTO regions VALUES (?, ?)", (rid, _j(r)))
        for ev in w.events:
            con.execute("INSERT INTO events VALUES (?, ?, ?, ?)", (ev["id"], ev["date"], ev["type"], _j(ev)))
        for c in w.chronicle:
            con.execute("INSERT INTO chronicle (data) VALUES (?)", (_j(c),))
        con.commit()
    finally:
        con.close()
    os.replace(tmp, final)


def load_game(game, slot):
    path = _path(slot)
    if not os.path.exists(path):
        raise ValueError("그 슬롯에는 저장된 게임이 없어요.")
    con = sqlite3.connect(path)
    try:
        meta = {k: json.loads(v) for k, v in con.execute("SELECT key, value FROM meta")}
        w = World(seed=meta["world"]["seed"])
        w.load_scalars(meta["world"])
        w.characters = {}
        apps = {cid: json.loads(d) for cid, d in con.execute("SELECT character_id, data FROM appearances")}
        for cid, d in con.execute("SELECT id, data FROM characters"):
            ch = json.loads(d)
            ch["appearance"] = apps.get(cid, {})
            w.characters[cid] = ch
        w.relationships = {f"{a}>{b}": json.loads(d) for a, b, d in con.execute("SELECT src, dst, data FROM relationships")}
        w.regions = {rid: json.loads(d) for rid, d in con.execute("SELECT id, data FROM regions")}
        # 예전 저장 파일에 없는 고을(3단계에서 늘어난 군·국)을 채워 넣는다
        import copy
        from data.regions import REGIONS
        for rid, r in REGIONS.items():
            if rid not in w.regions:
                w.regions[rid] = copy.deepcopy(r)
            else:
                w.regions[rid]["neighbors"] = dict(r["neighbors"])
        w.events = [json.loads(d) for (d,) in con.execute("SELECT data FROM events ORDER BY id")]
        w.chronicle = [json.loads(d) for (d,) in con.execute("SELECT data FROM chronicle ORDER BY id")]
    finally:
        con.close()
    game.world = w
    game.current = meta["current"]
    game.notice = ""


def list_saves():
    out = []
    for slot in SLOTS:
        path = _path(slot)
        info = {"slot": slot, "empty": True}
        if os.path.exists(path):
            try:
                con = sqlite3.connect(path)
                row = con.execute("SELECT value FROM meta WHERE key='summary'").fetchone()
                con.close()
                info.update(json.loads(row[0]))
                info["empty"] = False
            except sqlite3.Error:
                info["broken"] = True
        out.append(info)
    return out
