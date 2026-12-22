"""twai_missram.py - MRM1 (owner 22.12., game test 20261222_022538): no melee foot left for the ram, a missile unit takes it.

Finding: A1.6 (missile) was the ram's crew and MSC1 made it drop the ram while all four melee units had towers. The gate
stayed shut and the eight riders were useless outside.

Rule (holds): a ram exists (vehicle kind ram, live), its gate is neither broken nor open, more than one mounted own unit
is alive and not routing (riders, chariots, elephants; the general does NOT count) and no free melee foot unit is left.
Free is judged like the take-over candidates of update_vehicles (no tower, ladder or ram job, no crew, no taker, no
follower; TW1 walkers are free), and a free melee unit that a tower or ladder without a melee crew still needs is not
free for the ram.

Then exactly one missile foot unit is the ram crew, sticky (never artillery, the general or a routing unit):
- the missile unit that holds the ram keeps it (MSC1 skips it);
- a ram without a crew gets one by the take-over of update_vehicles, only after it found no melee candidate (take):
  with a shield first, then the highest armour, then the nearest.
It is treated as ram crew foot for the whole siege step (split, after), with fire at will and skirmish off. It sets off
with the towers while TS1 holds them (hold). It rams on despite losses: only routing, death, a lost ram or a failed
take-over end it, then the same rule picks again. Every take-over crew of a ram (melee too) gets its gate order at once
(took_over). After the gate is broken or open it drops the ram and steps aside of the gate, then it is a missile unit
again. While it fights in front of the gate the nearest free rider helps (enemies outside the walls only).

Hooks: twai_siege.SiegeAttack.step (split, after), _carrier_group (hold), update_vehicles (take, took_over),
twai_misscrew.step and twai_ramkeep.crew_able (keeps), twai_missloose.step (keeps). Switch MRM1_ON. State sa._mrm1.
Log "MRM1:". Never raises.
"""
import math

MRM1_ON = True
MRM1_MOUNTED_MIN = 2       # owner: "more than one mounted unit"
MRM1_ASIDE_OUT_M = 20.0    # guessed: the spot beside the gate, this far out from it
MRM1_ASIDE_SIDE_M = 35.0   # guessed: ... and this far to the side of the passage
MRM1_ASIDE_MAX_S = 30      # guessed: after this long the step aside is over, arrived or not
MRM1_AT_M = 8.0            # guessed: arrived at the spot
MRM1_HELP_M = 150.0        # owner: "about 150 m"
MRM1_MELEE_M = 25.0        # as RM_CONTACT_M: an enemy this close to the fighting crew is in the melee
MRM1_GATE_M = 60.0         # guessed: "in front of the gate"
MRM1_CHASE_M = 60.0        # guessed: the rider lets the enemy go when it is this far from the crew
LBL = "MRM1: "


def _mem(sa):
    return sa.__dict__.setdefault("_mrm1", {"crew": None, "failed": set(), "aside": None, "help": None, "wait": False,
                                           "err": False, "now": 0})


def _sg():
    return __import__("twai_siege")


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _p(u):
    return (u["x"], u["z"])


def _fail(sa, ex, what):
    try:
        m = _mem(sa)
        if not m["err"]:
            m["err"] = True
            sa.tac.log(LBL + "error %r (%s)" % (ex, what))
    except Exception:  # noqa
        pass


def keeps(sa, uid):
    """True: uid is the missile ram crew of MRM1 (on the ram or on the way to it)."""
    if not MRM1_ON:
        return False
    cr = (getattr(sa, "_mrm1", None) or {}).get("crew")
    return bool(cr) and cr["uid"] == uid


def _gone(u):
    return u is None or u.get("routing") or (u.get("men") or 0) <= 0


def _inside(sa, u):
    c = sa.tac.city
    return (c is not None and c.is_inside(u["x"], u["z"]) is True) or sa.tac.elevated(u) is True


def mounted(sa, st):
    """Own riders, chariots and elephants that are alive and not routing, without the general."""
    from twai_tactics import is_cav
    out = []
    for u in sa.tac.own(st):
        if _gone(u) or sa.tac.is_general(u):
            continue
        r = sa.tac.eff_role(u)
        if u.get("kind") == "cav" or is_cav(r) or r in ("elephant", "chariot"):
            out.append(u)
    return out


