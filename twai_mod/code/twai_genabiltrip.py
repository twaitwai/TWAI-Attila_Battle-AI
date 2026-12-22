# -*- coding: utf-8 -*-
"""twai_genabiltrip.py - GAP1: the general's trip for rally and inspire in every battle kind (switch GAP1_ON).

Owner 22.12.: routing units never count. Trips of up to 200 m in field, village, fort, siege defence and siege attack,
always at a run, then back to his old place. Cover is good but no condition:
- urgent (important unit in melee at break score GA3_WAVER_AT or more, or two or more low units): no cover needed, down
  to 25 m from enemies that are bound in melee, 40 m from free enemies, tower range allowed;
- otherwise useful: another own fighting unit near the spot, 40 m from any enemy, no tower range.
He stays away only when free enemy riders catch him on the way, when he is worn, or when the unit breaks before he is
there (rough estimate). The spot is behind or beside the unit, never in front of it.

One state machine per battle (GenAbil._gap1): idle -> out (run to the spot, use at once when in reach) -> back -> idle.
Also here: the need test the reflex shares with the trip, the ability times of Attila's data (twai_game.py
GENABIL_DATA_TIMES; Rome II has no twai_game.py and keeps the GA3 values) and the use report 15 s later.
Every public function catches its errors: GAP1 never raises. Log prefix "GAP1: "."""
import math

import twai_breakuse as BU

GAP1_ON = True              # switch (off: the old step-up, trigger and ability times exactly)
TRIP_MAX_M = 200.0          # owner 22.12.: trip up to 200 m from his place
SAFE_M = 40.0               # owner 22.12.: distance to free enemies, and to any enemy when the trip is only useful
SAFE_BOUND_M = 25.0         # owner 22.12.: urgent: distance to enemies that are bound in melee
MELEE_M = 45.0              # "in melee": the old rule of the reflex
GEN_MELEE_M = 20.0          # chosen: an enemy this near the general: he fights, no trip
COVER_M = 60.0              # chosen: a useful trip needs another own fighting unit this near the spot
ARRIVE_M = 8.0              # chosen: this near the spot he is there
HOME_M = 6.0                # chosen: this near his old place he is back (short trips run too)
HOLD_S = 3.0                # chosen: after the send he waits this long for the game's answer
RESERVE_S = 8.0             # chosen: time reserve on the way (at least; or 20 % of the way time)
GRACE_S = 8.0               # chosen: a need that flickers away this long does not end the trip
STALE_S = 10.0              # chosen: so long without a call (another order for him) ends the trip
BREAK_AT = 100.0            # guessed: the unit breaks at this H1 break score (for "he would come too late")
WATCH_S = 15                # brief: the use report comes this many seconds later
SPEED_RIDER, SPEED_FOOT = 7.0, 3.5   # guessed: run speed m/s when the unit data has none
GATE_PASS_M = 20.0          # chosen: a way that crosses the wall line this near an open gate passes through the gate
GATE_OWN_M, GATE_FOE_M = 60.0, 30.0  # chosen: own foot inside and no enemy inside this near: the gate area is held
WALL_OFF_M = 5.0            # chosen: the spot keeps this clear of the wall (he never climbs)
LBL = "GAP1: "


def _ga():
    import twai_genabil as GA   # late: twai_genabil imports this module
    return GA


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _p(u):
    return (u["x"], u["z"])


def on():
    """The trigger and time rules of GAP1 (they build on the GA3 rules)."""
    return bool(GAP1_ON and _ga().GA3_ON)


def trips_on():
    return bool(on() and _ga().GA3S_ON)


# ---------------------------------------------------------------------- ability times (Attila data)
def row(ga, key):
    """(range, recharge, active, uses) of the game's own data row for `key`, or None (switch off, Rome II, no data)."""
    GA = _ga()
    if not (on() and getattr(GA._GM, "GENABIL_DATA_TIMES", False)):
        return None
    w = ga.wire.get(key)
    if not w or w[0] not in getattr(ga, "gap_rows", ()):
        return None
    return ga.info[w[0]]


def active_s(ga, key):
    r = row(ga, key)
    return r[2] if r else _ga().GA3_ACTIVE_S


def cooldown(ga, key):
    r = row(ga, key)
    return r[1] if r else _ga().GA3_CD.get(key, ga.info.get(key, (75, 240, 60, 3))[1])


