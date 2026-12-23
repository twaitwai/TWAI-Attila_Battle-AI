"""twai_siegecover.py - CVF1 (owner 22.12., game test 20261222_022538): cover fire for an assault on a city or settlement.

Owner: "the missile units and the missile cavalry did not go forward to give cover fire; they follow the ladders and shoot
at the defenders in the city where the ladders attack". Cause: SGM1 counted an engine only once it stood at the wall (the
archers then had 180 m to walk and shot almost nothing), a marching unit in tower range got no target, and missile
cavalry had no cover rule at all. The owner rule of 21.12. stays: no engine on its way or at work, no missiles in tower range.

Walled city (hooks in twai_siege.SiegeAttack._other_groups, before SGM1 and before the riders):
1. Places: every engine job that has set off (CVF1_OFF_M nearer to its wall piece or gate) plus SGM1's working places.
   A place keeps its point and each unit its spot from the start of the engine to the fight on the wall. An engine that
   does not come nearer for CVF1_STALL_S (and is not at the wall) counts no more.
2. Follow: units walk to their spot, but stay CVF1_GAP_M farther from the wall than the engine they follow.
3. Fire: a defender on the wall or in the city in range, near the place first; none in melee with own men by order.
4. Missile cavalry (json role missile_cav, ammunition left, not the general) does the same after the foot, until the
   riders may go into the city (SCV1 then leads them as before).
Settlement without walls (hook in twai_village._attack): missile cavalry had no branch. It shoots what is in range and
follows the lead foot of its gap, but stays outside the houses. Missile foot has VIL4b there.
twai_exec.attack_order asks fire(): a cover fire rider shoots from where it stands (no detour, no charge).
Switch CVF1_ON. State sa._cvf1. Log "CVF1:". Never raises. CVF2 (twai_coverspot) chooses and moves the spot.
"""
import math

import twai_coverspot as COV   # CVF2: where a unit stands (switch COV.CVF2_ON)
import twai_siegemiss as SGM
import twai_stageslot as STS

CVF1_ON = True
CVF1_OFF_M = 12.0      # guessed: an engine this much nearer to its place than at first has set off
CVF1_STALL_S = 60      # guessed: no progress this long, not at the wall: no longer followed (TS1 holds are shorter)
CVF1_GAP_M = 45.0      # guessed: missiles stay this far behind the engine
CVF1_STEP_M = 10.0     # the engine distance in steps: no new move order every second
CVF1_SAME_M = 30.0     # two sightings this close are one place (wall pieces are 40 m apart)
CVF1_NEAR_M = 80.0     # defenders this close to the place come first
CVF1_MELEE_M = 12.0    # guessed: an own unit this close to the target: it is in melee
CVF1_RUN_M = 40.0      # farther behind than this: run
CVF1_KEEP_M = 40.0     # riders: evade an enemy this close (walls are farther away)
CVF1_OUT_M = 40.0      # village: riders stay this far outside the gap
LBL = "CVF1: "
NAME = "Cover fire"


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _p(u):
    return (u["x"], u["z"])


def mem(sa):
    m = getattr(sa, "_cvf1", None)
    if m is None:
        m = sa._cvf1 = {"tick": None, "n": 0, "places": {}, "spot": {}, "start": {}, "tgt": {}, "said": {}}
    return m


def _say(sa, m, uid, key, text):
    if m["said"].get(uid) != key:
        m["said"][uid] = key
        sa.tac.log(LBL + text)


def rng_of(tac, u):
    return (tac.db.get(u["type"]).get("missile") or {}).get("range") or u.get("range") or 0


def shooter(tac, u):
    """Missile cavalry with ammunition, not the general."""
    try:
        return (u.get("kind") == "cav" and not u.get("general") and not u.get("routing") and (u.get("ammo") or 0) > 0
                and tac.db.role_of(u) == "missile_cav" and rng_of(tac, u) > 0)
    except Exception:  # noqa
        return False


