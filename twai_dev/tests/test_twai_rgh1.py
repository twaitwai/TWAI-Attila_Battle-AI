"""test_twai_rgh1.py - RGH1 (owner 22.12., siege test 20261222_124227): TWAI steers the ram and hands it to the game AI
about 50 m before the gate, with fallbacks; a released crew gets no line. The real Commander (its wire lines, after the
hands_off filter) on a stub city with one gate at the origin and a small bridge. Start:
python twai_dev\\tests\\test_twai_rgh1.py"""
import _twaipath  # noqa: F401,E402

import math
import os
import tempfile

import twai_general2 as G2
import twai_ramhand as RH
import twai_siege as SG
import twai_tactics as T
import twai_terrain
from _siegescene import CAPS, TYPES, City, unit

__import__("twai_gateway").GAW1_KNOWN = None      # the forms in turn (the known form first: test_twai_gaw1 3b)
fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


class Bridge:
    """The ram (vehicle 5) runs trail m ahead of its crew towards the gate (22 m as in the siege test). The v= position is
    refreshed every 5 ticks only, as in the pack. ai = what the game AI does with a released crew: go (to the gate),
    stand, away, leave (the crew walks off its ram). A TWAI move or attack_building walks the crew; the ram stops stop m out."""

    def __init__(self, units, ramx=100.0, trail=22.0, ai="go", stop=8.0):
        db = T.UnitDB(os.path.join(_twaipath.MOD_CODE, os.pardir, "data", "twai_units_vanilla.json"))
        db.data = TYPES
        d, self.logs = tempfile.mkdtemp(), []
        c = G2.Commander(G2.NoBackend(), db, d, self.logs.append, G2.NullDiag())
        c.level, c.setup = "easy", lambda st: None
        c.tac.battle = {"kind": "siege", "ai": "attacker", "battle_type": "settlement_standard", "text": "test"}
        city = City()
        city.inside, city.pieces = True, [{"cat": "x", "key": "x", "pos": (0.0, 0.0), "k": 999}]
        twai_terrain.LAST_CITY[d] = city
        c.tac.city, c.tac.city_ok, c.tac.place_fn = city, True, lambda x, z: ""
        self.cmd, self.tac = c, c.tac
        self.sa = c.tac.siege_attack = SG.SiegeAttack(c.tac)
        sec = {"gate": city.gates[0], "stage": (250.0, 0.0), "docks": [], "army": (200.0, 0.0)}
        self.sa.choose_sector = lambda st: sec
        self.units = {u["id"]: dict(u) for u in units}
        self.veh = {5: {"x": float(ramx), "z": 0.0}}
        self.trail, self.ai, self.stop, self.grow = trail, ai, stop, trail
        self.health, self.tick, self.dest, self.game, self.sent = 1.0, 0, {}, set(), []
        self.deaf = False      # occupy does not move a crew that stands more than 15 m from the ram
        self.vsnap, self.blind = {i: dict(v) for i, v in self.veh.items()}, False

    def state(self):
        us = [dict(u) for u in self.units.values()]
        return {"tick": self.tick, "phase": "battle", "units": us, "by_id": {u["id"]: u for u in us}, "last_seq": "1",
                "vehicles": {} if self.blind else {i: dict(v) for i, v in self.vsnap.items()}, "end": None,
                "buildings": {100: {"health": self.health, "owner": 1}}, "caps": set(CAPS) | {"melee"}}

    def step(self):
        self.tick += 1
        if self.tick % 5 == 0:
            self.vsnap = {i: dict(v) for i, v in self.veh.items()}
        lines = self.cmd.tick(self.state()) or []
        self.sent.append((self.tick, lines))
        for ln in lines:
            f = ln[2:].split(",")
            uid, what = f[0], f[1]
            if what == "release":
                self.game.add(uid)
                self.dest.pop(uid, None)
            elif what in ("move", "attack_building", "occupy", "halt"):
                self.game.discard(uid)
                self.dest[uid] = (float(f[2]), float(f[3])) if what == "move" else (
                    "gate" if what == "attack_building" else "veh" if what == "occupy" else None)
        for uid, u in self.units.items():
            if u["width"] >= 10 and self.dest.get(uid) != "veh":
                continue
            self._move(uid, u)

    def _move(self, uid, u):
        v = self.veh.get(5)
        rides = v is not None and self.sa.veh_crew.get(5) == uid and u["width"] < 10 and math.hypot(
            v["x"] - u["x"], v["z"] - u["z"]) <= self.trail + 12
        if uid in self.game:
            if self.ai == "retreat" and v["x"] > 15:      # archers walk back to shoot, still narrow (session 20261222_140541)
                u["x"] += 2.0
                return
            if self.ai == "leave":
                u["width"] = 25.0
                u["x"] += 2.0
                return
            step = {"retreat": -2.0 if rides and v["x"] > self.stop else 0.0,
                    "go": -2.0 if rides and v["x"] > self.stop else 0.0, "stand": 0.0, "away": 2.0}[self.ai]
            u["x"] += step
            if rides:
                v["x"] += step
            return
        d = self.dest.get(uid)
        if d is None:
            return
        p = (0.0, 0.0) if d == "gate" else (v["x"], v["z"]) if d == "veh" else d
        dist = math.hypot(p[0] - u["x"], p[1] - u["z"])
        if d == "veh" and self.deaf and dist > 15:
            return
        if d == "veh" and dist <= self.trail + 1:
            u["width"] = 9.0
            return
        if (rides and d != "veh" and v["x"] <= self.stop) or dist < 0.5:
            return
        s = min(2.0, dist) / dist
        u["x"], u["z"] = u["x"] + (p[0] - u["x"]) * s, u["z"] + (p[1] - u["z"]) * s
        if rides and d != "veh":
            self.trail = min(self.grow, self.trail + 1.0)      # a column that stretches behind its ram
            v["x"], v["z"] = u["x"] - self.trail, u["z"]

    def run(self, n, until=None):
        for _ in range(n):
            self.step()
            if until and until():
                return True
        return False

    def lines(self, uid="A1.6", since=0):
        return [(t, ln) for t, ls in self.sent for ln in ls if t > since and ln[2:].split(",")[0] == uid]

    def cmds(self, uid="A1.6", since=0):
        return [ln.split(",")[1] for _t, ln in self.lines(uid, since)]

    def releases(self, uid="A1.6"):
        return [t for t, ln in self.lines(uid) if ln == "o=%s,release" % uid]

    def said(self, part):
        return [s for s in self.logs if part in s]


