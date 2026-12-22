"""test_twai_gaw1.py - GAW1 (owner 22.12.): the part number in the attack order on a gate and riders that burn a second gate.
Scene: owner test 20261222_143026 (eastern city, ram at the North gate 10, Northeast gate 12 damaged to 0.02, four melee
riders idle north of the wall). City and tactician are stubs, SGB1's free rider rule, the module, the executor line and the
Lua part (lupa) are real.
Start: python twai_dev\\tests\\test_twai_gaw1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import math
import os
import types

import twai_exec as X
import twai_gateway as GAW

fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


GATES = [{"k": 10, "name": "North gate", "pos": (23, 0)}, {"k": 11, "name": "Northwest gate", "pos": (-197, -190)},
         {"k": 12, "name": "Northeast gate", "pos": (233, -190)}]
RIDERS = {"A1.8": (231, 306), "A1.9": (170, 306), "A1.10": (313, 252), "A1.11": (268, 258)}


class Scene:
    """works: the form that moves a unit to a gate (None: none does); burns: damage per s at the gate."""

    def __init__(self, works=3, burns=0.0, ram=True, riders=RIDERS, jobs=None, walk=8):
        self.walk = walk     # m per s under the attack order
        self.works, self.burns, self.t, self.logs = works, burns, 0, []
        self.pos, self.foes = dict(riders), []
        self.health = {10: 1.0, 11: 1.0, 12: 0.02}
        self.taken, self.sent = set(), []
        city = types.SimpleNamespace(gates=GATES, is_inside=lambda x, z: z < 0)
        tac = types.SimpleNamespace(city=city, log=self.logs.append, elevated=lambda u: False, eff_role=lambda u: u["role"],
                                    contacts=lambda u, foes: [e for e in foes if math.dist((u["x"], u["z"]), (e["x"], e["z"])) < 25],
                                    own=lambda st: [u for u in st["units"] if u["side"] == "A"])
        self.sa = types.SimpleNamespace(tac=tac, phase="assault", open_gates=set(), jobs=jobs if jobs is not None else {}, docked={},
                                        burn=None, kinds={"A1.6": "ram"} if ram else {}, sector={"gate": GATES[0]}, reocc={},
                                        locked=lambda st: set(), gate_open=lambda st, g: self.health[g["k"]] <= 0.003)

    def step(self, busy=()):
        self.t += 1
        us = [{"id": i, "side": "A", "x": p[0], "z": p[1], "men": 80, "kind": "cav", "role": "shock_cav", "type": "h"}
              for i, p in self.pos.items()]
        us.append({"id": "A1.6", "side": "A", "x": 0, "z": 100, "men": 130, "kind": "ranged", "role": "missile", "type": "b"})
        st = {"tick": self.t, "units": us, "buildings": {k: {"health": h} for k, h in self.health.items()}}
        cav = [u for u in us if u["kind"] == "cav" and u["id"] not in busy]
        self.busy = set(busy)
        out = GAW.groups(self.sa, st, self.foes, cav, self.busy, self.t)
        for g, _w in out:
            uid = g["units"][0]
            if g["task"] == "move":        # a gallop
                p, q = self.pos[uid], g["to"]
                d = math.dist(p, q)
                self.pos[uid] = tuple(p[n] + (q[n] - p[n]) / max(d, 1e-9) * min(8, d) for n in (0, 1))
            if g["task"] != "assault":
                continue
            w = GAW.way(g["building"], uid)
            self.sent.append((self.t, uid, g["building"], w))
            if w == self.works:
                p, q = self.pos[uid], g["building_pos"]
                d = math.dist(p, q)
                if d > 8:
                    self.pos[uid] = (p[0] + (q[0] - p[0]) / d * min(self.walk, d), p[1] + (q[1] - p[1]) / d * min(self.walk, d))
                else:
                    self.health[g["building"]] = max(0.0, self.health[g["building"]] - self.burns)
        return out

    def run(self, n, **k):
        for _ in range(n):
            self.last = self.step(**k)
        return self

    def said(self, w):
        return [x for x in self.logs if w in x]


GAW.GAW1_KNOWN, GAW.GAW1_EARLY_ON = None, False      # sections 1 to 3: the trial and the old timing
print("--- 1. the trial")
s = Scene()
o = s.step()
check("one rider unit halts first, it is busy, the others stay free", len(o) == 1 and o[0][0]["task"] == "halt" and len(s.busy) == 1, o)
s.run(16)
check("part 1 does nothing: logged, next part", len(s.said("form 1 part 1")) == 1 and "no effect" in s.said("form 1")[0], s.logs)
s.run(28)
check("part 3 moves it: it is the winner, one line", GAW.won() == 3 and len(s.said("works on")) == 1, s.logs)
check("the winner counts for every unit at a gate, not for a wall piece", GAW.way(10, "A1.6") == 3 and GAW.way(28047, "A1.2") is None)
s = Scene(works=None).run(130)
check("no part works: six lines, a last one, then no order any more", GAW.won() is None and len(s.said("no effect")) == 6
      and len(s.said("no burning in this battle")) == 1 and s.last == [], s.logs)
s = Scene()
s.foes = [{"id": "E1.1", "side": "E", "x": x, "z": z + 60, "men": 80} for x, z in RIDERS.values()]
check("no trial with enemies near", s.run(10).last == [] and not s.sent, s.sent)
s = Scene()
s.run(6)
u = s.sent[-1][1]
s.run(1, busy=(u,))
check("the trial unit helps the general: another one takes the same form from the halt on", s.last[0][0]["task"] == "halt"
      and s.last[0][0]["units"] != [u] and not s.said("no effect"), s.last)

print("--- 2. burning the second gate")
s = Scene(burns=0.002).run(62)
us = {x[1] for x in s.sent if x[0] > 58}
check("two riders go to the Northeast gate (lowest health, the ram has the North gate), two stay back", len(us) == 2
      and {x[2] for x in s.sent if x[0] > 58} == {12}, (us, s.logs))
s.run(90)
check("it takes damage and opens: first damage logged, they stop", s.health[12] <= 0.003 and len(s.said("takes damage")) == 1
      and len(s.said("the gate is open")) >= 1, (s.health, s.logs))
s = Scene(burns=0.0).run(200)
check("no damage for 60 s right at the gate: they leave, the gate is not tried again", len(s.said("no damage in 60 s")) >= 1
      and len([x for x in s.logs if "go to burn Northeast gate" in x]) == 1, s.logs)
s = Scene(jobs={"A1.2": {"what": "wall", "k": 28047}}).run(75)
check("a tower is still under way: trial yes, burning no", GAW.won() == 3 and not s.said("go to burn"), s.logs)
s.sa.docked = {28047: {}}
check("it docked: they go", s.run(2).said("go to burn"), s.logs)
s = Scene(riders={"A1.8": (231, 306)}).run(75)
check("only one free rider unit: it stays for the general", GAW.won() == 3 and not s.said("go to burn"), s.logs)
s = Scene().run(58)
s.sa.open_gates = {"North gate"}
check("a gate is open: burning ends", s.run(1).last == [] and s.said("a gate is open"), s.logs)
s = Scene().run(2)
check("has_ram: a living ram crew keeps the riders off its gate", GAW.has_ram(s.sa, {"units": [
    {"id": "A1.6", "side": "A", "men": 9}]}) and not GAW.has_ram(s.sa, {"units": [{"id": "A1.6", "side": "A", "men": 9, "routing": True}]}))

print("--- 3. ram, executor, switch, errors")
Scene().step()
n = [GAW.ram_way("A1.6", i) for i in range(5)]
check("the ram tries the forms in turn while there is no winner", n == ["part %d" % i for i in (1, 2, 3, 4, 5)], n)
s = Scene()
s.run(6)
uid = s.sent[-1][1]
st = {"tick": 7, "units": [{"id": uid, "side": "A", "x": 231.0, "z": 306.0, "men": 80, "kind": "cav", "type": "h", "routing": False}]}
st["by_id"] = {uid: st["units"][0]}
plan, _warn = X.normalize_plan({"groups": [s.last[0][0]]}, st) if isinstance(X.normalize_plan({"groups": []}, st), tuple) else (
    X.normalize_plan({"groups": [s.last[0][0]]}, st), None)
grp = (plan["groups"] if isinstance(plan, dict) else plan)[0]
ex = types.SimpleNamespace(status={})
o = X.Executor.unit_order(ex, st["units"][0], {"group": grp}, [], st)
check("the trial's part number survives the executor's plan clean-up (session 20261222_150618: it was lost)",
      o == ("attack_building", 10, "run", "melee", None, 1), o)
src = open(X.__file__, encoding="utf-8").read()
check("the executor line carries the part", ",way=%d" in src)
GAW.GAW1_ON = False
s = Scene().run(30)
check("switch off: no order, no form", not s.sent and GAW.way(10, "A1.6") is None and GAW.ram_way("A1.6", 0) == "" and not s.logs)
GAW.GAW1_ON = True
s = Scene()
s.sa.tac.city.gates = None
check("an error gives no groups and one line", s.step() == [] and len(s.said("GAW1: error")) == 1, s.logs)

print("--- 3b. known form, early ride (owner 22.12., session 20261222_171248)")
GAW.GAW1_KNOWN, GAW.GAW1_EARLY_ON = 2, True
OUT = {10: (24, 32), 11: (-221, -168), 12: (258, -170)}
for g in GATES:
    g["outside"] = OUT[g["k"]]
NE = (233, -190)
tower = {"A1.2": {"what": "wall", "k": 28047}}
s = Scene(works=2, burns=0.002, jobs=dict(tower)).run(1)
check("no trial: two riders ride out to the Northeast gate in the first second, at the run", len(s.last) == 2 and all(
    g["task"] == "move" and g["run"] for g, _w in s.last) and s.said("go to burn Northeast gate"), s.last)
s.run(80)
d = [math.dist(s.pos[u], NE) for u in {g["units"][0] for g, _w in s.last}]
check("they wait out of tower range, beside each other, no attack while the towers are under way", min(d) >= 230 and not s.sent
      and math.dist(*[s.pos[g["units"][0]] for g, _w in s.last]) > 30, (d, s.sent[:2]))
s.sa.docked = {28047: {}}
t0 = s.t
s.run(1)
check("the assault reaches the wall: they gallop, one line", all(g["task"] == "move" for g, _w in s.last) and len(s.said("gallop to")) == 1, s.last)
while not s.sent and s.t < t0 + 60:
    s.step()
check("the attack order comes at the gate, with the known form", s.sent and s.sent[0][2:] == (12, 2) and s.t - t0 <= 35
      and math.dist(s.pos[s.sent[0][1]], NE) <= GAW.GAW1_AT_M + 9, (s.t - t0, s.sent[:1]))
s.sa.open_gates = {"North gate"}
check("the ram's gate is open: they finish theirs", len(s.run(2).last) == 2 and not s.said("leave Northeast"), s.logs)
s.run(40)
check("the gate opens", s.health[12] <= 0.003, s.health)
s = Scene(works=2, jobs=dict(tower)).run(5)
s.sa.open_gates = {"North gate"}
check("a gate is open while they still wait far out: they come back", s.run(1).last == [] and s.said("a gate is open"), s.logs)
# owner 22.12., session 20261222_182025: they galloped at once and left a gate with 2 % health after 5 to 10 s at it
s = Scene(works=2, burns=0.002, jobs={}).run(2)
s.sa.jobs.update(tower)
s.run(60)
check("battle start: the towers get their job 2 s later, the riders wait all the same", not s.said("gallop to") and not s.sent, s.logs)
s = Scene(works=2, jobs={}).run(GAW.GAW1_START_S)
a = len(s.said("gallop to"))
check("no tower at all: they gallop after 15 s", a == 0 and len(s.run(1).said("gallop to")) == 1, s.logs)
s = Scene(works=2, burns=0.0, walk=0.7)
while not s.sent:
    s.step()
t0 = s.t
while not s.said("leave Northeast") and s.t < t0 + 200:
    s.step()
check("a slow walk to the gate does not count: they stay 60 s right at it", s.said("no damage in 60 s") and s.t - t0 >= 85, (s.t - t0, s.logs))
s = Scene(works=None, burns=0.0)
while not s.sent:
    s.step()
t0 = s.t
while not s.said("leave Northeast") and s.t < t0 + 200:
    s.step()
check("they stand still 30 m before it: they leave after 30 s", s.said("no damage in 30 s") and s.t - t0 <= 32, (s.t - t0, s.logs))
s = Scene(works=2, burns=0.001)
s.health[12] = 1.0
s.run(420)
check("a gate that burns slowly is not left after 300 s", s.said("takes damage") and s.t > 400 and not s.said("leave"), (s.health, s.logs))
s = Scene(works=2, burns=0.0).run(170)
check("the known form does no damage: the trial runs after all", s.said("no damage in 60 s") and s.said("no effect") + s.said("works on"), s.logs)
Scene().step()
n = [GAW.ram_way("A1.6", i) for i in range(4)]
check("the ram takes the known form first, then the others", n == ["part 2", "part 1", "part 3", "part 4"], n)

print("--- 4. the bridge")
LUA = os.path.join(os.path.dirname(os.path.abspath(GAW.__file__)), "twai_battle4f.lua")
lua = open(LUA, encoding="utf-8").read()
try:
    from lupa import lua51 as LR
except Exception:  # noqa
    LR = None
if LR is None:
    check("lupa not installed: skipped", True)
else:
    sec = lua[lua.index("twai_gwy = {HOLD"):lua.index("function twai_wsc_tick()")]
    L = LR.LuaRuntime().execute("""
