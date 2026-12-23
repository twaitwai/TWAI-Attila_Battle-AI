"""twai_gateround.py - GWR1 (owner 23.12.2026): siege attack, the way to another gate goes round outside of the enemy's range.

Owner: "do the units run along the wall or outside the range of the missiles?" They ran along the wall: TWAI orders the
end point only and the game takes the shortest way. Now: first round the city out of the range of the towers and of the
men on the wall, then straight in to the gate.
Who: the pair at a gate (NEQ1), riders who burn a gate (GAW1), missiles and riders with cover fire (SGM1, CVF1) and the
foot that marches to the hold point of a gate (GQ1). lead() works on the finished orders of the tick, no other writer.
Way: cheapest way on a grid of GWR1_CELL_M. A metre in range costs GWR1_IN to GWR1_IN + GWR1_DEEP (nearer the wall costs
more), the wall and the city are closed. So a field edge or water needs no rule: with no room outside, the way goes as far
from the wall as it can. Used only when it saves GWR1_SAVE_M in range, else the old order stays.
Lead: a move order to the next corner; dropped when the unit gets no nearer to it for GWR1_STUCK_S.
length() gives NEQ1 the way in metres: two pairs set off so that they arrive together. Log "GWR1:". Never raises."""
import heapq
import math

import twai_stageslot as STS
from twai_unitq import dist_pt as _d
from twai_unitq import xz_pos as _p

GWR1_ON = True
GWR1_CELL_M = 16.0
GWR1_MARGIN_M = 15.0     # as SGM1_MARGIN_M, on top of the tower range
GWR1_WALL_M = 165.0      # chosen: range of bows on the wall (up to 150 m) and a margin
GWR1_IN = 3.0            # chosen: cost of a metre at the edge of the range (outside: 1)
GWR1_DEEP = 4.0          # chosen: more cost right at the wall
GWR1_CLOSED_M = 14.0     # the wall line itself (more than half a diagonal step)
GWR1_SAVE_M = 60.0       # chosen: fewer metres in range than this are not worth a way round
GWR1_AT_M = 30.0         # a corner counts as reached
GWR1_GOAL_M = 60.0       # a goal that moved less keeps its way
GWR1_STUCK_S = 40        # as VWP1_STUCK_S
GWR1_GAP_S = 20          # chosen: no march order for this long: a new way next time
GWR1_SPREAD_M = 120.0    # chosen: a group wider than this is not led as one
GWR1_EDGE_M = 20.0       # distance to the edge of the map grid
NAMES = ("NEQ1 run", "GAW1 ride", "Missiles", "Cover fire", "GQ ready", "GQ wait", "GQ support")
LBL = "GWR1: "


