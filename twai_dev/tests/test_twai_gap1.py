"""test_twai_gap1.py - GAP1 (owner 22.12.): the general's trip for rally and inspire in every battle kind
(twai_genabiltrip.py, switch GAP1_ON; hooks in twai_genabil, the field, village, fort and both sieges). Routing units never
count, trips of up to 200 m at a run and back, cover is good but no condition, Attila's ability times from the data.
The city of the siege checks is a stub, the ability data is the real Attila file. Start: python test_twai_gap1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import glob
import inspect
import math
import os

import twai_genabil as GA
import twai_genabiltrip as GAP
import twai_siege as SG
import twai_tactics as T

T.H1_ON = False   # the stub below stands in for tac.h1
CODE = os.path.dirname(os.path.abspath(__import__("twai_paths").__file__))
ABIL = sorted(glob.glob(os.path.join(os.path.dirname(CODE), "data", "twai_abilities_auto_*.json")))[0]
DB = T.UnitDB(os.path.join(CODE, "twai_units.json"))
fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(info)[:500]))
    if not ok:
        fails.append(name)


INF, CAV = "Rom_Hastati_Early_Allied", "Rom_General"


class H1:
    def __init__(self, scores):
        self.s = scores

    def score(self, uid):
        return self.s.get(uid, 10)

    def level(self, uid):
        return 2

    def facts(self, uid):
        return None


def U(uid, x, z, typ=INF, men=150, **k):
    u = {"id": uid, "side": uid[0], "type": typ, "kind": "cav" if typ == CAV else "inf", "x": float(x), "z": float(z),
         "bearing": 0.0, "men": men, "routing": False, "moving": False, "visible": True, "ammo": None,
         "general": uid == "A1.1", "width": None, "hidden": False, "under_fire": False, "range": None, "idle": False,
         "ctl": True, "spear": False}
    u.update(k)
    return u


GATE = {"name": "East gate", "pos": (0.0, 0.0), "outside": (20.0, 0.0), "k": 7}


class City:
    """Walled square x -300..0, z -300..300 with one gate in the east wall."""

    def __init__(self):
        self.wall_segs = [((0.0, -300.0), (0.0, 300.0)), ((-300.0, -300.0), (-300.0, 300.0)),
                          ((-300.0, 300.0), (0.0, 300.0)), ((-300.0, -300.0), (0.0, -300.0))]
        self.gates, self.plaza, self.water, self.tower_pts, self.pieces = [GATE], (-150.0, 0.0), None, [], []

    def is_inside(self, x, z):
        return -300 < x < 0 and -300 < z < 300


class World:
    """A general, own units and enemies; step() runs the step-up hook, moves him and asks the ability lines."""

    def __init__(self, units, scores=None, keys=("com_rally",), gtype=CAV, data=True, siege=False):
        self.logs = []
        self.t = T.Tactician(DB, log=self.logs.append)
        self.t.gabil = GA.GenAbil(self.logs.append, ABIL if data else None)
        self.t.gabil.avail = {k: "test" for k in keys}
        self.t.gabil.known, self.t.gabil.probe = True, set()
        self.scores = dict(scores or {})
        self.t.h1 = H1(self.scores)
        self.t.roles = {u["id"]: ("general" if u["id"] == "A1.1" else "line1") for u in units if u["side"] == "A"}
        self.units = units
        self.g = units[0]
        self.g["type"], self.g["kind"] = gtype, "cav" if gtype == CAV else "inf"
        for u in units:
            self.t.init_men[u["id"]] = u["men"]
        self.tick, self.uses, self.trail = 100, [], []
        self.sa = None
        if siege:
            self.t.city = City()
            self.sa = SG.SiegeAttack(self.t)
            self.sa.phase = "assault"
            self.t.siege_attack = self.sa

    def st(self):
        return {"tick": self.tick, "units": self.units, "by_id": {u["id"]: u for u in self.units}, "buildings": {}}

    def foes(self):
        return [u for u in self.units if u["side"] == "E"]

    def unit(self, uid):
        return next(u for u in self.units if u["id"] == uid)

    def move(self, p, dt):
        d = math.dist((self.g["x"], self.g["z"]), p)
        k = min(1.0, float(DB.get(self.g["type"])["speed_run"]) * dt / d) if d else 0.0
        self.g["x"] += (p[0] - self.g["x"]) * k
        self.g["z"] += (p[1] - self.g["z"]) * k

    def step(self, home=None, dt=1):
        self.tick += dt
        st = self.st()
        if self.sa is None:
            p = self.t.gabil.step_spot(self.g, home, st, self.t, self.foes())
            run = GAP.fast(self.t, self.g)
        else:
            tr = GAP.siege(self.sa, st, self.foes(), self.g, home or (self.g["x"], self.g["z"]), GATE, None, False)
            p = tr[0]["to"] if tr else None
            run = bool(tr and tr[0]["run"])
            self.order = tr[0] if tr else None
        fast = GAP.fast(self.t, self.g)
        abil = self.t.gabil.lines(st, self.t, self.foes())
        for line in abil:
            if ",ability," in line:
                self.uses.append((self.tick, line.split(",")[-1], (self.g["x"], self.g["z"])))
        self.trail.append((p, run, fast))
        if p is not None:
            self.move(p, dt)
        elif home is not None:
            self.move(home, dt)
        return p

    def run(self, n, home=None):
        return [self.step(home) for _ in range(n)]

    def said(self, text):
        return [s for s in self.logs if text in s]

    def trip(self):
        return (self.t.gabil.__dict__.get("_gap1") or {}).get("trip")


def pos(u):
    return (u["x"], u["z"])


def field(extra=(), gpos=(200, 0), second=True, **k):
    """A1.2 190 m from the general, in melee with E1.1 north of it; A1.3 fights 30 m west of it (cover)."""
    units = [U("A1.1", *gpos, typ=CAV), U("A1.2", 10, 0), U("E1.1", 10, 30)]
    if second:
        units += [U("A1.3", -30, 0), U("E1.2", -30, 30)]
    k.setdefault("scores", {"A1.2": 80})
    return World(units + list(extra), **k)


GAP.GAP1_ON = True
print("--- 1. triggers: routing units never count")
w = World([U("A1.1", 0, 0, typ=CAV), U("A1.2", 10, 20, routing=True), U("A1.3", -10, 20, routing=True),
           U("E1.1", 10, 45)], scores={})
w.run(5)
routers = not w.uses and w.trip() is None
w = World([U("A1.1", 0, 0, typ=CAV), U("A1.2", 10, 20), U("E1.1", 10, 200)], scores={"A1.2": 85})
w.run(5)
check("1a: 300 routing men next to the general, or a wavering unit not in melee: no rally and no trip",
      routers and not w.uses and w.trip() is None, w.logs)

print("--- 2. field trip of 190 m and back")
home = (200.0, 0.0)
w = field()
w.run(60, home)
used = w.uses[0] if w.uses else None
check("2b: rally on arrival, in Attila's 45 m reach of the unit, and only once",
      len(w.uses) == 1 and used[1] == "com_rally" and math.dist(used[2], (10, 0)) <= 45.0, w.uses)
check("2a: the log names units, distance, reason and at the use the fighting own units in reach",
      w.said("runs to rally A1.2") and w.said("m away; urgent: A1.2 break 80")
      and w.said("com_rally used by A1.1: ") and w.said("fighting own units in reach (A1.2")
      and w.said("15 s after com_rally: A1.2 break 80 -> 80"), w.logs)
check("2d: the trip says run on every step out and back, then he is back and idle",
      w.said("runs back") and w.said("is back") and w.trip() is None
      and all(f for p, r, f in w.trail[:w.trail.index(next(x for x in w.trail if not x[2]))]) and
      math.dist(pos(w.g), home) <= GAP.HOME_M, (w.trail[-3:], pos(w.g)))
w = field()
while not w.uses and w.tick < 160:
    w.step(home)
w.t.gabil.report("A1.1", "att_gen_rally_05", False, GA.GA2_TEXT)
w.run(40, home)
check("2e: a refused level: he stays for the next level and uses it", len(w.uses) == 2 and w.uses[1][0] - w.uses[0][0] >= 8
      and w.t.gabil.wire["com_rally"][0] == "att_gen_rally_04" and w.said("has used rally"), (w.uses, w.logs))
w = field()
w = field(second=False, extra=[U("E1.5", 45, -55)])   # urgent, no cover, a free enemy 55 m from the spot
w.unit("E1.1")["id"] = "E1.9"   # E1.1 would be the enemy general (GN1 hunts him)
runs, seen, called = [], False, []
for k in range(60):
    w.tick += 1
    for u in w.units:
        w.t.init_men.setdefault(u["id"], u["men"])
    w.t.anchor, w.t.face, w.t.plan = (200.0, -60.0), (10.0, 300.0), {"intent": "x", "posture": "defend"}
    plan, abil = w.t.step(w.st())
    called += [a for a in abil or [] if a.endswith(",ability,com_rally")]
    for gr in getattr(w.t, "last_groups", None) or plan.get("groups", []):
        if "A1.1" in gr.get("units", []) and GAP.fast(w.t, w.g):
            runs.append(gr.get("run"))
            seen = True
            at = gr.get("to") or (gr["positions"][0]["x"], gr["positions"][0]["z"]) if gr.get("positions") else gr.get("to")
            if at:
                w.move(tuple(at), 1)
check("2f: full Tactician.step: urgent without cover past a free enemy: no evade, the order runs, the rally is sent",
      seen and all(runs) and called, (runs[:5], w.logs[-8:]))

print("--- 3. siege attack")
w = field(siege=True)
home = (200.0, 0.0)
w.run(60, home)
orders = [r for p, r, f in w.trail if p is not None]
check("3a: siege attack: 190 m trip, rally on arrival, every order out and back runs, then the slot takes over",
      len(w.uses) == 1 and w.uses[0][1] == "com_rally" and len(orders) > 20 and all(orders) and w.said("is back")
      and w.order is None, (w.uses, w.logs[-6:]))
w = field(siege=True)
w.t.db, w.t.gabil.dir = DB, None
w.tick += 1
w.sa.phase = "approach"
gq_general = [w.g]
got = []
st = dict(w.st(), vehicles={})
try:
    groups, used_ids = [], set()

    def add(g, why):
        groups.append(g)
        used_ids.update(g["units"])
    w.sa._other_groups({"docks": [], "gate": GATE, "stage": (200.0, 0.0)}, w.foes(), w.t, [], used_ids, (200.0, 0.0),
                       (-1.0, 0.0), (0.0, 1.0), add, GATE, w.t.city, [], st, [], None, [], gq_general, groups)
    got = [g for g in groups if "A1.1" in g["units"]]
except Exception as ex:  # noqa
    got = [repr(ex)]
check("3b: the general slot of SiegeAttack gives the trip order instead (run, no engage reflex)",
      len(got) == 1 and isinstance(got[0], dict) and got[0]["run"] and "engage_within_m" not in got[0]
      and math.dist(got[0]["to"], (10, 0)) <= 45.0, (got, w.logs))
w.run(1, (200.0, 0.0))
on_trip = w.trip() is not None
orders, used_ids = [], {"A1.1"}
w.sa._other_groups({"docks": [], "gate": GATE, "stage": (200.0, 0.0)}, w.foes(), w.t, [], used_ids, (200.0, 0.0),
                   (-1.0, 0.0), (0.0, 1.0), lambda g, why: orders.append(g), GATE, w.t.city, [], dict(w.st(), vehicles={}),
                   [], None, [], [w.g], orders)
GAP.threat(w.sa, w.st(), [w.g], {"A1.1"})
src = inspect.getsource(SG.SiegeAttack)
check("3c: a general taken by SGC1 / SGB1 gets no second order and his trip ends",
      on_trip and not [g for g in orders if "A1.1" in g["units"]] and w.trip() is None and w.said("threat near him")
      and src.index("SGB.groups(self") < src.index(".threat(self, st, general, busy)") < src.index("GAP.siege(self"), w.logs)

print("--- 4. walls, gates and towers")


def walled(ux, gx=200, **k):
    """A1.2 inside the city at (ux, 100) in melee with an enemy deeper in; the general outside."""
    return World([U("A1.1", gx, 100, typ=CAV), U("A1.2", ux, 100), U("E1.1", ux - 25, 100),
                  U("A1.3", 12, 100), U("E1.2", 12, 125)], scores={"A1.2": 80}, siege=True, **k)


w = walled(-12)
p = w.step()
check("4a: a unit just behind the wall: the spot is outside, in reach through the wall, the way crosses no wall",
      p is not None and p[0] > 0 and math.dist(p, (-12, 100)) <= 45.0 and not GAP._Ground(w.t).crosses((200, 100), p), p)
w = walled(-90)
w.run(3)
check("4b: a unit deep inside and no gate open: no trip (no way through the wall)", w.trip() is None and not w.uses, w.logs)


def deep_gate(phase):
    w = World([U("A1.1", 90, 0, typ=CAV), U("A1.2", -80, 0), U("E1.1", -108, 0), U("A1.3", -12, 0)],
              scores={"A1.2": 80}, siege=True)
    w.sa.phase, w.sa.open_gates = phase, {"East gate"}
    w.t.inner_spot = lambda g, d: (-15.0, 0.0)   # the stub city has no streets
    w.tick += 1
    return w, GAP.siege(w.sa, w.st(), w.foes(), w.g, (90.0, 0.0), GATE, None, True)


w, tr = deep_gate("city")
early = deep_gate("assault")[1]
check("4c: open gate held by own foot inside: he goes through it (city phase only)",
      tr and w.t.city.is_inside(*tr[0]["to"]) and [20.0, 0.0] in tr[0].get("waypoints", [])
      and [0.0, 0.0] in tr[0]["waypoints"] and early is None, (tr, early, w.logs))


def towered(score):
    w = field(siege=True, scores={"A1.2": score})
    w.t.city.tower_pts = [(10.0, -150.0)]
    w.run(2, (200.0, 0.0))
    return w


check("4d: tower range: an urgent trip enters it, a merely useful one not",
      towered(80).trip() is not None and towered(60).trip() is None, towered(60).logs)

print("--- 5. cover, riders, worn and time")
w = field(second=False, scores={"A1.2": 80})
w.run(1)
urgent = w.trip()
w = field(second=False, scores={"A1.2": 60})
w.run(3)
covered = field(scores={"A1.2": 60})
covered.run(1)
check("5a: urgent goes without cover; useful does not, but goes with another own fighting unit near the spot",
      urgent is not None and w.trip() is None and covered.trip() is not None and not covered.trip()["urgent"],
      (w.logs, covered.logs))
w = field(extra=[U("E1.4", 150, -80, typ=CAV)])
w.run(3)
stays = w.trip() is None and not w.uses
w = field()
w.run(2)
w.units.append(U("E1.4", 90, -70, typ=CAV))
w.run(3)
rider = w.said("caught by enemy riders") and w.said("nothing used") and not w.uses
w = field(second=False)
w.run(3)
w.units += [U("E1.6", 55, 0), U("E1.7", 10, -45), U("E1.8", -35, 0)]
w.run(1)
check("5b: a rider that would catch him: he stays, or turns back on the way; enemies on every spot: back at once",
      stays and rider and w.said("finds no safe spot any more") and not w.uses, w.logs)
a, b = field(gpos=(160, 0)), field(gpos=(160, 0), gtype=INF)
a.run(1)
b.run(1)
short = field(gpos=(65, 0))
short.step()
check("5c: on foot the same way has a longer time limit (run speed from the data); a trip of a few metres runs too",
      a.trip() and b.trip() and b.trip()["limit"] > 1.5 * a.trip()["limit"] and short.trip()
      and short.trip()["phase"] == "out" and GAP.fast(short.t, short.g), (a.logs, b.logs, short.logs))
w = field()
w.t.h1.facts = lambda uid: {"lost": 0.8} if uid == "A1.1" else None
w.run(3)
check("5d: a worn general stays", w.trip() is None, w.logs)

print("--- 6. unit routs, flicker, no restart loop")
w = field()
w.run(5)
for uid in ("A1.2", "A1.3"):
    w.unit(uid)["routing"] = True
w.run(20)
check("6a: the units rout on the way: nothing is used, he runs back", not w.uses and w.said("nothing used")
      and len(w.said("runs to rally")) == 1, w.logs)
w = field()
for k in range(20):
    w.scores["A1.2"] = 80 if k % 4 else 30
    w.step((200.0, 0.0))
flicker = len(w.said("runs to rally")) == 1 and not w.said("nothing used")
w = field()
w.run(3)
w.units.append(U("E1.4", 90, -70, typ=CAV))
w.run(3)
w.units.pop()
w.run(30)
check("6b: a flickering need does not end a trip; after a trip without use no new trip at once (STEP_COOL_S)",
      flicker and len(w.said("runs to rally")) == 1, w.logs)

print("--- 7. Attila times and ranges, Rome II values, switch off")


def times():
    ga = field().t.gabil
    ga.last["com_rally"] = 1000
    return (ga.ready("com_rally", 1119), ga.ready("com_rally", 1120), ga.ready("com_rally", 1175),
            GAP.active_s(ga, "com_rally"), ga.reach("com_rally"), field(keys=("com_inspire_unit",)).t.gabil.inspire_reach(
                "com_inspire_unit"))


att = times()
gm, GA._GM = GA._GM, None
rome = times()
GA._GM = gm
check("7a: Attila: 120 s, 30 s, reach 45 and 95 from the data row; without twai_game (Rome II): 175 s, 60 s, 30 m",
      att == (False, True, True, 30.0, 45.0, 95.0) and rome[:4] == (False, False, True, 60.0) and rome[5] == 30.0,
      (att, rome))
GAP.GAP1_ON = False
off = times()
w = World([U("A1.1", 0, 0, typ=CAV), U("A1.2", 10, 20, routing=True), U("A1.3", -10, 20, routing=True),
           U("E1.1", 10, 45)])
w.run(1)
routed = [u[1] for u in w.uses]
w = field()
p = w.step()
GAP.GAP1_ON = True
check("7b: switch off: old times, routing men fire the rally, old step-up spot 45 m before the unit, no trip",
      off[:4] == (False, False, True, 60.0) and routed == ["com_rally"] and p is None and w.trip() is None, (off, routed, p))

print("--- 8. inspire, two generals, errors")
w = World([U("A1.1", 200, 0, typ=CAV), U("A1.2", 10, 0), U("E1.1", 10, 30), U("A1.3", -30, 0), U("E1.2", -30, 30)],
          scores={"A1.2": 45}, keys=("com_inspire_unit",))
w.run(40, (200.0, 0.0))
check("8a: inspire trip: used on arrival with both units", [u[1] for u in w.uses] == ["com_inspire_unit"]
      and w.said("runs to inspire A1.2,A1.3"), (w.uses, w.logs))
w = World([U("A1.1", 200, 0, typ=CAV), U("A1.2", 10, 0), U("E1.1", 10, 30), U("A1.3", -30, 0), U("E1.2", -30, 30)],
          scores={"A1.2": 45}, keys=("com_inspire_unit",))
w.t.gabil.ga3_cover["rally"] = (w.tick, {"A1.2", "A1.3"})
w.run(3, (200.0, 0.0))
check("8b: no inspire trip that would arrive inside the 60 s after a rally on the same units", w.trip() is None, w.logs)
w = field()
second = U("A1.9", 205, 0, typ=CAV, general=True)
w.units.append(second)
w.run(1)
p2 = w.t.gabil.step_spot(second, None, w.st(), w.t, w.foes())
only_first = p2 is None and w.trip()["gid"] == "A1.1"
w = field()
w.t.clamp_to_map = lambda p, margin=40.0: (_ for _ in ()).throw(RuntimeError("boom"))
r = [w.step((200.0, 0.0)) for _ in range(3)]
check("8c: only the first general makes trips; an error gives no trip and one 'GAP1: error' line, no exception",
      only_first and r == [None] * 3 and len(w.said("GAP1: error")) == 1
      and w.t.gabil._gap1["cool"] > 0, (p2, w.logs))
hooks = {"twai_tactics": ("near200 or GA.GAP.fast(self, g)", "> 40 or GA.GAP.fast(self, u)", "inside=self.city.is_inside), spot)"),
         "twai_vildef": ("> 80.0 or GA.GAP.fast(tac, g)",), "twai_fort": ("> 80.0 or GA.GAP.fast(tac, u)", "m.plaza) or m.plaza")}
check("8d: village, fort, siege defence and field orders run on a trip", all(
    v in inspect.getsource(__import__(k)) for k, vs in hooks.items() for v in vs))

print("RESULT gap1: %s (%d checks, %d failures)" % ("OK" if not fails else "FAILED", N[0], len(fails)))
raise SystemExit(len(fails))
