"""twai_coverspot.py - CVF2 (owner siege test, session 20261222_124227: "the riders were too far away and did little
missile damage"). Fix of CVF1 (twai_siegecover.py): where a cover fire unit stands.

Cause 1: with no spot out of tower range, SGM1's spot_for takes the candidate farthest from the towers, so the riders stood
at 0.85 of their range from the wall piece. The defenders stand on the wall or behind it, out of reach. CVF1 kept the
spot for the whole life of the place.
Cause 2: a second tower for the same wall piece set off late. The place took its distance and held the riders 37 m off
their spot, with nothing in range.

1. Spot (riders, a new place): a spot out of tower range stays only when a defender is in reach from it. Else 0.55 to 0.65
   of the missile range from the place, CVF2_WALL_M from the wall or more. No room: a row at CVF2_ROW2_K. Foot keeps the
   CVF1 spot.
2. No defender in range for CVF2_IDLE_S and not getting nearer: one step towards the nearest defender at the place, down
   to CVF2_NEAR_K of the range. A new step at most every CVF2_STEP_GAP_S. Only inwards.
3. Riders with a long shot (over CVF2_LONG_K of the range): a closer target first, else a step nearer.
4. Riders that lose men fast (CVF2_FAST_LOSS in CVF2_FAST_S) or much (CVF2_ALL_LOSS) go back to the far row and stay.
5. Riders keep the evade distance on their move orders too (twai_siegecover).
6. The hold behind an engine only shrinks. It ends once an engine was at the wall, and from the breach on for a place
   opened in the assault. A place opened later follows its engine as before.
7. Blocked shot (CVF2b, owner 22.12., session 20261222_133930: the archers A1.7 stood 130 s with an attack order 137 m from
   a unit on the wall and shot no arrow; the bridge does not report a blocked line of fire): ammunition unchanged for
   CVF2_BLK_S on the same spot and target: another defender in range, else a step nearer, down to CVF2_BLK_K of the range.
   Foot and riders. Switch CVF2_BLK_ON.
8. Not under the wall (CVF2c, owner 22.12.): foot and riders keep CVF2_WALL_M (45 m) from the wall, else they shoot from
   below against it. Only when nobody is in range from there they go nearer (CVF2_FOOT_WALL_M). An attack order makes the
   game walk a unit nearer by itself: it goes back out and shoots from there without an attack order (fire at will).
   Switch CVF2_OUT_ON.
Switch CVF2_ON. State sa._cvf2. Log "CVF2:". Never raises. All numbers are chosen, not measured.
"""
import math

import twai_siegemiss as SGM

CVF2_ON = True
CVF2_CAV_K = (0.60, 0.55, 0.65)   # chosen: rider spot at this share of the missile range from the place
CVF2_ROW2_K = (0.75,)             # chosen: second row when there is no room beside each other
CVF2_BACK_K = (0.75, 0.80)        # chosen: where riders with losses go back to
CVF2_WALL_M = 45.0                # owner: cover fire units not nearer to the wall ...
CVF2_FOOT_WALL_M = 30.0           # chosen: ... but down to this when nobody is in range from there
CVF2_OUT_ON = True
CVF2_OUT_PAD_M = 8.0              # chosen: sent back out to this much more than CVF2_WALL_M, called in this much under it
CVF2_NEAR_K = 0.60                # chosen: a step ends at this share of the range to the defender
CVF2_LONG_K = 0.85                # chosen: a shot over this share of the range is long (riders)
CVF2_IDLE_S = 8                   # chosen: this long nobody in range: step nearer
CVF2_STEP_GAP_S = 10              # chosen: a new step at most this often
CVF2_STEP_M = 30.0                # chosen: one step (more than the executor's slot tolerance of 12 m)
CVF2_MIN_STEP_M = 14.0            # chosen: a smaller step is not worth an order
CVF2_AT_M = 12.0                  # chosen: a step is done this close to its point
CVF2_GO_S = 25                    # chosen: a step or the way back is given up after this long
CVF2_FAST_LOSS = 0.20             # chosen: share of the start men lost ...
CVF2_FAST_S = 60                  # chosen: ... within this long
CVF2_ALL_LOSS = 0.35              # chosen: share of the start men lost in total
CVF2_BLK_ON = True
CVF2_BLK_S = 25                   # chosen: over one reload (22 s); shooting archers never paused more than 12 s
CVF2_BLK_SKIP_S = 60              # chosen: a blocked target comes last for this long
CVF2_BLK_K = 0.40                 # chosen: a step for a free shot ends at this share of the range to the defender
CVF2_PREFIX = "CVF2: "
_ANGLES = (0, 10, -10, 20, -20, 30, -30, 45, -45, 55, -55, 65, -65)


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _p(u):
    return (u["x"], u["z"])