def army(crew="spear", *extra):
    return [unit("A1.1", "horse", 300, -40), unit("A1.6", crew, 122, 0, 9),
            unit("E1.1", "foe", -150, 0)] + list(extra)


def ramx(b):
    return b.veh[5]["x"]


KEEP = RH.RGH1_WAYS, RH.RGH1_STALL_S      # sections A and B: the timers and the one way of the first version
RH.RGH1_WAYS, RH.RGH1_STALL_S = ("order",), 60

# --- A: a melee ram crew, the game AI drives the released ram on to the gate
b = Bridge(army())
b.run(1)
check("A1 no ram crew is left with the game AI from the start: no 'hands' job, TWAI may order it",
      "A1.6" not in b.tac.hands_off and not (b.sa.jobs.get("A1.6") or {}).get("hands") and not b.said("with the game AI:"),
      (b.tac.hands_off, b.sa.jobs))
b.run(15)
check("A2 farther than 50 m from the gate TWAI steers it: an order on the gate or a push, no release",
      any(c in ("attack_building", "move") for c in b.cmds()) and not b.releases() and ramx(b) > 50,
      (b.cmds(), ramx(b)))
ok = b.run(80, lambda: b.releases())
t0 = b.tick
rel = [ln for t, ln in b.lines() if t == t0]
check("A3 the release comes once the RAM is within 50 m (the crew centre is still farther out)", ok and ramx(b) <= 50
      and ramx(b) > 38 and b.units["A1.6"]["x"] > 55, (ramx(b), b.units["A1.6"]["x"]))
