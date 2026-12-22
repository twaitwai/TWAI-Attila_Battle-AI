"""test_twai_mrm1.py - MRM1 (owner 22.12., game test 20261222_022538): no melee foot left for the ram and more than one
mounted unit: one missile unit is the ram crew, sticky, handed on only on rout or loss; after the gate it steps aside;
riders help it at the gate. Full SiegeAttack.step ticks. Start: python twai_dev\\tests\\test_twai_mrm1.py"""
import _twaipath  # noqa: F401,E402

import twai_missram as MR
from _siegescene import World, unit

__import__("twai_ramswap").RSW1_ON = False   # RSW1 (22.12.) has its own test: here MRM1 alone, no spear unit takes the ram
fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


V = {1: (230, 60), 2: (230, 90), 3: (230, 120), 4: (230, 150), 5: (230, 0)}


def army(*extra, riders=2, missiles=("pavise",)):
    out = [unit("A1.1", "horse", 300, -40)]
    out += [unit("A1.%d" % (2 + n), "spear", 230, 60 + 30 * n, 7) for n in range(4)]
    out += [unit("A1.6", "bow", 230, 0, 9)]
    out += [unit("A1.%d" % (20 + n), t, 260, -20 - 15 * n) for n, t in enumerate(missiles)]
    out += [unit("A1.%d" % (8 + n), "horse", 290, -80 - 30 * n) for n in range(riders)]
    return out + list(extra)


def drops(w, uid):
    return [s for s in w.lines if s == "o=%s,drop" % uid]


def names(w, uid, since=0):
    return [o[3] for o in w.orders if o[1] == uid and o[0] > since]


def crew(w):
    return (getattr(w.sa, "_mrm1", None) or {}).get("crew") or {}


# --- A: the layout of the game test: four melee on towers, a crossbow on the ram, eight riders and the general
w = World(army(riders=8), V)
w.run(2)
check("A1 the missile ram crew keeps the ram at once, with the gate as its job", crew(w).get("uid") == "A1.6"
      and w.sa.jobs.get("A1.6", {}).get("what") == "gate" and w.sa.veh_crew.get(5) == "A1.6", (crew(w), w.sa.jobs))
check("A2 in the approach it waits with the towers (TS1), a pure halt", (w.grp("A1.6") or {}).get("task") == "halt"
      and w.grp("A1.6").get("pure"), w.grp("A1.6"))
start = w.u("A1.6")["x"]
w.run(60)
check("A3 it sets off with the towers: an assault order on the gate and it moves", (w.grp("A1.6") or {}).get("task")
      == "assault" and w.grp("A1.6")["building"] == 100 and w.u("A1.6")["x"] < start - 3, (w.grp("A1.6"), w.u("A1.6")))
check("A4 one latch, no drop or missile order after tick 1, fire and skirmish off once, no formation line",
      (not drops(w, "A1.6")
      and not [n for n in names(w, "A1.6", 1) if n.startswith("Missiles")] and len(w.said("A1.6 keeps it")) == 1)
      and (w.lines.count("o=A1.6,fire,0")
      == 1 and w.lines.count("o=A1.6,skirmish,0") == 1 and not [s for s in w.lines if s.startswith("o=A1.6,loose")]),
      ((w.lines, names(w, "A1.6", 1)[:6], w.said("MRM1")), w.lines))
check("A6 the other missile unit keeps its missile orders, no error in the log", any(
    n.startswith("Missiles") for n in names(w, "A1.20", 40)) and not w.errors(), (names(w, "A1.20")[-3:], w.errors()))

# --- B: sticky: a melee unit that gets free later and fewer riders change nothing; a weak crew rams on
w.units.append(unit("A1.30", "spear", 225, 5))
w.u("A1.8")["men"] = 0
w.u("A1.9")["men"] = 0
w.u("A1.6")["men"] = 20
w.run(30)
check("B1 the missile crew keeps the ram (melee free later, riders gone, 20 of 120 men)", crew(w).get("uid") == "A1.6"
      and w.sa.veh_crew.get(5) == "A1.6" and not w.sa.reocc and not drops(w, "A1.6"), (crew(w), w.sa.reocc))

# --- C: it routs: no melee left, the next missile unit (shield first) takes it and gets the order at once
w = World(army(missiles=("bow", "heavybow", "pavise")), V)
w.run(70)
u = w.u("A1.6")
u["routing"], u["x"] = True, u["x"] + 80.0
w.run(40)
taker = crew(w).get("uid")
check("C1 the next missile unit takes it, the one with a shield, closed up on its way", taker == "A1.22"
      and "o=A1.22,loose,0" in w.lines, (taker, w.said("MRM1")))