def mem(sa):
    m = getattr(sa, "_cvf2", None)
    if m is None:
        m = sa._cvf2 = {"unit": {}}
    return m


def _unit(sa, uid):
    return mem(sa)["unit"].setdefault(uid, {"start": None, "hist": [], "back": False, "step_t": -999,
                                            "idle_t": None, "best": 1e9, "seen": -999,
                                            "walk_t": None, "walk_d": 1e9})


def engine(sa, place):
    """How far the place's engine still is, for the hold behind it. It only ever shrinks: a second engine for the same
    place holds nobody back again. 0 once an engine was at the wall, and from the breach on for a place of the assault."""
    d = place.get("eng", 0.0)
    if not CVF2_ON:
        return d
    d = place["least"] = min(d, place.get("least", d))
    if d <= SGM.SGM1_NEAR_M or (sa.phase in ("breach", "city") and place.get("born") == "assault"):
        place["there"] = True
    return 0.0 if place.get("there") else d


def defenders(sa, foes):
    tac, c = sa.tac, sa.tac.city
    return [e for e in foes if not e.get("routing") and e.get("visible") is not False
            and (tac.elevated(e) is True or c.is_inside(e["x"], e["z"]) is True)]


def _wall_m(sa, p, place):
    wp = SGM._mod(sa).nearest_wall_point(sa.tac.city, p)
    return _d(p, wp if wp is not None else place)


def _open(sa, p):
    """A point a unit can stand on: outside the city, walkable, on the map."""
    return (abs(p[0]) < 1000 and abs(p[1]) < 1000 and sa.tac.city.is_inside(p[0], p[1]) is not True
            and SGM._mod(sa).walkable(sa.tac.city, p))


def _ring(sa, place, rng, stage, ks, floor):
    """[(point, share of the range)] outside the wall around the place, at least floor metres from the wall."""
    mod, c = SGM._mod(sa), sa.tac.city
    wp = mod.nearest_wall_point(c, place) or tuple(place)
    n = mod.wall_normal_out(c, wp) or mod.norm(stage[0] - wp[0], stage[1] - wp[1])
    base = math.atan2(n[1], n[0])
    out = []
    for k in ks:
        for da in _ANGLES:
            a = base + math.radians(da)
            p = (wp[0] + k * rng * math.cos(a), wp[1] + k * rng * math.sin(a))
            if _open(sa, p) and _wall_m(sa, p, place) >= floor - 0.5:
                out.append((p, k))
    return out