def _blocked_at(ga, key, ids, t):
    """ga3_blocked without its log: would the use be held back at tick t?"""
    GA = _ga()
    for fam, keys in (("rally", GA.GA3_RALLY_KEYS), ("inspire", GA.GA3_INSPIRE_KEYS)):
        c = ga.ga3_cover.get(fam)
        if not c:
            continue
        if key in keys:
            if t - c[0] < active_s(ga, key):
                return True
        elif t - c[0] < GA.GA3_OVERLAP_S and ids & c[1]:
            return True
    return False


# ---------------------------------------------------------------------- walls and gates
class _Ground:
    """Walls of a city (nothing in the field): what a straight line may not cross."""

    def __init__(self, tac):
        self.tac = tac
        self.city = getattr(tac, "city", None)
        self.segs = getattr(self.city, "wall_segs", None) or []
        sa = getattr(tac, "siege_attack", None)
        gates = getattr(self.city, "gates", None) or []
        if sa is not None:
            gates = [g for g in gates if g.get("name") in sa.open_gates]
        self.holes = [tuple(g["pos"]) for g in gates if g.get("pos")]

    def crosses(self, a, b):
        for s, t in self.segs:
            def side(p, q, r):
                return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
            d1, d2 = side(s, t, a), side(s, t, b)
            if d1 * d2 < 0 and side(a, b, s) * side(a, b, t) < 0:
                k = d1 / (d1 - d2)
                x = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
                if not any(_d(x, h) <= GATE_PASS_M for h in self.holes):
                    return True
        return False

    def apart(self, u, e):
        """No melee between own u and enemy e although near: one on the wall and the other not, or the wall between."""
        if not self.segs:
            return False
        up, eup = self.tac.elevated(u) is True, self.tac.elevated(e) is True
        return up != eup if (up or eup) else self.crosses(_p(u), _p(e))


def _enemy(e):
    return (e.get("men") or 0) > 0 and not e.get("routing") and not e.get("ghost")


def fighting(tac, u, foes, gr=None):
    """u is in melee: not routing, an enemy that fights within MELEE_M on the same side of the wall."""
    gr = gr or _Ground(tac)
    return bool(not u.get("routing") and (u.get("men") or 0) > 0 and any(
        _enemy(e) and _d(_p(e), _p(u)) < MELEE_M and not gr.apart(u, e) for e in foes))


def low(ga, tac, units, foes, now, gr=None):
    """Units that need a rally: in melee, not routing, important at GA3_IMPORTANT_AT, others at GA3_WAVER_AT."""
    GA, gr = _ga(), gr or _Ground(tac)
    return [u for u in units if fighting(tac, u, foes, gr)
            and ga.ga3_low(tac, u, foes, now, GA.GA3_IMPORTANT_AT if ga.ga3_important(tac, u) else GA.GA3_WAVER_AT)]


def _need(ga, tac, units):
    """GA3 rally rule: an important unit, or two or more."""
    return len(units) >= 2 or any(ga.ga3_important(tac, u) for u in units)


def _needy(ga, tac, units, foes, now, gr):
    """Units that need an inspire (GA3 rule), in melee."""
    GA = _ga()
    return [u for u in units if fighting(tac, u, foes, gr)
            and (ga.ga3_important(tac, u) or ga.ga3_low(tac, u, foes, now, GA.GA3_INSPIRE_AT))]


def _inspire_ok(ga, tac, cov, foes, now):
    GA = _ga()
    return (len(cov) >= GA.INSPIRE_UNITS and sum(u["men"] for u in cov) >= GA.INSPIRE_MEN
            and any(ga.ga3_low(tac, u, foes, now, GA.GA3_INSPIRE_AT) or ga.ga3_losing(tac, u, foes, now) for u in cov))


def _urgent(ga, tac, cov):
    GA = _ga()
    if len(cov) >= 2:
        return True
    return any(ga.ga3_important(tac, u) and (BU.score(tac, u) or 0) >= GA.GA3_WAVER_AT for u in cov)


# ---------------------------------------------------------------------- the general
def _speed(tac, g):
    try:
        v = float(tac.db.get(g["type"])["speed_run"])
        if v > 0:
            return v
    except Exception:  # noqa
        pass
    return SPEED_RIDER if g.get("kind") == "cav" else SPEED_FOOT


def _main_general(tac, st):
    """The general whose abilities GenAbil.lines sends: the first one."""
    return next((u for u in tac.own(st) if tac.is_general(u) and u.get("kind") != "ship"), None)


