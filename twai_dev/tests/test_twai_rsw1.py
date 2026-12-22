"""test_twai_rsw1.py - RSW1 (owner 22.12.): archers push the ram, all spear units have towers: a spear unit with a shield
leaves its tower and takes the ram, that tower stays behind. Scene as 20261222_150618: four towers, one ram with archers.
Start: python twai_dev\\tests\\test_twai_rsw1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)

import twai_missram as MR
import twai_ramswap as R
from _siegescene import World, unit

fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


class W(World):
    """As in the game (20261222_170338): a unit keeps its narrow width after a drop and for the whole battle; nobody can
    take the ram while the archers hold it (stuck: they never let go)."""
    stuck = False

    def step(self, move=True):
        old = {u["id"]: (u["x"], u["z"], u["width"]) for u in self.units}
        super().step(move)
        for g in self.groups:
            if g["task"] == "occupy" and self.stuck:
                u = self.u(g["units"][0])
                u["x"], u["z"], u["width"] = old[u["id"]]


def scene(towers=4, typ="spear", riders=4, stage=(250.0, 0.0)):
    veh = {n + 1: (230, 60 + 30 * n) for n in range(towers)}
    veh[5] = (230, 0)
    us = [unit("A1.1", "horse", 300, -40), unit("A1.6", "bow", 230, 0, 9), unit("A1.20", "pavise", 260, -20)]
    us += [unit("A1.%d" % (2 + n), typ, 230, 60 + 30 * n, 7) for n in range(towers)]
    us += [unit("A1.%d" % (8 + n), "horse", 290, -80 - 30 * n) for n in range(riders)]
    return W(us, veh, stage=stage)


def drops(w, uid):
    return w.lines.count("o=%s,drop" % uid)


print("--- 1. the swap")
w = scene()
w.run(4)
check("the nearest spear unit with a shield leaves its tower, one line", len(w.said("RSW1: A1.2 has a shield")) == 1, w.said("RSW1"))
check("it and the archers get a drop line, nobody else", drops(w, "A1.2") == 1 and drops(w, "A1.6") == 1
      and not any(drops(w, u) for u in ("A1.3", "A1.4", "A1.5")), w.lines)
check("its tower does not count any more", 1 in w.sa._fge1["far"] and 1 not in w.sa.veh_crew, (w.sa._fge1, w.sa.veh_crew))
x0 = {n: w.u("A1.%d" % n)["x"] for n in (3, 4, 5)}
n = 0
while R.pending(w.sa) and n < 100:
    w.step()
    n += 1
check("it has the ram", w.sa.veh_crew.get(5) == "A1.2" and w.sa.kinds.get("A1.2") == "ram" and w.said("A1.2 has the ram after"), w.said("RSW1"))
check("the towers waited for it", all(x0[k] - w.u("A1.%d" % k)["x"] < 25 for k in x0), (x0, w.said("RFT1")))
w.run(4)
j = w.sa.jobs.get("A1.2") or {}
check("the gate is its job at once", j.get("what") == "gate" and j.get("k") == 100, (j, w.said("MRM1")))
check("the archers are a missile unit again: no job, never back on the ram", "A1.6" not in w.sa.jobs
      and w.sa.veh_crew.get(5) == "A1.2" and not w.said("MSC1"), (w.sa.jobs, w.sa.veh_crew, w.said("MSC1")))
a = w.u("A1.2")["x"]
w.run(80)
check("ram and the three other towers go on to gate and wall", w.u("A1.2")["x"] < a - 20
      and [w.sa.jobs.get("A1.%d" % n, {}).get("what") for n in (3, 4, 5)] == ["wall piece"] * 3, (a, w.u("A1.2")["x"], w.sa.jobs))
check("nobody takes the empty tower, it stands where it was left", w.veh[1] == {"x": 230.0, "z": 60.0} and 1 not in w.sa.veh_crew
      and not w.said("(vehicle 1) at"), (w.veh, w.said("vehicle 1")))
check("once per battle, no error", len(w.said("has a shield")) == 1 and not w.errors(), w.errors())

print("--- 1b. nobody else commands them (20261222_165134: the rider army's burn rule sent the spear unit to the gate)")
w = scene(riders=40, stage=(230.0, 75.0))      # the assault starts at once, as in the game
mine, n = [], 0
while (n < 4 or R.pending(w.sa)) and n < 100:
    w.step()
    n += 1
    if R.pending(w.sa):
        mine += [(g["name"], g["task"]) for g in w.groups if set(g["units"]) & {"A1.2", "A1.6"}]
        two = [u for u in ("A1.2", "A1.6") if sum(1 for g in w.groups if u in g["units"]) != 1]
        if two:
            mine.append(("not one order", two))
check("a rider army: the spear unit gets only RSW1's orders, the archers their missile orders, one per tick", mine and all(
    a in ("Swap A1.2", "Missiles A1.6") for a, _t in mine), [x for x in mine if x[0] not in ("Swap A1.2", "Missiles A1.6")][:5])
check("a rider army: the spear unit has the ram within 40 s", w.sa.veh_crew.get(5) == "A1.2" and n <= 45, (n, w.said("RSW1")))
check("a rider army: the gate is not burnt by others while the ram changes its crew (phase assault)", w.sa.phase == "assault"
      and w.sa.burn is None and not w.said("burn the gate"), (w.sa.phase, w.sa.burn, w.said("SCV1")))
own = [t for a, t in mine if a == "Swap A1.2"]
check("both drop, two seconds later the order to take the ram, nothing in between", own[:1] == ["keep"] and own.count("keep") <= 2
      and set(own[own.count("keep"):]) == {"occupy"}, own[:12])
w.run(30)
j = w.sa.jobs.get("A1.2") or {}
check("a rider army: then it pushes the ram to the gate", j.get("what") == "gate" and (w.grp("A1.2") or {}).get("name") in (
    "Ram A1.2", "Assault A1.2", "Engine A1.2"), (j, w.grp("A1.2")))

print("--- 2. when not")
w = scene(towers=2)
w.run(6)
check("only two towers: both keep their crew, the archers keep the ram (MRM1)", not w.said("RSW1") and w.said("A1.6 keeps it"), w.logs[-5:])
w = scene(typ="foe")
w.u("A1.1")
w.run(6)
check("no crew with a shield: no swap", not w.said("RSW1"), w.said("RSW1"))
w = scene(riders=0)
w.run(6)
check("no riders outside: MRM1 wants nobody on the ram, no swap", not w.said("RSW1"), w.said("RSW1"))
w = scene()
for k in (1, 2, 3, 4):
    w.veh[k]["x"] = 90.0
    w.u("A1.%d" % (k + 1))["x"] = 90.0
w.run(6)
check("the towers are already near the wall: no swap", not w.said("RSW1"), w.said("RSW1"))
R.RSW1_ON = False
w = scene()
w.run(6)
check("switch off: the archers keep the ram", not w.said("RSW1") and w.said("A1.6 keeps it"))
R.RSW1_ON = True

print("--- 3. the way back")
w = scene()
w.run(6)
w.u("A1.2")["routing"] = True
w.run(3)
check("it routs on the way: the swap ends, the tower counts again", w.said("RSW1: A1.2 does not take the ram (it routs")
      and 1 not in w.sa._fge1["far"] and not R.pending(w.sa), w.said("RSW1"))
w.run(130)      # take-overs by the old rules start with the assault
check("then the ram gets a crew by the old rules", w.sa.veh_crew.get(5) not in (None, "A1.2"), (w.sa.veh_crew, w.said("MRM1")))
w = scene()
w.stuck = True
w.run(R.RSW1_MAX_S + 12)
n = w.lines.count("o=A1.2,occupy,5,run")
check("while it stands still the order to take the ram goes out again every 5 s", 15 <= n <= 25, n)
check("it cannot take the ram: over after 120 s, ram and tower count again", w.said("more than 120 s")
      and not w.sa._fge1["far"] and not R.pending(w.sa), (w.said("RSW1"), w.sa._fge1))
w = scene()
w.run(3)
check("the ram and the empty tower are out of sight of all other rules in the swap", w.sa._fge1["far"] == {1, 5})
w = scene()
w.run(3)
w.sa._rsw1.pop("ram")
w.run(2)
check("an error: one line, no swap", len(w.said("RSW1: error")) == 1 and not R.pending(w.sa) and 1 not in w.sa._fge1["far"], w.said("RSW1"))
check("MRM1 is asked again after the swap", MR.holds.__name__ == "holds" and not R.pending(w.sa))

print("%d checks, %d failed" % (N[0], len(fails)))
raise SystemExit(len(fails))
