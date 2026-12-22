"""twai_towerkeep.py - TKH1 (owner game tests 20261221_154232 and _162317): a unit that holds its own tower is not sent
to another one.

Finding: A1.3 and A1.4 stood narrow (about 7 m) at their own towers. Their take-over had not been recognised, so they
counted as free foot and update_follow made them followers of ANOTHER docked tower; their towers stayed behind. TW1 had
the exclusion already (XB1, _carriers), update_follow and LATE1s had none. RM1 adopt_holder gives the job back only to a
unit whose own take-over timed out.

Rule, siege attack, phases assault, breach and city, no gate open: a melee foot unit that holds a live, not docked
vehicle (tower, ladder, engine or ram: the crew twai_siege.crew_at sees, narrow and near it) or is taking one over is no
follower of another vehicle. It gets the job for its own vehicle (the job of the old crew, else a free wall piece, a ram
the closed gate without a ram). A new holder waits TKH1_HOLD_S first (a unit passing by is no crew), halted. A docked,
dead (SE1) or gallery vehicle frees its unit as before; missile units still drop towers and ladders (MSC1). A unit
TWAI has already taken off its equipment (no_equip: refused, lost or dropped, e.g. SE1) is free as before, so a job
that fails is not handed out again. (The units of the two game tests had no such decision.)

Hooks: twai_siege.SiegeAttack.step after the take-over orders (step), twai_late._join (blocked). Switch TKH1_ON. State
sa._tkh1. Log "TKH1:". Never raises.
"""
import math

TKH1_ON = True
TKH1_HOLD_S = 3        # guessed: this long at the vehicle before it counts as its crew
LBL = "TKH1: "
_KINDS = ("tower", "ladder", "engine", "ram")


def _mem(sa):
    return sa.__dict__.setdefault("_tkh1", {"seen": {}})


def _sg():
    return __import__("twai_siege")


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def live(sa, st, i, v):
    """True: vehicle i is a tower, ladder, engine or ram that is not docked, not dead and outside the city."""
    kind = (getattr(sa, "veh_kind", None) or {}).get(i)
    if kind not in _KINDS:
        return False
    p, c = (v["x"], v["z"]), sa.tac.city
    dead = ((getattr(sa, "se1", None) or {}).get("dead") or {}).get(i)
    if dead is not None and _d(dead, p) <= _sg().ATT_VEH_CREW_M:
        return False
    if c is not None and c.is_inside(p[0], p[1]) is True:
        return False
    crew = sa.veh_crew.get(i)
    j = sa.jobs.get(crew) or (getattr(sa, "veh_job", None) or {}).get(i)
    if kind != "ram":
        if j is not None and (j.get("docked") or j.get("k") in (getattr(sa, "docked", None) or {})):
            return False
        d35 = _sg().dock_dist(c, p[0], p[1]) if c is not None else None
        if d35 is not None and d35 <= _sg().ATT_DOCKED_D35_M:
            return False
    return True


def holders(sa, st):
    """{uid: vehicle i} of the melee foot units that hold a live vehicle now (none that is off its equipment)."""
    veh = st.get("vehicles") or {}
    if not veh:
        return {}
    import twai_misscrew as MC
    tac, c = sa.tac, sa.tac.city
    own = {u["id"]: u for u in tac.own(st) if u.get("kind") in ("inf", "ranged")}
    out = {}
    for i, v in sorted(veh.items()):
        if not live(sa, st, i, v):
            continue
        uid = sa.crew_at(own, (v["x"], v["z"]), None, veh, i)
        u = own.get(uid) if uid else None
        if u is None or uid in out or u.get("routing") or not MC.melee(tac, u) or uid in sa.no_equip:
            continue
        if (c is not None and c.is_inside(u["x"], u["z"]) is True) or tac.elevated(u) is True:
            continue
        if uid in (getattr(tac, "hands_off", None) or ()) or (sa.burn and uid in sa.burn.get("units", ())):
            continue
        out[uid] = i
    return out


def blocked(sa, st, uid):
    """True: uid may not become a follower (it holds a live vehicle or takes one over). Never raises."""
    if not TKH1_ON:
        return False
    try:
        r = (getattr(sa, "reocc", None) or {}).get(uid)
        if r is not None and r.get("i") in (st.get("vehicles") or {}):
            return True
        return uid in holders(sa, st)
    except Exception:  # noqa
        return False


