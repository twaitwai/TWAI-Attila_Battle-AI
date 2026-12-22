"""test_twai_vwp1.py - VWP1 (owner 22.12.): siege engines drive round rocks and houses, 50 m before the wall their own order.
Scene: eastern_city_a, owner test 20261222_150618: the ram starts at (-13, 240), the rocks (0, 168) and (3, 172) stand on
its straight way to the North gate (23, 0). The real map is checked too when it is there.
Start: python twai_dev\\tests\\test_twai_vwp1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import math
import os
import types

import twai_engineroute as R
import twai_siege as SG
import twai_stadt as S

fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def thing(key, x, z, cat="incidental"):
    mx, my = S.to_map(x, z)
    return {"key": key, "x": mx, "y": my, "cat": cat}


ROCKS = [thing("gaul_rock_02", 0, 168), thing("gaul_rock_01", 3, 172), thing("gaul_rock_02", -18, 139)]
GATE = {"k": 10, "name": "North gate", "pos": (23, 0), "outside": (24, 32)}


class Scene:
    """The engine follows its last move order; the crew trails 22 m behind (a tower: 0 m)."""

    def __init__(self, things=ROCKS, uid="A1.6", at=(-13.0, 240.0), job=None, blocks=(), kind="ram", ms=1.0):
        self.logs, self.t, self.uid, self.ms = [], 0, uid, ms
        city = types.SimpleNamespace(buildings=list(things), blocks=[[S.to_map(*p) for p in b] for b in blocks], cliffs=[])
        tac = types.SimpleNamespace(city=types.SimpleNamespace(city=city, gates=[GATE]), log=self.logs.append)
        self.j = job or {"what": "gate", "k": 10, "pos": (23, 0), "direct": 1}
        self.sa = types.SimpleNamespace(tac=tac, kinds={uid: kind}, veh_crew={5: uid}, jobs={uid: self.j})
        self.v, self.trail, self.width, self.path, self.orders = list(at), 22.0 if kind == "ram" else 0.0, 9.0, [tuple(at)], []

    def step(self):
        self.t += 1
        u = {"id": self.uid, "x": self.v[0], "z": self.v[1] + self.trail, "width": self.width}
        R.note(self.sa, {"tick": self.t, "vehicles": {5: {"x": self.v[0], "z": self.v[1]}}})
        gs = []
        led = R.lead(self.sa, self.j, u, lambda g, why: gs.append(g))
        if led:
            self.orders.append(gs[0])
            p = gs[0]["to"]
            d = math.dist(p, self.v)
            if d > 0:
                self.v = [self.v[n] + (p[n] - self.v[n]) / d * min(self.ms, d) for n in (0, 1)]
                self.path.append(tuple(self.v))
        return led

    def run(self, n=400):
        while n and self.step():
            n -= 1
        return self

    def near(self, x, z):
        return min(math.dist(p, (x, z)) for p in self.path)

    def said(self, w):
        return [x for x in self.logs if w in x]


print("--- 1. the ram and the rocks of the scene")
s = Scene().run()
ds = [round(s.near(*p), 1) for p in ((0, 168), (3, 172), (-18, 139))]
check("the ram passes every rock with at least 10 m (rock 5 m + half an engine 5 m)", min(ds) >= 10, ds)
check("the straight way would have hit them", S._segd(0, 168, -13, 240, 23, 50) < 10)
length = sum(math.dist(a, b) for a, b in zip(s.path, s.path[1:]))
check("the detour is short (under 40 m)", length <= math.dist((-13, 240), (24, 50)) + 40, length)
g = s.orders[0]
check("plain move orders: point only, walk, no reform", g["task"] == "move" and g["run"] is False and g["free_form"] is True, g)
check("few orders: one per waypoint", len({tuple(o["to"]) for o in s.orders}) <= R.VWP1_MAX_PTS)
d = math.dist(s.v, (23, 0))
check("it ends about 50 m before the gate and gets its own order: the push to the gate", 45 <= d <= 70 and s.j["vwp"]["pts"] == []
      and s.j.get("walk") and "direct" not in s.j and s.said("its own order"), (d, s.j, s.logs))
check("no second route afterwards", s.step() is False and len(s.said("by ")) == 1, s.logs)
check("the no-move timers of the job are kept fresh (TS1's flag)", s.j["ts1"] is True)

print("--- 2. only when needed")
check("nothing in the way: the old orders at once, no line", Scene(things=()).step() is False and not Scene(things=()).logs)
s = Scene(things=[thing("lowfence_1", x, 81) for x in range(-20, 30, 10)])
s.run()
check("the ram goes round a fence line when that is cheap, else straight through: never closed", s.j["vwp"]["pts"] == []
      and not s.said("no way"), s.logs)
job = {"what": "wall piece", "k": 28052, "pos": (203, 10)}
s = Scene(things=[thing("lowfence_1", 130, 160)], uid="A1.4", at=(69.0, 243.0), job=dict(job), kind="tower")
check("a tower ignores fences", s.step() is False and s.j["vwp"]["pts"] == [], s.logs)
s = Scene(things=[thing("gaul_rock_01", 192, 108)], uid="A1.4", at=(69.0, 243.0), job=dict(job), kind="tower")
check("a tower that passes a rock with more than 10 m keeps its old order", s.step() is False, s.logs)
s = Scene(things=[thing("gaul_rock_01", 137, 152)], uid="A1.4", at=(69.0, 243.0), job=dict(job), kind="tower").run()
check("a rock right in its way: the tower drives round it, then its old order without the ram's push", s.orders
      and s.near(137, 152) >= 9 and "walk" not in s.j, (s.near(137, 152), s.j, s.logs))
s = Scene(at=(20.0, 70.0))
check("already near the gate: no route", s.step() is False and s.j["vwp"]["pts"] == [])
s = Scene(things=(), blocks=[[(-40, 120), (60, 120), (60, 150), (-40, 150)]]).run()
check("a house block (outline) in the way: round it", s.orders and not [p for p in s.path if -40 < p[0] < 60 and 120 < p[1] < 150], s.path[::20])
s = Scene(things=[thing("house", x, 140, "generic") for x in range(-140, 160, 10)])
check("no way round: one line, the old orders", s.step() is False and s.said("no way round"), s.logs)

s = Scene(things=[thing("gaul_rock_01", 185, 100)], uid="A1.4", at=(69.0, 243.0), job=dict(job), kind="ladder").run()
check("a ladder keeps 10 m from a rock beside its way too (owner 22.12.)", s.orders and s.near(185, 100) >= 9.5, s.near(185, 100))
s = Scene(things=[thing("gaul_rock_01", 100, 130)])
a, path, seen = [100.0, 240.0], [], set()
for _ in range(400):
    p = R.via(s.sa, 7, tuple(a), (100.0, 20.0))
    seen.add(tuple(p))
    d = math.dist(p, a)
    if d < 0.5:
        break
    a = [a[n] + (p[n] - a[n]) / d * min(1.0, d) for n in (0, 1)]
    path.append(tuple(a))
check("a gallery goes round a rock to its spot at the wall", tuple(p) == (100.0, 20.0) and math.dist(a, p) < 1 and len(seen) > 1
      and min(math.dist(q, (100, 130)) for q in path) >= 9.5, (a, seen, s.logs))
check("a gallery with a clear way goes straight", R.via(Scene(things=()).sa, 7, (100.0, 240.0), (100.0, 20.0)) == (100.0, 20.0))

print("--- 3. it gives up, never blocks")
s = Scene(ms=0.0).run(80)
check("no progress for 40 s: the old orders", s.t <= 45 and s.said("no progress in 40 s"), (s.t, s.logs))
s = Scene()
s.step()
s.t += 60      # a halt of the convoy (RFT1 goes first, lead is not asked)
check("a halt of 60 s does not count as stuck", s.step() is True and not s.said("no progress"), s.logs)
s = Scene()
s.step()
s.trail = 60.0
check("the crew left its engine: the old orders (the take-over rules work)", s.step() is False and s.said("off its engine"), s.logs)
s = Scene()
s.width = 25.0
check("a wide unit carries nothing: no route", s.step() is False and "vwp" not in s.j)
no = [Scene(job=dict({"what": "gate", "k": 10, "pos": (23, 0)}, **k)).step() for k in ({"game": 5}, {"claim": (5, 1)}, {"rgh": {"m": 1}})]
check("a ram with the game AI, one being boarded, one already handed over: never led", no == [False] * 3, no)
R.VWP1_ON = False
check("switch off: no route", Scene().step() is False)
R.VWP1_ON = True
s = Scene()
s.sa.tac.city.city = None
check("no map data: the old orders without a line", s.step() is False and not s.logs, s.logs)
s = Scene()
check("the way that is left counts the waypoints (RFT1 convoy)", s.step() and R.left(s.j, tuple(s.v)) > math.dist(s.v, (23, 0)) + 1
      and R.left({"pos": (0, 0)}, (30, 40)) == 50)
s = Scene()
s.sa.tac.city.city.buildings = None
check("an error: one line, the old orders", s.step() is False and s.said("VWP1: error"), s.logs)
src = open(SG.__file__, encoding="utf-8").read()
check("hook after the waits of RFT1 and TS1", src.index('"twai_ramfirst").hold') < src.index('"twai_towersync").hold')
      < src.index('"twai_engineroute").lead') < src.index('"twai_recrewdock").step(self, j, u)'))

print("--- 4. the real map")
KARTEN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(R.__file__))), "data", "twai_karten")
try:
    real = S.CityModel(KARTEN, "settlement_eastern_cities/eastern_city_a", "small")
except Exception as ex:  # noqa
    real = None
    print("real map not usable: %r" % (ex,))
if real is None:
    check("SKIP (no map dump) the ram's way on the real map", True)
else:
    s = Scene()
    s.sa.tac.city = real
    s.run()
    rocks = [S.to_game(b["x"], b["y"]) for b in real.city.buildings if "rock" in b["key"]]
    d = min(s.near(*r) for r in rocks)
    check("eastern_city_a: the ram passes all rocks with at least 10 m and arrives", d >= 10 and s.said("its own order"), (d, s.logs))

print("%d checks, %d failed" % (N[0], len(fails)))
raise SystemExit(len(fails))
