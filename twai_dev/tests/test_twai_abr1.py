"""Test ABR1 (owner 23.12.2026): siege attack, artillery and holes in the wall.
Start: python twai_dev\\tests\\test_twai_abr1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import os
import sys
import types

import _siegescene as C
import twai_gatequeue as GQ
import twai_siege as SG
import twai_wallgap as ABR

bad = n_all = 0
asked = []


def check(name, ok, info=""):
    global bad, n_all
    n_all += 1
    bad += 0 if ok else 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   " + str(info)[:600]))


C.TYPES["gun"] = {"role": "artillery", "armour": 0, "shield_def": 0, "men": 40, "missile": {"range": 320, "type": "stone"}}
KS = {300: 0.0 + 40, 301: 80.0, 302: 120.0, 303: 160.0, 304: -80.0}


class Town(C.City):
    """The city x < 0 behind a wall on x = 0, wall pieces 300 to 304 beside the East gate, piece 310 on another side."""

    def __init__(self):
        super().__init__()
        self.wall_segs = [((0.0, -300.0), (0.0, 300.0)), ((0.0, 300.0), (-300.0, 300.0))]
        self.pieces = [{"k": k, "cat": "fort_wall", "key": "w", "pos": (0.0, z), "map": (1.0, 1.0)} for k, z in KS.items()]
        self.pieces += [{"k": 310, "cat": "fort_wall", "key": "w", "pos": (-60.0, 300.0)},
                        {"k": 320, "cat": "fort_wall", "key": "w", "pos": (0.0, 200.0)}, {"k": 321, "cat": "fort_wall", "key": "w",
                                                                                          "pos": (0.0, 200.0)},   # a corner
                        {"k": 311, "cat": "unbreachable_fort_wall", "key": "w", "pos": (0.0, 20.0)}]


ABR._ask = lambda sa, ps: asked.append([p["k"] for p in ps]) or True


def world(health=None, gate=1.0, vehicles=None, extra=(), guns=1, listed=True):
    own = [C.unit("A1.1", "spear", 300, 0)] + [C.unit("A1.%d" % i, "spear", 300, 20 * i - 100) for i in range(2, 8)]
    own += [C.unit("A1.%d" % (30 + i), "gun", 280, 30 * i, kind="other") for i in range(guns)] + list(extra)
    w = C.World(own, vehicles or {}, [C.unit("E1.1", "foe", -80, 0)])
    w.tac.city = Town()
    w.health, w.walls = gate, {**{k: 1.0 for k in KS}, **(health or {})}
    st0 = w.state

    def state():
        st = st0()
        if listed:
            st["buildings"].update({k: {"health": h, "owner": 1} for k, h in w.walls.items()})
        return st
    w.state = state
    return w


def go(w, n, until=None):
    for _ in range(n):
        w.step()
        if until and until(w):
            return True
    return False


def shot(w, uid="A1.30"):
    g = w.grp(uid)
    return g.get("building") if g and g["task"] == "assault" else None


w = world()
go(w, 70)
check("1 pieces on the gate's side only, breakable ones, no corner with several pieces on one spot, the bridge is asked once", asked == [[300, 301, 304, 302, 303]], asked)
check("2 sound walls, gate closed: the artillery shoots the gate as before", shot(w) == 100 and not w.said("ABR1: artillery"), w.grp("A1.30"))
w = world({302: 0.6})
go(w, 70)
check("3 a damaged piece with less health than the gate: the piece", shot(w) == 302 and w.said("less left than East gate"), w.logs[-4:])
w = world({302: 0.6}, gate=0.3)
go(w, 70)
check("4 the gate has less left: the gate", shot(w) == 100, w.grp("A1.30"))
w = world({302: 0.6}, gate=0.3)
w.units.append(C.unit("A1.8", "horse", 20, 0))
w._walk = lambda *a, **k: None
go(w, 70)
check("5 own men at the gate: the damaged piece, not into the own men", shot(w) == 302 and w.said("own men are at East gate"), w.logs[-4:])
w = world()
w.units.append(C.unit("A1.8", "horse", 20, 0))
w._walk = lambda *a, **k: None
got = []
w.tac.arty = types.SimpleNamespace(siege_job=lambda sa, st, u, g, o, f: got.append([x["name"] for x in o]) or (
    {"name": "Artillery %s" % u["id"], "units": [u["id"]], "task": "halt"}, "towers"))
go(w, 70)
check("6 own men at the gate, no damaged piece: the towers there", got and got[0] == ["East gate"] and shot(w) is None, got[:2])

w = world(gate=0.0)
go(w, 70)
k = shot(w)
check("7 gate broken, no siege equipment: a sound piece for a second way in, not right beside the gate", k in (301, 302, 303, 304)
      and w.said("a second way in"), (k, w.logs[-5:]))
w2 = world(gate=0.0, guns=3)
go(w2, 70)
check("8 all artillery shoots the same piece", len({shot(w2, "A1.%d" % (30 + i)) for i in range(3)}) == 1 and shot(w2) is not None)
w2 = world(gate=0.0, vehicles={1: (320.0, 60.0)}, extra=[C.unit("A1.9", "spear", 320, 60, width=6.0)])
go(w2, 70)
check("9 with siege equipment no sound wall is shot", shot(w2) not in KS, (shot(w2), w2.logs[-5:]))
w2 = world({303: 0.5}, gate=0.0, vehicles={1: (320.0, 60.0)}, extra=[C.unit("A1.9", "spear", 320, 60, width=6.0)])
go(w2, 70)
check("10 ... but a damaged one is", shot(w2) == 303, (shot(w2), w2.logs[-5:]))

c0 = w.tac.city
w.walls[k] = 0.0
go(w, 2)
gap = [g for g in w.tac.city.gates if g.get("gap")]
check("11 the piece breaks: one more way in", len(gap) == 1 and gap[0]["k"] == k and "Wall gap %d" % k in w.sa.open_gates, w.logs[-4:])
check("12 its points: in front of the hole outside, behind it inside", gap and gap[0]["outside"][0] >= 20 and gap[0]["route"]["via"][0][0] < 0
      and w.sa.way_in(gap[0])[0] == gap[0]["outside"], gap)
check("13 the cached city model stays without the hole", not [g for g in c0.gates if g.get("gap")] and w.tac.city is not c0)
go(w, 5)
check("14 one hole is enough: no further wall", shot(w) not in KS, shot(w))
del w.walls[k]
go(w, 3)
check("15 the game lists the broken piece no more: the hole stays", "Wall gap %d" % k in w.sa.open_gates)

w = world({301: 0.0}, gate=1.0)
go(w, 90)
check("16 broken from the start: a way in at once, no withdrawal, the army goes there", w.said("broken from the start") and not w.said("withdraws")
      and any("Wall gap 301" in l for l in w.logs if l.startswith("GQ1:")), w.logs[-6:])
first = []
for _ in range(400):
    w.step()
    first += [(g["units"][0], g["task"], w.sa._gq1.gates.get("Wall gap 301", {}).get("head")) for g in w.groups
              if g["name"].startswith(("City", "GQ in", "GQ gate")) and len(g["units"]) == 1]
    if first:
        break
u = w.u(first[0][0]) if first else None
check("17 the first unit is sent in through the hole, the others wait before it", u and first[0][2] == u["id"] and w.said(
      "admitted to Wall gap 301") and not w.said("to East gate"), (first[:1], u and (u["id"], u["x"], u["z"]), w.logs[-5:]))
w = world({301: 0.0}, vehicles={1: (320.0, 60.0)}, extra=[C.unit("A1.9", "spear", 320, 60, width=6.0)])
go(w, 60)
w3 = [l for l in w.logs if "it counts as open when no tower" in l]
check("18 ... with a tower on its way it waits for the tower (as SOG1)", w3 and not [g for g in w.tac.city.gates if g.get("gap")], w.logs[-5:])

w = world({302: 0.5})
go(w, 70)
P = [({"k": 200 + i, "pos": (0.0, z)}, (10.0, z)) for i, z in enumerate((60.0, 125.0, 170.0))]
check("19 no tower or ladder at the piece the artillery takes", [p["k"] for p, _f in ABR.docks(w.sa, w.state(), P)] == [200, 202], ABR.docks(w.sa, w.state(), P))
check("20 nothing else left: a damaged piece still takes one, a hole never", ABR.docks(w.sa, w.state(), P[1:2]) == P[1:2])
w.walls[302] = 0.0
go(w, 1)
check("21 ... a hole never", ABR.docks(w.sa, w.state(), P[1:2]) == [])
w = world({302: 0.5})
ok = go(w, 400, until=lambda w: w.said("no walls for gun any more"))
go(w, 2)
check("22 no damage at the wall: back to the gate, no endless shooting", ok and shot(w) == 100, w.logs[-4:])
w = world({302: 0.5}, listed=False)
go(w, 70)
check("23 no wall health from the bridge (old bridge): the old rule", shot(w) == 100 and not w.said("ABR1: artillery"))
ABR.ABR1_ON = False
w = world({302: 0.5, 301: 0.0})
go(w, 70)
check("24 switch off: the old rule", shot(w) == 100 and not w.said("ABR1:"), w.logs[-3:])
ABR.ABR1_ON = True

try:
    from lupa import lua51 as LUART
except Exception:  # noqa
    LUART = None
lua = open(os.path.join(_twaipath.MOD_CODE, "twai_battle4f.lua"), encoding="utf-8").read()
sec = lua[lua.index("twai_wal = {FILE"):lua.index("function twai_bridge_tick()")]
if LUART is None:
    for i in (25, 26, 27, 28):
        check("%d bridge (lupa not installed: skipped)" % i, True)
else:
    def bridge():
        return LUART.LuaRuntime().execute("""
