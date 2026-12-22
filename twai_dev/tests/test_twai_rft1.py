"""test_twai_rft1.py - RFT1 (owner 22.12.): the ram works on the gate before towers and ladders dock.
Scene: owner test 20261222_150618 (ram 242 m from the North gate, four towers 230 m from the wall). Movement is a small
stub (ram 0.87 m/s, towers 1.48 m/s), the module is real.
Start: python twai_dev\\tests\\test_twai_rft1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import os
import types

import twai_ramfirst as RF
import twai_siege as SG

fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


class Scene:
    def __init__(self, ram=True, ram_ms=0.87, damage=True, job=True):
        self.t, self.logs, self.ram_ms, self.damage = 0, [], ram_ms, damage
        self.d = {"A1.2": 230.0, "A1.3": 236.0, "A1.6": 242.0}
        self.h, self.rout, self.dock_t, self.hit_t, self.set_off = 1.0, False, None, None, None
        jobs = {u: {"what": "wall piece", "k": k, "pos": (0.0, 0.0)} for u, k in (("A1.2", 1), ("A1.3", 2))}
        if ram and job:
            jobs["A1.6"] = {"what": "gate", "k": 10, "pos": (0.0, 0.0)}
        tac = types.SimpleNamespace(log=self.logs.append, own=lambda st: st["units"])
        self.sa = types.SimpleNamespace(tac=tac, phase="assault", open_gates=set(), docked={}, jobs=jobs,
                                        kinds={"A1.6": "ram"} if ram else {}, veh_crew={5: "A1.6"})

    def step(self):
        self.t += 1
        us = [{"id": u, "x": d + (22.0 if u == "A1.6" else 0.0), "z": 0.0, "men": 100, "routing": self.rout and u == "A1.6"}
              for u, d in self.d.items()]
        st = {"tick": self.t, "units": us, "vehicles": {5: {"x": self.d["A1.6"], "z": 0.0}}, "buildings": {10: {"health": self.h}}}
        RF.step(self.sa, st)
        self.held = {}
        self.gaps = getattr(self, "gaps", [])
        if self.dock_t is None and not (self.sa.__dict__.get("_rft1") or {}).get("off"):
            self.gaps.append(min(self.d["A1.2"], self.d["A1.3"]) - (self.d["A1.6"] - 8))
        for u in us:
            j = self.sa.jobs.get(u["id"])
            if j and j["what"] == "wall piece" and j["k"] not in self.sa.docked:
                gs = []
                self.held[u["id"]] = RF.hold(self.sa, j, u, lambda g, why: gs.append(g))
                if self.held[u["id"]]:
                    self.halt = gs[0]
                    continue
                self.set_off = self.set_off or self.t
                self.d[u["id"]] = max(0.0, self.d[u["id"]] - 1.48)
                if self.d[u["id"]] == 0:
                    self.sa.docked[j["k"]] = {}
                    self.dock_t = self.dock_t or self.t
        if self.t > 25 and not self.rout:
            self.d["A1.6"] = max(8.0, self.d["A1.6"] - self.ram_ms)
        if self.d["A1.6"] <= 8.0 and self.damage and self.dock_t is None:
            self.at = getattr(self, "at", self.t)
            if self.t - self.at >= 20:
                self.h -= 0.007
                self.hit_t = self.hit_t or self.t

    def run(self, n):
        for _ in range(n):
            self.step()
        return self

    def said(self, w):
        return [x for x in self.logs if w in x]


print("--- 1. the scene")
s = Scene().run(3)
check("towers wait at their start with a pure halt (it keeps the vehicle)", s.held == {"A1.2": True, "A1.3": True}
      and s.halt["task"] == "halt" and s.halt["pure"], s.held)
check("one log line, the no-move timers of a held job start again (TS1's flag)", len(s.said("goes first")) == 1
      and s.sa.jobs["A1.2"]["ts1"] is True, s.logs)
s.run(500)
check("the ram damages the gate before the first tower docks", s.hit_t and s.dock_t and s.hit_t < s.dock_t, (s.hit_t, s.dock_t))
check("the towers dock soon after the first damage (at most 30 s)", s.dock_t - s.hit_t <= 30, (s.hit_t, s.dock_t))
check("they set off while the ram is still on its way", s.set_off < s.at, (s.set_off, s.at))
check("log: set off, then the damage", len(s.said("drive through")) == 1 and len(s.said("damages the gate (health")) == 1, s.logs)

b, late, far = Scene().run(3), 0, []
for _ in range(500):
    b.step()
    m = b.sa._rft1
    late += bool((m["off"] or m["go"]) and any(b.held.values()))
    if b.dock_t is None and 30 < b.d["A1.6"] < 150:
        far.append(b.d["A1.2"] - b.d["A1.6"])
check("owner 22.12.: the ram is not alone, in bow reach (150 m) the towers are at most 60 m behind it", far and max(far) <= 60, max(far))
check("no tower overtakes the ram before the last stretch", min(b.gaps[60:]) >= 15, min(b.gaps[60:]))
check("on the last stretch no tower stops again", b.dock_t and late == 0, late)

print("--- 2. they never wait for nothing")
s = Scene(damage=False).run(420)
check("the ram arrives but does no damage: the towers drive on and dock, nobody stands before the wall",
      s.dock_t and s.dock_t - s.sa._rft1["best"][1] <= 45 and len(s.said("drive through")) == 1, (s.dock_t, s.sa._rft1, s.logs))
s = Scene().run(230)
s.ram_ms = 0.0
d0 = s.d["A1.6"]
s.run(75)
check("the ram gets stuck near the gate: the towers go after 60 s", d0 < 75 and s.sa._rft1["go"], (d0, s.logs))
RF.RFT1_NEAR_ON = True
s = Scene(damage=False).run(520)
check("second wait switched on, no damage: at most RFT1_WAIT_S before the wall, RFT1_MAX_S in all", s.dock_t and len(s.said("go on: waited")) == 1
      and s.dock_t <= RF.RFT1_MAX_S + 35, (s.set_off, s.dock_t, s.logs))
RF.RFT1_NEAR_ON = False
s = Scene(ram=False).run(3)
check("no ram: no wait", s.held == {"A1.2": False, "A1.3": False}, (s.held, s.logs))
s = Scene().run(40)
s.rout = True
check("the ram crew routs: they go", s.run(2).held["A1.2"] is False and s.said("no ram crew"), s.logs)
s = Scene(ram_ms=0.0).run(75)
check("the ram does not move: they go after RFT1_STUCK_S", s.held["A1.2"] is False and s.said("came no nearer in 60 s"), s.logs)
s = Scene(job=False).run(29)
a = s.held["A1.2"]
s.run(5)
check("the ram has no gate job after 30 s: they go", s.held["A1.2"] is False and s.said("the ram has no gate"), (a, s.logs))
s = Scene().run(5)
s.sa.open_gates = {"East gate"}
check("a gate is open: they go", s.run(1).held["A1.2"] is False)
s = Scene().run(5)
s.sa.docked[7] = {}
check("another one has docked: they go", s.run(1).held["A1.2"] is False)
s = Scene(ram_ms=0.2).run(RF.RFT1_MAX_S + 5)
check("a very slow ram: they go after RFT1_MAX_S at the latest", s.held["A1.2"] is False, s.logs)

print("--- 3. borders")
s = Scene().run(3)
u = {"id": "A1.2", "x": 230.0, "z": 0.0}
no = [RF.hold(s.sa, dict(s.sa.jobs["A1.2"], **k), u, None) for k in ({"game": 5}, {"gallery": 1}, {"docked": 1}, {"what": "gate"})]
check("a tower with the game AI, a gallery, a docked one and the ram's own job are never held", no == [False] * 4, no)
RF.RFT1_ON = False
s = Scene().run(3)
check("switch off: no wait, no line", s.held == {"A1.2": False, "A1.3": False} and not s.logs)
RF.RFT1_ON = True
s = Scene()
s.sa.kinds = None
s.run(2)
check("an error: one line, the towers go", len(s.said("RFT1: error")) == 1 and s.held["A1.2"] is False, s.logs)
src = open(SG.__file__, encoding="utf-8").read()
check("hooks in twai_siege: step after TS1, hold before TS1", src.index('"twai_towersync").step') < src.index('"twai_ramfirst").step')
      and src.index('"twai_ramfirst").hold') < src.index('"twai_towersync").hold'))
check("the second wait is off by default", RF.RFT1_NEAR_ON is False and os.path.exists(RF.__file__))

print("%d checks, %d failed" % (N[0], len(fails)))
raise SystemExit(len(fails))