check("A4 melee mode off goes out before the release, the release is the last line for the crew",
      rel == ["o=A1.6,melee,0", "o=A1.6,release"], rel)
h = b.said("handed to the game AI (release")
check("A5 one log line with distance and gate health", len(h) == 1 and "gate health 1.000" in h[0]
      and "the ram is" in h[0], h)
b.run(40)
check("A6 no rule sends the released crew a line (assault phase, ram at the gate)", not b.lines(since=t0)
      and b.releases() == [t0] and "A1.6" in b.tac.hands_off and ramx(b) <= 15, (b.lines(since=t0), ramx(b)))
g = b.said("RGH1: A1.6: ram")
b.sa.set_phase("breach", b.tick, "test")
b.blind = True      # one state without any v= line
b.run(1)
b.blind = False
b.run(9)
check("A7 the health is logged about every 10 s; breach phase and a tick without v= lines change nothing: no line",
      3 <= len(g) <= 5 and "game AI" in g[-1] and not b.lines(since=t0) and b.releases() == [t0]
      and not b.said("TWAI's again") and not b.said("RGH1: error"), (g, b.lines(since=t0)))

# --- B: at the gate without damage: attack_building once, 20 s later the release again, alternating
ok = b.run(60, lambda: len(b.said("TWAI takes it back")) == 1)
tb = b.tick
b.run(5)
check("B1 after 60 s at the gate without damage TWAI takes it back with one attack_building", ok and tb - t0 >= 60
      and b.cmds(since=tb - 1).count("attack_building") == 1, (tb - t0, b.cmds(since=tb - 1)))
for _ in range(60):
    b.health -= 0.004
    b.step()
check("B2 damage under attack_building: it goes on past 40 s, no move order replaces it, no release",
      len(b.releases()) == 1 and "move" not in b.cmds(since=tb - 1), (b.releases(), b.cmds(since=tb - 1)))
td = b.tick
b.run(30, lambda: len(b.releases()) == 2)
check("B3 about 20 s after the damage stops it is released again", len(b.releases()) == 2
      and 18 <= b.releases()[1] - td <= 24, (b.releases(), td))
b.run(59)
check("B4 no rapid changes: nothing more for the next 59 s", len(b.releases()) == 2
      and not b.lines(since=b.releases()[1]), b.lines(since=b.releases()[1]))
for _ in range(100):
    b.health -= 0.004
    b.step()
check("B5 while the gate takes damage it stays with the game AI", len(b.releases()) == 2
      and not b.lines(since=b.releases()[1]), b.lines(since=b.releases()[1]))
b.health = 0.0
t1 = b.tick
b.run(5)
check("B6 the gate breaks: TWAI takes the crew back first and orders it again", "A1.6" not in b.tac.hands_off
      and b.lines(since=t1) and b.said("TWAI takes it back first"), (b.tac.hands_off, b.lines(since=t1)))

RH.RGH1_WAYS, RH.RGH1_STALL_S = KEEP

# --- C: the game AI lets the ram stand, or drives it away
c = Bridge(army(), ai="stand")
c.run(80, lambda: c.releases())
t0 = c.tick
ok = c.run(45, lambda: c.said("comes no nearer"))
tb = c.tick
c.run(3)
check("C1 no nearer for 30 s: TWAI takes it back and pushes it by a move order", ok and 30 <= tb - t0 <= 33
      and "move" in c.cmds(since=tb - 1) and "release" not in c.cmds(since=tb - 1), (tb - t0, c.cmds(since=t0)))
c.run(60, lambda: len(c.releases()) == 2)
check("C2 the second release comes at the gate (about 15 m), not at 50 m again", len(c.releases()) == 2
      and ramx(c) <= 15, (c.releases(), ramx(c)))