class Field:
    """Cost of every cell round the city; the living towers are fixed at the time it is built."""

    def __init__(self, sa):
        import numpy as np
        c = self.c = sa.tac.city
        self.tow = tuple(tuple(t) for t in STS.towers(sa))
        x0, x1, z0, z1 = getattr(c, "bounds", None) or (-1000.0, 1000.0, -1000.0, 1000.0)
        x0, x1, z0, z1 = max(x0, -1000.0), min(x1, 1000.0), max(z0, -1000.0), min(z1, 1000.0)
        self.x0, self.z0 = x0 + GWR1_EDGE_M, z0 + GWR1_EDGE_M
        self.nx = max(2, int((x1 - GWR1_EDGE_M - self.x0) // GWR1_CELL_M) + 1)
        self.nz = max(2, int((z1 - GWR1_EDGE_M - self.z0) // GWR1_CELL_M) + 1)
        X = self.x0 + GWR1_CELL_M * np.arange(self.nx)[:, None] * np.ones((1, self.nz))
        Z = self.z0 + GWR1_CELL_M * np.arange(self.nz)[None, :] * np.ones((self.nx, 1))
        wall = np.full(X.shape, 1e9)
        for (ax, az), (bx, bz) in c.wall_segs:
            dx, dz = bx - ax, bz - az
            t = np.clip(((X - ax) * dx + (Z - az) * dz) / ((dx * dx + dz * dz) or 1.0), 0.0, 1.0)
            np.minimum(wall, np.hypot(X - ax - t * dx, Z - az - t * dz), out=wall)
        r = STS.tower_range(sa)[0] + GWR1_MARGIN_M
        deep = np.clip(1.0 - wall / GWR1_WALL_M, 0.0, 1.0)
        inr = wall < GWR1_WALL_M
        for tx, tz in self.tow:
            d = np.hypot(X - tx, Z - tz)
            inr |= d < r
            np.maximum(deep, np.clip(1.0 - d / r, 0.0, 1.0), out=deep)
        self.inr = inr
        self.cost = np.where(inr, GWR1_IN + GWR1_DEEP * deep, 1.0)
        self.shut = wall < GWR1_CLOSED_M
        self.open = {}

    def cell(self, p):
        return (min(self.nx - 1, max(0, int(round((p[0] - self.x0) / GWR1_CELL_M)))),
                min(self.nz - 1, max(0, int(round((p[1] - self.z0) / GWR1_CELL_M)))))

    def at(self, q):
        return (self.x0 + GWR1_CELL_M * q[0], self.z0 + GWR1_CELL_M * q[1])

    def free(self, q):
        """Outside the city, not in the wall, walkable."""
        r = self.open.get(q)
        if r is None:
            import twai_siege as S
            p = self.at(q)
            r = self.open[q] = bool(not self.shut[q] and self.c.is_inside(p[0], p[1]) is not True and S.walkable(self.c, p))
        return r

    def line(self, a, b):
        """(cost, metres in range, free) of the straight way."""
        n = max(1, int(_d(a, b) / (GWR1_CELL_M / 2.0)))
        s, cost, inr, ok = _d(a, b) / n, 0.0, 0.0, True
        for i in range(n):
            t = (i + 0.5) / n
            q = self.cell((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            cost += s * float(self.cost[q])
            inr += s if self.inr[q] else 0.0
            ok = ok and (self.free(q) or min(t, 1.0 - t) * n * s <= 1.5 * GWR1_CELL_M)      # start and goal may be tight
        return cost, inr, ok

    def way(self, a, b):
        """Corners from a to b with b as the last one, or None."""
        s, g = self.cell(a), self.cell(b)
        best, prev, heap = {s: 0.0}, {}, [(0.0, s)]
        while heap:
            f, q = heapq.heappop(heap)
            if q == g:
                break
            if f > best[q]:
                continue
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    n = (q[0] + dx, q[1] + dz)
                    if (not dx and not dz) or not (0 <= n[0] < self.nx and 0 <= n[1] < self.nz) or (n != g and not self.free(n)):
                        continue
                    w = f + GWR1_CELL_M * (1.4142 if dx and dz else 1.0) * 0.5 * float(self.cost[q] + self.cost[n])
                    if w < best.get(n, 1e18):
                        best[n], prev[n] = w, q
                        heapq.heappush(heap, (w, n))
        if g not in best:
            return None
        cells = [g]
        while cells[-1] != s:
            cells.append(prev[cells[-1]])
        pts = [tuple(a)] + [self.at(q) for q in cells[::-1][1:-1]] + [tuple(b)]
        acc = [0.0]
        for p, q in zip(pts, pts[1:]):
            acc.append(acc[-1] + self.line(p, q)[0])
        out, i = [], 0
        while i < len(pts) - 1:          # the farthest point a straight leg reaches at (nearly) the same cost
            k = i + 1
            for n in range(len(pts) - 1, i + 1, -1):
                c, _r, ok = self.line(pts[i], pts[n])
                if ok and c <= 1.03 * (acc[n] - acc[i]) + 5.0:
                    k = n
                    break
            out.append(pts[k])
            i = k
        return out


def _mem(sa):
    m = getattr(sa, "_gwr1", None)
    if m is None:
        m = sa._gwr1 = {"f": None, "u": {}, "err": False}
    return m


def _field(sa):
    m, c = _mem(sa), sa.tac.city
    if not getattr(c, "wall_segs", None):
        return None
    if m["f"] is None or m["f"].tow != tuple(tuple(t) for t in STS.towers(sa)):
        m["f"] = Field(sa)
    return m["f"]


def corners(sa, a, b):
    """The corners before b, [] = the straight order is good enough."""
    f = _field(sa)
    if f is None or _d(a, b) <= 2 * GWR1_AT_M or f.c.is_inside(a[0], a[1]) is True or f.c.is_inside(b[0], b[1]) is True:
        return []
    _c, old, ok = f.line(a, b)
    if ok and old < GWR1_SAVE_M:
        return []
    w = f.way(a, b)
    if not w or len(w) < 2:
        return []
    new = sum(f.line(p, q)[1] for p, q in zip([a] + w, w))
    return w[:-1] if not ok or old - new >= GWR1_SAVE_M else []


def length(sa, a, b):
    """Metres of the way from a to b as lead() would take it. Never raises."""
    try:
        w = (corners(sa, a, b) if GWR1_ON else []) + [tuple(b)]
        return sum(_d(p, q) for p, q in zip([tuple(a)] + w, w))
    except Exception:  # noqa
        return _d(a, b)


def on(sa, uid):
    """True while this unit is on a way round (clocks that wait for "nearer to the gate" stand still)."""
    s = (getattr(sa, "_gwr1", None) or {}).get("u", {}).get(uid)
    return bool(GWR1_ON and s and s["pts"])


def _next(sa, st, key, ids, here, goal, m):
    """The point to march to now, or None: the order's own goal."""
    now, s = st["tick"], m["u"].get(key)
    if s is None or _d(s["goal"], goal) > GWR1_GOAL_M or now - s["seen"] > GWR1_GAP_S:
        s = m["u"][key] = {"goal": goal, "pts": corners(sa, here, goal), "seen": now, "near": 1e9, "t": now}
        if s["pts"]:
            sa.tac.log(LBL + "%s go round out of range: %s, then to (%.0f, %.0f)" % (
                ", ".join(ids), " ".join("(%.0f, %.0f)" % p for p in s["pts"]), goal[0], goal[1]))
    s["seen"] = now
    pts = s["pts"]
    while pts and (_d(here, pts[0]) <= GWR1_AT_M or (len(pts) > 1 and _d(here, pts[1]) < _d(pts[0], pts[1]) - GWR1_AT_M
                                                     and _field(sa).line(here, pts[1])[2])):
        pts.pop(0)
        s["near"], s["t"] = 1e9, now
    if not pts:
        return None
    d = _d(here, pts[0])
    if d < s["near"] - 3.0:
        s["near"], s["t"] = d, now
    elif now - s["t"] >= GWR1_STUCK_S:
        sa.tac.log(LBL + "%s get no nearer to (%.0f, %.0f) for %d s: straight to the goal" % (
            ", ".join(ids), pts[0][0], pts[0][1], GWR1_STUCK_S))
        s["pts"] = []
        return None
    return pts[0]


def lead(sa, st, groups):
    """Hook at the end of twai_siege.SiegeAttack.step: the same groups, march orders to another gate by corners."""
    if not GWR1_ON or not getattr(sa.tac.city, "wall_segs", None):
        return groups
    m = _mem(sa)
    try:
        own, out = {u["id"]: u for u in sa.tac.own(st)}, []
        for g in groups:
            us = [own[x] for x in g.get("units") or () if x in own]
            if g.get("task") != "move" or not g.get("to") or not us or not str(g.get("name")).startswith(NAMES):
                out.append(g)
                continue
            here = (sum(u["x"] for u in us) / len(us), sum(u["z"] for u in us) / len(us))
            if len(us) > 1 and max(_d(_p(u), here) for u in us) > GWR1_SPREAD_M:
                out.append(g)
                continue
            q = _next(sa, st, us[0]["id"] if len(us) == 1 else g["name"], [u["id"] for u in us], here, tuple(g["to"][:2]), m)
            if q is not None:
                g = dict(g, to=list(q), face=[2 * q[0] - here[0], 2 * q[1] - here[1]])
                if g.get("positions"):
                    g["positions"] = [dict(p, x=q[0], z=q[1]) for p in g["positions"]]
            out.append(g)
        return out
    except Exception as ex:  # noqa
        if not m["err"]:
            m["err"] = True
            sa.tac.log(LBL + "error %r, the straight orders go on" % (ex,))
        return groups