def gate_of(sa, st, i):
    """The gate of ram i: that of its job or of the old crew's job, else the gate of the attacked sector."""
    cid = sa.veh_crew.get(i)
    j = sa.jobs.get(cid) if cid else None
    if not j or j.get("what") != "gate":
        j = (getattr(sa, "veh_job", None) or {}).get(i)
    k = j.get("k") if j and j.get("what") == "gate" else ((sa.sector or {}).get("gate") or {}).get("k")
    return next((g for g in sa.tac.city.gates if g.get("k") == k), None)


def _closed(sa, st, g):
    return g is not None and not sa.gate_broken(st, g) and not sa.gate_open(st, g)


def ram_live(sa, st, i):
    v = (st.get("vehicles") or {}).get(i)
    return v is not None and sa.veh_kind.get(i) == "ram" and __import__("twai_towerkeep").live(sa, st, i, v)


def free_melee(sa, st):
    """The melee foot units that could take a vehicle now (the candidate rules of update_vehicles, over all own units)."""
    import twai_misscrew as MC
    SG, tac = _sg(), sa.tac
    crews = set(sa.veh_crew.values())
    burn = (sa.burn or {}).get("units", ()) if getattr(sa, "burn", None) else ()
    out = []
    for u in tac.own(st):
        uid = u["id"]
        if u.get("kind") != "inf" or _gone(u) or tac.is_general(u) or not MC.melee(tac, u) or _inside(sa, u):
            continue
        if (u.get("width") or 99) < SG.EQUIP_WIDTH_M or uid in crews or uid in sa.jobs or uid in sa.reocc:
            continue
        if uid in sa.follow or uid in sa.no_reocc or uid in (getattr(tac, "hands_off", None) or ()) or uid in burn:
            continue
        if sa.kinds.get(uid) in ("ram", "tower", "engine") and uid not in sa.no_equip:
            continue
        out.append(u)
    return out


def left_for_ram(sa, st, i):
    """The free melee units within reach of ram i that no tower or ladder still needs."""
    import twai_misscrew as MC
    import twai_towerkeep as TK
    SG, tac = _sg(), sa.tac
    veh = st.get("vehicles") or {}
    own = {u["id"]: u for u in tac.own(st) if u.get("kind") in ("inf", "ranged")}
    free = free_melee(sa, st)
    for x, v in sorted(veh.items()):
        if x == i or sa.veh_kind.get(x) == "ram" or not TK.live(sa, st, x, v):
            continue
        p = (v["x"], v["z"])
        cid = sa.crew_at(own, p, None, veh, x)
        u = own.get(cid) if cid else None
        if u is not None and MC.melee(tac, u) and not u.get("routing"):
            continue
        if any(r.get("i") == x and w in own and MC.melee(tac, own[w]) for w, r in sa.reocc.items()):
            continue
        near = [f for f in free if _d(_p(f), p) <= SG.ATT_REOCC_M]
        if near:
            free.remove(min(near, key=lambda f: _d(_p(f), p)))
    p = (veh[i]["x"], veh[i]["z"])
    return [f for f in free if _d(_p(f), p) <= SG.ATT_REOCC_RAM_M]


def holds(sa, st, i):
    """True: the owner rule wants a missile unit on ram i."""
    return (MRM1_ON and not __import__("twai_ramswap").pending(sa) and ram_live(sa, st, i) and _closed(sa, st, gate_of(sa, st, i))
            and len(mounted(sa, st)) >= MRM1_MOUNTED_MIN and not left_for_ram(sa, st, i))


def _missile_foot(sa, u):
    import twai_misscrew as MC
    return (u.get("kind") in ("inf", "ranged") and not _gone(u) and not sa.tac.is_general(u) and MC.missile(sa.tac, u)
            and sa.tac.eff_role(u) != "artillery")


