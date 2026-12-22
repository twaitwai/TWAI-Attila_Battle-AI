"""test_twai_sgc1.py - SGC1: in a siege attack the general counter-charges riders that attack him
(twai_siegegencharge.py, hook in twai_siegegenbox.groups). Owner siege test 20261222_032826: general A1.1 stood at
(374, -451) behind the staging line, player riders E1.12 came from the north and charged him, phase "city". Towers as in
that battle. The city, the unit data and the force check are stubs, the closing test and the motion code are the real ones.
"""
import _twaipath  # noqa: F401
import math
import twai_siege as SG
import twai_siegegenbox as SGB
import twai_siegegencharge as SGC
import twai_stageslot as STS
import twai_tactics as T

fails, count = [], [0]


def check(name, ok, info=""):
    count[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)[:600]))
    if not ok:
        fails.append(name)


SG.ammo_json = lambda: {"proj": {"att_arrow_tower_stone_normal": [220, 0, 30, 5, 0, 0]}}
TOWERS = [(-172.1, -95.9), (-128.3, -103.0), (68.6, -253.1), (45.8, -388.8), (40.0, -422.2), (-114.2, -542.1),
          (-243.8, -520.0), (-386.1, -354.3), (-506.7, -165.2), (-501.4, -137.4)]
GATE = {"name": "Southeast gate", "pos": (42.0, -405.0), "outside": (70.0, -405.0), "k": 12}
GEN = (374, -451)


class City:
    def __init__(self):
        self.tower_pts, self.pieces = list(TOWERS), []
        self.gates, self.plaza, self.water, self.wall_segs = [GATE], (-200.0, -300.0), None, []

    def is_inside(self, x, z):
        return -500 < x < 40 and -530 < z < -100


class DB:
    def get(self, typ):
        return {"speed_run": 9.0}

    def role_of(self, u):
        return u.get("role") or ("shock_cav" if u["kind"] == "cav" else "heavy_inf")


class Tac:
    motion = T.Tactician.motion

    def __init__(self):
        self.city, self.db, self.logs = City(), DB(), []
        self.poshist, self.init_men, self.notes, self.h1 = {}, {}, {}, None

    def log(self, s):
        self.logs.append(s)

    def own(self, st):
        return [u for u in st["units"] if u["side"] == "A"]

    def elevated(self, u):
        return bool(u.get("up"))

    def foe_role(self, e):
        return self.db.role_of(e)

    def is_general(self, u):
        return u["id"] == "A1.1"

    def contacts(self, u, units):
        return [x for x in units if math.hypot(x["x"] - u["x"], x["z"] - u["z"]) < 35.0]


Tac.__module__ = "twai_tactics"   # GE._T looks the tactician's module up by this name


def U(uid, x, z, **k):
    return dict({"id": uid, "side": uid[0], "type": "horse", "kind": "cav", "x": float(x), "z": float(z), "men": 79,
                 "routing": False, "visible": True, "ammo": None}, **k)


class Battle:
    def __init__(self, phase="city", helpers=False, **gk):
        self.tac = Tac()
        self.sa = SG.SiegeAttack(self.tac)
        self.sa.phase = phase
        self.sa.locked = lambda st: set()
        self.gen = U("A1.1", *GEN, **gk)
        self.riders = [U("A1.13", 354, -284), U("A1.14", 357, -239)] if helpers else []
        for u in self.riders:
            STS.mem(self.sa)["slots"][u["id"]] = {"pos": (u["x"], u["z"]), "hw": 20, "cav": True, "what": "riders"}
        STS.mem(self.sa)["slots"]["A1.1"] = {"pos": GEN, "hw": 20, "cav": True, "what": "general"}
        self.tick, self.busy = 1000, set()
        SGB.FC.decide = lambda *a, **k: (True, 1.4)

    def step(self, *foes, dt=1):
        self.tick += dt
        units = [self.gen] + self.riders + list(foes)
        for u in units:
            ph = self.tac.poshist.setdefault(u["id"], [])
            ph.append((self.tick, u["x"], u["z"]))
            del ph[:-30]
            self.tac.init_men.setdefault(u["id"], u["men"])
        st = {"tick": self.tick, "units": units, "by_id": {u["id"]: u for u in units}, "buildings": {}}
        self.busy = set()
        return SGB.groups(self.sa, st, list(foes), self.riders, self.busy, self.tick, [self.gen])

    def ride(self, start, step, n, **k):
        """Enemy rider from start, step (dx, dz) per second, n seconds: [(distance to the general, groups)]."""
        out = []
        for i in range(n):
            e = U("E1.12", start[0] + step[0] * i, start[1] + step[1] * i, **k)
            o = self.step(e)
            out.append((math.hypot(e["x"] - self.gen["x"], e["z"] - self.gen["z"]), o))
        return out

    def lines(self):
        return [s for s in self.tac.logs if s.startswith("SGC1: ")]