def _unfit(tac, st, g, foes, gr):
    """Why he may not be on a trip now, else None."""
    busy = _ga().step_busy(tac)
    if busy:
        return busy
    if g.get("routing") or (g.get("men") or 0) <= 0:
        return "he routs"
    try:   # the GN1 worn terms (as SGC1)
        import twai_genescape as GE, twai_genplus as GNP, twai_genstrike as GS  # noqa: E401
        if GE._level(tac, g["id"]) >= GNP.GN1_END_LEVEL or GS.men_share(tac, g) < GNP.GN1_END_MEN:
            return "he is worn"
    except Exception:  # noqa
        pass
    if any(_enemy(e) and _d(_p(e), _p(g)) < GEN_MELEE_M and not gr.apart(g, e) for e in foes):
        return "he is in melee"
    return None


# ---------------------------------------------------------------------- the way
class _Siege:
    """Siege attack: the way goes around no wall; it goes through an open gate or stays on his side."""

    def __init__(self, sa, st, gq, cin):
        self.sa, self.st, self.gq, self.cin = sa, st, gq, cin

    def held(self, gate, foes):
        """Own foot inside at the gate and no enemy inside near it."""
        tac, inside = self.sa.tac, self.sa.tac.city.is_inside
        at = tuple(gate["pos"])
        foot = any(not tac.is_general(u) and u.get("kind") != "cav" and _d(_p(u), at) <= GATE_OWN_M
                   and inside(u["x"], u["z"]) is True and tac.elevated(u) is not True for u in tac.own(self.st))
        return foot and not any(_enemy(e) and _d(_p(e), at) <= GATE_FOE_M and inside(e["x"], e["z"]) is True
                                and tac.elevated(e) is not True for e in foes)

    def way(self, a, p, uid, foes, gr):
        """Waypoints ending in p, or None."""
        sa, c = self.sa, self.sa.tac.city
        a_in, p_in = c.is_inside(a[0], a[1]) is True, c.is_inside(p[0], p[1]) is True
        if a_in == p_in:
            return None if gr.crosses(a, p) else [p]
        if p_in and not (sa.phase == "city" and self.cin and (self.gq is None or uid in self.gq)):
            return None   # in only when the foot is in the city and the gate queue lets him through
        best = None
        for g in c.gates:
            if g.get("name") not in sa.open_gates or (p_in and not self.held(g, foes)):
                continue
            mid = [tuple(g.get("outside") or g["pos"]), tuple(g["pos"]), tuple(sa.inner_target(g))]
            pts = (mid if p_in else mid[::-1]) + [p]
            if not any(gr.crosses(x, y) for x, y in zip([a] + pts, pts)):
                if best is None or _length(a, pts) < _length(a, best):
                    best = pts
        return best

    def in_tower_range(self, a, pts):
        import twai_stageslot as STS
        STS.note(self.sa, self.st)
        towers, r = STS.towers(self.sa), STS.tower_range(self.sa)[0]
        return any(_d(q, t) <= r for q, _ in _samples(a, pts) for t in towers)


def _length(a, pts):
    return sum(_d(x, y) for x, y in zip([a] + pts, pts))


def _samples(a, pts, step=20.0):
    """(point, metres walked) along the way, without the start."""
    out, done = [], 0.0
    for x, y in zip([a] + pts, pts):
        L = _d(x, y)
        n = max(1, int(math.ceil(L / step)))
        for i in range(1, n + 1):
            out.append(((x[0] + (y[0] - x[0]) * i / n, x[1] + (y[1] - x[1]) * i / n), done + L * i / n))
        done += L
    return out


