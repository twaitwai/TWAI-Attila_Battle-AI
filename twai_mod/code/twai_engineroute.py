"""twai_engineroute.py - VWP1: siege engines drive round rocks and houses by waypoints, up to 50 m before the wall.

Owner 22.12. (idea of 21.12., was parked): the ram is steered through rocks and often stops; read the map, pass the rocks
with a safety distance, let the towers come along piece by piece (RFT1 convoy), about 50 m before the wall everybody gets
its own order. Sessions 20261222_124227 to _150618 (eastern_city_a): the ram drives about 1.0 m/s in the open, 0.4 to 0.7
at the rocks (0, 168) and (-18, 139) and at the fence line z 80.
The map gives points (rocks, houses, fences) and outlines (house blocks, cliffs), no footprints: the radii are guessed.
Route: once per engine a cheapest way on a grid of VWP1_CELL_M from the engine to a point VWP1_END_M before its target.
Solid things are closed with their radius + VWP1_HALF_M, up to VWP1_CLEAR_M more it costs extra; for a ram a fence costs
extra too (towers drove over the fences at full speed, 1.65 m/s).
The way is cut to few waypoints; none when the straight way is clear (then nothing changes: the old orders).
Lead: a move order to the next waypoint (point only, walk; move orders move rams and carried towers, MPW1, SOG1). Next one
VWP1_NEXT_M before it. Given up (old orders) when: no progress in VWP1_STUCK_S while it drives, the crew is off its
engine, no way found. A halt by RFT1, TS1 or MRM1 goes first. At the end a ram is pushed on to the gate by a move order.
Galleries take the same way round (via, hook in twai_gallery._push).
Hook in twai_siege._carrier_group after the waits. Switch VWP1_ON. State sa._vwp1, j["vwp"]. Log "VWP1:". Never raises.
"""
import heapq
import math

import twai_stadt as S
from twai_unitq import dist_pt as _d
from twai_unitq import xz_pos as _p

VWP1_ON = True           # switch (owner 22.12.)
VWP1_END_M = 50.0        # owner: about 50 m before the wall everybody gets its own order
VWP1_CELL_M = 4.0
VWP1_HALF_M = 5.0        # guessed: half the width of an engine with its crew
VWP1_BODY_M = 5.0        # owner 22.12.: towers and ladders keep clear of things too (half an engine beside the thing)
VWP1_CLEAR_M = 8.0       # chosen: safety distance on top, avoided when there is room
VWP1_PAD_M = 80.0        # chosen: the grid reaches this far beyond start and end
VWP1_NEXT_M = 15.0       # chosen: the next waypoint is ordered this far before the engine arrives
VWP1_STUCK_S = 40        # chosen: no VWP1_GAIN_M nearer to the waypoint in this long
VWP1_GAIN_M = 4.0
VWP1_CREW_M = 45.0       # as RGH1_TRAIL_M: a ram's crew trails up to 30 m behind it
VWP1_MAX_PTS = 6
SOLID = (("rock", 5.0), ("boulder", 5.0), ("cliff", 8.0), ("barricade", 4.0), ("carport", 4.0))   # guessed radii by name
HOUSE_M = 7.0            # guessed: category generic
WALL_M = 12.0            # wall pieces are 20 m long
FENCE = "fence"
FENCE_M = 10.0           # half a fence (5 m) + half an engine: no threading through the gaps
COST_NEAR, COST_FENCE = 3.0, 1.0      # chosen: extra cost per cell
LBL = "VWP1: "


def _solid(b):
    """Radius of a thing an engine cannot pass, or 0."""
    k, c = b.get("key") or "", b.get("cat")
    if c in ("fort_wall", "unbreachable_fort_wall", "fort_tower", "gate"):
        return WALL_M
    if c == "generic":
        return HOUSE_M
    return next((r for w, r in SOLID if w in k), 0.0)