def charge(out):
    return next((g for g, _w in out if g["name"].startswith("SGC1")), None)


def first(run):
    return next(((d, charge(o)) for d, o in run if charge(o)), (None, None))


print("--- 1. the scene: phase city, riders from the north from 120 m")
b = Battle()
run = b.ride((374, -331), (0, -8), 11)
d, g = first(run)
check("attack order before 40 m, not before 80 m", d is not None and 40 < d <= 80, d)
check("order: attack E1.12, run, halt on lost target, no cycle", g is not None and g["units"] == ["A1.1"] and
      (g["task"], g["target"], g["run"], g["on_target_lost"], g["cycle"]) == ("attack", "E1.12", True, "halt", False), g)
check("the general is busy, one start line", "A1.1" in b.busy and len(b.lines()) == 1, (b.busy, b.lines()))
o = b.step(U("E1.12", 374, -361))   # 90 m again, standing
check("no flicker: at 90 m he keeps the target", charge(o) is not None and len(b.lines()) == 1, b.lines())

print("--- 2. phase assault with helpers: the charge beats the ride to a helper")
b = Battle(phase="assault", helpers=True)
run = b.ride((374, -321), (0, -8), 9)
ride = [o for dd, o in run if dd > 80]
check("outside 80 m SGB1 rides him to a helper", any(g["name"].startswith("SGB1 general") for g, _ in ride[-1]), ride[-1])
o = run[-1][1]
mine = [g["name"] for g, _ in o if "A1.1" in g["units"]]
check("inside 80 m only the SGC1 order for him", mine == ["SGC1 general A1.1"], [g["name"] for g, _ in o])
check("the helpers still help", any(g["name"].startswith("SGB1 help") for g, _ in o), [g["name"] for g, _ in o])
b = Battle(phase="city", helpers=True)
o = b.ride((374, -331), (0, -8), 9)[-1][1]
check("phase city: he counter-charges and a helper comes (SGB1_CITY_ON, owner 22.12.)", o[0][0]["name"] == "SGC1 general A1.1"
      and any(g["name"].startswith("SGB1 help") for g, _ in o), o)
SGB.SGB1_CITY_ON = False
b = Battle(phase="city", helpers=True)
o = b.ride((374, -331), (0, -8), 9)[-1][1]
check("phase city, that switch off: no helper groups, only the general", [g["name"] for g, _ in o] == ["SGC1 general A1.1"], o)
SGB.SGB1_CITY_ON = True

b = Battle(phase="assault", helpers=True)
o = b.step(U("E1.12", 374, -426))          # already 25 m from him
mine = [g["name"] for g, _ in o if "A1.1" in g["units"]]
check("in melee with helpers: helper groups and exactly one group for him",
      mine == ["SGC1 general A1.1"] and any(g["name"].startswith("SGB1 help") for g, _ in o), [g["name"] for g, _ in o])

print("--- 3. no trigger")
b = Battle()
check("a rider passing by: none", first(b.ride((310, -381), (8, 0), 15))[1] is None, b.lines())
b = Battle()
check("a standing rider at 70 m: none", first(b.ride((374, -381), (0, 0), 6))[1] is None, b.lines())
b = Battle()
check("closing foot: none", first(b.ride((374, -341), (0, -6), 10, kind="inf"))[1] is None, b.lines())
bad = {}
for name, gk, fn in (("on foot", {"kind": "inf"}, None), ("on a wall", {"up": True}, None),
                     ("siege job", {}, lambda x: x.sa.jobs.update({"A1.1": {}})),
                     ("worn", {}, lambda x: x.tac.init_men.update({"A1.1": 200}))):
    b = Battle(**gk)
    if fn:
        fn(b)
    bad[name] = first(b.ride((374, -331), (0, -8), 11))[1]
check("general on foot, on a wall, with a siege job or worn: none", not [k for k, v in bad.items() if v], bad)

print("--- 3b. missile riders (owner 22.12.): only nearer than 40 m")
MC = {"role": "missile_cav"}
b = Battle()
b.tac.contacts = lambda u, units: []       # no melee: only the distance rule
run = b.ride((374, -331), (0, -8), 14, **MC)
d, g = first(run)
check("missile rider: no charge from 80 to 40 m, charge below 40 m", d is not None and 30 < d < 40, d)
o = b.step(U("E1.12", 374, -386, **MC))    # 65 m off again
check("he lets it go beyond 60 m", charge(o) is None and "gets away" in b.lines()[-1], b.lines())

print("--- 4. towers")