def rank(sa, u, p):
    """With a shield first, then the highest armour (reference scale), then the nearest. A missing value counts as none."""
    db = getattr(sa.tac, "db", None)
    d = (db.get(u.get("type")) or {}) if db is not None else {}
    armour = db.armour_ref(d, 0) if d else 0
    return (0 if (d.get("shield_def") or 0) > 0 else 1, -(armour or 0), _d(_p(u), p))


def _lines(sa, uid, on):
    """Fire at will and skirmish of the ram crew (bridge lines through the GAL1 channel)."""
    cap = getattr(sa.tac, "cap", None)
    if not cap:
        return
    import twai_galdrop as GD
    for name in ("fire", "skirmish"):
        if cap(name):
            GD._mem(sa)["lines"].append("o=%s,%s,%d" % (uid, name, on))


def _latch(sa, st, u, i, why):
    uid = u["id"]
    g = gate_of(sa, st, i)
    _mem(sa)["crew"] = {"uid": uid, "i": i, "since": st["tick"], "on": False}
    sa.no_reocc.discard(uid)
    sa.no_equip.discard(uid)
    _lines(sa, uid, 0)
    sa.tac.log(LBL + "no melee foot is left for the ram (vehicle %d, gate %d) and %d mounted units wait outside: %s %s" % (
        i, g["k"], len(mounted(sa, st)), uid, why))


def take(sa, st, i):
    """update_vehicles, a free ram without a melee candidate: [the missile unit that takes it] or []."""
    if not MRM1_ON:
        return []
    try:
        m = _mem(sa)
        if m["crew"] is not None or not holds(sa, st, i):
            return []
        v = st["vehicles"][i]
        p = (v["x"], v["z"])
        veh = st["vehicles"]
        own = {u["id"]: u for u in sa.tac.own(st) if u.get("kind") in ("inf", "ranged")}
        if sa.crew_at(own, p, None, veh, i) is not None:
            return []     # somebody still holds it (a routing crew not yet away)
        SG, tac = _sg(), sa.tac
        others = {c for x, c in sa.veh_crew.items() if x != i and x in veh and c in own     # busy with another vehicle
                  and _d(_p(own[c]), (veh[x]["x"], veh[x]["z"])) <= SG.ATT_VEH_CREW_M
                  and (own[c].get("width") or 99) < SG.EQUIP_WIDTH_M}
        burn = (sa.burn or {}).get("units", ()) if getattr(sa, "burn", None) else ()
        cands = [u for u in own.values() if _missile_foot(sa, u) and not _inside(sa, u) and u["id"] not in m["failed"]
                 and (u.get("width") or 99) >= SG.EQUIP_WIDTH_M      # CN1: still narrow from a drop is no taker yet
                 and u["id"] not in others and u["id"] not in sa.jobs and u["id"] not in sa.follow
                 and u["id"] not in sa.reocc and u["id"] not in (getattr(tac, "hands_off", None) or ())
                 and u["id"] not in burn and _d(_p(u), p) <= SG.ATT_REOCC_RAM_M]
        if not cands:
            return []
        u = min(cands, key=lambda w: rank(sa, w, p))
        _latch(sa, st, u, i, "takes it (shield, armour, distance)")
        return [u]
    except Exception as ex:  # noqa
        _fail(sa, ex, "take")
        return []


def _job(sa, st, u, i, g):
    """The gate job of a ram crew, at once; old jobs of other crews on this gate end."""
    uid, now = u["id"], st["tick"]
    own = {w["id"]: w for w in sa.tac.own(st)}
    crews = set(sa.veh_crew.values())
    for w, j in list(sa.jobs.items()):
        if w != uid and j.get("what") == "gate" and j.get("k") == g["k"] and (_gone(own.get(w)) or w not in crews):
            sa.jobs.pop(w)
    sa.hands_off(uid, False)
    sa.hands_tried.add(uid)
    sa.kinds[uid] = "ram"
    sa.no_equip.discard(uid)
    old = sa.jobs.get(uid)
    if old and old.get("what") == "gate":
        old["mpw1"] = True     # MPW1 runs it in the approach too
        return
    d = _d(_p(u), tuple(g["pos"]))
    sa.jobs[uid] = {"what": "gate", "k": g["k"], "pos": tuple(g["pos"]), "since": now, "start_d": d, "mpw1": True}
    sa.tac.log(LBL + "%s has the ram (vehicle %d): attack order on %s (building %d) at once" % (
        uid, i, g.get("name", "gate"), g["k"]))
    sa.direct_claim(st, u, "ram")