# ---------------------------------------------------------------------- the spot
class _Ctx:
    """One step: everything the spot tests need."""

    def __init__(self, ga, st, tac, g, foes, keep, sx):
        self.ga, self.st, self.tac, self.g, self.keep, self.sx = ga, st, tac, g, keep, sx
        self.now = st["tick"]
        self.gr = _Ground(tac)
        self.foes = [e for e in foes if _enemy(e)]
        self.own = [u for u in tac.own(st) if u["id"] != g["id"] and not u.get("routing") and u.get("men", 0) > 0]
        self.fight = [u for u in self.own if fighting(tac, u, self.foes, self.gr)]
        self.riders = None
        self.speed = _speed(tac, g)

    def pool(self, kind):
        if kind == "rally":
            return low(self.ga, self.tac, self.fight, self.foes, self.now, self.gr)
        return _needy(self.ga, self.tac, self.fight, self.foes, self.now, self.gr)

    def cover(self, kind, key, p, pool):
        if kind == "inspire":
            return self.ga.inspire_cover(self.st, self.tac, self.g, p, key, pool)
        return [u for u in pool if _d(_p(u), p) <= self.ga.reach(key)]

    def meets(self, kind, cov, strict):
        if kind == "inspire":
            return _inspire_ok(self.ga, self.tac, cov, self.foes, self.now)
        return _need(self.ga, self.tac, cov) if strict else bool(cov)

    def behind(self, u):
        """Unit vector from the enemies at u to u."""
        es = [e for e in self.foes if _d(_p(e), _p(u)) < MELEE_M and not self.gr.apart(u, e)]
        if not es:
            return None
        v = (u["x"] - sum(e["x"] for e in es) / len(es), u["z"] - sum(e["z"] for e in es) / len(es))
        L = math.hypot(*v)
        return (v[0] / L, v[1] / L) if L > 1.0 else None

    def spots(self, n, R):
        """Candidate points behind and beside unit n."""
        GA, b, gp = _ga(), self.behind(n), _p(self.g)
        v = (gp[0] - n["x"], gp[1] - n["z"])
        L = math.hypot(*v) or 1.0
        v = (v[0] / L, v[1] / L)
        dirs = [v]
        if b is not None:
            for a in (0.0, 45.0, -45.0, 90.0, -90.0):
                c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                dirs.append((b[0] * c - b[1] * s, b[0] * s + b[1] * c))
        s = max(10.0, min(GA.STEP_STANDOFF_M, R - 10.0))
        for d in (s, 0.6 * s, 10.0):
            for u in dirs:
                yield (n["x"] + u[0] * d, n["z"] + u[1] * d)
        if self.sx is not None and self.gr.segs:   # outside the wall, in reach of a unit on or just behind it
            import twai_siege as SG
            q = SG.nearest_wall_point(self.sx.sa.tac.city, _p(n))
            if q is not None and _d(q, _p(n)) <= R:
                out = SG.wall_normal_out(self.sx.sa.tac.city, q)
                if out is not None:
                    for d in (WALL_OFF_M + 3.0, WALL_OFF_M + 15.0):
                        yield (q[0] + out[0] * d, q[1] + out[1] * d)

    def covered(self, p, urgent, first):
        """Cover for a useful trip: another own fighting unit near the spot."""
        return urgent or any(u["id"] != first and _d(_p(u), p) <= COVER_M for u in self.fight)

    def safe(self, p, cov, urgent):
        """Enemy distances, never in front of the unit, clear of the wall."""
        for u in cov:
            b = self.behind(u)
            v = (p[0] - u["x"], p[1] - u["z"])
            if b is not None and v[0] * b[0] + v[1] * b[1] < -0.3 * math.hypot(*v) and math.hypot(*v) > 5.0:
                return False
        for e in self.foes:
            d = _d(_p(e), p)
            if d >= SAFE_M or (self.gr.segs and (self.tac.elevated(e) is True or self.gr.crosses(_p(e), p))):
                continue   # on the wall or behind it: he cannot reach him
            if not (urgent and d >= SAFE_BOUND_M and any(_d(_p(u), _p(e)) < MELEE_M for u in self.fight)):
                return False
        wd = getattr(self.tac.city, "wall_dist", None) if self.gr.segs else None
        return not (wd and wd(p[0], p[1]) < WALL_OFF_M)

    def way(self, p, urgent):
        """(waypoints ending in p, metres) or None."""
        a = _p(self.g)
        if self.sx is None:
            pts = None if self.gr.crosses(a, p) else [p]
        else:
            pts = self.sx.way(a, p, self.g["id"], self.foes, self.gr)
        if pts is None or (self.sx is not None and not urgent and self.sx.in_tower_range(a, pts)):
            return None
        return pts, _length(a, pts)

    def caught(self, pts):
        """A free enemy rider is at some point of the way before he is."""
        if self.riders is None:
            own = self.tac.own(self.st)
            self.riders = [(e, _speed(self.tac, e)) for e in self.foes if self.tac.is_free_cav(e, own, True)]
        for q, walked in _samples(_p(self.g), pts):
            for e, ve in self.riders:
                if _d(_p(e), q) / ve <= walked / self.speed and not self.gr.crosses(_p(e), q):
                    return True
        return False


def _too_late(S, tac, cov, eta):
    """All covered units break before he is there (rise of the break score over the last seconds)."""
    def breaks(u):
        h = S["hist"].get(u["id"]) or []
        if len(h) < 2 or h[-1][0] - h[0][0] < 4:
            return False
        rate = (h[-1][1] - h[0][1]) / float(h[-1][0] - h[0][0])
        return rate > 0 and (BREAK_AT - h[-1][1]) / rate < eta
    return bool(cov) and all(breaks(u) for u in cov)


