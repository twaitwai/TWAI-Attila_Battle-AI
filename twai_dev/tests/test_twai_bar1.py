"""Test BAR1 (owner 22.12.2026): street barricades. Start: python twai_dev\\tests\\test_twai_bar1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import os
import sys
import tempfile
import types

import twai_barricade as BAR
import twai_cavroute as CR
import twai_exec as X
import twai_route as RT
import twai_stadt as S
import twai_streets as STR
import twai_vil5 as V5

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "twai_mod", "code")
KARTEN = os.path.join(os.path.dirname(CODE), "data", "twai_karten")
bad = n_all = 0


def check(name, ok, info=""):
    global bad, n_all
    n_all += 1
    bad += 0 if ok else 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   " + str(info)[:300]))


NODES = {1: (0, 0), 2: (200, 0), 3: (0, 200), 4: (200, 200)}


class Net:
    """Square of four streets: 1-2 (id 11, the direct one), 1-3 (12), 3-4 (13), 4-2 (14). Places on 11 and 13."""

    def __init__(self, blds=((100, 0), (100, 200))):
        self.nodes = {n: {"c": p} for n, p in NODES.items()}
        self.streets, self.links = [], []
        for i, a, b in ((11, 1, 2), (12, 1, 3), (13, 3, 4), (14, 4, 2)):
            p, q = NODES[a], NODES[b]
            self.streets.append({"id": i, "a": a, "b": b, "len": 200.0, "width": 20.0, "kind": "street", "line": [p, q],
                                 "pt": ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)})
        self.city = types.SimpleNamespace(buildings=[{"key": "house", "x": 1.0, "y": 1.0}] + [
            dict(key=BAR.KEY, x=S.to_map(*b)[0], y=S.to_map(*b)[1]) for b in blds])

    def node_at(self, x, z, near_m=None):
        d, n = min((STR.dist((x, z), p), n) for n, p in NODES.items())
        return n if d <= (near_m or 15.0) else None

    def in_house(self, x, z):   # everything off the streets
        return all(STR.edge_dist(e, (x, z)) > 12.0 for e in self.streets)

    def is_inside(self, x, z):
        return True


class Tac:
    def __init__(self, c):
        self.city, self.lines = c, []

    def log(self, m, *a):
        self.lines.append(m)


def unit(uid, x, z, **k):
    return dict({"id": uid, "x": float(x), "z": float(z), "men": 100, "kind": "inf"}, **k)


def st(t, units, barr=None, phase="battle"):
    d = {"tick": t, "units": units, "phase": phase, "by_id": {u["id"]: u for u in units}}
    if barr is not None:
        d["barricades"] = {i: {"k": k, "health": h, "owner": 2} for i, (k, h) in barr.items()}
    return d


def new(**k):
    BAR.reset()
    t = Tac(Net(**k))
    BAR._ask = lambda *a: None
    BAR.watch(t, st(0, []), {})
    return t


ASK = BAR._ask
t = new()
c = t.city
sp = BAR._B["spots"]
check("1 both places found on their streets", [s["eid"] for s in sp] == [11, 13] and [s["k"] for s in sp] == [2, 3], sp)
base = STR.path(c, {1: 0.0}, 2)
check("2 no evidence: nothing closed, the direct street stays", BAR.closed() == [] and [e["id"] for e in base[1]] == [11])
av = (5,)
check("3 no evidence: helpers hand back their input", BAR.shut(c, av) is av and BAR.cross((0, 0), (200, 0)) is None)

BAR.watch(t, st(5, [], {1: (900, 1.0), 2: (901, 1.0)}), {})
check("4 all places listed alike: no verdict, one log line", not BAR.closed() and "alike" in t.lines[-1], t.lines)
BAR.watch(t, st(6, [], {1: (900, 0.8), 2: (901, 1.0)}), {})
check("5 a place that loses health stands", [s["i"] for s in BAR.closed()] == [1], t.lines)
r = STR.path(c, {1: 0.0}, 2)
check("6 the way goes round by the other three streets", [e["id"] for e in r[1]] == [12, 13, 14] and r[0] == 600.0, r)
BAR.watch(t, st(9, [], {1: (900, 0.0), 2: (901, 1.0)}), {})
check("7 broken: the street is open again", not BAR.closed() and "broken" in t.lines[-1], t.lines)

t = new()
c = t.city
BAR.watch(t, st(5, [], {1: (900, 1.0), 2: (0, None)}), {})
check("8 one listed, the other not: the listed one stands", [s["i"] for s in BAR.closed()] == [1], t.lines)
check("9 a unit on that street starts only at its own end", V5._src(c, (60, 0)) == {1: 60.0} and V5._src(c, (140, 0)) == {2: 60.0},
      (V5._src(c, (60, 0)), V5._src(c, (140, 0))))
check("10 a target behind it is reached from the far end", V5._dst(c, (90, 0)) == 1 and V5._dst(c, (110, 0)) == 2)
fr = {"edge": c.streets[0], "node": None, "c": (130.0, 0.0), "key": ("e", 11)}
sd = STR.sides(c, fr, {1: 0.0})
check("11 a front behind it is attacked from the far end only", [x["end"] for x in sd] == [2], sd)
w = CR.ways(c, {1: 0.0}, ("n", 2), ())
check("12 riders: no way over the closed street", w and all(11 not in [e["id"] for e in x[1]] for x in w), w)
RT_way = RT.def_way(c, (20.0, 0.0), (180.0, 0.0))
check("13 the defenders' street walk goes round and no shortcut crosses", RT_way is not None and RT_way[1] > 400
      and BAR.cross_way([(20.0, 0.0)] + RT_way[0]) is None, RT_way)
check("14 a line beside the blocked width is free", BAR.cross((50, 0), (150, 0)) is not None and BAR.cross((50, 40), (150, 40)) is None)
BAR.BAR1_ON = False
off = STR.path(c, {1: 0.0}, 2)
check("15 switch off: the old way", off == base and BAR.cross((50, 0), (150, 0)) is None)
BAR.BAR1_ON = True

for i, x in enumerate((60, 80, 95, 118, 140)):
    BAR.watch(t, st(10 + 2 * i, [unit("A1.1", x, 2)], {1: (900, 1.0), 2: (0, None)}), {})
check("16 a unit that runs across opens it", not BAR.closed() and "ran across" in t.lines[-1], t.lines)
BAR.watch(t, st(30, [], {1: (900, 0.5), 2: (0, None)}), {})
check("17 ... for good", not BAR.closed())

t = new()
o = {"A1.1": ("move", 160.0, 0.0, "run", None, None)}
t._rtdef = {"A1.1": {"pts": [(60, 0), (160, 0)], "k": 0}, "A1.2": {"pts": [(0, 100), (0, 200)], "k": 0}}
for k in range(24):
    BAR.watch(t, st(40 + k, [unit("A1.1", 84, 0)]), o)
check("18 a unit stuck in front of a place closes it, its running walk ends", [s["i"] for s in BAR.closed()] == [1]
      and list(t._rtdef) == ["A1.2"], (t.lines, t._rtdef))
BAR.watch(t, st(70, [], {1: (0, None), 2: (0, None)}), {})
check("19 the game listing nothing does not open it again", len(BAR.closed()) == 1)
t = new()
for k in range(24):
    BAR.watch(t, st(40 + k, [unit("A1.1", 84, 0), unit("E1.1", 110, 0)]), o)
check("20 standing still in a fight is no evidence", not BAR.closed(), t.lines)
t = new()
for k in range(24):
    BAR.watch(t, st(40 + k, [unit("A1.1", 84, 0)], {1: (9, 1.0), 2: (0, None)}, phase="deploy"), o)
check("21 nothing is judged during the deployment", not BAR.closed(), t.lines)
t2 = Tac(Net())
BAR.watch(t2, st(1, []), {})
check("22 a new battle starts without old verdicts", BAR._B["tac"] is t2 and all(s["state"] is None for s in BAR._B["spots"]))

p = X.parse_state("tick=7\nbarr=1,3977,1,2\nbarr=2,0,nil,nil\nend\n")
check("23 state lines", (p or {}).get("barricades") == {1: {"k": 3977, "health": 1.0, "owner": 2.0}, 2: {"k": 0, "health": None, "owner": None}}, p)

# the request: 40 items, the game leaves out 3 before the place
blds = [{"key": "h%d" % i, "x": 10.0 + i, "y": 20.0} for i in range(40)]
blds[24]["key"] = BAR.KEY
cc = types.SimpleNamespace(city=types.SimpleNamespace(buildings=blds))
fp = {"count": 37, "items": [(k, S.to_game(10.0 + k - 1 + s_, 20.0), None, "h%d" % (k - 1 + s_)) for k, s_ in
                             ((1, 0), (5, 0), (15, 3), (18, 3), (30, 3), (33, 3))]}
w, why = BAR.windows(cc, fp, [{"i": 1, "k": 25}])
check("24 the item numbers to read hold the right one, few in all", len(w) == 1 and w[0][0] <= 22 <= w[0][1] and w[0][1] - w[0][0] <= 6, (w, why))
check("25 no sample: a reason, no numbers", BAR.windows(cc, "too old", [{"i": 1, "k": 25}])[0] == [])

try:
    from lupa import lua51 as LUART
except Exception:  # noqa
    LUART = None
lua = open(os.path.join(CODE, "twai_battle4f.lua"), encoding="utf-8").read()
sec = lua[lua.index("twai_bar = {FILE"):lua.index("function twai_bridge_tick()")]
if LUART is None:
    for i in (26, 27, 28, 29):
        check("%d bridge (lupa not installed: skipped)" % i, True)
else:
    L = LUART.LuaRuntime().execute("""
