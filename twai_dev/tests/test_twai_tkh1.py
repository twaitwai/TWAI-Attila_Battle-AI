"""test_twai_tkh1.py - TKH1 (owner game tests 20261221_154232, _162317): a unit that stands narrow at its own tower is no
follower of another docked tower; it takes its own tower on. Full SiegeAttack.step ticks.
Start: python twai_dev\\tests\\test_twai_tkh1.py"""
import _twaipath  # noqa: F401,E402

import twai_towerkeep as TK
from _siegescene import World, unit

fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


V = {1: (230, 60), 2: (200, 150)}


def scene(typ="spear", width=7.0, kind="tower", ticks=2):
    """A1.2 has docked its tower at wall piece 200; A1.3 was wide at the start and now stands at tower 2 (a take-over
    that was not recognised: no job, no equipment guess)."""
    units = [unit("A1.1", "horse", 300, -40), unit("A1.2", "spear", 230, 60, 7), unit("A1.3", typ, 260, 150)]
    w = World(units, V)
    w.run(ticks)
    w.sa.set_phase("assault", w.tick, "test")
    w.sa.veh_kind[2] = kind
    w.sa.jobs.pop("A1.2", None)
    w.sa.no_equip.add("A1.2")
    w.sa.docked[200] = {"pos": (0.0, 60.0), "to": (-5.0, 60.0), "since": w.tick, "by": "A1.2", "sent": 0}
    w.sa.veh_job = {1: {"what": "wall piece", "k": 200, "pos": (0.0, 60.0), "docked": 1}}
    w.veh[1] = {"x": 8.0, "z": 60.0}
    w.u("A1.2")["x"] = 10.0
    u = w.u("A1.3")
    u["x"], u["z"], u["width"] = 203.0, 150.0, width
    w.lines, w.orders = [], []
    return w


def follows(w):
    return "A1.3" in w.sa.follow or any(o[1] == "A1.3" and o[3].startswith(("Follow", "Tower walk")) for o in w.orders)


TK.TKH1_ON = False
w = scene()
w.run(8, move=False)
check("1 switch off reproduces the bug: the holder follows the other docked tower", follows(w), w.grp("A1.3"))
TK.TKH1_ON = True

w = scene()
w.step(move=False)
check("2 first seen at the tower: a pure halt, no follower", not follows(w) and (w.grp("A1.3") or {}).get("task")
      == "halt" and w.grp("A1.3").get("pure"), w.grp("A1.3"))
w.run(6, move=False)
j = w.sa.jobs.get("A1.3") or {}
check("3 after the hold time it has the job of its own tower: a free wall piece", j.get("what") == "wall piece"
      and j.get("k") != 200 and w.sa.veh_crew.get(2) == "A1.3" and not follows(w), (j, w.sa.follow, w.said("TKH1")))
check("4 it gets carrier orders (occupy or assault on its piece), one log line", (w.grp("A1.3") or {}).get("task")
      in ("occupy", "assault", "halt") and len(w.said("TKH1: A1.3 holds")) == 1, (w.grp("A1.3"), w.said("TKH1")))

w = scene()
w.sa.veh_job[2] = {"what": "wall piece", "k": 203, "pos": (0.0, 150.0), "since": 0, "start_d": 200.0}
w.run(8, move=False)
check("5 the wall piece of the old crew is taken on", (w.sa.jobs.get("A1.3") or {}).get("k") == 203, w.sa.jobs)

w = scene()
w.sa.set_phase("breach", w.tick, "test")
w.run(8, move=False)
check("6 also in the breach, where the hand-out gives towers no job", "A1.3" in w.sa.jobs and not follows(w),
      (w.sa.jobs, w.sa.follow))

w = scene()
w.run(8, move=False)
w.sa.jobs.pop("A1.3")
w.sa.no_equip.add("A1.3")      # as after "no siege equipment" or SE1
w.run(8, move=False)
check("7 a unit taken off its equipment is free as before: the job is not handed out again", "A1.3" not in w.sa.jobs
      and follows(w) and len(w.said("TKH1: A1.3 holds")) == 1, (w.sa.jobs, w.sa.follow))

w = scene(width=25.0)
w.run(8, move=False)
check("8 a wide unit next to the tower holds nothing: it follows", follows(w) and "A1.3" not in w.sa.jobs, w.sa.follow)

w = scene()
w.veh[2] = {"x": 12.0, "z": 150.0}
w.u("A1.3")["x"] = 14.0
w.sa.docked[201] = {"pos": (0.0, 150.0), "to": (-5.0, 150.0), "since": w.tick, "by": "A1.9", "sent": 0}
w.sa.veh_job[2] = {"what": "wall piece", "k": 201, "pos": (0.0, 150.0), "docked": 1}
w.run(8, move=False)
check("9 its own tower is docked: free", follows(w) and "A1.3" not in w.sa.jobs, (w.sa.jobs, w.sa.follow))

w = scene(kind="gallery")
w.run(8, move=False)
check("10 a gallery is no tower: nothing from TKH1", not w.said("TKH1") and "A1.3" not in w.sa.jobs, w.said("TKH1"))

w = scene()
w.sa.se1 = {"seen": {}, "gone": {}, "still": {}, "dead": {2: (200.0, 150.0)}, "nveh": None, "err": False}
w.run(8, move=False)
check("11 a dead vehicle (SE1) traps nobody", follows(w) and "A1.3" not in w.sa.jobs, (w.sa.jobs, w.sa.follow))

w = scene(typ="bow")
w.step(move=False)
st = w.state()
check("12 a missile unit is no holder (MSC1 drops it)", "A1.3" not in TK.holders(w.sa, st), TK.holders(w.sa, st))

w = scene()
w.step(move=False)
st = w.state()
w.sa.reocc["A1.2"] = {"i": 2, "since": w.tick}
check("13 blocked (LATE1s hook): the holder and a taker yes, others no", TK.blocked(w.sa, st, "A1.3")
      and TK.blocked(w.sa, st, "A1.2") and not TK.blocked(w.sa, st, "A1.1"))

w = scene()
w.sa.gate_open = lambda st, g: True
w.run(8, move=False)
check("14 a gate is open: TKH1 does nothing", not w.said("TKH1") and "A1.3" not in w.sa.jobs, w.said("TKH1"))

import twai_gatequeue as GQ  # noqa: E402

w = scene()
w.step(move=False)
st = w.state()
st["buildings"][100]["health"] = 0.0
real, GQ.Queue.decide = GQ.Queue.decide, lambda self, *a, **k: {"A1.3": ("climb", 200)}
try:
    g = w.tac.city.gates[0]
    w.sa.follow.pop("A1.3", None)
    GQ.step(w.sa, st, [], [u for u in st["units"] if u["id"] == "A1.3"], [g], (250.0, 0.0), g, lambda *a: None)
finally:
    GQ.Queue.decide = real
check("16 the gate queue sends no holder up another tower either", "A1.3" not in w.sa.follow and not w.errors(),
      (w.sa.follow, w.errors()))

w = scene()
w.run(30)
check("15 it moves its tower, no follower, no error", w.veh[2]["x"] < 195.0 and not follows(w) and not w.errors(),
      (w.veh[2], w.sa.jobs.get("A1.3"), w.errors()))

print("RESULT tkh1: %s (%d checks, %d failures)" % ("OK" if not fails else "FAIL", N[0], len(fails)))
raise SystemExit(len(fails))