def _search(S, x, kind, origin, strict, sticky):
    """Best spot for a trip of `kind`, or None: dict(p, ids, key, urgent, pts, length, eta, kind)."""
    ga, tac, gp = x.ga, x.tac, _p(x.g)
    key = ga.pick(kind, x.now + TRIP_MAX_M / x.speed)   # ready at the latest on arrival (checked again below)
    if key is None:
        return None
    pool = x.pool(kind)
    if strict and (not x.meets(kind, pool, True) or x.meets(kind, x.cover(kind, key, gp, pool), True)):
        return None   # nothing to do, or in reach from here: the reflex uses it
    R = ga.reach(key) if kind == "rally" else ga.inspire_reach(key)
    cands = []
    for n in pool:
        if _d(origin, _p(n)) > TRIP_MAX_M + R:
            continue
        for p in x.spots(n, R):
            p = tac.clamp_to_map(p)
            p = x.keep(p) if x.keep else p
            if p is None or _d(origin, p) > TRIP_MAX_M:
                continue
            cov = x.cover(kind, key, p, pool)
            if not cov or not x.meets(kind, cov, strict):
                continue
            urgent = kind == "rally" and (sticky or _urgent(ga, tac, cov))
            score = (urgent, any(ga.ga3_important(tac, u) for u in cov), len(cov), -_d(gp, p))
            cands.append((score, p, cov, urgent, n["id"]))
    for _, p, cov, urgent, first in sorted(cands, key=lambda c: c[0], reverse=True):
        if not (x.safe(p, cov, urgent) and x.covered(p, urgent, first)):
            continue
        way = x.way(p, urgent)
        if way is None or way[1] > TRIP_MAX_M or x.caught(way[0]):
            continue
        eta = way[1] / x.speed
        ids = {u["id"] for u in cov}
        key2 = ga.pick(kind, x.now + eta)
        if key2 is None or _blocked_at(ga, key2, ids, x.now + eta) or _too_late(S, tac, cov, eta):
            continue
        return {"p": p, "ids": ids, "key": key2, "kind": kind, "urgent": urgent, "pts": way[0], "length": way[1],
                "eta": eta, "first": first}
    return None


# ---------------------------------------------------------------------- state
def _state(ga, now):
    S = ga.__dict__.get("_gap1")
    if S is None or now < S["t"]:   # a new battle: the tick went back
        S = ga._gap1 = {"trip": None, "cool": -99.0, "watch": [], "hist": {}, "t": now, "err": False}
    S["t"] = now
    return S


def _note_scores(S, tac, st):
    now = st["tick"]
    for u in tac.own(st):
        s = BU.score(tac, u)
        if s is None:
            continue
        h = S["hist"].setdefault(u["id"], [])
        if not h or h[-1][0] != now:
            h.append((now, s))
        while h and now - h[0][0] > 15:
            h.pop(0)


def _why(x, best):
    s = ["%s break %s" % (u["id"], BU.score(x.tac, u)) for u in x.own if u["id"] in best["ids"]]
    return "%s: %s" % ("urgent" if best["urgent"] else "useful", ", ".join(s))


def _limit(eta):
    return eta + max(RESERVE_S, 0.2 * eta)


def _turn_back(S, x, trip, why):
    """End of the way out: run back to his old place."""
    w = x.way(trip["origin"], True)   # through the gate when he is inside
    d = w[1] if w else _d(_p(x.g), trip["origin"])
    trip.update(phase="back", t=x.now, limit=_limit(d / x.speed))
    x.ga.log(LBL + "general %s %s; runs back (%.0f m)%s"
             % (x.g["id"], why, d, "" if trip["used"] else ", nothing used"))


def _end(S, ga, trip, why):
    if not trip["used"]:
        S["cool"] = S["t"]
    S["trip"] = None
    ga.log(LBL + "general %s %s" % (trip["gid"], why))


def _start(S, x):
    if S["trip"] or x.now - S["cool"] < _ga().STEP_COOL_S:
        return
    for kind in ("rally", "inspire"):
        best = _search(S, x, kind, _p(x.g), True, False)
        if best:
            S["trip"] = {"phase": "out", "gid": x.g["id"], "origin": _p(x.g), "t": x.now, "need_t": x.now,
                         "seen": x.now, "limit": _limit(best["eta"]), "max": 2 * _limit(best["eta"]) + HOLD_S,
                         "used": False, "sent": None, "p": best["p"], "pts": best["pts"], "ids": best["ids"],
                         "key": best["key"], "kind": kind, "urgent": best["urgent"], "first": best["first"]}
            x.ga.log(LBL + "general %s runs to %s %s (spot %.0f m away; %s)" % (
                x.g["id"], kind, ",".join(sorted(best["ids"])), best["length"], _why(x, best)))
            return