tick, bphase = 0, "deploy"
local file, logs, marks, blist, reads = nil, {}, {}, {}, 0
local goff = false
local function log(s) logs[#logs + 1] = s end
local function open(n, m) if m == "w" then return {write = function(_, t) file = t end, close = function() end} end
	if file == nil then return nil end return {read = function() return file end, close = function() end} end
local newk = {}
local function newk_setup() newk.barrcheck = {off = goff, why = "test"} end
local function newk_mark(k, t) marks[#marks + 1] = k .. ":" .. t end
local function v2s(v) return tostring(v) end
local function safe_call(o, m) local f = o[m]; if f then return f() end end
twai_mfp = {done = true}
twai_wsc = {pos = function(b) local p = b.position(); return p.x, p.z end}
bm = {buildings = function() return {item = function(_, k) reads = reads + 1; local e = blist[k]; if not e then return nil end
	return {name = function() return e[1] end, position = function() return {x = e[2], z = e[3]} end, health = function() return e[4] end,
		alliance_owner_id = function() return 2 end} end} end}
""" + sec + """
return {item = function(k, n, x, z, h) blist[k] = {n, x, z, h} end, file = function(t) file = t end, get = function() return file end,
	phase = function(p) bphase = p end, guard = function() goff = true end, reads = function() return reads end,
	tick = function() tick = tick + 1; local r = twai_bar.tick(); return r and table.concat(r, "|") or "" end,
	logs = function() return table.concat(logs, "|") end, marks = function() return table.concat(marks, "|") end}""")
    check("26 bridge: the request of the last battle is dropped at load", L.get() == "pending\n", L.get())
    L.item(12, "x/occupiable_barricade", 100.0, 0.0, 1)
    L.item(13, "occupiable_barricade", 300.0, 0.0, 1)   # another place, 200 m off
    L.file("time=1\nspot=1,100.5,0.0\nspot=2,100.0,200.0\nitems=1,40\nend\n")
    d = [L.tick() for _ in range(10)]
    r0 = L.reads()
    L.phase("battle")
    o1 = [L.tick() for _ in range(12)]
    check("27 bridge: silent in the deployment, then place 1 found, place 2 not", not any(d) and r0 == 0
          and o1[-1] == "barr=1,12,1,2|barr=2,0,nil,nil", (d, o1))
    check("28 bridge: each number read once, marker set and cleared", 40 <= L.reads() <= 46 and L.marks().endswith("barrcheck:"), (L.reads(), L.marks()))
    L.item(12, "house", 1.0, 1.0, 1)
    L.item(11, "occupiable_barricade", 100.0, 0.0, 0.4)
    o2 = [L.tick() for _ in range(25)]
    check("29 bridge: the numbers moved: read again", o2[-1].startswith("barr=1,11,0.4"), (o2, L.logs()))
check("30 bridge: kind barrcheck guarded and out of the cap= line", '= "barrcheck"' in lua and 'k ~= "barrcheck" and' in lua)

if os.path.isdir(KARTEN):
    import twai_cityfp as CF
    m = CF.TurnedCity(CF.Cand(KARTEN, "assembly_kit/toulouse small 1", "battlefield").turned((-90, 0, 0)))
    sp = BAR.find(m)
    check("31 real map (turned like in the battle): five places, each closes one street", len(sp) == 5 and len({s["eid"] for s in sp}) == 5, sp)
else:
    check("31 real map (no twai_karten: skipped)", True)
print("%d checks, %d failed" % (n_all, bad))
sys.exit(bad)
