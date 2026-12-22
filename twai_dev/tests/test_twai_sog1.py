"""test_twai_sog1.py - SOG1 (owner game test 20261222_133930): a second gate that is broken at the start does not pull the
tower and ladder crews along the wall. Full SiegeAttack.step ticks.
Start: python twai_dev\\tests\\test_twai_sog1.py"""
import _twaipath  # noqa: F401,E402

import twai_startgate as SOG
from _siegescene import World, unit

fails, N = [], [0]
CREWS = ("A1.2", "A1.3", "A1.4", "A1.5")
V = {1: (230, 60), 2: (230, 90), 3: (230, 120), 4: (230, 150)}


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


class W2(World):
    """A second gate 300 m along the wall. health2: its health, health: the main gate's."""
    health2 = 0.0

    def state(self):
        st = super().state()
        st["buildings"][101] = {"health": self.health2, "owner": 1}
        return st


def scene(health2=0.0, main=1.0, crews=True, docks=4):
    units = [unit("A1.1", "horse", 300, -40)] + [
        unit(c, "spear", V[i + 1][0], V[i + 1][1], 7 if crews else 25) for i, c in enumerate(CREWS)]
    w = W2(units, V if crews else {}, docks=docks)
    w.health2, w.health = health2, main
    w.sa.tac.city.gates.append({"name": "South gate", "k": 101, "pos": (0.0, -300.0), "outside": (20.0, -300.0)})
    w.step(move=False)
    w.sa.set_phase("assault", w.tick, "test")
    return w


def wall_jobs(w):
    return [c for c in CREWS if (w.sa.jobs.get(c) or {}).get("what") == "wall piece"]


def dropped(w):
    return [x for x in w.lines if x.endswith(",drop")]


SOG.SOG1_ON = False
w = scene()
w.run(6)
check("1 switch off reproduces the bug: breach in the first seconds, no crew gets a dock", w.sa.phase == "breach"
      and not wall_jobs(w), (w.sa.phase, w.sa.jobs))
SOG.SOG1_ON = True

w = scene()
w.run(6)
check("2 with SOG1 the phase stays assault", w.sa.phase == "assault", w.sa.phase)
check("3 every crew has a wall piece", len(wall_jobs(w)) == 4, w.sa.jobs)
check("4 the broken gate is not in open_gates", not w.sa.open_gates, w.sa.open_gates)
check("5 one log line names the gate and the crews", len(w.said("SOG1: South gate broken at the start")) == 1,
      w.said("SOG1"))
g2 = w.sa.tac.city.gates[1]
check("6 gate_open says no, gate_broken still says yes", not w.sa.gate_open(w.raw, g2) and w.sa.gate_broken(w.raw, g2))
w.run(40)
check("7 no crew goes to the South gate, nobody drops anything", all(w.u(c)["z"] > 20 for c in CREWS) and not dropped(w),
      ([(c, w.u(c)["x"], w.u(c)["z"]) for c in CREWS], w.lines))

for c in CREWS:
    w.u(c)["routing"] = True
w.run(2)
check("8 no crew left on its way: the gate counts as open", w.sa.open_gates == {"South gate"} and w.said("counts as open now"),
      (w.sa.open_gates, w.said("SOG1")))

w = scene()
w.run(6)
SOG.SOG1_MAX_S, keep = 10, SOG.SOG1_MAX_S
w.run(8)
SOG.SOG1_MAX_S = keep
check("9 after the longest time the gate counts anyway", "South gate" in w.sa.open_gates, w.said("SOG1"))
check("10 a crew with a job keeps its tower then", not [x for x in dropped(w) if x.split(",")[0][2:] in wall_jobs(w)], w.lines)

w = scene(crews=False)
w.run(4)
check("11 without towers and ladders the gate counts at once", "South gate" in w.sa.open_gates and not w.said("SOG1:"),
      (w.sa.open_gates, w.said("SOG1")))

w = scene(health2=1.0)
w.run(6)
check("12 no broken gate: nothing changes", w.sa.phase == "assault" and not w.said("SOG1:"), w.said("SOG1"))
w.health2 = 0.0
w.run(2)
check("13 a gate broken during the battle counts at once", "South gate" in w.sa.open_gates, w.sa.open_gates)

w = scene(health2=0.02)
w.run(6)
check("22 a gate at 2 % health is not open: nobody got through (20261222_133930, _140541)", w.sa.phase == "assault"
      and not w.sa.open_gates and not w.sa.gate_broken(w.raw, w.sa.tac.city.gates[1]), (w.sa.phase, w.sa.open_gates))

w = scene(health2=1.0, main=0.0)
w.run(3)
check("14 the main gate broken at the start counts at once", w.sa.open_gates == {"East gate"}, w.sa.open_gates)
d = dropped(w)
check("15 its crews let go of their equipment, one line each", sorted(d) == ["o=%s,drop" % c for c in CREWS], d)
check("16 they get no other order right after the line", all((w.grp(c) or {}).get("task") == "keep" for c in CREWS),
      [w.grp(c) for c in CREWS])
for c in CREWS:
    w.u(c)["width"] = 25.0
w.run(12)
check("17 free again: no second line, they are led by other rules", len(dropped(w)) == 4
      and all((w.grp(c) or {}).get("task") != "keep" for c in CREWS), (dropped(w), [w.grp(c) for c in CREWS]))

w = scene(health2=1.0, main=0.0)
w.run(40, move=False)
check("18 a crew that stays narrow gets two lines at most", len(dropped(w)) == 8, dropped(w))

w = scene(health2=1.0, main=0.0)
for i, c in enumerate(CREWS):
    w.u(c)["x"] = 12.0
    w.veh[i + 1]["x"] = 10.0
w.run(3, move=False)
check("19 equipment at the wall is not dropped", not dropped(w), dropped(w))

w = scene(health2=1.0, main=0.0)
w.tac.caps.discard("drop")
w.run(3)
check("20 without the bridge's drop call no line", not dropped(w), dropped(w))
check("21 no error line in any scene", not w.errors() and not getattr(w.sa, "_sog1", {}).get("err"), w.errors())

print("RESULT sog1: %s (%d checks, %d failures)" % ("OK" if not fails else "FAIL", N[0], len(fails)))
raise SystemExit(len(fails))