c = Bridge(army(), ai="away")
c.run(80, lambda: c.releases())
x0 = ramx(c)
ok = c.run(20, lambda: c.said("goes away from the gate"))
check("C3 the game AI drives it about 15 m farther off: taken back", ok and 10 < ramx(c) - x0 <= 19, ramx(c) - x0)
c = Bridge(army(), ramx=200.0)
c.units["A1.6"]["x"], c.grow = 222.0, 34.0
c.run(60)
check("C4 a narrow crew 34 m behind a moving ram is not taken off it (no false re-occupy)",
      not c.said("takes its ram") and c.said("narrow and moving with it") and "occupy" not in c.cmds(), c.said("RM1"))

c = Bridge(army(), ai="leave")
c.run(80, lambda: c.releases())
t0 = c.tick
ok = c.run(30, lambda: c.said("is off its ram with the game AI"))
tb = c.tick
c.run(40, lambda: len(c.releases()) == 2)
check("C5 the game AI walks the crew off its ram: after 10 s TWAI takes it back, occupies, pushes and releases again",
      ok and 10 <= tb - t0 <= 14 and c.cmds(since=tb - 1)[0] == "occupy" and len(c.releases()) == 2,
      (tb - t0, c.cmds(since=t0)))

# --- D: the released crew routs: the normal take-over, the new crew is led by TWAI and released too
d = Bridge(army("spear", unit("A1.7", "spear", 140, 20)))
d.run(80, lambda: d.releases())
u = d.units["A1.6"]
u["routing"], u["x"], u["width"] = True, u["x"] + 120.0, 25.0
t0 = d.tick
d.run(120, lambda: d.sa.veh_crew.get(5) == "A1.7")
took = d.tick
d.run(60, lambda: d.releases("A1.7"))
check("D1 the free melee unit takes the ram and gets TWAI orders", "occupy" in d.cmds("A1.7")
      and d.sa.veh_crew.get(5) == "A1.7" and "A1.6" not in d.tac.hands_off, (d.cmds("A1.7"), d.sa.veh_crew))
print("      (take-over to release: %s s)" % (d.releases("A1.7")[0] - took if d.releases("A1.7") else "-"))
check("D2 the ram already stands within 50 m: released right after it has taken it", len(d.releases("A1.7")) == 1
      and d.releases("A1.7")[0] - took <= 35 and d.cmds("A1.7")[-1] == "release", (d.releases("A1.7"), d.cmds("A1.7")))

# --- E: a missile ram crew (MRM1): fire on before the release, the MRM1 drop after the gate broke
riders = [unit("A1.%d" % (8 + n), "horse", 290, -80 - 30 * n) for n in range(3)]
e = Bridge(army("bow", *riders))
e.run(80, lambda: e.releases())
rel = [ln for t, ln in e.lines() if t == e.tick]
check("E1 a missile crew 50 m out: only the release, its fire stays off (it walked back to shoot)", rel == ["o=A1.6,release"],
      rel)
e.run(5)
e.health = 0.0
t1 = e.tick
e.run(3)
check("E2 gate broken: the drop line of MRM1 gets through", "drop" in e.cmds(since=t1), e.cmds(since=t1))

# --- F: waiting for the towers, no hand-over farther out, the switch
real = RH._waits
RH._waits = lambda sa, st: st["tick"] < 12
f = Bridge(army())
f.run(11)
x = f.units["A1.6"]["x"]
f.run(20)
RH._waits = real
check("F1 a melee ram crew waits with the towers (halt) and then sets off", x == 122.0 and f.units["A1.6"]["x"] < 117
      and "halt" in f.cmds()[:2], (x, f.units["A1.6"]["x"], f.cmds()))