check("C2 it took the ram and has the assault order on the gate", w.sa.veh_crew.get(5) == "A1.22"
      and (w.grp("A1.22") or {}).get("task") == "assault" and w.sa.jobs.get("A1.22", {}).get("what") == "gate",
      (w.sa.veh_crew, w.grp("A1.22"), w.said("vehicle 5")))
took = [s for s in w.logs if "took over vehicle 5" in s]
t0 = next(o[0] for o in w.orders if o[1] == "A1.22" and o[3].startswith("Crew"))
t1 = next(o[0] for o in w.orders if o[1] == "A1.22" and o[2] == "assault")
check("C3 one take-over, no flip flop (occupy orders end with it), the attack order comes in the step of the take-over, no error",
      (len(took) == 1 and not w.sa.reocc
      and len(w.said("takes it (shield")) == 1)
      and (all(
    o[2] == "occupy" for o in w.orders if o[1] == "A1.22" and t0 <= o[0] < t1) and t1 - t0 < 15 and not w.errors()),
      ((took, w.said("vehicle 5")), (t0, t1, w.errors())))

# --- I: a taker times out and mounts a moment later (seen twice in the game): no drop, one crew
for label, second in (("I1 a late mount after the take-over timed out keeps the ram, no drop line", False),
                      ("I2 also with a second missile unit already on its way: one final crew", True)):
    w = World(army(missiles=("pavise", "bow") if second else ("pavise",)), V)
    w.run(70)
    u = w.u("A1.6")
    u["routing"], u["x"] = True, u["x"] + 80.0
    for _ in range(40):
        w.step(move=False)
        if w.sa.reocc:
            break
    late = next(iter(w.sa.reocc))
    for _ in range(100):        # it does not arrive: the take-over times out
        w.step(move=False)
        if late in w.sa.no_reocc:
            break
    if second:
        w.step(move=False)
    on_way = list(w.sa.reocc)
    w.step(move=False)
    a = w.u(late)
    a["x"], a["z"], a["width"] = w.veh[5]["x"], w.veh[5]["z"], 8.0
    w.lines = []
    w.run(6, move=False)
    check(label, crew(w).get("uid") == late and w.sa.veh_crew.get(5) == late and not w.sa.reocc
          and w.sa.jobs.get(late, {}).get("what") == "gate" and not drops(w, late) and (not second or bool(on_way)),
          (late, on_way, crew(w), w.sa.veh_crew, w.said("MRM1")[-4:], drops(w, late)))

# --- J: the army starts at the staging line: the assault begins in the first step, as in the game test
w = World(army(), V, stage=(230.0, 90.0))
w.run(8)
check("J1 assault in the first step: latched at the second, no drop line, the gate order", w.sa.phase == "assault"
      and crew(w).get("uid") == "A1.6" and not drops(w, "A1.6") and (w.grp("A1.6") or {}).get("task") == "assault",
      (w.sa.phase, w.lines, w.grp("A1.6")))

# --- K: a rider army: the missile crew starts no gate burning and the riders' orders are the same as without it
def rider_army(on):
    MR.MRM1_ON = on
    w = World(army(riders=8), V)
    w.run(70)
    burn = w.sa.burn
    w.health = 0.0
    w.run(3)
    for uid in ("A1.2", "A1.3", "A1.4", "A1.5"):
        w.u(uid)["x"] = -20.0          # the foot is in through the gate and up the towers: phase city
    w.run(5, move=False)
    MR.MRM1_ON = True
    ids = ["A1.%d" % n for n in range(8, 16)] + ["A1.1"]
    return w, (burn, w.sa.burn), [((w.grp(x) or {}).get("name"), (w.grp(x) or {}).get("to")) for x in ids]


w, burn, got = rider_army(True)
_w, burn_off, was = rider_army(False)
check("K1 no burn job, and after the gate the riders and the general get the same orders as without MRM1",
      burn == (None, None) and burn_off == (None, None) and got == was and not w.errors(), (burn, got[:3], was[:3]))

# --- D: it routs and a melee unit is free: the melee takes it, with the order at once
w = World(army(), V)
w.run(70)
w.units.append(unit("A1.30", "spear", 225, 20))
u = w.u("A1.6")
u["routing"], u["x"] = True, u["x"] + 80.0
w.run(40)
check("D1 a free melee unit comes before the next missile unit and gets the gate order (also with no job before)",
      (w.sa.veh_crew.get(5) == "A1.30" and not crew(w))
      and ((w.grp("A1.30") or {}).get(
    "task") == "assault" and w.sa.jobs.get("A1.30", {}).get("what") == "gate"),
      ((w.sa.veh_crew, crew(w), w.said("MRM1")), (w.grp("A1.30"), w.sa.jobs.get("A1.30"))))

