"""test_twai_siegecover.py - CVF1 (owner 22.12., game test 20261222_022538): missiles and missile cavalry follow the
ladders and towers and give cover fire (twai_siegecover.py). Synthetic city with the geometry of that battle (wall x = 223,
four towers from x = 445, archers at x = 499 and 515, horse archers behind), no map data needed.
Start: python twai_dev\\tests\\test_twai_siegecover.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import math

import twai_exec as X
import twai_siege as SG
import twai_siegecover as CVF
import twai_village as V

import twai_coverspot as COV

COV.CVF2_ON = False   # CVF1 alone: one fixed spot per unit. CVF2 (spot choice, steps) has test_twai_cvf2.py

fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)[:600]))
    if not ok:
        fails.append(name)


GATE = {"name": "East gate", "pos": (223.0, -190.0), "k": 12}
STAGE, FWD, LAT = (467.0, -190.0), (-1.0, 0.0), (0.0, 1.0)
WALL = 223.0


class City:
    """East wall x = 223 (outside = east), four gate and wall towers on it."""
    def __init__(self):
        self.wall_segs = [((WALL, -600.0), (WALL, 300.0))]
        self.tower_pts = [(WALL, -400.0), (WALL, -210.0), (WALL, -170.0), (WALL, 0.0)]
        self.gates = [GATE]
        self.plaza = (0.0, -190.0)

    def is_inside(self, x, z):
        return x < WALL - 3


ROLE = {"bow": "missile_inf", "ha": "missile_cav", "lance": "shock_cav", "spear": "spear_inf"}
RNG = {"bow": 140, "ha": 150}


class DB:
    def get(self, typ):
        return {"missile": {"range": RNG[typ]}} if typ in RNG else {}

    def role_of(self, u):
        return ROLE.get(u["type"])


class Tac:
    def __init__(self):
        self.city, self.db, self.logs, self.notes = City(), DB(), [], {}

    def log(self, s):
        self.logs.append(s)

    def own(self, st):
        return [u for u in st["units"] if u["side"] == "A"]

    def elevated(self, e):
        return bool(e.get("up"))

    def foe_role(self, e):
        return ROLE.get(e["type"])

    def ask(self, *a):
        pass


def U(uid, typ, x, z, side="A", **k):
    kind = {"bow": "ranged", "ha": "cav", "lance": "cav"}.get(typ, "inf")
    d = {"id": uid, "side": side, "type": typ, "kind": kind, "x": float(x), "z": float(z), "men": 100, "width": 40.0,
         "ammo": 2000 if typ in RNG else 0, "routing": False, "general": False, "visible": True, "moving": False,
         "idle": True, "hidden": False, "under_fire": False, "range": RNG.get(typ, 0), "bearing": 270.0}
    d.update(k)
    return d


PIECES = {"A1.2": -30.0, "A1.3": -250.0, "A1.4": -130.0, "A1.5": -290.0}


def scene(foes=None):
    tac = Tac()
    sa = SG.SiegeAttack(tac)
    sa.phase = "assault"
    sa.on_wall = lambda st_: []
    sa.cover_point = lambda sec: (343.0, -190.0)
    tow = [U(u, "spear", 445, z, width=6.0) for u, z in (("A1.2", -159), ("A1.3", -203), ("A1.4", -181), ("A1.5", -223))]
    bows = [U("A1.6", "bow", 515, -208), U("A1.7", "bow", 499, -221)]
    ha = [U("A1.12", "ha", 505, -363), U("A1.13", "ha", 530, -68), U("A1.14", "ha", 539, 23), U("A1.15", "ha", 575, -73)]
    lance = [U("A1.10", "lance", 492, -472)]
    if foes is None:
        foes = [U("E1.%d" % i, "spear", 221, z, side="B", up=True) for i, z in enumerate((-30, -130, -250, -290), 1)]
    for uid, z in PIECES.items():
        sa.jobs[uid] = {"what": "wall piece", "k": int(-z), "pos": (WALL, z), "since": 0, "start_d": 0.0}
    st = {"tick": 100, "units": tow + bows + ha + lance + foes, "vehicles": {}}
    return tac, sa, st, bows, ha, lance, foes


def step(sa, st, bows, cav, foes, opened=(), entry=None):
    groups, used = [], set()

    def add(g, why):
        groups.append(g)
        used.update(g["units"])
    sec = {"docks": [], "gate": GATE, "stage": STAGE}
    sa._other_groups(sec, foes, sa.tac, bows, used, STAGE, FWD, LAT, add, GATE, sa.tac.city, [], st, list(opened), entry,
                     cav, [], groups)
    return {g["units"][0]: g for g in groups}


def walk(u, p, v):
    d = math.hypot(p[0] - u["x"], p[1] - u["z"])
    if d > 0:
        k = min(1.0, v / d)
        u["x"], u["z"] = u["x"] + (p[0] - u["x"]) * k, u["z"] + (p[1] - u["z"]) * k


def play(t_end=170, stop=None):
    """The battle in seconds: the towers wait 20 s, then walk 1.7 m/s; missiles by order. First fire second per unit."""
    tac, sa, st, bows, ha, lance, foes = scene()
    by = {u["id"]: u for u in st["units"]}
    res = {"fire": {}, "dock": None, "early": [], "over": [], "melee": [], "spots": {}, "tac": tac, "g": None}
    for t in range(t_end):
        st["tick"] = 100 + t
        for uid, z in PIECES.items():
            if t >= 20 and (stop is None or t < stop):
                walk(by[uid], (WALL + 8, z), 1.7)
        if res["dock"] is None and all(by[u]["x"] < WALL + 12 for u in PIECES):
            res["dock"] = t
        gs = res["g"] = step(sa, st, bows, ha + lance, foes)
        front = min(by[u]["x"] for u in PIECES)
        for uid, s in getattr(sa, "_cvf1", {"spot": {}})["spot"].items():
            res["spots"].setdefault(uid, set()).add(s["pos"])
        for u in bows + ha:
            g = gs[u["id"]]
            if g["task"] == "attack":
                res["fire"].setdefault(u["id"], t)
                if u["kind"] == "cav" and X.Executor.attack_mode(u, g) != "fire":
                    res["melee"].append(u["id"])
            else:
                if t < 20 and "Cover fire" in g["name"]:
                    res["early"].append(u["id"])
                walk(u, g["to"], (3.6 if u["kind"] == "ranged" else 6.0) if g.get("run") else 1.6)
            if u["x"] < front:
                res["over"].append((t, u["id"]))
    return res


print("--- 1. the owner's battle, second by second")
CVF.CVF1_ON = False
old = play()
CVF.CVF1_ON = True
new = play()
ids = {"A1.6", "A1.7", "A1.12", "A1.13", "A1.14", "A1.15"}
check("switch off shows the bug: no archer shoots before the towers dock, no horse archer ever",
      old["dock"] and all(t > old["dock"] for t in old["fire"].values()) and not any(
          k in old["fire"] for k in ("A1.12", "A1.13", "A1.14", "A1.15")), old["fire"])
check("switch on: both archers and all four horse archers shoot by 10 s after the dock",
      set(new["fire"]) == ids and max(new["fire"].values()) <= new["dock"] + 10, (new["dock"], new["fire"]))
check("nobody goes forward before the towers set off", not new["early"], new["early"])
check("nobody is nearer to the wall than the foremost tower", not new["over"], new["over"][:5])
check("every unit keeps one spot from the start to the fight on the wall",
      set(new["spots"]) == ids and all(len(s) == 1 for s in new["spots"].values()), new["spots"])
check("the four towers get cover: at least three places used", len(
    {round(min(PIECES.values(), key=lambda z: abs(z - p[1]))) for s in new["spots"].values() for p in s}) >= 3, new["spots"])
check("a horse archer's fire order is never melee", not new["melee"])
check("the lancer keeps its flank slot", new["g"]["A1.10"]["name"].startswith("Cavalry"), new["g"]["A1.10"])
check("log lines", any("CVF1: A1.12 follows" in x for x in new["tac"].logs) and not any(
    "error" in x for x in new["tac"].logs), [x for x in new["tac"].logs if "error" in x])

print("--- 2. the owner rule of 21.12. stays: no engine, no missiles in tower range")
tac, sa, st, bows, ha, lance, foes = scene()
sa.jobs.clear()
g = step(sa, st, bows, ha, foes)
check("without an engine archers and horse archers keep their waiting slots", all(
    not v["name"].startswith("Cover") and v["task"] == "move" and v["to"][0] > WALL + 200 for v in g.values()), g)
r = play(t_end=130, stop=50)
check("towers that stand still 60 s on the way: the missiles go back out", all(
    v["task"] == "move" and v["to"][0] > WALL + 200 for k, v in r["g"].items() if k in ids),
    {k: v.get("to") for k, v in r["g"].items()})

print("--- 3. targets")


def docked(foes, extra=()):
    tac, sa, st, bows, ha, lance, _f = scene(foes)
    for u in st["units"]:
        if u["id"] in PIECES:
            u["x"], u["z"] = WALL + 8, PIECES[u["id"]]
    st["units"] += list(extra)
    return tac, sa, st, bows, ha, lance


e1, e2 = U("E1.1", "spear", 221, -250, side="B", up=True), U("E1.2", "spear", 190, -245, side="B")
tac, sa, st, bows, ha, lance = docked([e1, e2])
bows[1].update(x=330.0, z=-245.0)
g = step(sa, st, bows[1:], [], [e1, e2])["A1.7"]
sa._cvf1["spot"]["A1.7"].update(place=(WALL, -250.0))
check("a defender on the wall at the place is shot", g["task"] == "attack" and g["target"] == "E1.1", g)
own = U("A1.9", "spear", 219, -252, up=True)
tac, sa, st, bows, ha, lance = docked([e1, e2], [own])
bows[1].update(x=325.0, z=-245.0)
g = step(sa, st, bows[1:], [], [e1, e2])["A1.7"]
check("a defender in melee with own men is spared, the one behind it in the city is shot", g.get("target") == "E1.2", g)
out = U("E1.3", "spear", 300, -245, side="B")
tac, sa, st, bows, ha, lance = docked([out])
bows[1].update(x=330.0, z=-245.0)
g = step(sa, st, bows[1:], [], [out])["A1.7"]
check("an enemy outside the city is no cover fire target (sally rules)", g["task"] == "move", g)

print("--- 4. riders: who, when")
tac, sa, st, bows, ha, lance, foes = scene()
check("shooter: horse archer yes; without ammunition, general, routing, lancer, foot no", CVF.shooter(tac, ha[0]) and not any(
    CVF.shooter(tac, u) for u in (dict(ha[0], ammo=0), dict(ha[0], general=True), dict(ha[0], routing=True), lance[0], bows[0])))
tac, sa, st, bows, ha, lance = docked([e1])
ha[0]["ammo"] = 0
g = step(sa, st, bows, ha, [e1])
check("a horse archer without ammunition gets the old flank slot", g["A1.12"]["name"].startswith("Cavalry") and
      g["A1.13"]["name"].startswith("Cover fire"), g["A1.12"])
keep = SG.SCV.cav_in
SG.SCV.cav_in = lambda *a: True
calls = []
keep_r = CVF.riders
CVF.riders = lambda *a: calls.append(1)
try:
    step(sa, st, bows, [], [e1], entry=GATE)
finally:
    SG.SCV.cav_in, CVF.riders = keep, keep_r
check("once the riders may go into the city the old rules lead them", not calls)
ha[1]["ammo"] = 500
cg = {"name": "Cover fire A1.13", "task": "attack", "target": "E1.1", "keep_range_m": 40.0}
check("executor hook: fire from the place; other groups, lancers and dry riders keep the normal code",
      CVF.fire(ha[1], cg, e1) == ("attack", "E1.1", "fire") and CVF.fire(ha[1], dict(cg, name="Cavalry A1.13"), e1) is None
      and CVF.fire(dict(ha[1], ammo=0), cg, e1) is None)


class Ex(X.Executor):
    def __init__(self):
        self.status = {}


st["by_id"] = {u["id"]: u for u in st["units"]}
o = Ex().attack_order(ha[1], {"group": dict(cg, on_target_lost="halt"), "target": "E1.1", "phase": None}, [e1], st, False)
check("the real Executor.attack_order gives that order (no detour, no charge cycle)", o == ("attack", "E1.1", "fire"), o)

print("--- 5. settlement without walls")


class M:
    plaza = (0.0, 0.0)


def vil(u, foes, go=True, through=False, lead=(0.0, 180.0)):
    tac = Tac()
    s = {"go": go, "through": {"A1.2": through}, "mine_now": set()}
    foot = U("A1.2", "spear", *lead)
    gap = {"name": "North", "pt": (0.0, 150.0), "out": (0.0, 1.0), "inner": (0.0, 120.0)}
    out, used = [], set()
    ok = CVF.village(tac, s, M(), out, used, u, gap, [foot], 0, foes, 100, V)
    return ok, out, tac


ok, out, tac = vil(U("A1.12", "ha", 0, 300), [U("E1.1", "spear", 40, 170, side="B")])
check("an enemy in range is shot (fire, not melee)", ok and out and out[0]["task"] == "attack" and out[0]["keep_range_m"]
      and CVF.fire(U("A1.12", "ha", 0, 300), out[0], {"id": "E1.1"}), (out, tac.logs))
ok, out, tac = vil(U("A1.12", "ha", 0, 500), [])
check("no enemy in range: behind the lead foot of its gap", ok and out and out[0]["task"] == "move"
      and 200 < out[0]["to"][1] < 260, (out, tac.logs))
ok, out, tac = vil(U("A1.12", "ha", 0, 300), [], through=True, lead=(0.0, 40.0))
check("the foot is in the streets: the riders stay outside the houses", ok and out and out[0]["to"][1] >= 150 + CVF.CVF1_OUT_M,
      (out, tac.logs))
ok, out, tac = vil(U("A1.10", "lance", 0, 300), [])
check("a lancer keeps the VIL1 rider rules", ok is False and not out)

print("--- 6. switch and errors")
CVF.CVF1_ON = False
tac, sa, st, bows, ha, lance = docked([e1])
check("switch off: no cover fire group", not any(v["name"].startswith("Cover") for v in step(sa, st, bows, ha, [e1]).values()))
CVF.CVF1_ON = True
sa.jobs = None
check("a broken state never raises and is logged", CVF.order(sa, st, bows[0], bows, STAGE, [e1], []) is None and any(
    "CVF1: error" in x for x in tac.logs), tac.logs)

print("RESULT siegecover: %s (%d failures)" % ("OK" if not fails else "FAIL", len(fails)))
raise SystemExit(len(fails))
