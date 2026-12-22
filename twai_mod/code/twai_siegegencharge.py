"""twai_siegegencharge.py - SGC1: in a siege attack the mounted general counter-charges riders that attack him.

Owner siege test 20261222_032826: the general stood on his slot behind the staging line and let riders charge him. SGB1
helps him with other units but is off in phase "city", so only the executor's 40 m slot reflex was left: too late to
charge. The field rules GE1/GE2 are never reached in a siege attack. Owner decision 22.12.: "the general shall
counter-charge when he is attacked". It goes before SGB1's ride to a helper or hold, in every phase.

Rule (switch SGC1_ON), called from twai_siegegenbox.groups (the SGB1 hook in SiegeAttack.step):
- Trigger: a visible, not routing enemy rider outside the walls and not on a wall that is in melee with him, or that is
  within SGC1_CHARGE_M of him and closing on him (the GE2 test twai_genfight.closing). Enemy foot is no trigger here.
- Missile riders (role missile_cav, owner 22.12.: they shall not lure him) start a charge only within SGC1_MCAV_M, and he
  lets them go beyond SGC1_MCAV_KEEP_M.
- Order: task attack on that rider, run, on_target_lost halt, no cavalry cycle.
- He keeps the target until it routs, dies, is out of sight, goes inside the walls, comes in range of a live tower or is
  more than SGC1_LEASH_M from his anchor (his slot if he started on it, else where he started). A running melee with the
  target overrides walls, tower and leash. The anchor stays after a charge until he is back near it or SGC1_REST_S passed, so
  repeated charges do not walk him away.
- Not for a general on foot, on a wall, inside the walls, with a siege job, withdrawing, or worn (the GN1 worn terms:
  H1 level or men share). In melee with another enemy he is left to the old rules.
Log prefix "SGC1: ", one line per start and end. State on the SiegeAttack object: sa._sgc1. Never raises.
"""
import twai_siegegenbox as SGB
import twai_siegecav as SCV
import twai_stageslot as STS
from twai_unitq import dist_pt as _d
from twai_unitq import xz_pos as _p

SGC1_ON = True            # switch (owner 22.12.)
SGC1_CHARGE_M = 80.0      # per the brief: a closing enemy rider this near him is charged
SGC1_LEASH_M = 120.0      # per the brief: a target this far from his anchor is left alone
SGC1_BACK_M = 30.0        # chosen: this near his slot he stands on it; this near the anchor the anchor is free again
SGC1_REST_S = 30          # chosen: so long without a charge frees the anchor too
SGC1_MCAV_M = 40.0        # owner 22.12.: a missile rider starts a charge only when it is nearer than this
SGC1_MCAV_KEEP_M = 60.0   # chosen: farther than this he lets a missile rider go (no chase, no flicker at 40 m)
LBL = "SGC1: "


def _mem(sa, now):
    m = getattr(sa, "_sgc1", None)
    if m is None or now < m.get("t", now):   # a new battle: the tick went back
        m = sa._sgc1 = {"eid": None, "gid": None, "anchor": None, "te": now, "err": False, "t": now}
    m["t"] = now
    return m


def _unfit(sa, st, g):
    """Why the general does not counter-charge (the old rules hold), else None."""
    import twai_genescape as GE, twai_genplus as GNP, twai_genstrike as GS  # noqa: E401
    tac, uid = sa.tac, g["id"]
    if g.get("routing") or (g.get("men") or 0) <= 0:
        return "he routs or is dead"
    if not GE._cav(tac, g):
        return "he is on foot"
    if tac.city.is_inside(g["x"], g["z"]) is True or tac.elevated(g) is True:
        return "he is inside the walls or on a wall"
    try:
        locked = sa.locked(st)
    except Exception:  # noqa
        locked = set()
    if uid in sa.jobs or uid in locked or uid in getattr(sa, "reocc", {}) or SCV.burner(sa, uid):
        return "he has a siege job"
    if uid in (getattr(tac, "withdrawn", None) or ()) or uid in (getattr(tac, "retreating", None) or {}):
        return "he withdraws"
    # GE.worn is field only, so its two terms are asked directly
    if GE._level(tac, uid) >= GNP.GN1_END_LEVEL or GS.men_share(tac, g) < GNP.GN1_END_MEN:
        return "he is worn"
    return None


def _rider(tac, e):
    """A visible enemy rider that still fights."""
    import twai_genescape as GE
    return bool((e.get("men") or 0) > 0 and not e.get("routing") and not e.get("ghost") and e.get("visible") is not False
                and e.get("kind") != "ship" and GE._cav(tac, e))


def _mcav(tac, e):
    return tac.foe_role(e) == "missile_cav"


def _outside(sa, e):
    """e is outside the walls and not on a wall. Contact is only a distance: across a wall it is no melee."""
    return sa.tac.city.is_inside(e["x"], e["z"]) is not True and sa.tac.elevated(e) is not True