def spot(sa, u, place, rng, stage, foes, taken, gap, old, safe):
    """(spot, out of tower range) for a new place. old, safe: the CVF1 spot (twai_siegemiss.spot_for)."""
    try:
        if not CVF2_ON:
            return old, safe
        if u.get("kind") != "cav":
            if not CVF2_OUT_ON or _wall_m(sa, old, place) >= CVF2_WALL_M:
                return old, safe
            for g in (gap, SGM.SGM1_SPOT_GAP_M):      # the CVF1 spot is under the wall: one farther out
                free = [p for p, _k in _ring(sa, place, rng, stage, (SGM.SGM1_RANGE_K, 0.7, 0.55), CVF2_WALL_M)
                        if all(_d(p, t) >= g for t in taken)]
                if free:
                    p = min(free, key=lambda q: (not SGM.tower_ok(sa, q), _d(q, _p(u))))
                    return p, SGM.tower_ok(sa, p)
            return old, safe
        if _unit(sa, u["id"])["back"]:
            p = _back_spot(sa, place, rng, stage, _p(u), taken, gap)
            return (p, SGM.tower_ok(sa, p)) if p else (old, safe)
        tg = defenders(sa, foes)
        if safe and (any(_d(_p(e), old) <= CVF2_LONG_K * rng for e in tg)
                     or (not tg and _d(old, place) <= max(CVF2_CAV_K) * rng)):
            return old, True
        here = _p(u)
        for ks, g in ((CVF2_CAV_K, gap), (CVF2_ROW2_K, gap), (CVF2_CAV_K + CVF2_ROW2_K, SGM.SGM1_SPOT_GAP_M)):
            for k in ks:      # the aimed share first
                free = [p for p, _k in _ring(sa, place, rng, stage, (k,), CVF2_WALL_M)
                        if all(_d(p, t) >= g for t in taken)]
                if free:
                    p = min(free, key=lambda q: (not SGM.tower_ok(sa, q), _d(q, here)))
                    return p, SGM.tower_ok(sa, p)
        return old, safe
    except Exception as ex:  # noqa
        sa.tac.log(CVF2_PREFIX + "error %r (spot), the CVF1 spot is used" % (ex,))
        return old, safe


def _back_spot(sa, place, rng, stage, here, taken, gap):
    for g in (gap, SGM.SGM1_SPOT_GAP_M):
        free = [p for p, _k in _ring(sa, place, rng, stage, CVF2_BACK_K, CVF2_WALL_M)
                if all(_d(p, t) >= g for t in taken) and _d(p, place) > _d(here, place)]
        if free:
            return min(free, key=lambda q: (not SGM.tower_ok(sa, q), _d(q, here)))
    return None


def _losses(sa, u, r, now):
    """True when the riders lose men fast or have lost much."""
    men = u.get("men") or 0
    if r["start"] is None:
        r["start"] = men
    r["hist"] = [h for h in r["hist"] if now - h[0] <= CVF2_FAST_S] + [(now, men)]
    start = float(r["start"] or 1)
    return (max(h[1] for h in r["hist"]) - men) / start >= CVF2_FAST_LOSS or (start - men) / start > CVF2_ALL_LOSS


def _blocked(sa, u, r, e, tg, rng, now):
    """(target, True when the unit has shot nothing for CVF2_BLK_S and has no other target)."""
    if not CVF2_BLK_ON or e is None or u.get("ammo") is None:
        r["shot"] = None
        return e, False
    skip = r.setdefault("skip", {})
    for k in [k for k, t in skip.items() if now >= t]:
        skip.pop(k)
    here = _p(u)

    def other():
        return min((f for f in tg if f["id"] not in skip and _d(_p(f), here) <= rng and not _melee(sa, f)),
                   key=lambda f: _d(_p(f), here), default=None)
    if e["id"] in skip:
        e = other() or e
    s = r.get("shot")
    if s is None or s["ammo"] != u["ammo"] or s["id"] != e["id"] or _d(s["pos"], here) > 5.0:
        r["shot"] = {"ammo": u["ammo"], "id": e["id"], "pos": here, "t": now}
        return e, False
    if now - s["t"] < CVF2_BLK_S:
        return e, False
    s["t"] = now
    skip[e["id"]] = now + CVF2_BLK_SKIP_S
    f = other()
    if f is None:
        return e, True
    r["shot"] = {"ammo": u["ammo"], "id": f["id"], "pos": here, "t": now}
    sa.tac.log(CVF2_PREFIX + "%s shot nothing at %s for %d s (blocked line of fire?): shoots %s instead" % (
        u["id"], e["id"], CVF2_BLK_S, f["id"]))
    return f, False


def _melee(sa, f):
    """f is in melee with own men (as the target rule of CVF1)."""
    import twai_siegecover as CVF
    up = sa.tac.elevated(f) is True
    return any((sa.tac.elevated(a) is True) == up and _d(_p(a), _p(f)) <= CVF.CVF1_MELEE_M for a in mem(sa).get("own", ()))