class Grid:
    """Closed cells and extra costs of the box round a and b."""

    def __init__(self, city, a, b, fences=True):
        c = VWP1_CELL_M
        self.x0, self.z0 = min(a[0], b[0]) - VWP1_PAD_M, min(a[1], b[1]) - VWP1_PAD_M
        self.w = int((abs(a[0] - b[0]) + 2 * VWP1_PAD_M) / c) + 1
        self.h = int((abs(a[1] - b[1]) + 2 * VWP1_PAD_M) / c) + 1
        self.shut, self.cost, self.what, self.poly = set(), {}, [], set()
        for o in city.buildings:
            x, z = S.to_game(o["x"], o["y"])
            if not (self.x0 - 25 < x < self.x0 + self.w * c + 25 and self.z0 - 25 < z < self.z0 + self.h * c + 25):
                continue
            r = _solid(o)
            if r:
                self.what.append((x, z, r + VWP1_HALF_M))
                self._disc(x, z, r + VWP1_HALF_M, r + VWP1_HALF_M + VWP1_CLEAR_M, COST_NEAR)
            elif fences and FENCE in (o.get("key") or ""):
                self._disc(x, z, 0.0, FENCE_M, COST_FENCE)
        for poly in list(getattr(city, "blocks", None) or []) + list(getattr(city, "cliffs", None) or []):
            self._poly([S.to_game(*p) for p in poly])

    def cell(self, p):
        return int((p[0] - self.x0) / VWP1_CELL_M), int((p[1] - self.z0) / VWP1_CELL_M)

    def mid(self, q):
        return self.x0 + (q[0] + 0.5) * VWP1_CELL_M, self.z0 + (q[1] + 0.5) * VWP1_CELL_M

    def _disc(self, x, z, hard, soft, extra):
        (i0, k0), (i1, k1) = self.cell((x - soft, z - soft)), self.cell((x + soft, z + soft))
        for i in range(max(0, i0), min(self.w - 1, i1) + 1):
            for k in range(max(0, k0), min(self.h - 1, k1) + 1):
                d = _d(self.mid((i, k)), (x, z))
                if d <= hard:
                    self.shut.add((i, k))
                elif d <= soft:
                    self.cost[(i, k)] = max(self.cost.get((i, k), 0.0), extra)

    def _poly(self, g):
        if len(g) < 3:
            return
        lo, hi = (min(p[0] for p in g), min(p[1] for p in g)), (max(p[0] for p in g), max(p[1] for p in g))
        (i0, k0), (i1, k1) = self.cell((lo[0] - VWP1_HALF_M, lo[1] - VWP1_HALF_M)), self.cell((hi[0] + VWP1_HALF_M, hi[1] + VWP1_HALF_M))
        for i in range(max(0, i0), min(self.w - 1, i1) + 1):
            for k in range(max(0, k0), min(self.h - 1, k1) + 1):
                x, z = self.mid((i, k))
                inside = False
                for (ax, az), (bx, bz) in zip(g, g[1:] + g[:1]):
                    if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
                        inside = not inside
                    if (ax, az) != (bx, bz) and S._segd(x, z, ax, az, bx, bz) <= VWP1_HALF_M:
                        inside = True
                        break
                if inside:
                    self.shut.add((i, k))
                    self.poly.add((i, k))

    def hits(self, a, b):
        """True: a thing or an outline really stands in the straight way (or nearer beside it than VWP1_BODY_M)."""
        n = max(1, int(_d(a, b) / (VWP1_CELL_M / 2)))
        return any(S._segd(x, z, a[0], a[1], b[0], b[1]) <= r - VWP1_HALF_M + VWP1_BODY_M for x, z, r in self.what) or any(
            self.cell((a[0] + (b[0] - a[0]) * s / n, a[1] + (b[1] - a[1]) * s / n)) in self.poly for s in range(n + 1))

    def clear(self, a, b, soft=False):
        """True: the straight way a to b crosses no closed cell (soft: no cell with extra cost either)."""
        n = max(1, int(_d(a, b) / (VWP1_CELL_M / 2)))
        for s in range(n + 1):
            q = self.cell((a[0] + (b[0] - a[0]) * s / n, a[1] + (b[1] - a[1]) * s / n))
            if q in self.shut or (soft and q in self.cost):
                return False
        return True

    def way(self, a, b):
        """Points of the cheapest way a to b (a excluded, b included), or None."""
        s, t = self.cell(a), self.cell(b)
        # an engine that stands beside a thing gets out of it, its end may lie near the wall
        free = {s, t} | {q for q in self.shut if min(_d(self.mid(q), a), _d(self.mid(q), b)) <= VWP1_HALF_M + VWP1_CELL_M}
        best, prev, todo = {s: 0.0}, {}, [(0.0, s)]
        while todo:
            g, q = heapq.heappop(todo)
            if q == t:
                break
            if g > best[q]:
                continue
            for di in (-1, 0, 1):
                for dk in (-1, 0, 1):
                    r = (q[0] + di, q[1] + dk)
                    if r == q or not (0 <= r[0] < self.w and 0 <= r[1] < self.h) or (r in self.shut and r not in free):
                        continue
                    n = g + math.hypot(di, dk) * (1.0 + self.cost.get(r, 0.0))
                    if n < best.get(r, 1e18):
                        best[r], prev[r] = n, q
                        heapq.heappush(todo, (n, r))
        if t not in best:
            return None
        q, pts = t, [b]
        while q in prev:
            q = prev[q]
            pts.append(self.mid(q))
        pts[-1] = a
        pts.reverse()
        out, i = [], 0          # string pulling: the farthest point seen on a way that is as free as the found one
        while i < len(pts) - 1:
            k = next((k for k in range(len(pts) - 1, i + 1, -1) if self._as_free(pts, i, k)), i + 1)
            out.append(pts[k])
            i = k
        for k in range(len(out) - 2, -1, -1):      # no two waypoints close together
            if _d(out[k], out[k + 1]) < VWP1_NEXT_M + 5.0 and self.clear(out[k - 1] if k else a, out[k + 1]):
                out.pop(k)
        return out

    def _price(self, a, b):
        n = max(1, int(_d(a, b) / (VWP1_CELL_M / 2)))
        return _d(a, b) / n * sum(1.0 + self.cost.get(self.cell((a[0] + (b[0] - a[0]) * (s + 0.5) / n,
                                                                 a[1] + (b[1] - a[1]) * (s + 0.5) / n)), 0.0) for s in range(n))

    def _as_free(self, pts, i, k):
        return self.clear(pts[i], pts[k]) and self._price(pts[i], pts[k]) <= 1.05 * sum(
            self._price(pts[n], pts[n + 1]) for n in range(i, k))


