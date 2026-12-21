"""test_twai_wsc1.py - WSC1 (21.12., owner go for the Lua part): a ladder or tower assault on a wall piece goes to the
bridge with the piece's spot and name; the bridge reads the game's walls once per battle and attacks the right one.
Why: owner game test 20261221_134418 (Attila MK1212): every attack_building on a wall piece said "unknown building
28129" (map file 28146 buildings, the game 28107 and thousands of mod items in between), the ladders never moved.
Checks 1 to 8: twai_wallkey, twai_exec, the hooks (always). Checks 9 to 21: the WSC1 section of twai_battle4f.lua runs
against stubs (needs the lupa package, Lua 5.1; without it these checks are reported as skipped and pass).
Start: python twai_dev\\tests\\test_twai_wsc1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import os

import twai_exec as X
import twai_wallkey as WK

MOD_CODE = os.path.dirname(os.path.abspath(__import__("twai_paths").__file__))
LUA = os.path.join(MOD_CODE, "twai_battle4f.lua")
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


class City:
    pieces = [{"k": 11, "key": "western_fort_gate", "cat": "gate", "pos": (-504.0, -152.0)},
              {"k": 28129, "key": "western_fort_small_wall_straight", "cat": "fort_wall", "pos": (-514.04, -211.27)},
              {"k": 28140, "key": "odd name,with:marks", "cat": "unbreachable_fort_wall", "pos": (1.0, 2.0)}]


class Tac:
    city = City()


on = WK.WSC1_ON
WK.WSC1_ON = True
# ---------------------------------------------------------------- 1 - 8: Python side
check("1 a wall piece of the map: [x, z, name] for the bridge",
      WK.at(Tac(), 28129) == [-514.0, -211.3, "western_fort_small_wall_straight"], WK.at(Tac(), 28129))
check("2 owner 21.12.c: a gate gets its at too; an unknown number or no city model: no at",
      WK.at(Tac(), 11) == [-504.0, -152.0, "western_fort_gate"] and WK.at(Tac(), 5) is None and WK.at(object(), 28129) is None)
check("3 the field: ,at=x:z:name; , ; = : and spaces in a name become _, a bad value gives no field",
      WK.field([1, 2, "odd name,with:marks"]) == ",at=1.0:2.0:odd_name_with_marks" and WK.field(None) == ""
      and WK.field([1, 2]) == "" and WK.at(Tac(), 28140)[2] == "odd_name_with_marks")
WK.WSC1_ON = False
check("4 switch off: no at", WK.at(Tac(), 28129) is None)
WK.WSC1_ON = True
g = {"task": "assault", "building": 28129, "at": WK.at(Tac(), 28129), "run": False, "units": ["A1.2"]}
o = ("attack_building", 28129, "walk", "melee", tuple(g["at"]))
line = X.fmt("A1.2", o)
check("5 order line of a wall assault: melee and at= after the gait",
      line == "o=A1.2,attack_building,28129,walk,melee,at=-514.0:-211.3:western_fort_small_wall_straight", line)
check("6 a gate assault keeps its old line", X.fmt("A1.6", ("attack_building", 11, "walk", "melee")) ==
      "o=A1.6,attack_building,11,walk,melee")
src_x = open(os.path.join(MOD_CODE, "twai_exec.py"), encoding="utf-8").read()
src_s = open(os.path.join(MOD_CODE, "twai_siege.py"), encoding="utf-8").read()
check("7 hooks: the siege assault, burn and artillery groups carry at, the executor keeps it in the order tuple",
      '"at": __import__("twai_wallkey").at(self.tac, j["k"])' in src_s and 'at(self.tac, b["k"])' in src_s
      and 'at(self.tac, gate["k"])' in src_s and 'tuple(bat)' in src_x)   # WSH1: the executor keeps it in the order tuple (bat = g["at"] or the shifted piece's)
with open(LUA, "r", encoding="utf-8", errors="replace", newline="") as fh:
    lua = fh.read().replace("\r\n", "\n")
A = "-- ---------------------------------------------------------------- WSC1: the game's wall pieces"
B = "function twai_bridge_tick()"
sec = lua[lua.find(A):lua.find(B, lua.find(A))]
check("8 bridge: version line, crash guard kind wallscan, the at= field read in attack_building, tick call",
      "2026-12-21c WSC1 fix" in lua and '"wallscan"' in lua and 'string.sub(f[i], 1, 3) == "at="' in lua
      and "pcall(twai_wsc_tick)" in lua and len(sec) > 1000)

# ---------------------------------------------------------------- 9 - 21: the WSC1 section against stubs
try:
    from lupa import lua51 as LUART
except Exception:  # noqa
    LUART = None
NAMES = ["the scan waits for the fingerprint, then keeps walls and gates from both ends (name, spot), writes the file, logs once",
         "owner test 21.12.c: 40 items a tick (20 from the front, 20 from the end), the first chunk's time in the log",
         "map number right (name and spot): the same number, no log line",
         "owner game test: map number beyond the game's count: the wall of that name at that spot",
         "a mod item at the map number (wrong name): the wall of that name, not that item",
         "no wall of that name near: the nearest wall within NEAR_M",
         "nothing near: refused with the reason, never a wrong building",
         "before the scan ends a mismatch is refused (still running)",
         "the answer is kept: a second order gives the same number without a new log line",
         "a bad at= field: the order goes as before",
         "crash guard off (bad file): no scan, one log line, the order goes as before",
         "an error in the scan: the bridge goes on, the kind is off",
         "a field battle (fewer than MIN buildings): no scan",
         "owner 21.12.c: a gate at the front is found; a gate order with a wrong number goes to the gate of that name",
         "the nearest fallback keeps the kind: a gate order never goes to a wall piece next to it",
         "a wall found already is used before the scan ends",
         "21.12.d: without twai_wallscan_on.txt no scan, no building read, the order goes as before"]
if LUART is None:
    for n_, t_ in enumerate(NAMES, 9):
        check("%d (lupa not installed: skipped) %s" % (n_, t_), True)
else:
    rt = LUART.LuaRuntime()
    prog = """