def _out(sa, u, r, sp, rng, taken, tg, now):
    """CVF2c: (True, point) = the unit is under the wall and goes back out to the point, or it stands there and shoots at
    will. (False, None): the other rules go on. Nobody in range from out there: it may stay near."""
    here, o = _p(u), r.get("out")
    if o is not None:
        there = _d(here, sp["pos"]) <= CVF2_AT_M
        if not there and now - o["t"] < CVF2_GO_S:
            return True, sp["pos"]
        if o["ammo"] != u.get("ammo") or not o["there"]:
            o.update(ammo=u.get("ammo"), t=now, there=True)
        if any(_d(_p(e), here) <= rng for e in tg) and now - o["t"] < CVF2_BLK_S:
            return True, None
        r["out"] = None
        return False, None
    wp = SGM._mod(sa).nearest_wall_point(sa.tac.city, here)
    if wp is None or _d(here, wp) >= CVF2_WALL_M - CVF2_OUT_PAD_M or sa.tac.city.is_inside(*here) is True:
        return False, None
    d = max(_d(here, wp), 0.1)
    base = math.atan2(here[1] - wp[1], here[0] - wp[0])
    for g in (SGM.SGM1_SPOT_GAP_M, 0.0):
        for da in (0, 20, -20, 40, -40):
            a = base + math.radians(da)
            k = (CVF2_WALL_M + CVF2_OUT_PAD_M) / math.cos(math.radians(da))
            p = (wp[0] + k * math.cos(a), wp[1] + k * math.sin(a))
            if (_open(sa, p) and _wall_m(sa, p, sp["place"]) >= CVF2_WALL_M and all(_d(p, t) >= g for t in taken)
                    and any(_d(_p(e), p) <= 0.95 * rng for e in tg)):
                r["out"] = {"t": now, "ammo": u.get("ammo"), "there": False}
                sp["pos"], sp["go"], sp["blk"] = p, None, False
                sa.tac.log(CVF2_PREFIX + "%s stands %.0f m from the wall and shoots against it from below: back out to "
                           "(%.0f, %.0f)" % (u["id"], d, p[0], p[1]))
                return True, p
    return False, None


def _step_to(sa, u, sp, e, rng, taken, gap, near_k=None, floor=None):
    """One step from the unit towards the defender e, or None (near enough, the wall is too close, no room)."""
    here, t = _p(u), _p(e)
    d = _d(here, t)
    if floor is None:
        floor = CVF2_WALL_M if CVF2_OUT_ON or u.get("kind") == "cav" else CVF2_FOOT_WALL_M
    keep = (near_k or CVF2_NEAR_K) * rng
    base = math.atan2(t[1] - here[1], t[0] - here[0])
    for g in (gap, SGM.SGM1_SPOT_GAP_M):
        for da in (0, 30, -30, 60, -60):
            a = base + math.radians(da)
            step = min(CVF2_STEP_M, d - keep)
            while step >= CVF2_MIN_STEP_M:
                p = (here[0] + step * math.cos(a), here[1] + step * math.sin(a))
                if (d - _d(p, t) >= CVF2_MIN_STEP_M * 0.6 and _open(sa, p) and _wall_m(sa, p, sp["place"]) >= floor
                        and all(_d(p, q) >= g for q in taken)):
                    return p
                step -= 5.0
    return None