def _piece(sa, st, u, i):
    """(piece k, pos) for the vehicle of u: the old crew's wall piece while nobody else has it, else a free dock."""
    taken = {j.get("k") for uid, j in sa.jobs.items() if uid != u["id"] and j.get("what") == "wall piece"}
    taken |= set(getattr(sa, "docked", None) or {})
    old = (getattr(sa, "veh_job", None) or {}).get(i)
    if old and old.get("what") == "wall piece" and old.get("k") not in taken:
        return old["k"], tuple(old["pos"])
    free = [(p, f) for p, f in (getattr(sa, "sector", None) or {}).get("docks") or [] if p["k"] not in taken]
    if not free:
        return None
    pick = __import__("twai_towerorder").pick(sa, st, u, free)
    p, _f = pick or min(free, key=lambda pf: _d((u["x"], u["z"]), pf[1]))
    return p["k"], tuple(p["pos"])


def _gate(sa, st, u, i):
    """(gate k, pos) for the ram of u: its old gate or the sector gate, closed and without another ram crew."""
    old = (getattr(sa, "veh_job", None) or {}).get(i)
    k = old.get("k") if old and old.get("what") == "gate" else (sa.sector or {}).get("gate", {}).get("k")
    g = next((x for x in sa.tac.city.gates if x.get("k") == k), None)
    if g is None or sa.gate_open(st, g):
        return None
    for uid, j in sa.jobs.items():
        if uid != u["id"] and j.get("what") == "gate" and j.get("k") == k and uid in sa.veh_crew.values():
            return None
    return k, tuple(g["pos"])


def _give(sa, st, u, i):
    """The job for its own vehicle. True: u has it now."""
    uid, now, kind = u["id"], st["tick"], sa.veh_kind.get(i)
    spot = _gate(sa, st, u, i) if kind == "ram" else _piece(sa, st, u, i)
    if spot is None:
        return False
    k, pos = spot
    for x, c in list(sa.veh_crew.items()):
        if c == uid and x != i:
            sa.veh_crew.pop(x)
    sa.veh_crew[i] = uid
    sa.veh_free.pop(i, None)
    sa.kinds[uid] = kind
    sa.no_reocc.discard(uid)
    sa.follow.pop(uid, None)
    sa.jobs[uid] = {"what": "gate" if kind == "ram" else "wall piece", "k": k, "pos": pos, "since": now,
                    "start_d": _d((u["x"], u["z"]), pos)}
    __import__("twai_recrewdock").took_over(sa, uid, i, now)    # RCD1: not a deployment crew
    sa.tac.log(LBL + "%s holds its %s (vehicle %d): it takes it to %s %d and follows no other vehicle" % (
        uid, kind, i, "gate" if kind == "ram" else "wall piece", k))
    return True


def step(sa, st, rest, add):
    """After the take-over orders: the holders among rest leave it (job now, or a halt while the hold time runs).
    Returns the rest for the followers, galleries and the others. Never raises."""
    if not TKH1_ON or getattr(sa, "phase", None) not in ("assault", "breach", "city") or getattr(sa, "open_gates", None):
        return rest
    try:
        m, now = _mem(sa), st["tick"]
        h = holders(sa, st)
        for uid in list(m["seen"]):
            if h.get(uid) != m["seen"][uid][0]:
                m["seen"].pop(uid)
        by = {u["id"]: u for u in rest}
        out = set()
        for uid, i in h.items():
            u = by.get(uid)
            if u is None or uid in sa.jobs or uid in sa.reocc or sa.climbing(u):
                continue
            t0 = m["seen"].setdefault(uid, (i, now))[1]
            if now - t0 < TKH1_HOLD_S:
                out.add(uid)
                add({"name": "Carrier %s" % uid, "units": [uid], "task": "halt", "pure": True},
                    "stays at its vehicle %d (TKH1)" % i)
                continue
            if not _give(sa, st, u, i):
                continue
            out.add(uid)
            sa._carrier_group(u, add, sa.tac.city)
        return [u for u in rest if u["id"] not in out]
    except Exception as ex:  # noqa
        try:
            sa.tac.log(LBL + "error %r" % (ex,))
        except Exception:  # noqa
            pass
        return rest
