"""twai_wallgap.py - ABR1 (owner 23.12.2026): siege attack, artillery breaks a second way in, a hole in the wall is a way in.

Owner: "artillery shall shoot at the gate or at a wall that is damaged already (no ladder or tower there then), on the same
side of the city as the nearest gate." All units can walk through a hole. "Sound walls may be destroyed when there is no
siege equipment and the gate is broken already, to win a second entrance."
Known so far: health of gates and towers only; the artillery shot the main gate, then the towers.

1. walls(): the breakable wall pieces within ABR1_SIDE_M of the sector gate that face the same way. Their numbers go to the
   bridge (twai_wall_watch.txt, section ABR1 of twai_battle4f.lua, WSH1 numbers); it compares each spot and answers with
   b= lines under the map number. A piece without an answer is never used.
2. gaps(): a broken piece becomes one more entry of city.gates (a copy of the city model, name "Wall gap <k>"): gate_open,
   GQ1 (one unit after another), the riders and the general use it like a broken gate. Broken from the start: as SOG1, it
   counts when no tower or ladder is on its way any more.
3. job(), called where the artillery got its gate order: own men at the gate (ram, NEQ1 pair, riders): a damaged piece, else
   the towers there. Gate closed and free: gate or damaged piece, whichever has less health left. A gate open and no hole
   yet: a damaged piece; without any siege equipment left a sound one too, ABR1_NEAR_M to ABR1_FAR_M from the gate.
   All artillery shoots the same piece. No damage in ABR1_IDLE_S within range: never again at a wall with this unit type.
4. docks(): no tower or ladder within ABR1_KEEP_M of a hole or of the piece the artillery takes.
Log "ABR1:". Never raises."""
import copy
import math
import os

from twai_unitq import dist_pt as _d
from twai_unitq import xz_pos as _p

ABR1_ON = True
ABR1_SIDE_M = 250.0       # chosen: wall pieces this near to the gate, on its side
ABR1_FACE = 0.5           # chosen: at most 60 degrees between both outer sides
ABR1_MAX = 40             # pieces the bridge reads (as BAR1 a few per tick)
ABR1_DAMAGED = 0.97       # chosen: less health than this is damaged
ABR1_NEAR_M, ABR1_FAR_M = 50.0, 180.0     # chosen: a sound piece for the second entrance, distance to the gate
ABR1_KEEP_M = 30.0        # chosen: towers, ladders and own men keep this far from the piece
ABR1_GATE_M = 45.0        # chosen: own men this near to the gate are in the artillery's way
ABR1_IDLE_S = 150         # chosen: about four volleys
ABR1_LOST = 0.2           # a piece that had less than this and is not listed any more is broken
ABR1_OUT_M = 25.0         # the point in front of the hole
FILE = "twai_wall_watch.txt"
LBL = "ABR1: "


def _mem(sa):
    m = getattr(sa, "_abr1", None)
    if m is None:
        m = sa._abr1 = {"walls": None, "sent": False, "asks": 0, "gaps": {}, "first": {}, "last": {}, "k": None, "t": {}, "bad": set(), "err": False,
                        "said": set()}
    return m


def _err(sa, ex, where):
    m = _mem(sa)
    if not m["err"]:
        m["err"] = True
        sa.tac.log(LBL + "error in %s %r, the old orders go on" % (where, ex))


def _say(sa, key, text):
    m = _mem(sa)
    if key not in m["said"]:
        m["said"].add(key)
        sa.tac.log(LBL + text)


def walls(sa):
    """The breakable wall pieces on the side of the sector gate, the nearest first."""
    import twai_siege as S
    c, gp = sa.tac.city, tuple(sa.sector["gate"]["pos"])
    n = S.wall_normal_out(c, gp)
    out = []
    for p in getattr(c, "pieces", None) or []:
        if p.get("cat") != "fort_wall" or p.get("k") is None or _d(p["pos"], gp) > ABR1_SIDE_M:
            continue
        q = S.wall_normal_out(c, p["pos"])
        if not (n and q and n[0] * q[0] + n[1] * q[1] >= ABR1_FACE):
            continue
        x, z = p["pos"]
        if c.is_inside(x + ABR1_OUT_M * q[0], z + ABR1_OUT_M * q[1]) is True or c.is_inside(x - 20.0 * q[0], z - 20.0 * q[1]) is False \
                or any(o is not p and o.get("cat") == "fort_wall" and _d(o["pos"], p["pos"]) < 2.0 for o in c.pieces):
            continue      # corners: several pieces on one spot, no clear way through
        out.append(p)
    return sorted(out, key=lambda p: _d(p["pos"], gp))[:ABR1_MAX]