b = Battle()
b.gen = U("A1.1", 300, -421)               # 260 m from the tower at (40, -422)
STS.mem(b.sa)["slots"].pop("A1.1")
run = b.ride((180, -421), (8, 0), 8)       # closing, 64 to 120 m from him, at most 196 m from the tower
check("no charge at a closing rider in tower range", first(run)[1] is None and run[-1][0] < 80, b.lines())
b = Battle()
b.gen = U("A1.1", 270, -421)
o = b.step(U("E1.12", 245, -421))          # 25 m from him, 205 m from the tower
check("in melee in tower range: he fights back", charge(o) is not None, (o, b.lines()))

b = Battle()
b.gen = U("A1.1", 60, -300)                # outside, 20 m from the wall
o = b.step(U("E1.12", 35, -300))           # 25 m from him, but inside the walls
check("a rider behind the wall in contact distance starts no charge", charge(o) is None and not b.lines(), b.lines())

print("--- 5. the ends")
ends = {}
for name, kw in (("routs", {"routing": True}), ("is dead", {"men": 0}), ("is out of sight", {"visible": False}),
                 ("inside the walls", {"x": 0.0})):
    b = Battle()
    b.ride((374, -331), (0, -8), 9)
    o = b.step(U("E1.12", **dict({"x": 374, "z": -390}, **kw)))
    ends[name] = charge(o) is None and name in b.lines()[-1]
check("routs, dead, out of sight, inside the walls: the charge ends with that reason", all(ends.values()), ends)
b = Battle()
b.ride((374, -331), (0, -8), 9)
o = b.step(U("E1.12", 374, -320))          # 131 m from his slot
check("target more than 120 m from his slot: end", charge(o) is None and "more than 120 m" in b.lines()[-1], b.lines())
b.gen.update(z=-390.0)                     # he has ridden 61 m out
run = b.ride((374, -310), (0, -8), 3)      # closing again, 136 m and less from the slot
check("the leash does not ratchet: no new charge from where he stands", charge(run[2][1]) is None, b.lines())
o = b.step(U("E1.12", 374, -360), dt=SGC.SGC1_REST_S)
check("in melee beyond the leash he still fights", charge(o) is not None, (o, b.lines()))

print("--- 6. double group (twai_siege._other_groups with the GQ1b path), switch, errors")


def slot_groups(b, out):
    groups, used = [g for g, _ in out], set(b.busy)

    def add(g, why):
        groups.append(g)
        used.update(g["units"])
    seen = []
    old_cin, old_gq = SG.SCV.cav_in, SG.GQ.mounted
    SG.SCV.cav_in = lambda *a: True
    SG.GQ.mounted = lambda *a: seen.append([u["id"] for u in a[4]]) or old_gq(*a)
    try:
        st = {"tick": b.tick, "units": [b.gen], "by_id": {"A1.1": b.gen}, "buildings": {}, "vehicles": {}}
        b.sa._other_groups({"docks": [], "gate": GATE, "stage": (298.0, -441.0)}, [], b.tac, [], used, (298.0, -441.0),
                           (-1.0, 0.0), (0.0, -1.0), add, GATE, b.tac.city, [], st, [], GATE, [], [b.gen], groups)
    finally:
        SG.SCV.cav_in, SG.GQ.mounted = old_cin, old_gq
    return [g["name"] for g in groups if "A1.1" in g.get("units", ())], seen


b = Battle()
names, seen = slot_groups(b, b.ride((374, -331), (0, -8), 9)[-1][1])
check("charging: one group only, GQ1b asked and adds none", names == ["SGC1 general A1.1"] and seen == [["A1.1"]],
      (names, seen))
names, seen = slot_groups(Battle(), [])
check("control: without a charge he gets the General slot group", names == ["General A1.1"], names)
SGC.SGC1_ON = SGB.SGB1_CITY_ON = False
b = Battle()
check("switch off, phase city: no order, no line", first(b.ride((374, -331), (0, -8), 11))[1] is None and not b.lines()
      and "A1.1" not in b.busy, b.lines())
SGB.SGB1_CITY_ON = True
b = Battle(phase="assault", helpers=True)
o = b.ride((374, -321), (0, -8), 9)[-1][1]
check("switch off, assault: SGB1 rides him to a helper as before",
      any(g["name"].startswith("SGB1 general") for g, _ in o), [g["name"] for g, _ in o])
SGC.SGC1_ON = True
old = SGC._charge
SGC._charge = lambda *a: 1 / 0
b = Battle()
run = b.ride((374, -331), (0, -8), 3)
check("never raises: no order, one error line", all(o == [] for _d_, o in run) and len(b.lines()) == 1, b.lines())
SGC._charge = old

print("RESULT sgc1: %s (%d checks, %d failures)" % ("OK" if not fails else "FAILED", count[0], len(fails)))
raise SystemExit(len(fails))