def _end(sa, j, a):
    """The point VWP1_END_M before the target, on the outer side of its gate (a wall piece: of the sector gate)."""
    x, z = j["pos"]
    gs = [g for g in sa.tac.city.gates if g.get("outside")]
    g = next((g for g in gs if g.get("k") == j["k"]), None) if j["what"] == "gate" else None
    near = min(gs, key=lambda g: _d(g["pos"], (x, z))) if gs else None
    o = g or (near if near is not None and _d(near["pos"], (x, z)) <= 260 else None)
    v = (o["outside"][0] - o["pos"][0], o["outside"][1] - o["pos"][1]) if o else (a[0] - x, a[1] - z)
    if v[0] * (a[0] - x) + v[1] * (a[1] - z) <= 0:      # another side of the wall than the engine: straight at it
        v = (a[0] - x, a[1] - z)
    n = math.hypot(*v) or 1.0
    return x + v[0] / n * VWP1_END_M, z + v[1] / n * VWP1_END_M


def plan(sa, j, uid, a):
    """The waypoints of job j from a ([]: the straight way is clear, too short, or no way)."""
    if _d(a, tuple(j["pos"])) <= VWP1_END_M + 2 * VWP1_NEXT_M:
        return []
    b = _end(sa, j, a)
    ram = j["what"] == "gate"
    g = Grid(sa.tac.city.city, a, b, fences=ram)
    if g.clear(a, b, soft=True) if ram else not g.hits(a, b):   # a tower or ladder: nothing nearer than half an engine
        return []
    w = g.way(a, b)
    if not w:
        sa.tac.log(LBL + "%s: no way round found to %s %s, the old orders" % (uid, j["what"], j["k"]))
        return []
    if len(w) < 2 or len(w) > VWP1_MAX_PTS:
        if len(w) > VWP1_MAX_PTS:
            sa.tac.log(LBL + "%s: the way has %d waypoints, too many, the old orders" % (uid, len(w)))
        return []
    j["_vwpg"] = g
    sa.tac.log(LBL + "%s drives to %s %s by %d waypoints: %s (%.0f m, straight %.0f m)" % (
        uid, j["what"], j["k"], len(w), " ".join("(%.0f, %.0f)" % p for p in w),
        sum(_d(p, q) for p, q in zip([a] + w, w)), _d(a, b)))
    return w


def _reached(s, a):
    """The next waypoint may be ordered: near this one, or past it, and no corner is cut."""
    pts = s["pts"]
    if len(pts) == 1:
        return _d(a, pts[0]) <= VWP1_NEXT_M
    return _d(a, pts[0]) <= VWP1_CELL_M or (
        (_d(a, pts[0]) <= VWP1_NEXT_M or _d(a, pts[1]) < _d(pts[0], pts[1])) and s["grid"].clear(a, pts[1]))


def _over(sa, j, uid, why, ram, now):
    j["vwp"]["pts"] = []
    if why:
        sa.tac.log(LBL + "%s: %s" % (uid, why))
    if ram:       # straight on by a move order (attack_building moves no ram); as twai_mapwait.push
        j.pop("direct", None)
        j["walk"] = j["pushed"] = j["since"] = now
        j["claimed"] = True


