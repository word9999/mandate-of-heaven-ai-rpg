"""관직 임명과 해임.

- 공식 관직(office)과 실제 권한은 따로 본다. 1단계 데이터 구조만 먼저 만들고,
  승진·강등 판단과 지휘권은 4단계에서 붙인다.
- 모든 임명은 world.appointments에 '누가, 무슨 자리에, 누가 임명했고, 정식인지'를 남긴다.
"""

from data.offices import OFFICES, office_title
from data.regions import REGIONS


ONE_SEAT = ("taesu", "guksang", "hanamyun", "sambo", "hyeonryeong")  # 한 고을에 한 사람뿐인 자리


def _where_label(where):
    if where in REGIONS:
        r = REGIONS[where]
        return f"{r['province']} {r['name']}"
    if where in ("천하", "중앙", "궁중"):
        return ""
    return where


def appoint(world, cid, pos, where, appointer="조정", legal=None, note="", quiet=False, title=None):
    if pos not in OFFICES:
        raise ValueError(f"없는 관직: {pos}")
    ch = world.characters[cid]
    if ch.get("office"):
        dismiss(world, cid, "다른 자리로 옮김", quiet=True)
    if pos in ONE_SEAT and where in REGIONS:
        # 한 고을에 하나뿐인 자리: 새 사람이 오면 앞 사람(게임이 지어낸 장관 등)은 물러난다
        for c in list(world.characters.values()):
            o = c.get("office") or {}
            if c["id"] != cid and c["alive"] and o.get("pos") == pos and o.get("where") == where:
                dismiss(world, c["id"], "후임이 와서 물러남", quiet=True)
    off = {
        "pos": pos, "where": where, "where_label": _where_label(where),
        "appointer": appointer, "legal": legal or OFFICES[pos]["legal"],
        "since": world.date, "note": note,
    }
    if title:
        off["title"] = title
    elif pos == "sambo" and where in REGIONS:
        off["title"] = REGIONS[where]["name"]
    ch["office"] = off
    world.appointments.append(dict(off, cid=cid, until=None))
    if not quiet:
        world.log_event("appointment", [cid], [f"{{p:{cid}|이/가}} {office_title(off)}에 올랐다"],
                        cause=f"임명: {appointer}", region=where if where in REGIONS else None)
    return off


def dismiss(world, cid, reason, quiet=False):
    ch = world.characters[cid]
    off = ch.get("office")
    if not off:
        return
    for a in reversed(world.appointments):
        if a["cid"] == cid and a["until"] is None:
            a["until"] = world.date
            a["end_reason"] = reason
            break
    ch["office"] = None
    if not quiet:
        world.log_event("dismissal", [cid], [f"{{p:{cid}|이/가}} {office_title(off)}에서 물러났다 ({reason})"])


def holder(world, pos, where=None):
    for ch in world.characters.values():
        off = ch.get("office")
        if ch["alive"] and off and off["pos"] == pos and (where is None or off["where"] == where):
            return ch
    return None


def title_of(ch):
    return office_title(ch.get("office"))