def _ask(sa, ps):
    """Tells the bridge which pieces to read: wall=<map number>,<game number>,<x>,<z>."""
    import twai_paths
    import twai_wallshift as WS
    if WS.WSH1_ON and not WS.sure(sa.tac) and _mem(sa)["asks"] < 120:
        return False                        # the sample of the game's list is not there yet
    g = getattr(sa.tac, "game_dir", None) or twai_paths.game_dir()
    if not g:
        return True
    path = os.path.join(g, FILE)
    with open(path + ".tmp", "w", encoding="ascii") as f:
        f.write("".join("wall=%d,%d,%.1f,%.1f\n" % (p["k"], WS.game_k(sa.tac, p["k"]), p["pos"][0], p["pos"][1]) for p in ps) + "end\n")
    os.replace(path + ".tmp", path)
    return True


def _health(st, k):
    return ((st.get("buildings") or {}).get(k) or {}).get("health")


def _gap(sa, p):
    """The gate entry of a broken piece."""
    import twai_siege as S
    c, pos = sa.tac.city, (float(p["pos"][0]), float(p["pos"][1]))
    near = min(c.gates, key=lambda g: _d(g["pos"], pos))
    n = S.wall_normal_out(c, pos) or S.wall_normal_out(c, near["pos"]) or (0.0, 1.0)
    via = [tuple(q) for q in ((near.get("route") or {}).get("via") or [])]
    ins = (pos[0] - 20.0 * n[0], pos[1] - 20.0 * n[1])
    while via and _d(via[0], c.plaza) > _d(ins, c.plaza):      # not back to the gate first
        via.pop(0)
    pts = [pos, ins] + via + [tuple(c.plaza)]
    return dict(near, name="Wall gap %d" % p["k"], k=p["k"], pos=pos, map=p.get("map", near.get("map")), gap=True,
                outside=(round(pos[0] + ABR1_OUT_M * n[0]), round(pos[1] + ABR1_OUT_M * n[1])),
                route={"m": int(sum(_d(a, b) for a, b in zip(pts, pts[1:]))), "via": pts[1:-1]})


def update(sa, st, foot):
    """Hook in SiegeAttack.step before the open gates are read: asks the bridge once, new holes become ways in."""
    if not ABR1_ON:
        return
    m = _mem(sa)
    try:
        if m["walls"] is None:
            m["walls"] = walls(sa)
        if m["walls"] and not m["sent"]:
            m["asks"] += 1
            m["sent"] = _ask(sa, m["walls"])
        import twai_startgate as SOG
        for p in m["walls"]:
            k = p["k"]
            if k in m["gaps"]:
                continue
            h = _health(st, k)
            if h is None:
                if not (k in (st.get("buildings") or {}) and m["last"].get(k, 1.0) <= ABR1_LOST):
                    continue
                h = 0.0
            m["first"].setdefault(k, h)
            m["last"][k] = h
            if h > sys_open():
                continue
            start = m["first"][k] <= sys_open()
            m.setdefault("t0", st["tick"])
            if start and st["tick"] - m["t0"] < SOG.SOG1_MAX_S and any(SOG._under_way(sa, u, st["tick"]) for u in foot):
                _say(sa, ("start", k), "wall piece %d is broken from the start, it counts as open when no tower or ladder is on its way" % k)
                continue
            g = m["gaps"][k] = _gap(sa, p)
            c = copy.copy(sa.tac.city)      # the model is cached: a hole belongs to this battle only
            c.gates = list(c.gates) + [g]
            sa.tac.city = c
            st.setdefault("buildings", {}).setdefault(k, {})["health"] = 0.0
            sa.tac.log(LBL + "hole in the wall at piece %d (%.0f, %.0f)%s: one more way in" % (
                k, g["pos"][0], g["pos"][1], ", broken from the start" if start else ""))
        for k in m["gaps"]:                 # a broken piece stays broken, listed or not
            st.setdefault("buildings", {}).setdefault(k, {})["health"] = 0.0
    except Exception as ex:  # noqa
        _err(sa, ex, "update")


def sys_open():
    import twai_siege as S
    return S.ATT_GATE_OPEN_HEALTH


def _artillery(sa, st):
    return [u for u in sa.tac.own(st) if sa.tac.eff_role(u) == "artillery" and (u.get("men") or 0) > 0 and not u.get("routing")
            and u.get("ammo") != 0]