def took_over(sa, st, uid, i):
    """update_vehicles, after a take-over: a ram crew gets its gate order at once, whoever it is."""
    if not MRM1_ON or sa.veh_kind.get(i) != "ram":
        return
    try:
        g = gate_of(sa, st, i)
        u = next((w for w in sa.tac.own(st) if w["id"] == uid), None)
        if u is not None and _closed(sa, st, g):
            _job(sa, st, u, i, g)
    except Exception as ex:  # noqa
        _fail(sa, ex, "took_over")


def _end(sa, uid, i):
    sa.jobs.pop(uid, None)
    sa.reocc.pop(uid, None)
    sa.kinds.pop(uid, None)
    if sa.veh_crew.get(i) == uid:
        sa.veh_crew.pop(i)
    _lines(sa, uid, 1)
    m = _mem(sa)
    m["crew"], m["help"] = None, None


def _aside(sa, st, u, g):
    """The spot beside the gate, outside: the side away from the riders, never inside the city."""
    gp = tuple(g["pos"])
    out = tuple(g.get("outside") or (u["x"], u["z"]))
    nx, nz = out[0] - gp[0], out[1] - gp[1]
    ln = math.hypot(nx, nz) or 1.0
    nx, nz = nx / ln, nz / ln
    riders = [_p(r) for r in mounted(sa, st) if not _inside(sa, r)]
    spots = [(round(gp[0] + nx * MRM1_ASIDE_OUT_M - nz * s, 1), round(gp[1] + nz * MRM1_ASIDE_OUT_M + nx * s, 1))
             for s in (MRM1_ASIDE_SIDE_M, -MRM1_ASIDE_SIDE_M)]
    c = sa.tac.city
    ok = [p for p in spots if c is None or c.is_inside(p[0], p[1]) is not True] or spots
    if riders:
        mid = (sum(p[0] for p in riders) / len(riders), sum(p[1] for p in riders) / len(riders))
        return max(ok, key=lambda p: _d(p, mid))
    return min(ok, key=lambda p: _d(p, _p(u)))


def _done(sa, st, u, i, g):
    """The gate is broken or open: the ram is dropped (before the move, else it goes along) and the unit steps aside."""
    uid = u["id"]
    import twai_galdrop as GD
    if GD.active(sa):
        GD._mem(sa)["lines"].append("o=%s,drop" % uid)
    spot = _aside(sa, st, u, g)
    _end(sa, uid, i)
    sa.no_equip.add(uid)
    sa.no_reocc.add(uid)
    _mem(sa)["aside"] = {"uid": uid, "spot": spot, "since": st["tick"]}
    sa.tac.log(LBL + "%s is open: %s leaves the ram and clears the gateway for the riders, to (%.0f, %.0f)" % (
        g.get("name", "gate"), uid, spot[0], spot[1]))