def _out(S, x, trip):
    ga = x.ga
    if trip["sent"] is not None:   # sent is not accepted: a refused level is retried after the gap
        t, key = trip["sent"], trip["key"]
        if ga.last.get(key) != t:
            trip["sent"], trip["used"] = None, False   # refused: time for the next level after the gap
            for fam in [f for f, c in ga.ga3_cover.items() if c[0] == t]:
                del ga.ga3_cover[fam]   # nothing is at work on the units
            trip["limit"] = x.now - trip["t"] + _ga().GAP_S + RESERVE_S
            trip["max"] = max(trip["max"], trip["limit"])
        elif ga.ga3.get(key, {}).get("act") == t or x.now - t >= HOLD_S:
            _turn_back(S, x, trip, "has used %s" % trip["kind"])
            return
        else:
            return
    if x.now - trip["t"] > min(trip["limit"], trip["max"]):
        return _turn_back(S, x, trip, "takes too long")
    pool = x.pool(trip["kind"])
    cov = x.cover(trip["kind"], trip["key"], trip["p"], pool)
    way = x.way(trip["p"], trip["urgent"]) if cov and x.meets(trip["kind"], cov, False) else None
    if way and x.safe(trip["p"], cov, trip["urgent"]) and x.covered(trip["p"], trip["urgent"], trip["first"]) \
            and not x.caught(way[0]) and ga.pick(trip["kind"], x.now + way[1] / x.speed):
        trip["need_t"], trip["pts"] = x.now, way[0]
        return
    best = _search(S, x, trip["kind"], trip["origin"], False, trip["urgent"])
    if best:
        if best["ids"] != trip["ids"]:
            ga.log(LBL + "general %s turns to %s (spot %.0f m away; %s)" % (
                x.g["id"], ",".join(sorted(best["ids"])), best["length"], _why(x, best)))
        trip.update(p=best["p"], pts=best["pts"], ids=best["ids"], key=best["key"], urgent=best["urgent"],
                    first=best["first"], need_t=x.now, limit=x.now - trip["t"] + _limit(best["eta"]))
        return
    if not any(u["id"] in trip["ids"] for u in x.own):
        return _turn_back(S, x, trip, "has no unit left to reach (%s rout or are gone)" % ",".join(sorted(trip["ids"])))
    if ga.pick(trip["kind"], x.now + _d(_p(x.g), trip["p"]) / x.speed) is None:
        return _turn_back(S, x, trip, "finds %s not ready" % trip["kind"])
    w = x.way(trip["p"], trip["urgent"])
    if w is None or x.caught(w[0]):
        return _turn_back(S, x, trip, "would be caught by enemy riders" if w else "has no way any more")
    if not x.safe(trip["p"], cov, trip["urgent"]):   # danger has no grace
        return _turn_back(S, x, trip, "finds no safe spot any more")
    if x.now - trip["need_t"] > GRACE_S:   # need and cover may flicker
        return _turn_back(S, x, trip, "has no need or cover any more")


def _step(ga, g, home, st, tac, foes, keep, sx):
    S = _state(ga, st["tick"])
    main = _main_general(tac, st)
    if main is None or main["id"] != g["id"]:
        return None
    trip = S["trip"]
    if trip and (st["tick"] - trip["seen"] > STALE_S or trip["gid"] != g["id"]):
        _end(S, ga, trip, "had other orders, trip over")
        trip = None
    _note_scores(S, tac, st)
    x = _Ctx(ga, st, tac, g, foes, keep, sx)
    why = _unfit(tac, st, g, x.foes, x.gr)
    if why:
        if trip:
            _end(S, ga, trip, "ends the trip: %s%s" % (why, "" if trip["used"] else ", nothing used"))
        return None
    if not trip:
        if not ga.avail:
            return None
        _start(S, x)
        trip = S["trip"]
        if not trip:
            return None
    trip["seen"] = x.now
    if trip["phase"] == "out":
        _out(S, x, trip)
    if trip["phase"] == "out":
        return trip["p"]
    gp = _p(g)
    if _d(gp, trip["origin"]) <= HOME_M or (home is not None and _d(gp, home) <= HOME_M) \
            or x.now - trip["t"] > trip["limit"]:
        _end(S, ga, trip, "is back")
        return None
    return trip["origin"] if home is None else None   # with a home the caller's normal place is the way back


def _fail(ga, ex):
    S = ga.__dict__.get("_gap1") or {}
    S["trip"] = None
    S["cool"] = S.get("t", -99.0)   # no restart loop on a repeating error
    if not S.get("err"):
        S["err"] = True
        ga.log(LBL + "error %r, no trip" % (ex,))


