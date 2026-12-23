"""Test GWR1 (owner 23.12.2026): siege attack, the way to another gate goes round out of the enemy's range.
Start: python twai_dev\\tests\\test_twai_gwr1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import math
import os
import sys
import time

import _siegescene as C
import twai_gateround as GWR
import twai_noequip as NEQ

bad = n_all = 0
S = 150.0      # half side of the square city


def check(name, ok, info=""):
    global bad, n_all
    n_all += 1
    bad += 0 if ok else 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   " + str(info)[:600]))


class Town(C.City):
    """A square city round (-150, 0): the East gate at the origin, the North gate at (-150, 150)."""

    def __init__(self, bounds=None):
        super().__init__()
        self.gates.append({"name": "North gate", "k": 101, "pos": (-150.0, S), "outside": (-150.0, S + 20.0)})
        p = [(0.0, -S), (0.0, S), (-2 * S, S), (-2 * S, -S)]
        self.wall_segs = list(zip(p, p[1:] + p[:1]))
        self.tower_pts = [tuple(q) for q in p]
        self.bounds = bounds or (-1000.0, 1000.0, -1000.0, 1000.0)

    def is_inside(self, x, z):
        return -2 * S < x < 0 and -S < z < S

    def wall_dist(self, x, z):
        return min(math.hypot(x - max(min(a[0], b[0]), min(max(a[0], b[0]), x)), z - max(min(a[1], b[1]), min(max(a[1], b[1]), z)))
                   for a, b in self.wall_segs)


def world(town=None, n=8, **k):
    own = [C.unit("A1.1", "spear", 300, 0)] + [C.unit("A1.%d" % i, "spear", 300, 20 * i - 100) for i in range(2, 2 + n)]
    own += [C.unit("A1.20", "bow", 300, 150), C.unit("A1.21", "bow", 300, -150)]
    w = C.World(own, {}, [C.unit("E1.1", "foe", -30, 0), C.unit("E1.2", "bow", -6, 20, alt=12.0)], **k)
    w.tac.city = town or Town()
    return w


def seen(f, way):
    return sum(f.line(p, q)[1] for p, q in zip(way, way[1:]))


w = world()
f = GWR._field(w.sa)
A, N, E = (240.0, 0.0), (-150.0, 180.0), (30.0, 0.0)
co = GWR.corners(w.sa, A, N)
way = [A] + co + [N]
check("1 to the gate round the corner: a way with corners", 1 <= len(co) <= 6, co)
check("2 it never crosses the wall or the city", all(f.line(p, q)[2] for p, q in zip(way, way[1:])), way)
check("3 far fewer metres in range than the straight way", seen(f, way) < 0.6 * f.line(A, N)[1], (seen(f, way), f.line(A, N)))
check("4 the last leg goes straight in to the gate", abs(co[-1][0] - N[0]) <= 60 and co[-1][1] >= S + 120, co)
check("5 the gate in front: no way round, the old order", GWR.corners(w.sa, A, E) == [])
check("6 inside the city: nothing", GWR.corners(w.sa, (-100.0, 0.0), N) == [])
tight = world(Town(bounds=(-420.0, 320.0, -240.0, 240.0)))
t = GWR.corners(tight.sa, A, N)
ft = GWR._field(tight.sa)
check("7 no room outside (edge of the field): it stays on the field and off the wall", all(ft.x0 <= p[0] <= 320 and ft.z0 <= p[1] <= 240
      for p in t) and all(ft.line(p, q)[2] for p, q in zip([A] + t, t + [N]) if t), t)
check("8 length(): the way with its corners", GWR.length(w.sa, A, N) > math.dist(A, N) + 50 and abs(GWR.length(w.sa, A, E) - 210) < 1)
T = {"task": "move", "to": list(N), "shape": "free", "face": [0, 0], "run": True, "positions": [{"unit": "A1.2", "x": N[0], "z": N[1]}]}
g = dict(T, name="GAW1 ride A1.2", units=["A1.2"])
st = w.state()
o = GWR.lead(w.sa, st, [g])[0]
check("9 riders who burn a gate: the order goes to the first corner, position too", tuple(o["to"]) == GWR._mem(w.sa)["u"]["A1.2"]["pts"][0]
      and o["positions"][0]["x"] == o["to"][0] and g["to"] == list(N) and o["run"], o)
check("10 one log line for the way", len([l for l in w.logs if l.startswith("GWR1: A1.2")]) == 1 and GWR.on(w.sa, "A1.2"), w.logs)
o = GWR.lead(w.sa, st, [dict(T, name="Missiles A1.20", units=["A1.20"], positions=[{"unit": "A1.20", "x": N[0], "z": N[1]}])])[0]
check("11 missiles too", o["to"] != list(N), o)
o = GWR.lead(w.sa, st, [dict(T, name="GQ ready North gate", shape="line", units=["A1.%d" % i for i in range(2, 10)])])[0]
check("12 the foot on its march to the hold point of the other gate too", o["to"] != list(N), o)
same = [dict(T, name="Stage foot 1", units=["A1.3"]), {"name": "Missiles A1.20", "units": ["A1.20"], "task": "attack", "target": "E1.2"}]
check("13 all other orders stay as they are", GWR.lead(w.sa, st, same) == same)
u = w.u("A1.2")
u["x"], u["z"] = GWR._mem(w.sa)["u"]["A1.2"]["pts"][0]
n0 = len(GWR._mem(w.sa)["u"]["A1.2"]["pts"])
w.tick += 1
o = GWR.lead(w.sa, w.state(), [g])[0]
check("14 at a corner: the next one, or the goal after the last", len(GWR._mem(w.sa)["u"]["A1.2"]["pts"]) == n0 - 1)
w2 = world()
for k in range(GWR.GWR1_STUCK_S + 3):
    w2.tick += 1
    o = GWR.lead(w2.sa, w2.state(), [g])[0]
check("15 it gets no nearer to the corner: straight to the goal", o["to"] == list(N) and not GWR.on(w2.sa, "A1.2"), w2.logs)

# ---- full steps: two pairs, NEQ2
w = world(stage=(250.0, 0.0))
reach, inside = {}, set()
for _ in range(700):
    w.step()
    if any(GWR._field(w.sa).c.is_inside(u["x"], u["z"]) for u in w.units):
        inside.add(w.tick)
    for j in NEQ._jobs(w.sa):
        if any(math.dist((w.u(x)["x"], w.u(x)["z"]), j["pos"]) <= 45 for x in j["units"]):
            reach.setdefault(j["name"], w.tick)
    if len(reach) == 2:
        break
check("16 full steps: both pairs reach their gates", len(reach) == 2, (reach, w.logs[-8:]))
check("17 about at the same time", len(reach) == 2 and abs(reach["East gate"] - reach["North gate"]) <= 45, reach)
check("18 the pair with the short way waited for the other", w.said("so that both pairs arrive together"), w.logs)
check("19 nobody went through the city, no way was given up", not inside and not w.said("get no nearer") and not w.said("NEQ1: no damage"), w.logs[-6:])
GWR.GWR1_ON = False
check("20 switch off: the old orders", GWR.lead(w.sa, w.state(), [g]) == [g] and not GWR.on(w.sa, "A1.2"))
GWR.GWR1_ON = True
c0 = w.tac.city
w.tac.city = C.City()
check("21 no wall lines on the map: the old orders", GWR.lead(w.sa, w.state(), [g]) == [g])
w.tac.city = c0
KARTEN = os.path.join(_twaipath.MOD_CODE, os.pardir, "data", "twai_karten")
if os.path.isdir(KARTEN):
    import twai_cityfp as CF
    w3 = world(CF.TurnedCity(CF.Cand(KARTEN, "assembly_kit/toulouse small 1", "battlefield")))
    t0 = time.time()
    co = GWR.corners(w3.sa, (110.0, -540.0), (-217.0, -179.0))
    f = GWR._field(w3.sa)
    way = [(110.0, -540.0)] + co + [(-217.0, -179.0)]
    check("22 real map: a way round, fast enough for one tick", co and seen(f, way) < 0.6 * f.line(way[0], way[-1])[1] and time.time() - t0 < 1.0,
          (co, time.time() - t0))
else:
    check("22 real map (no twai_karten: skipped)", True)
check("23 no error lines", not w.errors() and not w2.errors(), w.errors())
print("%d checks, %d failed" % (n_all, bad))
sys.exit(bad)