def docks(sa, st, free):
    """Free docking pieces without those at a hole or at the piece the artillery takes (kept when nothing else is left)."""
    m = getattr(sa, "_abr1", None)
    if not ABR1_ON or not m or not m["walls"]:
        return free
    try:
        no = [p["pos"] for p in m["walls"] if p["k"] in m["gaps"] or (m["last"].get(p["k"]) or 1.0) <= sys_open()]
        soft = [p["pos"] for p in m["walls"] if m["last"].get(p["k"], 1.0) < ABR1_DAMAGED or p["k"] == m["k"]] if _artillery(sa, st) else []
        a = [f for f in free if all(_d(f[0]["pos"], q) > ABR1_KEEP_M for q in no)]
        b = [f for f in a if all(_d(f[0]["pos"], q) > ABR1_KEEP_M for q in soft)]
        return b or a
    except Exception as ex:  # noqa
        _err(sa, ex, "docks")
        return free


def _can(sa, u):
    """The unit's stones can damage buildings (unknown: yes), and it was no failure before."""
    import twai_artillery as A
    import twai_siege as S
    p = A.proj_table().get((S.ammo_table().get(u["type"]) or {}).get("d") or "")
    return u["type"] not in _mem(sa)["bad"] and not (p and len(p) > 5 and not p[5])


def _pick(sa, st, gate, opened, us):
    """(wall piece or None, own men are at the gate)."""
    m, gp = _mem(sa), tuple(gate["pos"])
    own = [u for u in sa.tac.own(st) if u["id"] not in us and (u.get("men") or 0) > 0 and not u.get("routing")]
    busy = any(_d(_p(u), gp) <= ABR1_GATE_M for u in own)
    if m["gaps"]:
        return None, busy
    posts = [tuple(j["pos"]) for j in sa.jobs.values() if j.get("pos")] + [tuple(d["pos"]) for d in sa.docked.values() if d.get("pos")]
    ok = [p for p in m["walls"] if _health(st, p["k"]) is not None and _health(st, p["k"]) > sys_open()
          and all(_d(q, p["pos"]) > ABR1_KEEP_M for q in posts) and all(_d(_p(u), p["pos"]) > ABR1_KEEP_M for u in own)]
    dmg = [p for p in ok if _health(st, p["k"]) < ABR1_DAMAGED]
    best = min(dmg, key=lambda p: (_health(st, p["k"]), _d(p["pos"], gp)), default=None)
    if not opened:
        gh = _health(st, gate["k"])
        return (best if best and (busy or _health(st, best["k"]) < (1.0 if gh is None else gh)) else None), busy
    if best is None:
        import twai_cityatt as CA
        if not CA.equipment_left(sa, st):
            old = next((p for p in ok if p["k"] == m["k"]), None)
            art = [_p(u) for u in sa.tac.own(st) if u["id"] in us]
            far = [p for p in ok if ABR1_NEAR_M <= _d(p["pos"], gp) <= ABR1_FAR_M]
            best = old or min(far, key=lambda p: min([_d(a, p["pos"]) for a in art] or [0.0]), default=None)
    return best, busy


def job(sa, st, u, gate, opened, foes, arty):
    """(group, why) for one artillery unit, or None: the old rule (main gate, towers, enemies outside)."""
    m = getattr(sa, "_abr1", None)
    if not ABR1_ON or not m or not m["walls"]:
        return None
    try:
        now = st["tick"]
        can = _can(sa, u)
        p, busy = _pick(sa, st, gate, opened, {x["id"] for x in _artillery(sa, st)}) if can or not opened else (None, False)
        if p is None or not can:
            if busy and not opened and arty is not None:
                _say(sa, "busy", "own men at %s: the artillery takes the towers there" % gate["name"])
                return arty.siege_job(sa, st, u, gate, [gate], foes)
            return None
        k, h = p["k"], _health(st, p["k"])
        if m["k"] != k:
            m["k"] = k
            sa.tac.log(LBL + "artillery shoots wall piece %d at (%.0f, %.0f), health %.2f: %s" % (
                k, p["pos"][0], p["pos"][1], h, "own men are at %s" % gate["name"] if busy and not opened else
                "less left than %s" % gate["name"] if not opened else "a second way in"))
        import twai_artillery as A
        t = m["t"].get(u["id"])
        if t is None or t["k"] != k or h < t["h"] - 0.002 or _d(_p(u), p["pos"]) > A.ranges(sa.tac, u)[0] or u.get("moving"):
            m["t"][u["id"]] = {"k": k, "h": h, "t": now}
        elif now - t["t"] >= ABR1_IDLE_S:
            m["bad"].add(u["type"])
            sa.tac.log(LBL + "%s did no damage to wall piece %d in %d s: no walls for %s any more" % (u["id"], k, ABR1_IDLE_S, u["type"]))
            return None
        return ({"name": "Artillery %s" % u["id"], "units": [u["id"]], "task": "assault", "building": k,
                 "building_pos": list(p["pos"]), "run": False}, "artillery shoots the wall (piece %d)" % k)
    except Exception as ex:  # noqa
        _err(sa, ex, "job")
        return None