def adjust(sa, st, u, sp, rng, stage, foes, e, held, taken, gap):
    """(target, point) for this tick. point not None: move there now. Else CVF1 goes on with the target (None: walk
    to sp["pos"]). sp is CVF1's spot record, its "pos" may move. held: the engine is still on its way."""
    try:
        uid, here, now, cav = u["id"], _p(u), st["tick"], u.get("kind") == "cav"
        r = _unit(sa, uid)
        if now - r["seen"] > 2:
            r["idle_t"], r["best"], r["walk_t"] = None, 1e9, None
        r["seen"] = now
        if cav and not r["back"] and _losses(sa, u, r, now):
            r["back"] = True
            p = _back_spot(sa, sp["place"], rng, stage, here, taken, gap)
            sa.tac.log(CVF2_PREFIX + "%s loses men (%d of %d left), it goes back to a farther spot" % (
                uid, u.get("men") or 0, r["start"]))
            if p:
                sp["pos"], sp["go"] = p, (p, now)
        if __import__("twai_gateround").on(sa, uid):      # GWR1: on its way round, no step nearer to the wall
            r["idle_t"], r["best"], r["walk_t"] = None, 1e9, None
            return e, None
        tg = defenders(sa, foes)
        mem(sa)["own"] = [a for a in sa.tac.own(st) if a["id"] != uid and not a.get("routing")]
        if CVF2_OUT_ON and not held:
            out, p = _out(sa, u, r, sp, rng, taken, tg, now)
            if out:
                return None, p or here
        e, blk = _blocked(sa, u, r, e, tg, rng, now)
        dist = _d(here, _p(e)) if e is not None else None
        long = cav and e is not None and dist > CVF2_LONG_K * rng
        go = sp.get("go")
        if go is not None:
            q, t0 = go
            if e is not None and not long and not r["back"] and not sp.get("blk"):     # in good range: it stays here
                sp["pos"], sp["go"] = here, None
                return e, None
            if _d(here, q) > CVF2_AT_M and now - t0 < CVF2_GO_S:
                return e, q
            sp["go"] = None
        sp["blk"] = False
        if r["back"] or held:
            return e, None
        if blk:      # CVF2b: a step nearer for a free shot
            p = _step_to(sa, u, sp, e, rng, taken, gap, CVF2_BLK_K)
            if p is not None:
                r["step_t"], r["idle_t"] = now, None
                sp["pos"], sp["go"], sp["blk"] = p, (p, now), True
                sa.tac.log(CVF2_PREFIX + "%s shot nothing at %s for %d s (blocked line of fire?): moves nearer, (%.0f, %.0f), "
                           "%.0f m from it" % (uid, e["id"], CVF2_BLK_S, p[0], p[1], _d(p, _p(e))))
                return e, p
        if e is None:
            if any(_d(here, _p(f)) <= rng for f in tg):       # in range but barred (melee): a step only adds fire
                r["idle_t"] = None
                return e, None
            near = [f for f in tg if _d(_p(f), sp["place"]) <= 80.0] or [f for f in tg if _d(_p(f), sp["place"]) <= rng]
            if not near:
                r["idle_t"] = None
                return e, None
            f = min(near, key=lambda x: _d(_p(x), here))
            d = _d(here, _p(f))
            if r["idle_t"] is None or d < r["best"] - 3.0:    # first look, or still getting nearer
                r["idle_t"], r["best"] = now, d
            if now - r["idle_t"] < CVF2_IDLE_S:
                return e, None
            why = "nobody in range"
        else:
            r["idle_t"] = None
            if not long:
                r["walk_t"] = None
                return e, None
            f, why, d = e, "long shot", dist
            if _d(here, sp["pos"]) > CVF2_AT_M and _d(sp["pos"], _p(f)) <= d - CVF2_MIN_STEP_M:
                if r["walk_t"] is None or d < r["walk_d"] - 3.0:      # its spot is nearer: walk on to it
                    r["walk_t"], r["walk_d"] = now, d
                if now - r["walk_t"] < CVF2_IDLE_S:
                    return e, sp["pos"]
        if now - r["step_t"] < CVF2_STEP_GAP_S:
            return e, None
        p = _step_to(sa, u, sp, f, rng, taken, gap)
        if p is None and e is None and CVF2_OUT_ON:      # owner: nearer than 45 m only when nobody is in range from there
            p = _step_to(sa, u, sp, f, rng, taken, gap, floor=CVF2_FOOT_WALL_M)
        if p is None:
            return e, None
        r["step_t"], r["idle_t"] = now, None
        sp["pos"], sp["go"] = p, (p, now)
        sa.tac.log(CVF2_PREFIX + "%s %s, moves nearer to %s: (%.0f, %.0f), %.0f m from it" % (
            uid, why, f["id"], p[0], p[1], _d(p, _p(f))))
        return e, p
    except Exception as ex:  # noqa
        sa.tac.log(CVF2_PREFIX + "error %r, CVF1 goes on" % (ex,))
        return e, None
