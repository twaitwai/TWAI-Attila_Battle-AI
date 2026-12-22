"""test_twai_cvf2.py - CVF2 (owner siege test, session 20261222_124227): "the riders were too far away and did little
missile damage" (twai_coverspot.py, hooks in twai_siegecover.py). Synthetic city (wall x = 223, outside = east), no map
data needed. A tower stands docked at (223, -100).
Start: python twai_dev\\tests\\test_twai_cvf2.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import math

import twai_coverspot as COV
import twai_exec as X
import twai_siege as SG
import twai_siegecover as CVF

fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)[:600]))
    if not ok:
        fails.append(name)


WALL = 223.0
PLACE = (WALL, -100.0)
STAGE = (467.0, -100.0)
RNG = {"bow": 140, "ha": 150}
ROLE = {"bow": "missile_inf", "ha": "missile_cav", "spear": "spear_inf"}


class City:
    def __init__(self, towers=((WALL, -200.0), (WALL, 0.0))):
        self.wall_segs = [((WALL, -700.0), (WALL, 500.0))]
        self.tower_pts = list(towers)
        self.gates = []
        self.plaza = (0.0, -100.0)

    def is_inside(self, x, z):
        return x < WALL - 3


class DB:
    def get(self, typ):
        return {"missile": {"range": RNG[typ]}} if typ in RNG else {}

    def role_of(self, u):
        return ROLE.get(u["type"])


class Tac:
    def __init__(self, towers):
        self.city, self.db, self.logs, self.notes = City(*towers), DB(), [], {}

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
    kind = {"bow": "ranged", "ha": "cav"}.get(typ, "inf")
    d = {"id": uid, "side": side, "type": typ, "kind": kind, "x": float(x), "z": float(z), "men": 90, "width": 80.0,
         "ammo": 2400 if typ in RNG else 0, "routing": False, "general": False, "visible": True, "moving": False,
         "idle": True, "hidden": False, "under_fire": False, "range": RNG.get(typ, 0), "bearing": 270.0}
    d.update(k)
    return d


def foe(uid="E1.1", x=221.0, z=-100.0, **k):
    return U(uid, "spear", x, z, side="B", **dict({"up": x >= 220}, **k))


def scene(units, towers=()):
    tac = Tac((towers,) if towers else ())
    sa = SG.SiegeAttack(tac)
    sa.phase = "assault"
    sa.on_wall = lambda st_: []
    sa.jobs["A1.2"] = {"what": "wall piece", "k": 1, "pos": PLACE, "since": 0, "start_d": 0.0}
    st = {"tick": 100, "units": [U("A1.2", "spear", WALL + 8, -100, width=6.0)] + units, "vehicles": {}}
    return tac, sa, st


def order(sa, st, u, foes, miss=None):
    o = CVF.order(sa, st, u, miss or [u], STAGE, foes, [], "Cover fire")
    return o[0] if o else None


def walk(u, p, v=6.0):
    d = math.hypot(p[0] - u["x"], p[1] - u["z"])
    if d > 0:
        k = min(1.0, v / d)
        u["x"], u["z"] = u["x"] + (p[0] - u["x"]) * k, u["z"] + (p[1] - u["z"]) * k


def play(u, sa, st, foes, secs, miss=None, stuck=False):
    """Seconds of battle for one unit: [(tick, group, x, z)]."""
    out = []
    for _ in range(secs):
        st["tick"] += 1
        g = order(sa, st, u, foes, miss)
        out.append((st["tick"], g, u["x"], u["z"]))
        if g["task"] == "move" and not stuck:
            walk(u, g["to"])
    return out


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def wall_m(p):
    return p[0] - WALL


def on(v):
    COV.CVF2_ON = v


print("--- 1. where a rider stands")
on(False)
u = U("A1.12", "ha", 505, -100)
tac, sa, st = scene([u])
order(sa, st, u, [])
p = sa._cvf1["spot"]["A1.12"]["pos"]
check("switch off shows the bug: the spot is at 0.85 of the range from the place", abs(dist(p, PLACE) - 127.5) < 2, p)
u.update(x=p[0], z=p[1])
log = play(u, sa, st, [foe(x=190.0)], 60)
check("switch off: 60 s with nobody in range and it never gets nearer", all(
    g["task"] == "move" and dist(g["to"], PLACE) > 120 for _t, g, _x, _z in log), log[-1])
on(True)
u = U("A1.12", "ha", 505, -100)
tac, sa, st = scene([u])
order(sa, st, u, [])
p = sa._cvf1["spot"]["A1.12"]["pos"]
check("switch on: the spot is 0.55 to 0.65 of the range from the place, 45 m from the wall or more",
      0.55 * 150 - 1 <= dist(p, PLACE) <= 0.65 * 150 + 1 and wall_m(p) >= COV.CVF2_WALL_M - 1, (p, dist(p, PLACE)))
b = U("A1.7", "bow", 505, -100)
tac, sa, st = scene([b])
order(sa, st, b, [])
p2 = sa._cvf1["spot"]["A1.7"]["pos"]
check("foot keeps the CVF1 spot", abs(dist(p2, PLACE) - 0.85 * 140) < 2, p2)
riders = [U("A1.1%d" % i, "ha", 505, -100 + 60 * i) for i in range(2, 7)]
tac, sa, st = scene(riders)
for r in riders:
    order(sa, st, r, [], riders)
ps = [s["pos"] for s in sa._cvf1["spot"].values()]
check("five riders 80 m wide: five points, 30 m apart or more, none beyond 0.80, none under 45 m to the wall",
      len(ps) == 5 and min(dist(a, b_) for i, a in enumerate(ps) for b_ in ps[i + 1:]) >= 30 - 1
      and max(dist(q, PLACE) for q in ps) <= 0.8 * 150 + 1 and min(wall_m(q) for q in ps) >= 44, ps)
tac, sa, st = scene([u])
far = (WALL + 120, -100.0)
near_foe, deep_foe = foe(x=221.0), foe(x=100.0)
a = COV.spot(sa, u, PLACE, 150, STAGE, [near_foe], [], 80, far, True)
b_ = COV.spot(sa, u, PLACE, 150, STAGE, [deep_foe], [], 80, far, True)
check("a spot out of tower range stays only when a defender is in reach from it",
      a == (far, True) and b_[0] != far and dist(b_[0], PLACE) <= 0.66 * 150, (a, b_))

print("--- 2. nobody in range: a step nearer")


def idle(x=WALL + 105, fx=170.0, extra=(), typ="ha"):
    u_ = U("A1.12", typ, x, -100)
    tac_, sa_, st_ = scene([u_] + list(extra))
    f = foe(x=fx)
    order(sa_, st_, u_, [])                       # the spot is made
    sa_._cvf1["spot"]["A1.12"]["pos"] = (u_["x"] + 37.0, -100.0)     # the unit stands 37 m off its spot
    return u_, tac_, sa_, st_, f


u, tac, sa, st, f = idle(x=WALL + 120)            # 173 m to the man behind the wall, range 150
log = play(u, sa, st, [f], 15, stuck=True)
moved = [t for t, g, x, z in log if g["task"] == "move" and dist(g["to"], (f["x"], f["z"])) < 173 - 10]
check("a rider 37 m off its spot with nobody in range: no step before 8 s, then one towards the defender",
      moved and 8 <= moved[0] - 101 <= 10, (moved[:3], tac.logs))
check("the step is over 12 m (the executor's slot tolerance)", moved and dist(
    next(g["to"] for t, g, _x, _z in log if t == moved[0]), (log[0][2], log[0][3])) > 14, moved)
play(u, sa, st, [f], 60)
log = play(u, sa, st, [f], 5)
check("it ends in range, shooting, 45 m from the wall or more", log[-1][1]["task"] == "attack"
      and dist((u["x"], u["z"]), (f["x"], f["z"])) <= 150 and wall_m((u["x"], u["z"])) >= 44, (u["x"], u["z"], log[-1][1]))
u, tac, sa, st, f = idle(x=WALL + 120, fx=150.0)  # well behind the wall: the wall floor stops it
play(u, sa, st, [f], 120)
check("a defender deep inside: it goes to 45 m from the wall and no nearer", 44 <= wall_m((u["x"], u["z"])) <= 62,
      (u["x"], u["z"]))
own = U("A1.9", "spear", 219, -102, up=True)
u, tac, sa, st, f = idle(x=WALL + 80, fx=221.0, extra=(own,))
f["up"] = True
log = play(u, sa, st, [f], 40)
check("a defender in melee with own men in range: no step (only more tower fire)", not any(
    "CVF2" in x for x in tac.logs), tac.logs)
b = U("A1.12", "bow", WALL + 120, -100)
tac, sa, st = scene([b])
play(b, sa, st, [foe(x=100.0)], 120)
check("foot steps too, down to 30 m from the wall", 29 <= wall_m((b["x"], b["z"])) <= 75, (b["x"], b["z"]))

print("--- 3. long shots and no jitter")
u = U("A1.12", "ha", WALL + 90, -100)
tac, sa, st = scene([u])
f_far, f_near = foe("E1.1", 221, -100), foe("E1.2", 200, -100, up=False)
u.update(x=336.0)                                  # 115 m and 136 m
order(sa, st, u, [f_far])
sa._cvf1["spot"]["A1.12"]["pos"] = (u["x"], u["z"])
f_old, f_new = foe("E1.1", 219, -224), foe("E1.2", 221, -100)      # 171 m and 115 m from the unit
f_old = foe("E1.1", 221, -184)                                       # about 143 m: a long shot, near the place
sa._cvf1["tgt"]["A1.12"] = "E1.1"
g = order(sa, st, u, [f_old, f_new])
check("a closer target beats a long shot", g["task"] == "attack" and g["target"] == "E1.2", g)
u = U("A1.12", "ha", WALL + 100, -100)
tac, sa, st = scene([u])
f = foe(x=190.0)                                   # 133 m: in range, over 0.85 (127.5 m)
order(sa, st, u, [])
sa._cvf1["spot"]["A1.12"]["pos"] = (u["x"], u["z"])
log = play(u, sa, st, [f], 40)
d = dist((u["x"], u["z"]), (190, -100))
check("only a long shot: the riders go nearer and then shoot", d <= 127.5 and log[-1][1]["task"] == "attack", (d, log[-1][1]))
spots = []
u = U("A1.12", "ha", WALL + 140, -100)
tac, sa, st = scene([u])
order(sa, st, u, [])
for _ in range(90):
    st["tick"] += 1
    g = order(sa, st, u, [foe(x=100.0)])
    spots.append((st["tick"], tuple(sa._cvf1["spot"]["A1.12"]["pos"])))
    if g["task"] == "move":
        walk(u, g["to"])
changes = [t for (t, p_), (_t0, q) in zip(spots[1:], spots) if p_ != q]
dists = [dist(p_, (100, -100)) for _t, p_ in spots]
check("a new spot at most every 10 s and only ever nearer", all(b2 - a2 >= 10 for a2, b2 in zip(changes, changes[1:]))
      and all(y <= x + 1 for x, y in zip(dists, dists[1:])), (changes, dists[::10]))

u = U("A1.12", "ha", 500, -100)
tac, sa, st = scene([u])
order(sa, st, u, [])
p0 = sa._cvf1["spot"]["A1.12"]["pos"]
log = play(u, sa, st, [foe(x=221.0)], 40)          # in range from x = 371 on, long until x = 348
check("a long shot on the way: it walks on to its spot, the spot does not move outwards",
      sa._cvf1["spot"]["A1.12"]["pos"] == p0 and not any("CVF2" in x for x in tac.logs) and log[-1][1]["task"] == "attack"
      and dist((u["x"], u["z"]), (221, -100)) <= 127.5, (p0, sa._cvf1["spot"]["A1.12"]["pos"], u["x"], tac.logs))

print("--- 4. losses")


def lose(drops, secs=3):
    u_ = U("A1.12", "ha", WALL + 70, -100)
    tac_, sa_, st_ = scene([u_])
    f = foe(x=190.0)
    order(sa_, st_, u_, [f])
    sa_._cvf1["spot"]["A1.12"]["pos"] = (u_["x"], u_["z"])
    for wait, men in drops:
        play(u_, sa_, st_, [f], wait)
        u_["men"] = men
    play(u_, sa_, st_, [f], secs)
    return u_, tac_, sa_, st_, f


u, tac, sa, st, f = lose([(5, 70)], 20)             # 22 % in a minute
check("20 % of the men within a minute: back to a farther spot", sa._cvf2["unit"]["A1.12"]["back"]
      and dist((u["x"], u["z"]), PLACE) >= 0.66 * 150 and any("goes back" in x for x in tac.logs), (u["x"], u["z"], tac.logs))
play(u, sa, st, [foe(x=60.0)], 60)
check("and it stays there, the step rule does not pull it in again", dist((u["x"], u["z"]), PLACE) >= 0.66 * 150,
      (u["x"], u["z"]))
u, tac, sa, st, f = lose([(5, 80), (70, 70), (70, 57)])
check("over 35 % in total: back, even when slow", sa._cvf2["unit"]["A1.12"]["back"], sa._cvf2["unit"])
u, tac, sa, st, f = lose([(5, 78), (70, 68), (70, 68)])
check("slow losses (13 % a minute, 24 % in total) keep it there", not sa._cvf2["unit"]["A1.12"]["back"], sa._cvf2["unit"])

print("--- 5. evade, errors")
u = U("A1.12", "ha", WALL + 100, -100)
tac, sa, st = scene([u])
g = order(sa, st, u, [])
check("a rider move keeps the evade distance", g["task"] == "move" and g.get("keep_range_m") == CVF.CVF1_KEEP_M, g)
sally = foe("E1.7", u["x"] - 25, u["z"], up=False)
m = {"group": dict(g, run=False, waf1=None), "target": None, "phase": None, "retreat": False, "home": (u["x"], u["z"]),
     "route": [tuple(g["to"])], "since": 0}
st["by_id"], st["caps"] = {x["id"]: x for x in st["units"] + [sally]}, ()
ex = X.Executor()
o = ex.unit_order(u, m, [sally], st)
check("an enemy sallying out 25 m away: the real Executor runs the riders away from it", o[0] == "move"
      and o[1] > u["x"] + 5, (o, ex.status))
tac, sa, st = scene([u])
keep = sa._cvf2 = {"unit": None}
res = COV.adjust(sa, st, u, {"place": PLACE, "pos": PLACE}, 150, STAGE, [], None, False, [], 30)
check("an error never raises: CVF1 goes on and it is logged", res == (None, None) and any("CVF2: error" in x for x in tac.logs),
      (res, tac.logs))
on(True)

print("--- 6. a second tower for the same wall piece (the owner's battle), full step of the siege attack")
GATE = {"name": "North gate", "pos": (WALL, -300.0), "k": 12}


def step(sa, st, ha, foes):
    groups, used = [], set()

    def add(g, why):
        groups.append(g)
        used.update(g["units"])
    sa.cover_point = lambda sec: (343.0, -100.0)
    sa._other_groups({"docks": [], "gate": GATE, "stage": STAGE}, foes, sa.tac, [], used, STAGE, (-1.0, 0.0), (0.0, 1.0),
                     add, GATE, sa.tac.city, [], st, [], None, ha, [], groups)
    return {g["units"][0]: g for g in groups}


def second(born, first=True):
    """The first tower comes to 50 m, a second one for the same piece sets off 195 m out, the first one is gone. born:
    the phase in which the place opens. The rider then stands 160 m from the place, the defender out of its range."""
    u_ = U("A1.12", "ha", WALL + 160, -100)
    tac_, sa_, st_ = scene([u_])
    sa_.phase = born
    by = {x["id"]: x for x in st_["units"]}
    a13 = U("A1.3", "spear", WALL + 195, -100, width=6.0)
    st_["units"].append(a13)
    if not first:
        del sa_.jobs["A1.2"]
    g = None
    for t in range(90):
        st_["tick"] = 100 + t
        if t == (8 if first else 0):
            sa_.jobs["A1.3"] = {"what": "wall piece", "k": 2, "pos": PLACE, "since": 0, "start_d": 0.0}
        by["A1.2"]["x"] = WALL + max(50.0, 100.0 - 4.0 * t)
        if t >= (8 if first else 0):
            a13["x"] = WALL + max(160.0, 195 - 1.5 * (t - 8 if first else t))
        if t == 20:
            sa_.jobs.pop("A1.2", None)
            u_.update(x=WALL + 160, z=-100.0)
        if born == "assault" and t == 25:
            sa_.phase = "breach"
        o = step(sa_, st_, [u_], [foe(x=221.0)] if t >= 20 else [])
        g = o["A1.12"]
        if g["task"] == "move" and t >= 20:
            walk(u_, g["to"])
    return u_, g, tac_, sa_


u, g, tac, sa = second("assault")
check("after the breach the place stays open: the rider moves in and shoots", g["task"] == "attack"
      and dist((u["x"], u["z"]), (221, -100)) <= 150 and len(sa._cvf1["places"]) == 1, (u["x"], g, tac.logs))
u, g, tac, sa = second("breach", first=False)
check("a place opened in the breach: the riders stay behind its engine", g["task"] == "move" and u["x"] >= WALL + 90
      and not any("CVF2" in x for x in tac.logs), (u["x"], g, tac.logs))

print("--- 7. blocked line of fire (session 20261222_133930: 130 s with an attack order, no arrow)")


def shots(secs, foes, blocked=lambda u, t: True, typ="bow", x=WALL + 125, switch=True):
    """play() where an attack order costs ammunition unless the shot is blocked."""
    COV.CVF2_BLK_ON = switch
    u = U("A1.12", typ, x, -100)
    tac, sa, st = scene([u])
    out = []
    for _ in range(secs):
        out += play(u, sa, st, foes, 1)
        g = out[-1][1]
        if g["task"] == "attack" and not blocked(u, g["target"]):
            u["ammo"] -= 5
    COV.CVF2_BLK_ON = True
    return u, tac, out


def gap(u, f):
    return dist((u["x"], u["z"]), (f["x"], f["z"]))


f1 = foe()
u, tac, out = shots(130, [f1], switch=False)
check("switch off reproduces the bug: 130 s on the spot, no arrow, no step", u["ammo"] == 2400 and gap(u, f1) > 120, gap(u, f1))
u, tac, out = shots(60, [f1], blocked=lambda u, t: gap(u, f1) > 112)
hits = [x for x in tac.logs if "blocked line of fire" in x]
check("switch on: after 25 s a step nearer, from there it shoots and stays", u["ammo"] < 2400 and len(hits) == 1
      and 85 <= gap(u, f1) <= 112, (u["ammo"], gap(u, f1), hits))
first = next(t for t, g, _x, _z in out if g["task"] == "attack")
step = next((t for t, g, _x, _z in out if t > first and g["task"] == "move"), 0)
check("no step before 25 s without a shot", step - first >= COV.CVF2_BLK_S, (first, step))
u, tac, out = shots(200, [f1])
check("always blocked: it stops at 0.40 of the range, 30 m or more from the wall", gap(u, f1) >= 0.40 * 140 - 1
      and u["x"] - WALL >= 29, (gap(u, f1), u["x"]))
f2 = foe("E1.2", z=-60.0)
u, tac, out = shots(60, [f1, f2], blocked=lambda u, t: t == "E1.1")
check("another defender in range is taken first, without a step", u["ammo"] < 2400 and out[-1][1].get("target") == "E1.2"
      and gap(u, f1) > 115, (out[-1][1], gap(u, f1), tac.logs))
u, tac, out = shots(120, [f1], blocked=lambda u, t: False)
check("a unit that shoots never moves for it", not [x for x in tac.logs if "blocked" in x], tac.logs)
u, tac, out = shots(200, [f1], typ="ha", x=WALL + 90)
check("riders too, 45 m from the wall or more", [x for x in tac.logs if "blocked" in x] and u["x"] - WALL >= 44.5,
      (u["x"] - WALL, tac.logs))
check("no error in the last scenes", not any("error" in x for x in tac.logs), tac.logs)

print("--- 8. not under the wall (owner 22.12.: 45 m, nearer only without a target from there)")


def near_wall(x, foes, secs=60, typ="bow", fires=True, drift=0.0, switch=True):
    """The unit stands x m from the wall. drift: the game walks it nearer under an attack order (m per second)."""
    COV.CVF2_OUT_ON = switch
    u = U("A1.12", typ, WALL + 100, -100)
    tac, sa, st = scene([u])
    order(sa, st, u, foes)
    u["x"] = WALL + x
    out = []
    for _ in range(secs):
        out += play(u, sa, st, foes, 1)
        if out[-1][1]["task"] == "attack":
            u["x"] -= drift
        if fires:
            u["ammo"] -= 3
    COV.CVF2_OUT_ON = True
    return u, tac, out


u, tac, out = near_wall(25, [foe()], switch=False)
check("switch off: a foot unit 25 m from the wall stays there", wall_m((u["x"], u["z"])) < 30, u["x"])
u, tac, out = near_wall(25, [foe()])
check("switch on: it goes back out to 45 m or more and stays there while it shoots", wall_m((u["x"], u["z"])) >= 40
      and len([x for x in tac.logs if "from below" in x]) == 1, (u["x"], tac.logs))
u, tac, out = near_wall(25, [foe()], typ="ha")
check("riders too", wall_m((u["x"], u["z"])) >= 40, u["x"])
u, tac, out = near_wall(100, [foe()], secs=200, drift=2.0)
check("the game walks it nearer under the attack order: it is called back, never long under the wall", min(
    x - WALL for _t, _g, x, _z in out) >= 30 and wall_m((u["x"], u["z"])) >= 35, (min(x - WALL for _t, _g, x, _z in out), u["x"]))
u, tac, out = near_wall(32, [foe(x=100.0)])
check("nobody in range from 45 m out: it stays near", not [x for x in tac.logs if "from below" in x]
      and wall_m((u["x"], u["z"])) <= 33, (u["x"], tac.logs))
u, tac, out = shots(200, [foe()])
check("a blocked shot brings it no nearer than 45 m", u["x"] - WALL >= 44.5, u["x"] - WALL)
c = City()
u = U("A1.12", "bow", WALL + 100, -100)
tac, sa, st = scene([u])
p, _s = COV.spot(sa, u, PLACE, 140, STAGE, [foe()], [], 30.0, (WALL + 13, -30.0), False)
check("a first spot under the wall is replaced by one 45 m out or more", wall_m(p) >= 44.5, p)
check("no error in these scenes", not any("error" in x for x in tac.logs), tac.logs)
print("RESULT cvf2: %s (%d failures)" % ("OK" if not fails else "FAIL", len(fails)))
raise SystemExit(len(fails))