# ---------------------------------------------------------------- places
def _under_way(sa, st, m):
    """[(point, why, distance of the engine to it)] of engine jobs that have set off."""
    now, own, out = st["tick"], {u["id"]: u for u in sa.tac.own(st)}, []
    for uid in [k for k in m["start"] if k not in sa.jobs]:
        m["start"].pop(uid)
    for uid, j in sa.jobs.items():
        u = own.get(uid)
        if u is None or u.get("routing") or j.get("pos") is None or j.get("gallery"):
            continue
        p = tuple(j["pos"])
        if j.get("game"):     # LG1: the game AI leads it, the job's wall piece may be another one
            p = tuple(SGM._mod(sa).nearest_wall_point(sa.tac.city, _p(u)) or p)
        d = _d(_p(u), p)
        r = m["start"].get(uid)
        if r is None or r["k"] != j.get("k"):
            r = m["start"][uid] = {"k": j.get("k"), "d0": max(d, j.get("start_d") or 0.0), "best": d, "t": now}
        r["d0"] = max(r["d0"], d)
        if d <= r["best"] - 3.0:
            r["best"], r["t"] = d, now
        if d > SGM.SGM1_NEAR_M and (r["d0"] - d < CVF1_OFF_M or now - r["t"] > CVF1_STALL_S):
            continue
        out.append((p, "%s of %s to the %s" % (sa.kinds.get(uid) or "equipment", uid, j.get("what") or "wall"), d))
    return out


def places(sa, st, opened, mids):
    """{id: place} of this tick; a place keeps its point as long as something is seen there."""
    m, now = mem(sa), st["tick"]
    if m["tick"] == now:
        return m["places"]
    m["tick"] = now
    seen = _under_way(sa, st, m) + [(p, why, 0.0) for p, why in SGM.working(sa, st, opened, mids)]
    fresh = {}
    for p, why, d in seen:
        k = min(m["places"], key=lambda q: _d(m["places"][q]["pos"], p), default=None)
        if k is None or _d(m["places"][k]["pos"], p) > CVF1_SAME_M:
            m["n"] += 1
            k = m["n"]
            m["places"][k] = {"pos": tuple(p), "why": why, "born": sa.phase}
        m["places"][k]["t"] = now
        fresh[k] = min(fresh.get(k, 1e9), d)
    for k, d in fresh.items():
        m["places"][k]["eng"] = d
    for k in [k for k, v in m["places"].items() if now - v["t"] > SGM.SGM1_HOLD_S]:
        m["places"].pop(k)
    for uid in [x for x, s in m["spot"].items() if s["key"] not in m["places"]]:
        m["spot"].pop(uid)
    return m["places"]


# ---------------------------------------------------------------- one unit
def _goal(here, sp, place, eng):
    """The point nearest to the spot sp on the way from here that keeps CVF1_GAP_M behind the engine."""
    lim = math.ceil(eng / CVF1_STEP_M) * CVF1_STEP_M + CVF1_GAP_M if eng > SGM.SGM1_NEAR_M else 0.0
    if _d(sp, place) >= lim or eng <= SGM.SGM1_NEAR_M:
        return sp
    for i in range(20, 0, -1):
        q = (here[0] + (sp[0] - here[0]) * i / 20.0, here[1] + (sp[1] - here[1]) * i / 20.0)
        if _d(q, place) >= lim:
            return q
    return here


