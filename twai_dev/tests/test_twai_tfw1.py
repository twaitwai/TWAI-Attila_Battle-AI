"""test_twai_tfw1.py - TFW1 (owner game test 20261222_032826): archers on the wall start no DG1 / DG1b withdraw
record for a unit on its way to a docked tower, and a follower that walks away from its tower is logged (twai_towerfoot.py,
hooks in twai_disengage._run and SiegeAttack.step). Positions of that battle. Start: python twai_dev\\tests\\test_twai_tfw1.py"""
import _twaipath  # noqa: F401,E402
import math
import os
import types

import twai_disengage as DG
import twai_exec as X
import twai_general2 as G2
import twai_siege as S
import twai_tactics as T
import twai_towerfoot as TF

MOD_CODE = os.path.dirname(os.path.abspath(__import__("twai_paths").__file__))
KARTEN = os.path.join(os.path.dirname(MOD_CODE), "data", "twai_karten")
DB = T.UnitDB(os.path.join(MOD_CODE, "twai_units.json"))
fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


# the wall of the battle between its towers: walkway line (28) and dock line (35), the outside is east of it
W0, W1, OUT = (20.8, -531.0), (65.6, -266.0), (0.986, -0.167)
LINES = {28: [[W0, W1]], 35: [[(W0[0] + 10 * OUT[0], W0[1] + 10 * OUT[1]), (W1[0] + 10 * OUT[0], W1[1] + 10 * OUT[1])]]}


class City:
    hint_lines, gates = LINES, [{"name": "Southeast gate", "pos": (42.0, -405.0), "k": 11}]

    def wall_dist(self, x, z):
        return S._nearest(LINES[28], x, z)[0]

    def is_inside(self, x, z):
        p = S._nearest(LINES[28], x, z)[1]
        return (x - p[0]) * OUT[0] + (z - p[1]) * OUT[1] < 1.2   # as on the real map: the walkway line is inside


def unit(uid, x, z, men=158, kind="inf", width=35.0, alt=711.7, moving=True):
    return {"id": uid, "side": uid[0], "type": "x", "kind": kind, "x": float(x), "z": float(z), "bearing": 0.0,
            "men": men, "routing": False, "moving": moving, "visible": True, "ammo": None, "general": False,
            "width": width, "hidden": False, "under_fire": False, "range": None, "idle": False, "ctl": True, "alt": alt}


class SA:
    """The parts of SiegeAttack the module reads."""

    def __init__(self, tac):
        self.tac, self.phase, self.open_gates = tac, "breach", set()
        self.docked = {28116: {"pos": (32.0, -464.0), "to": (34.0, -454.0), "since": 300, "by": "A1.6", "sent": 1}}
        self.kinds = {"A1.6": "tower", "A1.5": "tower"}
        self.follow, self.no_follow, self.last_up, self.high = {}, set(), {}, set()

    def is_up(self, u, now):
        return u["id"] in self.high

    def climbing(self, u):
        return u["id"] in self.high


def tactician():
    logs = []
    t = T.Tactician(DB, log=logs.append)
    t.city = City()
    t.ground_pts = [(80.0, -440.0, 711.7), (30.0, -473.0, 711.7), (50.0, -362.0, 711.7), (44.0, -402.0, 711.7)]
    t.siege_att, t.siege_def = (lambda: True), (lambda: False)
    t.siege_attack = SA(t)
    return t, logs


# ---------------------------------------------------------------- DG1: archers on the wall
ORDER = ("move", 35.0, -455.0, "run", 300.0, None)
E6, E17 = unit("E1.6", 30.7, -473.1, 90, width=78.0), unit("E1.17", 50.3, -361.7, 130, width=78.0)
RIDER = unit("E1.12", 88.8, -425.0, 80, kind="cav", width=35.0)