# --- E: who: shield, then armour, then distance
w = World(army(missiles=("bow", "heavybow", "pavise", "pavise")), V)
w.run(3)
st = w.state()
order = sorted((x for x in st["units"] if x["id"] in ("A1.20", "A1.21", "A1.22", "A1.23")),
               key=lambda x: MR.rank(w.sa, x, (230, 0)))
check("E1 shield first, then armour, then the nearest", [x["id"] for x in order] == ["A1.22", "A1.23", "A1.21", "A1.20"],
      [x["id"] for x in order])

# --- F: the rule does not hold: MSC1 drops the ram as before
for label, kw in (("F1 one mounted unit only, the general does not count", dict(riders=1)),
                  ("F2 a free melee unit is there", dict(extra=unit("A1.30", "spear", 225, 20)))):
    extra = kw.pop("extra", None)
    w = World(army(*([extra] if extra else []), **kw), V)
    w.run(3)
    check(label, bool(drops(w, "A1.6")) and not crew(w), (w.lines, crew(w)))
w = World(army(unit("A1.30", "spear", 225, 20)), dict(V, **{}))
w.veh[6] = {"x": 232.0, "z": 45.0}
w.sa.veh_kind[6] = "tower"
w.run(3)
check("F3 a free melee unit a crewless tower needs is not free for the ram", crew(w).get("uid") == "A1.6"
      and not drops(w, "A1.6"), (crew(w), w.lines))
MR.MRM1_ON = False
w = World(army(), V)
w.run(3)
check("F4 switch off: MSC1 drops the ram as before", bool(drops(w, "A1.6")) and not crew(w), w.lines)
MR.MRM1_ON = True

# --- G: the gate is broken: drop first, then one step aside outside beside the gate, then a missile unit again
w = World(army(), V)
w.run(70)
u = w.u("A1.6")
u["x"], u["z"] = 8.0, 0.0
w.veh[5] = {"x": 8.0, "z": 0.0}
w.run(3)
w.lines, w.orders = [], []
w.health = 0.0
w.step(move=False)
g = w.grp("A1.6") or {}
check("G1 the ram is dropped in the step the unit leaves", drops(w, "A1.6") and g.get("name") == "Ram clear A1.6",
      (w.lines, g))
to = g.get("to") or (0, 0)
check("G2 the spot is outside, beside the gate and not in the passage", to[0] > 0 and abs(to[1]) >= 25.0, to)
w.run(40)
check("G3 afterwards it is a missile unit again, the job is gone, fire at will and skirmish on again",
      ((w.grp("A1.6") or {}).get("name", "").startswith(
    "Missiles") and "A1.6" not in w.sa.jobs and not crew(w))
      and ("o=A1.6,fire,1" in w.lines and "o=A1.6,skirmish,1" in w.lines),
      ((w.grp("A1.6"), w.sa.jobs.get("A1.6"), crew(w)), w.lines))

# --- H: attacked in front of the gate: the nearest free rider helps, the same one until the enemy is gone
w = World(army(riders=3), V)
w.run(70)
w.u("A1.6")["x"], w.u("A1.6")["z"] = 25.0, 0.0
w.veh[5] = {"x": 25.0, "z": 0.0}
for uid, p in (("A1.8", (60.0, 30.0)), ("A1.9", (90.0, -40.0)), ("A1.10", (400.0, 0.0))):
    w.u(uid)["x"], w.u(uid)["z"] = p
w.foes = [unit("E1.1", "foe", 30.0, 4.0, men=60)]
w.step(move=False)
g = w.grp("A1.8") or {}
helpers = lambda: [x["units"][0] for x in w.groups if x.get("target") == "E1.1"]   # noqa: E731
check("H1 a free rider attacks the enemy that fights the ram crew", "A1.8" in helpers(), (g, w.said("MRM1"), helpers()))
w.run(3, move=False)
check("H2 the same rider stays on it", "A1.8" in helpers(), helpers())
w.foes[0]["x"] = -30.0      # it goes back into the city
w.run(2, move=False)
check("H3 never into the city, no error", not [x for x in w.groups if x.get("target") == "E1.1"] and not w.errors(),
      (helpers(), w.errors()))

print("RESULT mrm1: %s (%d checks, %d failures)" % ("OK" if not fails else "FAIL", N[0], len(fails)))
raise SystemExit(len(fails))
