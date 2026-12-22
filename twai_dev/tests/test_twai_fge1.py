"""test_twai_fge1.py - FGE1 (owner 22.12., game test 20261222_022538): siege equipment farther than 300 m from every own
foot unit at the first evaluation does not count. Start: python twai_dev\\tests\\test_twai_fge1.py"""
import _twaipath  # noqa: F401,E402

import twai_cityatt as CA
import twai_farequip as FE
from _siegescene import World, unit

fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def army():
    return [unit("A1.1", "horse", 300, -40), unit("A1.2", "spear", 230, 60, 7), unit("A1.3", "spear", 230, 90, 7),
            unit("A1.6", "bow", 230, 0, 9), unit("A1.8", "horse", 290, -80)]


# the layout of the game test: towers and a ram with the army, seven more vehicles on the other side of the city
V = {1: (230, 60), 2: (230, 90), 3: (230, 0)}
V.update({6 + n: (-413, -315 + 40 * n) for n in range(7)})

w = World(army(), V)
w.run(1)
sa = w.sa
check("1 the far vehicles are ignored, the near ones count", FE.ignored(sa) == set(range(6, 13)), FE.ignored(sa))
sa.set_phase("assault", w.tick, "test")
w.run(5)
check("2 no gallery, no take-over, no vehicle kind for a far one", not w.said("gallery") and not w.said("vehicle 6")
      and all(i < 6 for i in sa.veh_kind) and all(i < 6 for i in sa.veh_crew), (sa.veh_kind, w.said("vehicle")))
check("3 the numbers stay: the near vehicles keep theirs", sa.veh_crew == {1: "A1.2", 2: "A1.3", 3: "A1.6"}, sa.veh_crew)
check("4 one log line for the set", len(w.said("FGE1:")) == 1 and "7 of 10" in w.said("FGE1:")[0], w.said("FGE1:"))
check("5 the caller's state is not changed, the view keeps the raw dict", len(w.raw["vehicles"]) == 10
      and len(FE.view(sa, w.raw)["vehicles"]) == 3 and len(FE.view(sa, w.raw)["vehicles_all"]) == 10
      and FE.view(sa, w.raw)["units"] is w.raw["units"], sorted(w.raw["vehicles"]))
sa.jobs, sa.docked, sa.reocc, sa.kinds, sa.veh_kind = {}, {}, {}, {}, {6: "tower", 7: "ram"}
check("6 far equipment is no own siege equipment (cityatt)", not CA.equipment_left(sa, FE.view(sa, w.raw))
      and CA.equipment_left(sa, w.raw))
w.veh[6] = {"x": 232.0, "z": 30.0}
w.veh[1] = {"x": -500.0, "z": 60.0}
got = FE.view(sa, w.state())["vehicles"]
check("7 decided once: a far one that comes near stays out, a near one that leaves stays in", 6 not in got and 1 in got,
      sorted(got))
w.veh[20] = {"x": -600.0, "z": 0.0}
check("8 a number that was not there at the decision is kept", 20 in FE.view(sa, w.state())["vehicles"])


def fresh(units, veh):
    w = World(units, veh)
    w.tick = 1
    return w


w = fresh([unit("A1.8", "horse", 230, 0)], {1: (230, 0)})
FE.view(w.sa, w.state())
w.units.append(unit("A1.2", "spear", 230, 60))
w.veh[2] = {"x": -413.0, "z": 0.0}
FE.view(w.sa, w.state())
check("9 without own foot nothing is decided yet", FE.ignored(w.sa) == {2}, FE.ignored(w.sa))
w = fresh(army(), {})
a = w.state()
check("10 without vehicle data nothing is decided or changed", FE.view(w.sa, a) is a and w.sa._fge1["far"] is None)
w = fresh(army(), {1: (-413, 0)})
w.tac.city_ok = None
a = w.state()
check("11 before the city map is checked nothing is decided", FE.view(w.sa, a) is a and w.sa._fge1["far"] is None)
w = fresh([unit("A1.6", "bow", -150, 0), unit("A1.2", "spear", 600, 0)], {1: (-413, 0)})
check("12 missile foot counts as foot", FE.view(w.sa, w.state())["vehicles"].keys() == {1})
w = fresh([unit("A1.8", "horse", -413, 0), unit("A1.2", "spear", 0, 0)], {1: (-413, 0), 2: (300, 0), 3: (301, 0)})
got = FE.view(w.sa, w.state())["vehicles"]
check("13 riders do not count; 300 m still counts, more does not", set(got) == {2}, sorted(got))
FE.FGE1_ON = False
w = fresh(army(), V)
a = w.state()
check("14 switch off: the state goes through", FE.view(w.sa, a) is a and not FE.ignored(w.sa))
FE.FGE1_ON = True
w = fresh(army(), V)
w.tac.own = lambda st: 1 / 0
a = w.state()
check("15 an error: the state goes through, one log line", FE.view(w.sa, a) is a and len(w.said("FGE1: error")) == 1)

print("RESULT fge1: %s (%d checks, %d failures)" % ("OK" if not fails else "FAIL", N[0], len(fails)))
raise SystemExit(len(fails))