def dg(foes, follow=True, tw1=False, order=ORDER, ticks=6, men=lambda t: 158 - t):
    """Repeats and DG1 log lines for A1.3 marching from (94, -436) to the wall point."""
    t, _l = tactician()
    if follow:
        t.siege_attack.follow["A1.3"] = {"k": 28116, "to": (34.0, -454.0), "since": 300}
    if tw1:
        t.siege_attack._tw1 = {"A1.3": 1}
    logs = []
    com = types.SimpleNamespace(ex=X.Executor(), tac=t, log=logs.append, _dis_t={}, _dis_n={}, _dis_prev={})
    n = 0
    for k in range(ticks):
        us = [unit("A1.3", 94.0 - 0.5 * k, -436.0, men(k))] + foes
        lines = []
        if k == 0:
            com.ex.last["A1.3"], com.ex.sent["A1.3"] = order, 302
            lines = [X.fmt("A1.3", order)]
        st = {"tick": 302 + k, "units": us, "by_id": {u["id"]: u for u in us}, "buildings": {}}
        n += sum(l.startswith("o=A1.3,") for l in G2.Commander.disengage(com, st, lines)) if k else 0
    return n, com._dg1["rec"].get("A1.3"), logs


tt, _ = tactician()
check("1 the game gives the archers the ground height: foe_on_wall alone says no, TFW1 sees them on the wall",
      not tt.foe_on_wall(E6) and TF.on_wall(tt, E6) and TF.on_wall(tt, E17))
check("2 a rider and foot in the gate opening are no enemies on the wall", not TF.on_wall(tt, RIDER)
      and not TF.on_wall(tt, unit("E1.12", 44.1, -402.3, kind="cav")) and not TF.on_wall(tt, unit("E1.2", 44.1, -402.3)))
TF.TFW1_ON = False
n0, r0, l0 = dg([E6])
TF.TFW1_ON = True
check("3 switch off shows the fault: withdraw from E1.6 with repeats", n0 >= 2 and r0 is not None
      and any("withdraw from E1.6" in s for s in l0), (n0, l0))
n, r, l = dg([E6])
check("4 archers on the wall start no record, though arrows kill men every tick", n == 0 and r is None and not l, (n, l))
n, r, l = dg([E6], follow=False, tw1=True)
check("5 the same for a TW1 walker behind the tower", n == 0 and r is None, (n, l))
n, r, l = dg([E6], follow=False)
check("6 a unit that follows no tower: as before", n >= 2 and r is not None, (n, l))
n, r, l = dg([E6, RIDER])
check("7 a rider on the ground beside it counts as before", n >= 2 and r is not None and "E1.12" in r["foes"], (n, l))
SHORT = ("move", 100.0, -436.0, "run", 300.0, None)
FOOT = unit("E1.2", 90.0, -436.0, 150, width=24.0)
n, r, l = dg([E6, FOOT], order=SHORT)
check("8 DG1b (short leave) from foot on the ground: as before", r is not None and r.get("dg1b"), (n, r))
src = open(os.path.join(MOD_CODE, "twai_disengage.py"), encoding="utf-8").read()
check("9 one hook before both starts (DG1b and DG1)", 0 < src.find('"twai_towerfoot").wall_only(') < src.find("D2.start(")
      < src.find("ids = contact(u, foes)"))


# ---------------------------------------------------------------- the log line for a detour
PATH = ((94, -436), (85, -440), (88, -421), (87, -402), (93, -384), (112, -368), (144, -349), (122, -330), (101, -361))


def follower(path, up=False, on=True, docked=True):
    t, logs = tactician()
    s_ = t.siege_attack
    f = {"k": 28116, "to": (34.0, -454.0), "since": 302}
    s_.follow["A1.3"] = f
    s_.docked[28079] = {"pos": (58.0, -307.0), "to": (59.0, -305.0), "since": 308, "by": "A1.5", "sent": 0}
    s_.high = {"A1.3"} if up else set()
    s_.docked = s_.docked if docked else None
    TF.TFW1_LOG_ON = on
    for k, (x, z) in enumerate(path):
        TF.watch(s_, unit("A1.3", x, z), f, 302 + 5 * k)
    TF.TFW1_LOG_ON = True
    return logs, f