tick, bphase = 0, "deploy"
local file, logs, marks, blist, reads = nil, {}, {}, {}, 0
local goff = false
local function log(s) logs[#logs + 1] = s end
local function open(n, m) if m == "w" then return {write = function(_, t) file = t end, close = function() end} end
	if file == nil then return nil end return {read = function() return file end, close = function() end} end
local newk = {}
local function newk_setup() newk.wallwatch = {off = goff, why = "test"} end
local function newk_mark(k, t) marks[#marks + 1] = k .. ":" .. t end
local function v2s(v) return tostring(v) end
local function safe_call(o, m) local f = o[m]; if f then return f() end end
twai_mfp = {done = true}
twai_wsc = {pos = function(b) local p = b.position(); return p.x, p.z end}
bm = {buildings = function() return {item = function(_, k) reads = reads + 1; local e = blist[k]; if not e then return nil end
	return {position = function() return {x = e[1], z = e[2]} end, health = function() return e[3] end,
		alliance_owner_id = function() return 2 end} end} end}
""" + sec + """
return {item = function(k, x, z, h) blist[k] = {x, z, h} end, file = function(t) file = t end, get = function() return file end,
	phase = function(p) bphase = p end, guard = function() goff = true end, reads = function() return reads end,
	tick = function() tick = tick + 1; local r = twai_wal.tick(); return r and table.concat(r, "|") or "" end,
	logs = function() return table.concat(logs, "|") end, marks = function() return table.concat(marks, "|") end}""")
    L = bridge()
    L.item(60, 10.0, 20.0, 1)
    L.item(61, 10.0, 90.0, 1)
    old = L.get()
    L.file("wall=100,60,10.5,20.0\nwall=101,61,10.0,40.0\nwall=102,62,0.0,0.0\nend\n")
    d = [L.tick() for _ in range(10)]
    L.phase("battle")
    o = [L.tick() for _ in range(12)]
    check("25 bridge: silent in the deployment; the piece at its place answers under the map number, a wrong or missing one never",
          old == "pending\n" and not any(d) and o[-1] == "b=100,1,2", (old, d, o))
    L.item(60, 10.0, 20.0, 0.35)
    o = [L.tick() for _ in range(6)]
    check("26 bridge: falling health in the line and once in the log", o[-1].startswith("b=100,0.35") and L.logs().count("wall piece 100 health") == 1, (o, L.logs()))
    check("27 bridge: few reads, the crash mark is cleared", L.reads() <= 10 and L.marks().endswith("wallwatch:"), (L.reads(), L.marks()))
    L = bridge()
    L.guard()
    L.phase("battle")
    L.file("wall=100,60,10.5,20.0\nend\n")
    check("28 bridge: crash guard on: nothing is read", not any([L.tick() for _ in range(12)]) and L.reads() == 0, L.logs())
check("29 bridge: kind wallwatch guarded and out of the cap= line", '= "wallwatch"' in lua and 'k ~= "wallwatch" and' in lua)
check("30 no error lines", not w.errors(), w.errors())
print("%d checks, %d failed" % (n_all, bad))
sys.exit(bad)