f = Bridge(army(), ramx=200.0, stop=190.0)
f.units["A1.6"]["x"] = 222.0
f.run(120)
check("F2 a ram that does not move far out is never handed over, TWAI pushes on", not f.releases()
      and f.said("pushes on with a move order") and not (f.sa.jobs.get("A1.6") or {}).get("game"), f.said("RGH1"))
RH.RGH1_ON = False
off = Bridge(army())
off.run(5)
RH.RGH1_ON = True
check("F3 switch off: the never commanded ram crew stays with the game AI from the start, as before",
      (off.sa.jobs.get("A1.6") or {}).get("hands") or "A1.6" in off.tac.hands_off, (off.sa.jobs, off.cmds()))

# --- G: released 50 m out the archers walk back (sessions 20261222_133930 and _140541)
for deaf in (False, True):
    w = Bridge(army("bow", *riders), ai="retreat")
    w.run(80, lambda: w.releases())
    t0 = w.tick
    w.deaf = deaf
    ok = w.run(20, lambda: w.said("walks off its ram"))
    n = "G%d " % (4 if deaf else 1)
    check(n + "a crew that walks off is taken back within 12 s", ok and w.tick - t0 <= 12, (w.tick - t0, w.said("RGH1")[-2:]))
    far = abs(w.units["A1.6"]["x"] - ramx(w))
    if deaf:      # as in the game: far off, the occupy order does nothing
        w.units["A1.6"]["x"] = ramx(w) + 62.0
        w.vsnap = {i: dict(v) for i, v in w.veh.items()}
    ok = w.run(120, lambda: len(w.releases()) == 2)
    check(n[:-2] + str(5 if deaf else 2) + " it gets back on the ram and is released again at the gate", ok and ramx(w) <= 15,
          (w.tick - t0, ramx(w), w.units["A1.6"], w.said("RGH1")[-4:]))
    rel = [ln for t, ln in w.lines() if t == w.tick]
    check(n[:-2] + str(6 if deaf else 3) + " there with melee off and fire on", rel == [
        "o=A1.6,melee,0", "o=A1.6,fire,1", "o=A1.6,release"], rel)
check("G7 the occupy order that does nothing: it walks to its ram first", w.said("it walks to the ram first"), w.said("RGH1"))

# --- H: at the gate without damage: the ways in turn (session 20261222_143026: 6 minutes at the gate, no damage)
h = Bridge(army())
h.run(80, lambda: h.releases())
h.run(240)
c = h.cmds(since=h.releases()[0])
t = [x for x in h.logs if "next way" in x]
check("H1 the ways come in turn, the attack order first (owner 22.12.)", [x.split('next way "')[1].split('"')[0] for x in t][:4] == [
    "order", "occupy", "order", "through"], t)
w = [ln.split("way=")[1] for _t, ln in h.lines() if "attack_building" in ln and "way=" in ln]
check("H1b each attack order goes out in another form (GAW1)", list(dict.fromkeys(w))[:2] == ["1", "2"], w)
i = c.index("occupy")
check("H2 way occupy: occupy, then a push, then the release", "move" in c[i:c.index("release", i)] and "release" in c[i:], c[:12])
thru = [ln for _t, ln in h.lines() if ln.startswith("o=A1.6,move,-25")]
check("H3 way through: a move order to a point 25 m behind the gate", thru, h.cmds()[-20:])
check("H4 after every way it is released again", len(h.releases()) >= 4, h.releases())
h = Bridge(army())
h.run(80, lambda: h.releases())
h.run(80, lambda: len(h.releases()) == 2)
n = len(h.lines())
for _ in range(100):
    h.health -= 0.005
    h.step()
check("H5 damage after a way: it stays with it, one log line names the way", len(h.lines()) == n
      and len(h.said('first damage at East gate after the way "order part 1"')) == 1, (h.lines()[n:], h.said("first damage")))
check("H6 no error", not h.said("RGH1: error"), h.said("RGH1: error"))

print("%d checks, %d failed" % (N[0], len(fails)))
raise SystemExit(len(fails))