logs, f = follower(PATH)
check("10 the walk of that battle: exactly one detour line", len(logs) == 1 and logs[0].startswith("TFW1: A1.3 walks away"), logs)
check("11 it names the closest point and the other tower with its age and the distance then and now",
      "closest 53 m" in logs[0] and "28079 docked" in logs[0] and "137 > " in logs[0], logs)
check("12 a straight march to its tower: silent", follower([(94 - 4 * k, -436 - k) for k in range(15)])[0] == [])
check("13 climbing or up: silent", follower(PATH, up=True)[0] == [])
check("14 log switch off: silent", follower(PATH, on=False)[0] == [])
logs, f = follower(PATH, docked=False)
check("15 an error: no exception, one line", len(logs) == 1 and "TFW1: error" in logs[0], logs)
check("16 the way up in the follow record stays as it is", f["to"] == (34.0, -454.0) and f["k"] == 28116, f)

# ---------------------------------------------------------------- full step on the real map (SiegeAttack.step)
if os.path.isdir(KARTEN):
    import twai_cityfp as CF
    model = CF.TurnedCity(CF.Cand(KARTEN, "assembly_kit/european capital with river 1", "battlefield").turned((180, 0, 0)))
    ARMY = [dict(unit("A1.1", 374, -451, 79, kind="cav"), general=True), unit("A1.6", 27, -450, width=7.0, alt=720.0),
            unit("A1.3", 94, -436)] + [unit("A1.%d" % i, 298, -441 + 20 * (i - 9), moving=False) for i in range(8, 12)]
    FOES = [dict(unit("E1.1", -180, -264, 60, kind="cav"), general=True), E6, E17]

    lg = []
    t = T.Tactician(DB, log=lg.append)
    t.battle = {"kind": "siege", "ai": "attacker"}
    t.city, t.city_ok, t.place_fn = model, True, model.place_of
    check("17 real map: the archers of the battle are on the wall, the rider in the gate is not", TF.on_wall(t, E6)
          and TF.on_wall(t, E17) and not TF.on_wall(t, unit("E1.12", 44.1, -402.3, kind="cav")))

    def st(k, x, z):
        us = [dict(u, x=float(x), z=float(z)) if u["id"] == "A1.3" else dict(u) for u in ARMY + FOES]
        return {"tick": k, "phase": "battle", "units": us, "by_id": {u["id"]: u for u in us}, "buildings": {},
                "vehicles": {}, "caps": {"shot", "zone", "fire", "planner", "withdraw"}}
    t.step(st(1, 94, -436), {})
    s = t.siege_attack
    s.phase, s.phase_t = "breach", 300
    s.docked = {28116: {"pos": (32.0, -464.0), "to": (34.0, -454.0), "since": 300, "by": "A1.6", "sent": 1}}
    s.follow = {"A1.3": {"k": 28116, "to": (34.0, -454.0), "since": 302}}
    to = []
    for k, (x, z) in enumerate(PATH):
        gs = s.step(st(302 + 5 * k, x, z), FOES, set())
        to += [(g["task"], tuple(g["to"])) for g in gs if g["name"] == "Follow A1.3"]
    check("18 full step: the order stays the walkway point", len(to) == len(PATH) and set(to) == {("move", (34.0, -454.0))}, to)
    check("19 full step: the detour line comes once", sum("TFW1: A1.3 walks away" in x for x in lg) == 1, lg[-5:])
else:
    print("SKIP  17 to 19 (no twai_karten)")
print("RESULT tfw1: %s (%d checks, %d failures)" % ("OK" if not fails else "FAIL", N[0], len(fails)))
raise SystemExit(len(fails))