tick = 0
local logs, files, marks = {}, {}, {}
local function log(s) logs[#logs + 1] = s end
local function clock() return 0 end
local guard_off = false
local blist, err_at = {}, nil
local scan_on = true
local function open(name, mode)
	if name == "twai_wallscan_on.txt" then if scan_on then return {close = function() end} end return nil end
	local buf = {}
	return {write = function(_, s) buf[#buf + 1] = s end, close = function() files[name] = table.concat(buf) end}
end
local newk = {}
local function newk_setup() newk.wallscan = {off = guard_off, why = guard_off and "twai_wallscan_bad.txt" or nil} end
local function newk_mark(k, txt) marks[#marks + 1] = k .. ":" .. txt end
local function vec(x, z) return {x = x, z = z} end
local function safe_call(o, m) local f = o[m]; if f then return f() end end
twai_mfp = {done = false, hold = nil, xz = function(v) if v == nil then return nil, nil end return v.x, v.z end}
bm = {buildings = function()
	return {count = function() return #blist end,
		item = function(_, k)
			if err_at == k then error("boom") end
			local e = blist[k]
			if e == nil then return nil end
			return {name = function() return e[1] end, position = function() return vec(e[2], e[3]) end}
		end}
end}
""" + sec + """
return {
	set = function(n, k, name, x, z) for i = #blist + 1, n do blist[i] = {"lowfence_1", 9000, 9000} end
		if k then blist[k] = {name, x, z} end end,
	size = function() return #blist end,
	cut = function(n) for i = #blist, n + 1, -1 do blist[i] = nil end end,
	mfp = function(done, hold) twai_mfp.done = done; twai_mfp.hold = hold end,
	tick = function() tick = tick + 1; local ok, e = pcall(twai_wsc_tick); if not ok then twai_wsc.done, twai_wsc.off = true, true; log("ERR wallscan " .. tostring(e)) end end,
	resolve = function(k, at) local a, b = twai_wsc.resolve(k, at); return tostring(a) .. "|" .. tostring(b) end,
	logs = function() return table.concat(logs, "\\n") end,
	nlogs = function() return #logs end,
	file = function(n) return files[n] or "" end,
	walls = function() return #twai_wsc.walls end,
	done = function() return twai_wsc.done end,
	off = function() return twai_wsc.off end,
	k = function() return twai_wsc.k end,
	setstep = function(n) twai_wsc.STEP = n end,
	guardoff = function(v) guard_off = v end,
	errat = function(k) err_at = k end,
	scanon = function(v) scan_on = v end,
}
"""

    def new(n=28107):
        L = rt.execute(prog)
        L.set(n)
        return L

    AT = "-514.0:-211.3:western_fort_small_wall_straight"

    def game(L):   # the live walls of the owner's game: same pieces, other numbers
        L.set(L.size(), 28090, "western_fort_small_wall_straight", -513.0, -205.0)
        L.set(L.size(), 28091, "western_fort_small_wall_straight", -505.0, -150.0)
        L.set(L.size(), 28050, "western_fort_small_wall_curve_60m_radius", -520.0, -220.0)
        L.set(L.size(), 300, "barbarian_court_wall", 500.0, 500.0)

    def run(n_, fn):
        try:
            fn(n_)
        except Exception as e:  # noqa
            check("%d %s" % (n_, NAMES[n_ - 9]), False, repr(e))

    def t9(n_):
        L = new()
        game(L)
        L.tick()
        a = L.k() == 0 and not L.done()   # the fingerprint still runs
        L.mfp(True, None)
        for _ in range(10):
            L.tick()
        for _ in range(200):
            L.tick()
        f = L.file("twai_buildings_walls.txt")
        check("%d %s" % (n_, NAMES[n_ - 9]), a and L.done() and L.walls() == 4 and "w=28090,-513.0,-205.0,western_fort_small_wall_straight"
              in f and "w=300,500.0,500.0,barbarian_court_wall" in f and f.startswith("count=28107")
              and L.logs().count("4 walls and gates kept") == 1 and L.k() < 3000, (a, L.walls(), L.k(), f[:200], L.logs()))

    def scanned(L):
        L.mfp(True, None)
        for _ in range(200):
            L.tick()

    def full(L):   # no wall at the end: the whole list, 40 a tick
        L.mfp(True, None)
        for _ in range(1000):
            L.tick()

    def t10(n_):
        L = new()
        L.mfp(True, None)
        L.tick()
        check("%d %s" % (n_, NAMES[n_ - 9]), L.k() == 40 and not L.done() and "WSC1: first chunk 40 items in 0 ms (tick 1)" in L.logs(),
              (L.k(), L.logs()))

    def t11(n_):
        L = new(28200)
        L.set(28200, 28129, "western_fort_small_wall_straight", -514.0, -211.0)
        scanned(L)
        n0 = L.nlogs()
        check("%d %s" % (n_, NAMES[n_ - 9]), L.resolve(28129, AT) == "28129|nil" and L.nlogs() == n0, L.resolve(28129, AT))

    def t12(n_):
        L = new()
        game(L)
        scanned(L)
        r = L.resolve(28129, AT)
        check("%d %s" % (n_, NAMES[n_ - 9]), r == "28090|nil" and "WSC1: wall piece 28129 of the map is building 28090 of the game "
              "(same name western_fort_small_wall_straight, 6 m)" in L.logs(), (r, L.logs()))

    def t13(n_):
        L = new(28200)
        game(L)
        L.set(28200, 28129, "atilla_dead_body_04", -514.0, -211.0)
        scanned(L)
        check("%d %s" % (n_, NAMES[n_ - 9]), L.resolve(28129, AT) == "28090|nil", L.resolve(28129, AT))

    def t14(n_):
        L = new()
        L.set(L.size(), 28050, "western_fort_small_wall_curve_60m_radius", -520.0, -220.0)
        scanned(L)
        check("%d %s" % (n_, NAMES[n_ - 9]), L.resolve(28129, AT) == "28050|nil" and "nearest wall" in L.logs(), (L.resolve(28129, AT), L.logs()))

    def t15(n_):
        L = new()
        L.set(L.size(), 300, "barbarian_court_wall", 500.0, 500.0)
        full(L)
        r = L.resolve(28129, AT)
        check("%d %s" % (n_, NAMES[n_ - 9]), r.startswith("nil|no wall western_fort_small_wall_straight near (-514.0, -211.3) among 1"), r)

    def t16(n_):
        L = new()
        game(L)
        r = L.resolve(28129, AT)
        check("%d %s" % (n_, NAMES[n_ - 9]), r == "nil|wall scan still running", r)

    def t17(n_):
        L = new()
        game(L)
        scanned(L)
        L.resolve(28129, AT)
        n0 = L.nlogs()
        check("%d %s" % (n_, NAMES[n_ - 9]), L.resolve(28129, AT) == "28090|nil" and L.nlogs() == n0)

    def t18(n_):
        L = new()
        check("%d %s" % (n_, NAMES[n_ - 9]), L.resolve(28129, "garbage") == "28129|nil" and L.resolve(7, "1:2:") == "7|nil")

    def t19(n_):
        L = new()
        game(L)
        L.guardoff(True)
        scanned(L)
        check("%d %s" % (n_, NAMES[n_ - 9]), L.off() and L.walls() == 0 and L.resolve(28129, AT) == "28129|nil"
              and L.logs().count("WSC1: off (twai_wallscan_bad.txt)") == 1, L.logs())

    def t20(n_):
        L = new()
        L.errat(5)
        full(L)
        check("%d %s" % (n_, NAMES[n_ - 9]), L.done() and L.k() >= 5, (L.done(), L.k(), L.logs()))

    def t21(n_):
        L = new(40)
        scanned(L)
        check("%d %s" % (n_, NAMES[n_ - 9]), L.done() and L.off() and L.walls() == 0 and L.resolve(28129, AT) == "28129|nil")

    GAT = "-504.0:-152.0:western_fort_small_wall_gateway_a"

    def t22(n_):
        L = new()
        L.set(L.size(), 14, "western_fort_small_wall_gateway_a", -503.0, -150.0)
        L.set(L.size(), 28090, "western_fort_small_wall_straight", -513.0, -205.0)
        scanned(L)
        r = L.resolve(11, GAT)
        check("%d %s" % (n_, NAMES[n_ - 9]), r == "14|nil" and "w=14," in L.file("twai_buildings_walls.txt"), (r, L.logs()))

    def t23(n_):
        L = new()
        L.set(L.size(), 28090, "western_fort_small_wall_straight", -500.0, -146.0)
        scanned(L)
        r = L.resolve(11, GAT)
        check("%d %s" % (n_, NAMES[n_ - 9]), r.startswith("nil|no wall western_fort_small_wall_gateway_a"), r)

    def t24(n_):
        L = new()
        game(L)
        L.mfp(True, None)
        for _ in range(3):
            L.tick()
        check("%d %s" % (n_, NAMES[n_ - 9]), not L.done() and L.resolve(28129, AT) == "28090|nil", (L.done(), L.resolve(28129, AT)))

    def t25(n_):
        L = new()
        game(L)
        L.scanon(False)
        scanned(L)
        check("%d %s" % (n_, NAMES[n_ - 9]), L.off() and L.k() == 0 and L.resolve(28129, AT) == "28129|nil"
              and "off by default" in L.logs(), (L.off(), L.k(), L.logs()))

    for n_, fn in enumerate([t9, t10, t11, t12, t13, t14, t15, t16, t17, t18, t19, t20, t21, t22, t23, t24, t25], 9):
        run(n_, fn)
WK.WSC1_ON = on
print("RESULT wsc1: %s (%d checks, %d failures)" % ("OK" if not fails else "FAIL", 25, len(fails)))
raise SystemExit(len(fails))