def _comes(tac, g, e):
    """A melee rider closing on him, or a missile rider nearer than SGC1_MCAV_M (closing or not)."""
    if _mcav(tac, e):
        return _d(_p(e), _p(g)) < SGC1_MCAV_M
    return __import__("twai_genfight").closing(tac, g, e)


def _veto(sa, e, anchor):
    """Why he does not ride at e while they are not in melee, else None."""
    if sa.tac.elevated(e) is True:
        return "is on a wall"
    why = SGB._danger(sa, e)
    if why:
        return "is " + why
    if _d(_p(e), anchor) > SGC1_LEASH_M:
        return "is %d m from his place (more than %d m)" % (_d(_p(e), anchor), SGC1_LEASH_M)
    return None


def _anchor(sa, m, g):
    """The point the leash is measured from."""
    if m["anchor"] is not None:
        return m["anchor"]
    s = (STS.mem(sa).get("slots") or {}).get(g["id"])
    if s and _d(tuple(s["pos"]), _p(g)) <= SGC1_BACK_M:
        return tuple(s["pos"])
    return _p(g)


def _stop(sa, m, why):
    if m["eid"] is not None:
        sa.tac.log(LBL + "general %s stops the counter-charge: %s" % (m["gid"], why))
        m["eid"], m["te"] = None, m["t"]


def _charge(sa, st, foes, busy, now, general):
    tac = sa.tac
    m = _mem(sa, now)
    gens = [u for u in general if u["id"] not in busy]
    g = gens[0] if gens else None
    if g is None:
        _stop(sa, m, "he is not free")
        return []
    why = _unfit(sa, st, g)
    if why:
        _stop(sa, m, why)
        return []
    STS.note(sa, st)   # destroyed towers (SGB1 does not note them in phase city)
    if m["eid"] is None and m["anchor"] is not None and (
            _d(_p(g), m["anchor"]) <= SGC1_BACK_M or now - m["te"] >= SGC1_REST_S):
        m["anchor"] = None
    anchor = _anchor(sa, m, g)
    riders = [e for e in foes if _rider(tac, e)]
    melee = sorted([e for e in riders if _outside(sa, e) and tac.contacts(g, [e])], key=lambda e: _d(_p(e), _p(g)))
    cur = next((e for e in riders if e["id"] == m["eid"]), None) if m["eid"] is not None else None
    if m["eid"] is not None:
        if cur is None:
            _stop(sa, m, "%s %s" % (m["eid"], SGB._why_gone(sa, st, m["eid"])))
        elif not tac.contacts(g, [cur]):
            veto = _veto(sa, cur, anchor)
            if melee:                       # another rider got to him: he fights that one
                _stop(sa, m, "%s is in melee with him" % melee[0]["id"])
                cur = None
            elif veto:
                _stop(sa, m, "%s %s" % (cur["id"], veto))
                cur = None
            elif _mcav(tac, cur) and _d(_p(cur), _p(g)) > SGC1_MCAV_KEEP_M:
                _stop(sa, m, "%s is a missile rider and gets away" % cur["id"])
                cur = None
    # busy with another enemy (foot): no new ride at a rider, the old rules and his reflex hold that fight
    other = [e for e in foes if not e.get("routing") and (e.get("men") or 0) > 0 and e.get("visible") is not False
             and _outside(sa, e) and tac.contacts(g, [e])]
    if other and not melee:
        _stop(sa, m, "he is in melee with %s" % other[0]["id"])
        return []
    tgt, how = cur if m["eid"] is not None else None, ""
    if tgt is None:
        if melee:
            tgt, how = melee[0], "in melee with him"
        else:
            near = sorted([e for e in riders if _d(_p(e), _p(g)) < SGC1_CHARGE_M and _comes(tac, g, e)
                           and not _veto(sa, e, anchor)], key=lambda e: _d(_p(e), _p(g)))
            if near:
                tgt, how = near[0], "%d m away and closing" % _d(_p(near[0]), _p(g))
        if tgt is None:
            return []
        m["eid"], m["gid"], m["anchor"] = tgt["id"], g["id"], anchor
        tac.log(LBL + "general %s counter-charges %s (%s, phase %s)" % (g["id"], tgt["id"], how, sa.phase))
    return [({"name": "SGC1 general %s" % g["id"], "units": [g["id"]], "task": "attack", "target": tgt["id"],
              "run": True, "on_target_lost": "halt", "cycle": False},
             "SGC1: general counter-charges %s" % tgt["id"])]


def groups(sa, st, foes, busy, now, general):
    """[(group, why)] for the general; he is added to busy. Switch off or error: []."""
    if not SGC1_ON:
        return []
    try:
        out = _charge(sa, st, foes, busy, now, general)
    except Exception as ex:  # noqa
        m = _mem(sa, now)
        if not m["err"]:
            m["err"] = True
            sa.tac.log(LBL + "error %r, no counter-charge" % (ex,))
        return []
    for g, _why in out:
        busy.update(g["units"])
    return out