# ---------------------------------------------------------------------- hooks
def step(ga, g, home, st, tac, foes, keep=None, sx=None):
    """GenAbil.step_spot: the trip's spot (run there), or None (the caller's normal place). `home` = that normal place;
    without one the way back returns the point where he started."""
    try:
        return _step(ga, g, home, st, tac, foes, keep, sx)
    except Exception as ex:  # noqa: BLE001
        _fail(ga, ex)
        return None


def fast(tac, g):
    """True while the general is on a trip, out or back: every order then runs."""
    try:
        S = getattr(tac, "gabil", None).__dict__.get("_gap1")
        return bool(trips_on() and S and S["trip"] and S["trip"]["gid"] == g["id"])
    except Exception:  # noqa
        return False


def evade(tac, g, uncovered, own):
    """Field: on the way out only near enemies make him evade (25 m bound, 40 m free). Riders that would catch him are
    the trip's own test, which turns him back."""
    try:
        if not fast(tac, g) or tac.gabil._gap1["trip"]["phase"] != "out":
            return uncovered
        return [e for e in uncovered if _d(_p(e), _p(g)) < SAFE_M and (
            _d(_p(e), _p(g)) < SAFE_BOUND_M
            or not any(u["id"] != g["id"] and _d(_p(u), _p(e)) < MELEE_M for u in own))]
    except Exception:  # noqa
        return uncovered


def threat(sa, st, general, busy):
    """SiegeAttack after SGC1 and SGB1: a general they took (busy) ends his trip; no new one in this step."""
    sa._gap1_threat = any(u["id"] in busy for u in general)
    try:
        ga = getattr(sa.tac, "gabil", None)
        if ga is None or not sa._gap1_threat:
            return
        S = _state(ga, st["tick"])
        if S["trip"] and S["trip"]["gid"] in busy:
            _end(S, ga, S["trip"], "ends the trip: threat near him (counter-charge or help)")
    except Exception as ex:  # noqa: BLE001
        _fail(sa.tac.gabil, ex)


def claims(tac, st, g, foes, now):
    """GEN3 rides no rear strike while the general is on a trip or one is due: that own unit, or None."""
    try:
        ga = tac.gabil
        S = _state(ga, now)
        if S["trip"] and S["trip"]["gid"] == g["id"]:
            return next((u for u in tac.own(st) if u["id"] in S["trip"]["ids"]), None)
        key = ga.pick("rally", now)
        if key is None or now - S["cool"] < _ga().STEP_COOL_S:
            return None
        cand = low(ga, tac, [u for u in tac.own(st) if u["id"] != g["id"]], foes, now)
        if not _need(ga, tac, cand):
            return None
        R = ga.reach(key)
        return next((u for u in cand if R < _d(_p(u), _p(g)) <= TRIP_MAX_M), None)
    except Exception as ex:  # noqa: BLE001
        _fail(tac.gabil, ex)
        return None


def outside(sa, g):
    """True while g is on a trip to a spot outside the walls: he needs no place in the gate queue."""
    try:
        if not fast(sa.tac, g):
            return False
        p = sa.tac.gabil._gap1["trip"]["p"]
        return sa.tac.city.is_inside(g["x"], g["z"]) is not True and sa.tac.city.is_inside(p[0], p[1]) is not True
    except Exception:  # noqa
        return False


def siege(sa, st, foes, g, home, gate, gq, cin):
    """SiegeAttack's general slot: (group, why) for a trip order instead of the slot, or None. SGC1 and SGB1 come first:
    the general they ordered is not asked, a threat near him (sa._gap1_threat) ends the trip."""
    tac, ga = sa.tac, getattr(sa.tac, "gabil", None)
    if ga is None or not trips_on():
        return None
    try:
        S = _state(ga, st["tick"])
        job = g["id"] in sa.jobs or g["id"] in getattr(sa, "reocc", {}) or tac.elevated(g) is True
        if job or getattr(sa, "_gap1_threat", False):
            if S["trip"] and S["trip"]["gid"] == g["id"]:
                _end(S, ga, S["trip"], "ends the trip: %s" % ("siege job or on the wall" if job else "threat near him"))
            return None
        sx = _Siege(sa, st, gq, cin)
        p = step(ga, g, home, st, tac, foes, None, sx)
        if not fast(tac, g):
            return None
        gr = _Ground(tac)
        to = p if p is not None else home
        gp = _p(g)
        pts = sx.way(gp, to, g["id"], [e for e in foes if _enemy(e)], gr) or [to]
        while len(pts) > 1 and (_d(gp, pts[0]) <= ARRIVE_M
                                or (_d(gp, pts[1]) < _d(pts[0], pts[1]) and not gr.crosses(gp, pts[1]))):
            pts = pts[1:]   # passed: the executor starts its route anew with every order, he must not turn around
        why = "GAP1: trip for %s" % S["trip"]["kind"] if p is not None else "GAP1: runs back"
        grp = {"name": "General %s" % g["id"], "units": [g["id"]], "task": "move", "to": list(to), "shape": "free",
               "positions": [{"unit": g["id"], "x": to[0], "z": to[1]}], "face": list(gate["pos"]), "run": True}
        if len(pts) > 1:
            grp["waypoints"] = [list(q) for q in pts[:-1]]
        return grp, why
    except Exception as ex:  # noqa: BLE001
        _fail(ga, ex)
        return None