def _crew(sa, st, own):
    """The state of the latched crew, once per step."""
    import twai_ramkeep as RK
    m, now = _mem(sa), st["tick"]
    cr = m["crew"]
    uid, i = cr["uid"], cr["i"]
    u, veh = own.get(uid), st.get("vehicles") or {}
    if _gone(u):
        _end(sa, uid, i)
        sa.tac.log(LBL + "%s routs or is gone: the ram (vehicle %d) is free, a free melee unit takes it, else the next "
                   "missile unit" % (uid, i))
        return
    if i not in veh or sa.veh_kind.get(i) != "ram":
        _end(sa, uid, i)
        sa.tac.log(LBL + "the ram (vehicle %d) is gone: %s is a missile unit again" % (i, uid))
        return
    g = gate_of(sa, st, i)       # the job's gate: RM1 may have moved it to the gate the game AI drives to
    taker = uid in sa.reocc
    if g is None or RK.stably_open(sa, st, g) or (taker and sa.gate_open(st, g)):
        if g is not None and sa.veh_crew.get(i) == uid and not taker:
            _done(sa, st, u, i, g)
        else:
            _end(sa, uid, i)
            sa.tac.log(LBL + "the gate is open: %s needs the ram no more" % uid)
        return
    if taker:
        return
    if sa.veh_crew.get(i) != uid:
        if sa.veh_crew.get(i) is None or uid in sa.no_reocc:
            m["failed"].add(uid)     # its own take-over failed (time or SE1): not picked again
        _end(sa, uid, i)
        sa.tac.log(LBL + "%s does not have the ram (vehicle %d): it is a missile unit again" % (uid, i))
        return
    if cr["on"] and uid in sa.no_equip and uid not in sa.jobs:
        m["failed"].add(uid)
        _end(sa, uid, i)
        sa.tac.log(LBL + "%s lost its ram (vehicle %d)" % (uid, i))
        return
    if uid not in sa.jobs and _closed(sa, st, g):
        _job(sa, st, u, i, g)
    elif uid in sa.jobs:
        sa.jobs[uid]["mpw1"] = True
    cr["on"] = uid in sa.jobs


def _current(sa, st, own):
    """A missile unit that holds a ram keeps it while the rule holds, also one whose take-over had timed out."""
    veh = st.get("vehicles") or {}
    for i, uid in sorted(sa.veh_crew.items()):
        u = own.get(uid)
        if i not in veh or u is None or not _missile_foot(sa, u):
            continue
        foot = {w: x for w, x in own.items() if x.get("kind") in ("inf", "ranged")}
        v = veh[i]
        if sa.veh_kind.get(i) != "ram" or sa.crew_at(foot, (v["x"], v["z"]), None, veh, i) != uid or not holds(sa, st, i):
            continue
        _mem(sa)["failed"].discard(uid)     # it has the ram after all (a late mount)
        _latch(sa, st, u, i, "keeps it")
        _job(sa, st, u, i, gate_of(sa, st, i))
        _mem(sa)["crew"]["on"] = True
        return


def _waits(sa, st):
    """True while TS1 holds the towers and ladders: the missile ram crew sets off with them."""
    import twai_towersync as TS
    if not TS.TS1_ON or sa.phase not in ("approach", "assault") or (getattr(sa, "_ts1", None) or {}).get("go"):
        return False
    t0 = getattr(sa, "phase_t", None)
    if sa.phase == "assault" and t0 is not None and st["tick"] - t0 >= TS.TS1_MAX_S:
        return False
    return bool(TS._wall_vehicles(sa, st))


def split(sa, st, foot, miss):
    """SiegeAttack.step before the assault jobs: the latch of this tick; the ram crew counts as foot. (foot, miss)."""
    if not MRM1_ON or getattr(sa, "phase", None) not in ("approach", "assault", "breach", "city"):
        return foot, miss
    try:
        m = _mem(sa)
        own = {u["id"]: u for u in sa.tac.own(st)}
        if m["crew"] is not None:
            _crew(sa, st, own)
        if m["crew"] is None and sa.phase != "city":
            _current(sa, st, own)     # in the same step: MSC1 runs after this and must not hit a new holder
        cr = m["crew"]
        if cr is None:
            return foot, miss
        m["wait"], m["now"] = _waits(sa, st), st["tick"]
        u = next((w for w in miss if w["id"] == cr["uid"]), None)
        if u is None:
            return foot, miss
        return foot + [u], [w for w in miss if w is not u]
    except Exception as ex:  # noqa
        _fail(sa, ex, "split")
        return foot, miss


def hold(sa, j, u, add):
    """_carrier_group: True when the missile ram crew waits for the towers now (a pure halt keeps the ram)."""
    if not keeps(sa, u["id"]) or j.get("what") != "gate" or j.get("claim") or not _mem(sa)["wait"]:
        return False
    now = _mem(sa)["now"]
    j["since"], j["start_d"] = now, _d(_p(u), j["pos"])   # its no-move timers start again
    if j.get("direct") is not None:
        j["direct"] = now
    add({"name": "Ram %s" % u["id"], "units": [u["id"]], "task": "halt", "pure": True},
        "waits with its ram for the towers and ladders (TS1)")
    return True


