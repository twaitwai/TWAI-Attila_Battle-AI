"""Test NEQ1 (owner 22.12.2026, player report): siege attack without siege equipment, full SiegeAttack steps.
Start: python twai_dev\\tests\\test_twai_neq1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import sys

import _siegescene as C
import twai_noequip as NEQ

U = C.unit
bad = n_all = 0


def check(name, ok, info=""):
    global bad, n_all
    n_all += 1
    bad += 0 if ok else 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   " + str(info)[:500]))


def world(n=8, veh=None, extra=(), foes=None, **k):
    own = [U("A1.1", "spear", 300, 0)] + [U("A1.%d" % i, "spear", 300, 20 * i - 100, **k) for i in range(2, 2 + n)]
    own += [U("A1.20", "bow", 300, 150), U("A1.21", "bow", 300, -150)] + list(extra)
    f = foes if foes is not None else [U("E1.1", "foe", -30, 0), U("E1.2", "bow", -6, 20, alt=12.0), U("E1.3", "bow", -6, -20, alt=12.0)]
    return C.World(own, veh or {}, f)


def go(w, n, dmg=0.01, until=None):
    for _ in range(n):
        w.step()
        if dmg and any(g["task"] == "assault" and w.u(x)["x"] < 12 for g in w.groups for x in g["units"]):
            w.health = max(0.0, w.health - dmg)
        if until and until(w):
            return True
    return False


def tasks(w, t):
    return sorted(x for g in w.groups if g["task"] == t for x in g["units"])


w = world()
ok = go(w, 200, until=lambda w: NEQ.active(w.sa))
j = w.sa._neq1
check("1 no equipment, 2 times his power: the job starts at the main gate with two units", ok and j["k"] == 100 and len(j["units"]) == 2, w.logs)
pair = list(j["units"])
check("2 the pair is melee foot, not the general, no missiles", not {"A1.1", "A1.20", "A1.21"} & set(pair), pair)
check("3 nobody tries a wall piece without ladders any more", not w.said("assault wave by width"), w.logs)
w.step()
check("4 the pair waits for the missiles", not j["go"] and not tasks(w, "assault"))
ok = go(w, 120, dmg=0, until=lambda w: j["go"])
sp = [w.u(x) for x in ("A1.20", "A1.21")]
check("5 it goes when the missiles stand in reach of the wall", ok and all(u["x"] < 125 for u in sp), [(u["x"], u["z"]) for u in sp])
w.step()
g = w.grp(pair[0])
check("6 far away it runs to a point before the gate", g["task"] == "move" and g["run"] and 20 <= g["to"][0] <= 40, g)
ok = go(w, 150, dmg=0, until=lambda w: len(tasks(w, "assault")) == 2)
g = w.grp(pair[0])
check("7 near the gate: attack order in melee mode, two units at most", ok and g["melee"] and g["building"] == 100 and tasks(w, "assault") == sorted(pair), g)
rest = [w.u("A1.%d" % i) for i in range(2, 10) if "A1.%d" % i not in pair]
check("8 the army waits at the staging line, out of tower range", all(u["x"] >= 240 for u in rest), [(u["id"], u["x"]) for u in rest])
a = {x: w.grp(x) for x in ("A1.20", "A1.21")}
check("9 every missile unit shoots an enemy missile unit, though his foot stands nearer to the gate",
      all(g["task"] == "attack" and g["target"] in ("E1.2", "E1.3") for g in a.values()), a)
check("10 Claude's directives for the pair are refused", "destroys the gate" in (w.sa.crew_busy(pair[0]) or ""))
ok = go(w, 200, until=lambda w: w.health < 0.6)
go(w, 100, until=lambda w: w.health < 0.02)
check("11 the gate is about to break: the others march to it (GQ1)", any("breaks in about" in l for l in w.logs), w.logs[-6:])
go(w, 5)
w.health = 0.0
go(w, 3)
check("12 the gate is open: the job ends, the gate queue takes over", not NEQ.active(w.sa) and w.said("NEQ1: a gate is open")
      and w.said("GQ1: wave at East gate") and w.said("admitted to East gate"), w.logs[-8:])

w = world()
go(w, 200, until=lambda w: NEQ.active(w.sa) and w.sa._neq1["go"])
p0 = list(w.sa._neq1["units"])
w.u(p0[0])["routing"] = True
w.step()
p1 = w.sa._neq1["units"]
check("13 one breaks: another one takes over, still two", len(p1) == 2 and p0[0] not in p1 and p0[1] in p1, (p0, p1))
for u in w.units:
    if u["id"] not in p1 and u["id"] not in ("A1.20", "A1.21"):
        u["men"] = 5
w.u(p1[0])["routing"] = True
w.step()
check("14 the army has become weak: nobody replaces it", w.sa._neq1["units"] == [p1[1]], w.sa._neq1)

w = world()
ok = go(w, 500, dmg=0, until=lambda w: w.sa.__dict__.get("_neq1_dead"))
w.step()
check("15 no damage at the only gate: the army withdraws instead of waiting for ever", ok and len(tasks(w, "withdraw")) >= 8 or
      (ok and w.said("the army withdraws")), w.logs[-5:])

w = world(n=1)
go(w, 120, dmg=0)
check("16 less than 2 times his power: withdraws (city.11)", w.said("the army withdraws") and not w.said("NEQ1:"), w.logs)
w = world(veh={1: (320.0, 60.0)})
go(w, 60, dmg=0)
check("17 siege equipment on the field: the old rules", not w.said("NEQ1:") and not w.said("no siege equipment, no gate open"), w.logs)
w = world(extra=[U("A1.30", "spear", 300, 90, width=7.0)])
go(w, 40, dmg=0)
check("18 a narrow unit counts as equipment: the old rules", not w.said("no siege equipment, no gate open"), w.logs)
C.TYPES["gun"] = {"role": "artillery", "armour": 0, "shield_def": 0, "men": 40, "missile": {"range": 300, "type": "stone"}}
w = world(extra=[U("A1.31", "gun", 300, 90)])
go(w, 60, dmg=0)
check("19 artillery with ammunition shoots the gate itself: no pair", not w.said("NEQ1:"), w.logs)
w.u("A1.31")["ammo"] = 0
ok = go(w, 60, dmg=0, until=lambda w: NEQ.active(w.sa))
check("20 ... empty artillery: the pair goes", ok, w.logs[-4:])
w = world(foes=[U("E1.1", "foe", -30, 0)])
ok = go(w, 250, dmg=0, until=lambda w: any(w.grp(x)["task"] == "attack" for x in ("A1.20", "A1.21")))
check("21 no enemy missiles in reach: the cover fire goes on his foot", ok, w.groups)
w = world()
go(w, 200, until=lambda w: NEQ.active(w.sa) and w.sa._neq1["go"])
x = w.sa._neq1["units"]
w.foes.append(U("E1.9", "foe", 900, 900))
w.tac.contacts = lambda u, foes, *a, **k: ["E1.1"] if u["id"] in x else []
go(w, 200, dmg=0)
check("22 the pair in melee before the gate: the clock stands, the job goes on", NEQ.active(w.sa), w.logs[-4:])
w = world()
go(w, 200, until=lambda w: NEQ.active(w.sa) and w.sa._neq1["go"])
w._walk = lambda *a, **k: None
ok = go(w, 70, dmg=0, until=lambda w: NEQ.hopeless(w.sa) or not NEQ.active(w.sa))
check("23 the pair is stuck far from the gate: the job ends too, no endless wait", ok, w.logs[-4:])
w = world(n=0, extra=[U("A1.%d" % i, "bow", 300, 20 * i - 400) for i in range(22, 28)] + [U("A1.28", "pavise", 300, 90)],
          foes=[U("E1.1", "foe", -30, 0)])
ok = go(w, 250, until=lambda w: len(tasks(w, "assault")) == 2)
check("24 only missile foot: two of them destroy the gate, the one with a shield first, one group per unit", ok and
      w.sa._neq1["units"][0] == "A1.28" and all(sum(x in g["units"] for g in w.groups) == 1 for x in w.sa._neq1["units"]), w.logs[-5:])
w = world()
go(w, 200, until=lambda w: NEQ.active(w.sa) and w.sa._neq1["go"])
for u in w.units:
    if u["type"] == "spear" and u["id"] != "A1.1":
        u["routing"] = True
w.foes[:] = [U("E1.2", "bow", -6, 20, alt=12.0, men=10)]
go(w, 30, dmg=0)
check("25 the melee foot is used up: missile foot goes on", NEQ.active(w.sa) and set(w.sa._neq1["units"]) == {"A1.20", "A1.21"}, w.logs[-5:])
w = world(n=0, extra=[U("A1.%d" % i, "horse", 300, 20 * i - 400) for i in range(22, 28)], foes=[U("E1.1", "foe", -30, 0, men=60)])
n = 0
for _ in range(300):
    go(w, 1, dmg=0)
    n = max(n, sum(1 for g in w.groups if g["task"] == "assault" and not g["name"].startswith("GAW1")))   # not GAW1's short trial
check("26 riders in the majority (SCV1 burn): never more than two units on the burn jobs, no withdrawal at the start",
      1 <= n <= 2 and not w.said("SG1: no siege equipment, no gate open, power"), (n, w.logs[-6:]))
import twai_exec as X
w = world()
go(w, 300, until=lambda w: len(tasks(w, "assault")) == 2)
ex = X.Executor.__new__(X.Executor)
ex.status, ex.log = {}, w.logs.append
x = w.sa._neq1["units"][0]
w.step(move=False)
g = w.grp(x)
o = ex.unit_order(w.u(x), {"group": g}, [], w.raw)
check("27 the order to the game: attack on the gate, melee mode, with the gate part (GAW1)",
      o[0] == "attack_building" and o[1] == 100 and "melee" in o and len(o) == 6 and o[5], o)

# ---- NEQ2: by strength
def strong(n, feet, bows=2, his=1, second=(0.0, 260.0), ammo=20):
    own = [U("A1.1", "spear", 300, 0)] + [U("A1.%d" % i, "spear", 300, 20 * i - 100) for i in range(2, 2 + n)]
    own += [U("A1.%d" % (20 + i), "bow", 300, 150 - 60 * i, ammo=ammo) for i in range(bows)]
    f = [U("E1.%d" % (10 + i), "foe", -30 - 8 * i, 0) for i in range(feet)] + [U("E1.%d" % (2 + i), "bow", -6, 20 - 40 * i, alt=12.0) for i in range(his)]
    w = C.World(own, {}, f)
    if second:
        w.tac.city.gates.append({"name": "North gate", "k": 101, "pos": second, "outside": (20.0, second[1])})
    return w


def ratio(w):
    import twai_cityatt as CA
    a, b = CA.power_ratio(w.tac, w.state())
    return a / b


def tune(lo, hi, **k):
    """A world whose power ratio lies between lo and hi: he gets as many foot units as it takes."""
    for feet in range(0, 40):
        w = strong(feet=feet, **k)
        if lo <= ratio(w) < hi:
            return w
    raise SystemExit("no scene for %s %s" % (lo, hi))


w = tune(2.1, 2.6, n=8)
ok = go(w, 200, dmg=0, until=lambda w: NEQ.active(w.sa))
a, b = w.sa._neq1, w.sa._neq1b
check("28 from 2.0 times with 8 melee units: two gates at the same time, two units each, four different ones",
      ok and b and {a["k"], b["k"]} == {100, 101} and len(set(a["units"]) | set(b["units"])) == 4, w.logs[-5:])
ok = go(w, 250, dmg=0, until=lambda w: len(tasks(w, "assault")) >= 1 and a["go"] and b["go"])
go(w, 60, dmg=0)
sp = (w.sa._cvf1 or {}).get("spot") or {}
check("29 the missiles are split between both gates", len({round(s["place"][1]) for s in sp.values()}) == 2, sp)
check("30 each pair has orders for its own gate only", all((w.grp(x).get("building", a["k"])) == a["k"] for x in a["units"])
      and all((w.grp(x).get("building", b["k"])) == b["k"] for x in b["units"]), w.groups)
check("31 both gates are taken for the riders (GAW1)", NEQ.gates(w.sa) == {100, 101})
NEQ._end(w.sa, a, "no damage", failed=True)
check("32 one gate fails: the other pair goes on", NEQ.active(w.sa) and w.sa._neq1 is b and w.sa._neq1b is None)
w.sa.gate_open = lambda st, g: g["k"] == 101
go(w, 3, dmg=0)
check("33 a gate is open: every pair is free again", not NEQ.active(w.sa), w.logs[-4:])
w = tune(2.1, 2.6, n=7)
go(w, 200, dmg=0, until=lambda w: NEQ.active(w.sa))
check("34 seven melee units: one gate", NEQ.active(w.sa) and not w.sa._neq1b)
w = tune(2.1, 2.6, n=8, second=(0.0, 700.0))
go(w, 200, dmg=0, until=lambda w: NEQ.active(w.sa))
check("35 the other gate is too far away: one gate", NEQ.active(w.sa) and not w.sa._neq1b)
w = tune(1.6, 1.9, n=8)
go(w, 200, dmg=0, until=lambda w: NEQ.active(w.sa))
check("36 1.5 to 2.0 times: one gate, no withdrawal", NEQ.active(w.sa) and not w.sa._neq1b and not w.said("the army withdraws"), w.logs[-4:])
w = tune(1.0, 1.4, n=6, bows=4)
ok = go(w, 200, dmg=0, until=lambda w: bool(getattr(w.sa, "_neq1_shoot", None)))
check("37 under 1.5 times with more missile men: they shoot first", ok and not w.said("the army withdraws"), w.logs[-4:])


def fire(w, n, use, until=None):
    for _ in range(n):
        w.step()
        for g in w.groups:
            for x in g["units"]:
                if g["task"] == "attack" and w.u(x).get("ammo"):
                    w.u(x)["ammo"] = max(0, w.u(x)["ammo"] - use)
        if until and until(w):
            return True
    return False


ok = fire(w, 200, 0.05, until=lambda w: w.sa._neq1_shoot["shot"])
spears = [w.u("A1.%d" % i) for i in range(2, 8)]
check("38 the missiles shoot at the gate, the melee foot waits out of tower range", ok and all(u["x"] >= 240 for u in spears), w.groups)
for e in w.foes:
    if e["type"] == "foe":
        e["men"] = 30
ok = fire(w, 5, 0.05, until=lambda w: NEQ.active(w.sa))
check("39 the shooting makes him weak enough: the pair goes to the gate", ok and w.sa._neq1_shoot is None, w.logs[-4:])
w = tune(1.0, 1.4, n=6, bows=4)
ok = fire(w, 700, 0.5, until=lambda w: w.said("the army withdraws"))
check("40 the ammunition is gone and he is still too strong: withdraws", ok and w.said("no ammunition left"), w.logs[-4:])
w = tune(1.0, 1.4, n=6, bows=4)
ok = fire(w, 700, 0, until=lambda w: w.said("the army withdraws"))
check("41 nobody gets a shot: no endless wait, withdraws", ok and w.said("no shot for"), w.logs[-4:])
w = tune(1.0, 1.4, n=8, bows=1, his=2)
ok = go(w, 200, dmg=0, until=lambda w: w.said("the army withdraws"))
check("42 under 1.5 times without more missile men: withdraws as before", ok and not w.said("NEQ1:") and w.said("less than 1.5 times"), w.logs[-4:])
w = tune(1.6, 1.9, n=8)
import twai_cityatt as CA
CA.mem(w.sa)["had"] = True
w.sa.kinds["A1.2"] = "ram"
w.sa.no_equip.add("A1.2")
ok = go(w, 200, dmg=0, until=lambda w: w.said("the army withdraws"))
check("43 the army LOST its equipment: still 2.0 times (owner)", ok and w.said("less than 2.0 times"), w.logs[-4:])
errs = w.errors()
NEQ.NEQ1_ON = False
w = world()
go(w, 60, dmg=0)
check("44 switch off: the old trial by width", w.said("assault wave by width") and not w.said("NEQ1:"), w.logs)
NEQ.NEQ1_ON = True
errs += [l for l in w.errors()]
check("45 no error lines", not errs, errs)
print("%d checks, %d failed" % (n_all, bad))
sys.exit(bad)