def _target(sa, st, u, sp, foes, rng, m):
    """The defender to shoot, or None: in range, near the place first, never one in melee with own men."""
    tac, c, here = sa.tac, sa.tac.city, _p(u)
    own = [(_p(a), tac.elevated(a) is True) for a in tac.own(st) if a["id"] != u["id"] and not a.get("routing")]
    tg = [e for e in foes if not e.get("routing") and e.get("visible") is not False and _d(_p(e), here) <= rng
          and (tac.elevated(e) is True or c.is_inside(e["x"], e["z"]) is True)
          and all(up != (tac.elevated(e) is True) or _d(a, _p(e)) > CVF1_MELEE_M for a, up in own)]   # crew below: no melee
    near = [e for e in tg if _d(_p(e), sp["place"]) <= CVF1_NEAR_M]
    if not near and _d(here, sp["pos"]) > SGM.SGM1_ARRIVED_M:
        return None     # on the way only defenders at the place stop it
    near, tg = __import__("twai_noequip").prefer(sa, sp, near, tg)   # NEQ1 (owner 22.12.): his missiles first
    old = next((e for e in near if e["id"] == m["tgt"].get(u["id"])), None)
    if COV.CVF2_ON and u.get("kind") == "cav":     # CVF2: a closer target beats a long shot
        close = [e for e in (near or tg) if _d(_p(e), here) <= COV.CVF2_LONG_K * rng]
        if close:
            near, tg = (close, tg) if near else (near, close)
            old = old if old in close else None
    e = old or min(near or tg, key=lambda f: _d(_p(f), sp["place"]), default=None)
    m["tgt"][u["id"]] = e["id"] if e else None
    return e


def order(sa, st, u, miss, stage, foes, opened, name="Missiles"):
    """One missile unit of the siege attack: (group, why), or None (no assault under way: SGM1 and STS1 go on)."""
    if not CVF1_ON or sa.phase not in ("assault", "breach", "city"):
        return None
    try:
        tac, m, uid = sa.tac, mem(sa), u["id"]
        pl = places(sa, st, opened, {x["id"] for x in miss})
        if not pl or u.get("ammo") == 0:
            m["spot"].pop(uid, None)
            return None
        rng, here, cav = rng_of(tac, u) or 120, _p(u), u.get("kind") == "cav"
        sp = m["spot"].get(uid)
        if sp is None:
            load = {}
            for o in m["spot"].values():
                load[o["key"]] = load.get(o["key"], 0) + 1
            k = min(pl, key=lambda q: (load.get(q, 0), _d(pl[q]["pos"], here), q))
            p, safe = SGM.spot_for(sa, pl[k]["pos"], rng, here, stage, [o["pos"] for o in m["spot"].values()],
                                   STS.gate_step(sa, [u], SGM.SGM1_SPOT_GAP_M, cav=cav))
            p, safe = COV.spot(sa, u, pl[k]["pos"], rng, stage, foes, [o["pos"] for o in m["spot"].values()],
                               STS.gate_step(sa, [u], SGM.SGM1_SPOT_GAP_M, cav=cav), p, safe)     # CVF2
            sp = m["spot"][uid] = {"key": k, "pos": p, "place": pl[k]["pos"]}
            _say(sa, m, uid, "spot%s" % k, "%s follows the %s, cover fire from (%.0f, %.0f)%s" % (
                uid, pl[k]["why"], p[0], p[1], "" if safe else " (in tower range)"))
        g = {"name": "%s %s" % (name, uid), "units": [uid]}
        e = _target(sa, st, u, sp, foes, rng, m)
        eng, q = COV.engine(sa, pl[sp["key"]]), None
        if COV.CVF2_ON:
            e, q = COV.adjust(sa, st, u, sp, rng, stage, foes, e, eng > SGM.SGM1_NEAR_M,
                              [o["pos"] for x, o in m["spot"].items() if x != uid],
                              STS.gate_step(sa, [u], SGM.SGM1_SPOT_GAP_M, cav=cav))
            m["tgt"][uid] = e["id"] if e else None
        if e is not None and q is None:
            _say(sa, m, uid, "fire%s" % sp["key"], "%s opens cover fire on %s (%.0f m)" % (uid, e["id"], _d(_p(e), here)))
            g.update(task="attack", target=e["id"], on_target_lost="halt")
            if cav:
                g["keep_range_m"] = CVF1_KEEP_M
            return g, "cover fire for the assault, shoots %s (CVF1)" % e["id"]
        q = q or _goal(here, sp["pos"], sp["place"], eng)
        g.update(task="move", to=list(q), shape="free", positions=[{"unit": uid, "x": q[0], "z": q[1]}],
                 face=list(sp["place"]), run=_d(here, q) > CVF1_RUN_M)
        if cav and COV.CVF2_ON:
            g["keep_range_m"] = CVF1_KEEP_M     # CVF2: evade a sally on the way and on the spot
        return g, "follows the %s to give cover fire (CVF1)" % pl[sp["key"]]["why"]
    except Exception as ex:  # noqa
        sa.tac.log(LBL + "error %r, the old order is used" % (ex,))
        return None