tick = 0
local logs, marks, calls = {}, {}, {}
local function log(s) logs[#logs + 1] = s end
local newk, melee_state = {}, {["A1.8"] = true}
local function newk_setup() for n = 1, 8 do newk["gatepart" .. n] = {off = n == 5, why = "test"} end end
local function newk_mark(k, txt) marks[#marks + 1] = k .. ":" .. txt end
local function set_melee(id, uc, on) if melee_state[id] ~= on then calls[#calls + 1] = "melee"; melee_state[id] = on end end
local uc = {attack_building = function(_, b, r) if r == 3 then error("building piece index out of range") end calls[#calls + 1] = "ab " .. b .. " " .. tostring(r) end}
""" + sec + """
return {call = function(n) return twai_gwy.call("A1.8", uc, "gate", 10, n) end,
	tick = function() tick = tick + 1; twai_gwy.tick() end,
	logs = function() return table.concat(logs, "|") end, marks = function() return table.concat(marks, "|") end,
	calls = function() return table.concat(calls, "|") end}
""")
    r = L.call(2), L.call(2)
    check("part 2: melee set again with each order, then attack_building(b, 2)", r == ("ok", "ok")
          and L.calls() == "melee|ab gate 2|melee|ab gate 2", (r, L.calls()))
    m = L.marks()
    for _ in range(4):
        L.tick()
    check("one crash marker, cleared after HOLD ticks", m.startswith("gatepart2:part 2 on A1.8") and "|" not in m
          and L.marks() == m + "|gatepart2:", L.marks())
    r = L.call(3), L.call(5), L.call(9)
    check("a part out of range, a part that is off and an unknown part are answered, never raised", "failed" in r[0]
          and r[1] == "gatepart5 is off" and "unknown part" in r[2], r)
    try:
        LR.LuaRuntime().eval("function(s) local f, e = loadstring(s); return f and 'ok' or e end")(lua) == "ok" or 1 / 0
        ok = True
    except Exception as ex:  # noqa
        ok = repr(ex)
    check("the whole bridge file compiles, forms registered and kept out of the cap= line", ok is True
          and 'string.sub(k, 1, 8) ~= "gatepart"' in lua and "twai_gwy.call(id, uc, b, k" in lua, ok)

print("%d checks, %d failed" % (N[0], len(fails)))
raise SystemExit(len(fails))