def want(ga, st, tac, foes, g, gp, now):
    """GenAbil.lines: (key, why, unit ids) when the running trip is in reach of its units, else None."""
    try:
        S = ga.__dict__.get("_gap1")
        trip = S and S["trip"]
        if not (trips_on() and trip and trip["phase"] == "out" and trip["gid"] == g["id"] and trip["sent"] is None):
            return None
        kind, key = trip["kind"], ga.pick(trip["kind"], now)
        if key is None or now - trip["seen"] > STALE_S or now - trip["need_t"] > GRACE_S:
            return None
        gr = _Ground(tac)
        live = [u for u in tac.own(st) if u["id"] in trip["ids"] and fighting(tac, u, foes, gr)]
        R = ga.reach(key) if kind == "rally" else ga.inspire_reach(key)
        cov = [u for u in live if _d(_p(u), gp) <= R]
        if kind == "inspire":
            cov = ga.inspire_cover(st, tac, g, gp, key, live)
            if not _inspire_ok(ga, tac, cov, foes, now):
                return None
        if not cov or (len(cov) < len(live) and _d(gp, trip["p"]) > ARRIVE_M):
            return None
        trip["key"] = key
        return key, "GAP1 trip %s: %s in reach" % (kind, ",".join(u["id"] for u in cov[:4])), [u["id"] for u in cov]
    except Exception as ex:  # noqa: BLE001
        _fail(ga, ex)
        return None


def sent(ga, st, tac, foes, g, gp, key, now):
    """GenAbil.lines after a rally or inspire order: log the units in reach, watch them, end the way out."""
    try:
        GA = _ga()
        kind = "rally" if key in GA.GA3_RALLY_KEYS else "inspire" if key in GA.GA3_INSPIRE_KEYS else None
        if not on() or kind is None:
            return
        S = _state(ga, now)
        gr = _Ground(tac)
        own = [u for u in tac.own(st) if u["id"] != g["id"] and fighting(tac, u, foes, gr)]
        cov = (ga.inspire_cover(st, tac, g, gp, key, own) if key in GA.GA3_INSPIRE_KEYS and key != "com_rally_and_inspire"
               else [u for u in own if _d(_p(u), gp) <= ga.reach(key)])
        ga.log(LBL + "%s used by %s: %d fighting own units in reach%s" % (
            key, g["id"], len(cov), " (%s)" % ", ".join(u["id"] for u in cov) if cov else ""))
        S["watch"].append((now + WATCH_S, key, {u["id"]: BU.score(tac, u) for u in cov}))
        trip = S["trip"]
        if trip and trip["phase"] == "out" and trip["gid"] == g["id"] and \
                (key in (GA.GA3_RALLY_KEYS if trip["kind"] == "rally" else GA.GA3_INSPIRE_KEYS)):
            trip.update(sent=now, used=True, key=key)
    except Exception as ex:  # noqa: BLE001
        _fail(ga, ex)


def tick(ga, st, tac):
    """GenAbil.lines every step: the break scores WATCH_S after a use."""
    try:
        S = ga.__dict__.get("_gap1")
        if not S or not S["watch"]:
            return
        now = st["tick"]
        for w in [w for w in S["watch"] if now >= w[0]]:
            S["watch"].remove(w)
            by = {u["id"]: u for u in tac.own(st)}
            ga.log(LBL + "%d s after %s: %s" % (WATCH_S, w[1], ", ".join(
                "%s break %s -> %s" % (i, "?" if s is None else s,
                                       BU.score(tac, by[i]) if i in by else "routs or gone")
                for i, s in sorted(w[2].items())) or "no unit was in reach"))
    except Exception as ex:  # noqa: BLE001
        _fail(ga, ex)