def riders(sa, st, miss, cav, stage, foes, opened, used, add):
    """Missile cavalry of the siege attack, after the missile foot and before the flank slots."""
    if not CVF1_ON:
        return
    try:
        import twai_siegecav as SCV
        sh = [u for u in cav if u["id"] not in used and shooter(sa.tac, u) and not SCV.burner(sa, u["id"])
              and sa.tac.city.is_inside(u["x"], u["z"]) is not True]
        for u in sh:
            o = order(sa, st, u, list(miss) + sh, stage, foes, opened, NAME)
            if o is not None:
                add(o[0], o[1])
    except Exception as ex:  # noqa
        sa.tac.log(LBL + "error %r (riders), the old orders go on" % (ex,))


# ---------------------------------------------------------------- executor, village
def fire(u, g, t):
    """twai_exec.attack_order: the order of a cover fire rider (shoots from its place), None = the normal code."""
    if not CVF1_ON or u.get("kind") != "cav" or NAME not in str((g or {}).get("name") or "") or not (u.get("ammo") or 0) > 0:
        return None
    return ("attack", t["id"], "fire")


def village(tac, s, m, out, used, u, g, us, k, foes, now, V):
    """twai_village._attack: missile cavalry of a gap g (foot us, k-th unit there). False = the old way (no order)."""
    if not CVF1_ON or not shooter(tac, u):
        return False
    try:
        uid, here, rng = u["id"], _p(u), rng_of(tac, u)
        own = [_p(a) for a in us]
        e = min([f for f in foes if not f.get("routing") and _d(_p(f), here) <= rng * 0.95
                 and all(_d(a, _p(f)) > CVF1_MELEE_M for a in own)], key=lambda f: _d(_p(f), here), default=None)
        name = "%s %s" % (NAME, uid)
        if e is not None:
            V._group(tac, s, out, used, uid, name, now, task="attack", target=e["id"], keep_range_m=CVF1_KEEP_M,
                     on_target_lost="halt")
            return True
        lead, _thr = V._lead(s, g, us, m)
        o = g["out"]
        far = V._stage_m(s, g["name"]) + (len(us) + k) * V.VIL1_STAGE_STEP_M      # before the go: behind the column
        if s["go"] and lead is not None:
            far = (lead["x"] - g["pt"][0]) * o[0] + (lead["z"] - g["pt"][1]) * o[1] + V.VIL4B_BACK_M
            far = max(CVF1_OUT_M, far) + k * V.VIL1_STAGE_STEP_M
        side = (30.0 + 15.0 * k) * (1 if k % 2 else -1)       # beside the column, not in it
        p = (g["pt"][0] + o[0] * far - o[1] * side, g["pt"][1] + o[1] * far + o[0] * side)
        V._group(tac, s, out, used, uid, name, now, task="move", to=list(p), face=list(g["pt"]),
                 run=_d(here, p) > 60.0, **V._pt(uid, p))
        return True
    except Exception as ex:  # noqa
        tac.log(LBL + "error %r (village)" % (ex,))
        return uid in used
