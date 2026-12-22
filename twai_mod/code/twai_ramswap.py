"""twai_ramswap.py - RSW1: a shielded melee crew leaves its tower and takes the ram from the missile crew.

Owner 22.12.: in 20261222_150618 plain archers pushed the ram (MRM1) because all four spear units had towers. A spear unit
has a shield: it takes the ram, one tower stays behind. Owner after two failed tests: both drop their equipment, then the
spear unit gets the order to take the ram directly, it walks there by itself. No steps in between.
When: once per battle, in the approach or the first RSW1_START_S of the assault, exactly when MRM1 wants a missile unit on
the ram (MR.holds), at least RSW1_KEEP + 1 towers and ladders have a melee crew, ram and tower are still more than
RSW1_FAR_M from their targets, and a crew with a shield stands within RSW1_REACH_M of the ram (best by MR.rank).
How: 1. a drop line for both (GAL1 channel). 2. RSW1_WAIT_S later the occupy order on the ram, held (and repeated while it stands still) until the unit stands
where the old crew stood (or RSW1_NEAR_S over and it is near the ram). 3. MRM1.took_over gives it the gate.
Meanwhile no other rule may touch it: orders() comes first in the step, ram and tower are hidden from the siege step (FGE1's
list), so no take-over, drop or crew rule sees them. The unit width says nothing here: a unit keeps its narrow formation
after a drop (20261222_165134, _170338). The towers wait (RFT1), the gate stays the ram's (twai_gateway.has_ram).
Way back: it routs, the ram is gone, a gate opens or RSW1_MAX_S are over: ram and tower count again, the old rules decide.
Hooks: twai_siege.SiegeAttack.step (view, after FGE1; orders, before the sally rule), MR.holds, twai_ramfirst._step,
twai_gateway.has_ram. Switch RSW1_ON. State sa._rsw1. Log "RSW1:". Never raises.
"""
from twai_unitq import dist_pt as _d
from twai_unitq import xz_pos as _p

RSW1_ON = True           # switch (owner 22.12.)
RSW1_KEEP = 2            # chosen: at least this many towers and ladders keep their crew
RSW1_REACH_M = 150.0     # chosen: about 50 s of running
RSW1_FAR_M = 100.0       # chosen: the engines have not really set off yet
RSW1_START_S = 30        # chosen: only this early in the assault
RSW1_WAIT_S = 2          # the drop lines go out first
RSW1_AT_M = 12.0         # chosen: it stands where the old crew stood
RSW1_STILL_S = 3         # ... for this long
RSW1_AGAIN_S = 5         # it stands still elsewhere: the order again (the executor repeats none within 35 m of the vehicle)
RSW1_NEAR_S = 40         # take-overs took 20 to 30 s (21.12.): near the ram after this long counts too
RSW1_NEAR_M = 30.0       # as ATT_VEH_CREW_M
RSW1_MAX_S = 120
LBL = "RSW1: "


def pending(sa):
    """True while a melee crew is on its way from its tower to the ram."""
    return RSW1_ON and (getattr(sa, "_rsw1", None) or {}).get("uid") is not None


def _all(st):
    return st.get("vehicles_all") or st.get("vehicles") or {}


def _show(sa, *vs):
    """These vehicles count again."""
    far = (getattr(sa, "_fge1", None) or {}).get("far") or set()
    far.difference_update(v for v in vs if v is not None)


def _fail(sa, ex):
    m = getattr(sa, "_rsw1", None) or {}
    _show(sa, m.get("tower"), m.get("ram"))
    sa._rsw1 = {"over": True}
    sa.tac.log(LBL + "error %r, no swap" % (ex,))


def view(sa, st):
    """SiegeAttack.step, right after FGE1's view: the state without the vehicles of the swap."""
    if not RSW1_ON or (getattr(sa, "_rsw1", None) or {}).get("over"):
        return st
    raw = dict(st, vehicles=_all(st))
    try:
        if not (_run(sa, raw) if pending(sa) else _start(sa, st)):
            return st
    except Exception as ex:  # noqa
        _fail(sa, ex)
    raw.pop("vehicles_all", None)
    return __import__("twai_farequip").view(sa, raw)