def _help(sa, st, u, cav, used, add, foes):
    """The nearest free rider attacks the enemies outside the walls that fight the ram crew in front of the gate."""
    import twai_ramkeep as RK
    m = _mem(sa)
    cr = m["crew"]
    g = gate_of(sa, st, cr["i"])
    outs = {e["id"]: e for e in foes if not e.get("routing") and (e.get("men") or 0) > 0 and not _inside(sa, e)}
    by = {r["id"]: r for r in cav}
    old = m["help"]
    if old is not None:
        r, e = by.get(old[0]), outs.get(old[1])
        if _gone(r) or e is None or _d(_p(e), _p(u)) > MRM1_CHASE_M:
            m["help"] = old = None
    if old is None:
        if g is None or _d(_p(u), tuple(g["pos"])) > MRM1_GATE_M or not RK.in_melee(sa, st, u):
            return
        att = [e for e in outs.values() if _d(_p(e), _p(u)) <= MRM1_MELEE_M]
        if not att:
            return
        e = min(att, key=lambda f: _d(_p(f), _p(u)))
        near = [r for r in cav if r["id"] not in used and not _gone(r) and not _inside(sa, r)
                and _d(_p(r), _p(u)) <= MRM1_HELP_M and not RK.in_melee(sa, st, r)]
        near = __import__("twai_siegecav").sally(sa, st, near, e, foes, cav)   # SCV1: the force check of the sally
        if not near:
            return
        r = min(near, key=lambda w: _d(_p(w), _p(u)))
        m["help"] = old = (r["id"], e["id"])
        sa.tac.log(LBL + "%s is attacked in front of the gate: %s helps against %s" % (u["id"], r["id"], e["id"]))
    if old[0] in used:
        return
    add({"name": "Ram guard %s" % old[0], "units": [old[0]], "task": "attack", "target": old[1], "run": True,
         "on_target_lost": "halt"}, "helps the ram crew %s against %s" % (u["id"], old[1]))


def after(sa, st, rest, miss, used, add, foes, cav):
    """SiegeAttack.step after the take-over orders: the ram crew is no follower, foot or missile unit; the step aside;
    the rider help. Returns rest."""
    if not MRM1_ON or getattr(sa, "_mrm1", None) is None:
        return rest
    try:
        m, now = _mem(sa), st["tick"]
        m["now"] = now
        cr, a = m["crew"], m["aside"]
        own = {u["id"]: u for u in sa.tac.own(st)}
        uids = set()
        if a is not None:
            u = own.get(a["uid"])
            if _gone(u) or now - a["since"] >= MRM1_ASIDE_MAX_S or _d(_p(u), a["spot"]) <= MRM1_AT_M:
                m["aside"] = None
            else:
                uids.add(a["uid"])
                if a["uid"] not in used:
                    p = a["spot"]
                    add({"name": "Ram clear %s" % a["uid"], "units": [a["uid"]], "task": "move", "to": list(p),
                         "shape": "free", "positions": [{"unit": a["uid"], "x": p[0], "z": p[1]}], "run": True,
                         "free_form": True}, "clears the gateway for the riders")
        if cr is not None and cr["uid"] in own:
            uid, u = cr["uid"], own[cr["uid"]]
            uids.add(uid)
            r = sa.reocc.get(uid)
            if uid not in used:
                if r:
                    add({"name": "Crew %s" % uid, "units": [uid], "task": "occupy", "vehicle": r["i"], "run": True},
                        "takes over the ram (vehicle %d), no melee foot is left (MRM1)" % r["i"])
                elif uid in sa.jobs:
                    sa._carrier_group(u, add, sa.tac.city)
                else:
                    add({"name": "Ram %s" % uid, "units": [uid], "task": "halt", "pure": True}, "stays at its ram (MRM1)")
            _help(sa, st, u, cav, used, add, foes)
        miss[:] = [w for w in miss if w["id"] not in uids]
        return [w for w in rest if w["id"] not in uids and w["id"] not in used]
    except Exception as ex:  # noqa
        _fail(sa, ex, "after")
        return rest