def via(sa, i, a, to):
    """SE2 (twai_gallery._push): the point the gallery i at a is pushed to next on its way to `to` (its spot at the wall)."""
    if not VWP1_ON or a is None:
        return to
    m = sa.__dict__.setdefault("_vwp1_gal", {})
    try:
        s = m.get(i)
        if s is None or s["to"] != tuple(to):
            s = m[i] = {"to": tuple(to), "pts": []}
            city = getattr(getattr(sa.tac, "city", None), "city", None)
            if city is not None and _d(a, to) > VWP1_END_M:
                g = Grid(city, a, tuple(to), fences=False)
                w = (g.way(a, tuple(to)) or []) if g.hits(a, to) else []
                if 2 <= len(w) <= VWP1_MAX_PTS:
                    s.update(pts=w, grid=g)
                    sa.tac.log(LBL + "gallery %s goes by %d waypoints: %s" % (i, len(w), " ".join("(%.0f, %.0f)" % p for p in w)))
        while len(s["pts"]) > 1 and _reached(s, a):
            s["pts"].pop(0)
        return s["pts"][0] if len(s["pts"]) > 1 else to
    except Exception as ex:  # noqa
        m[i] = {"to": tuple(to), "pts": []}
        sa.tac.log(LBL + "error %r, the gallery goes straight" % (ex,))
        return to


def note(sa, st):
    """SiegeAttack.step, before the carriers' orders: the state of this tick for lead()."""
    sa._vwp1_st = st


def left(j, a):
    """RFT1: the way from a to the target of job j in m, along the waypoints that are left."""
    pts = [a] + list((j.get("vwp") or {}).get("pts") or []) + [tuple(j["pos"])]
    return sum(_d(p, q) for p, q in zip(pts, pts[1:]))


def lead(sa, j, u, add):
    """_carrier_group, after the waits: True when u got its move order to the next waypoint."""
    if not VWP1_ON or j.get("vwp", {}).get("pts") == [] or j.get("game") or j.get("docked") or j.get("gallery") \
            or j.get("rgh") or j.get("claim") or not j.get("pos") or j.get("what") not in ("gate", "wall piece"):
        return False
    try:
        return _lead(sa, j, u, add)
    except Exception as ex:  # noqa
        j["vwp"] = {"pts": []}
        sa.tac.log(LBL + "error %r, the old orders" % (ex,))
        return False


def _lead(sa, j, u, add):
    st = getattr(sa, "_vwp1_st", None)
    if st is None or getattr(getattr(sa.tac, "city", None), "city", None) is None:      # no map data: the old orders
        return False
    uid, now, ram = u["id"], st["tick"], sa.kinds.get(u["id"]) == "ram"
    i = next((k for k, c in sa.veh_crew.items() if c == uid), None)
    v = (st.get("vehicles") or {}).get(i)
    if v is None or (u.get("width") or 99) >= 10.0:
        return False
    a = _p(v)
    s = j.get("vwp")
    if s is None:
        if sa.__dict__.get("_vwp1_t") == now:      # one search per tick
            return False
        sa._vwp1_t = now
        s = j["vwp"] = {"pts": plan(sa, j, uid, a), "best": None, "k": (j["what"], j["k"])}
        s["grid"] = j.pop("_vwpg", None)
        if not s["pts"]:
            return False
    if s["k"] != (j["what"], j["k"]):
        _over(sa, j, uid, "another target, the old orders", ram, now)
        return False
    if _d(_p(u), a) > VWP1_CREW_M:
        _over(sa, j, uid, "the crew is off its engine, the old orders", False, now)
        return False
    while s["pts"] and _reached(s, a):
        s["pts"].pop(0)
        s["best"] = None
    if not s["pts"]:
        _over(sa, j, uid, "end of the way, %.0f m before %s %s: its own order" % (_d(a, tuple(j["pos"])), j["what"], j["k"]), ram, now)
        return False
    p = s["pts"][0]
    d = _d(a, p)
    if s["best"] is None or d <= s["best"][0] - VWP1_GAIN_M:
        s["best"] = [d, 0, now]
    elif now - s["best"][2] <= 3:      # only time under way counts, not a halt of the convoy
        s["best"][1] += now - s["best"][2]
    s["best"][2] = now
    if s["best"][1] >= VWP1_STUCK_S:
        _over(sa, j, uid, "no progress in %d s at (%.0f, %.0f), the old orders" % (VWP1_STUCK_S, a[0], a[1]), ram, now)
        return False
    if ram:               # it is pushed by move orders from now on: no 20 s of attack_building before (MPW1)
        j.pop("direct", None)
        j["walk"] = j["pushed"] = now
    j["ts1"] = True       # TS1.step: the no-move timers of the job start again
    add({"name": "Engine %s" % uid, "units": [uid], "task": "move", "to": list(p), "shape": "free",
         "positions": [{"unit": uid, "x": p[0], "z": p[1]}], "run": False, "free_form": True},
        "drives its %s round obstacles to (%.0f, %.0f) (VWP1)" % (sa.kinds.get(uid) or "engine", p[0], p[1]))
    return True