def _start(sa, st):
    import twai_farequip as FE
    import twai_galdrop as GD
    import twai_misscrew as MC
    import twai_missram as MR
    SG, tac, now, veh = __import__("twai_siege"), sa.tac, st["tick"], st.get("vehicles") or {}
    if sa.phase not in ("approach", "assault") or not GD.active(sa) or not MC.MSC1_ON or not FE.FGE1_ON \
            or (getattr(sa, "_fge1", None) or {}).get("far") is None or sa.open_gates or sa.docked:
        return False
    if sa.phase == "assault" and now - (getattr(sa, "phase_t", None) or 0) > RSW1_START_S:
        sa._rsw1 = {"over": True}
        return False
    own = {u["id"]: u for u in tac.own(st)}
    ram = next((i for i in sorted(veh) if sa.veh_kind.get(i) == "ram" and own.get(sa.veh_crew.get(i)) is not None
                and MC.missile(tac, own[sa.veh_crew[i]])), None)
    g = MR.gate_of(sa, st, ram) if ram is not None else None
    if g is None or _d(_p(veh[ram]), g["pos"]) <= RSW1_FAR_M or not MR.holds(sa, st, ram):
        return False
    crews = []
    for i, uid in sorted(sa.veh_crew.items()):
        u = own.get(uid)
        if i in veh and sa.veh_kind.get(i) in ("tower", "engine", "ladder") and u is not None and MC.melee(tac, u) \
                and not MR._gone(u) and (u.get("width") or 99) < SG.EQUIP_WIDTH_M:
            crews.append((i, u))
    if len(crews) < RSW1_KEEP + 1:
        return False
    p, hands = _p(veh[ram]), getattr(tac, "hands_off", None) or ()
    best = [(MR.rank(sa, u, p), i, u) for i, u in crews if u["id"] not in hands and _d(_p(u), p) <= RSW1_REACH_M
            and not (sa.jobs.get(u["id"]) or {}).get("game")
            and ("pos" not in (sa.jobs.get(u["id"]) or {}) or _d(_p(u), tuple(sa.jobs[u["id"]]["pos"])) > RSW1_FAR_M)]
    best = [b for b in best if b[0][0] == 0]       # only with a shield
    if not best:
        return False
    _r, i, u = min(best, key=lambda b: (b[0], b[1]))
    uid, cr, old = u["id"], MR._mem(sa)["crew"], sa.veh_crew[ram]
    if cr is not None:
        MR._end(sa, cr["uid"], cr["i"])       # the archers are a missile unit again
    sa._rsw1 = {"uid": uid, "ram": ram, "tower": i, "t": now, "job": sa.veh_job.get(i), "over": False,
                "spot": _p(own[old]), "here": None}
    for w in (uid, old):
        GD._mem(sa)["lines"].append("o=%s,drop" % w)
        for d in (sa.jobs, sa.kinds, sa.follow, sa.reocc):
            d.pop(w, None)
        sa.no_equip.add(w)
    for x in (i, ram):
        for d in (sa.veh_crew, sa.veh_free, sa.veh_job):
            d.pop(x, None)
        sa._fge1["far"].add(x)
    tac.log(LBL + "%s has a shield: it leaves its tower (vehicle %d) and takes the ram (vehicle %d, %.0f m away) from the "
            "archers, that tower stays behind (owner 22.12.)" % (uid, i, ram, _d(_p(u), p)))
    return True


def _run(sa, st):
    """One tick of the swap (st with every vehicle). True: it ended, the vehicles count again."""
    import twai_missram as MR
    tac, now, m = sa.tac, st["tick"], sa._rsw1
    uid, ram, u = m["uid"], m["ram"], next((w for w in sa.tac.own(st) if w["id"] == m["uid"]), None)
    v = st["vehicles"].get(ram)
    why = "it routs or is gone" if u is None or u.get("routing") or not u.get("men") else "the ram is gone" if v is None \
        else "a gate is open" if sa.open_gates else "it took more than %d s" % RSW1_MAX_S if now - m["t"] >= RSW1_MAX_S else None
    if why:
        m.update(uid=None, over=True)
        if m["job"]:
            sa.veh_job[m["tower"]] = m["job"]
        _show(sa, m["tower"], ram)
        tac.log(LBL + "%s does not take the ram (%s): the old rules decide, its tower counts again" % (uid, why))
        return True
    p = _p(u)
    if m["here"] is None or _d(p, m["here"][0]) > 1.0:
        m["here"] = (p, now)
    there = _d(p, m["spot"]) <= RSW1_AT_M and now - m["here"][1] >= RSW1_STILL_S and now - m["t"] >= RSW1_WAIT_S + RSW1_STILL_S
    if not there and not (now - m["t"] >= RSW1_NEAR_S and _d(p, _p(v)) <= RSW1_NEAR_M):
        if now - max(m["here"][1], m.get("sent", m["t"] + RSW1_WAIT_S)) >= RSW1_AGAIN_S and _d(p, m["spot"]) > RSW1_AT_M:
            m["sent"] = now       # the archers may have held the ram when the first order came
            __import__("twai_galdrop")._mem(sa)["lines"].append("o=%s,occupy,%d,run" % (uid, ram))
        return False
    m.update(uid=None, over=True)
    _show(sa, ram)            # the empty tower stays out of the battle
    sa.veh_crew[ram] = uid
    tac.log(LBL + "%s has the ram after %d s" % (uid, now - m["t"]))
    MR.took_over(sa, st, uid, ram)
    return True


def orders(sa, st, foot, miss, add, busy):
    """SiegeAttack.step, before every other rule: the order of the spear unit; (foot, miss) without it."""
    if not pending(sa):
        return foot, miss
    m = sa._rsw1
    uid = m["uid"]
    busy.add(uid)
    if st["tick"] - m["t"] < RSW1_WAIT_S:
        add({"name": "Swap %s" % uid, "units": [uid], "task": "keep"}, "drops its siege equipment (RSW1)")
    else:
        add({"name": "Swap %s" % uid, "units": [uid], "task": "occupy", "vehicle": m["ram"], "run": True},
            "takes the ram (vehicle %d) from the archers (RSW1)" % m["ram"])
    return [u for u in foot if u["id"] != uid], miss
