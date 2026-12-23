"""test_twai_crn1.py - CRN1: an army that cannot retreat any more attacks, all in (twai_cornered.py, hooks in
twai_general2, twai_tactics, twai_engineposture, twai_posture, twai_giveup; campaign script twai_campaign3.lua).
Start: python twai_dev\\tests\\test_twai_crn1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import os
import shutil
import tempfile
import types

import twai_cornered as CRN
import twai_engineposture as PS
import twai_giveup as GU
import twai_posture as PO

fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


print("--- 1. the reason")
R = CRN.reason
check("retreated before in this turn", "already retreated" in (R({"defender.retreated": "true"}) or ""))
check("strong enough, not retreated: none", R({"defender.retreated": "false", "pb.attacker_strength": "100",
                                                "pb.defender_strength": "50", "difficulty": "0"}) is None)
f = lambda d, diff: R({"pb.attacker_strength": "100", "pb.defender_strength": str(d), "difficulty": diff})  # noqa: E731
check("normal: under 0.3", f(29, "0") and not f(31, "0"))
check("very hard: under 0.45", f(44, "-2") and not f(46, "-2"))
check("unknown difficulty: only under 0.2", f(19, "-") and not f(25, "-") and not f(25, "nil"))
check("no strength, zero or text: none", R({}) is None and f(0, "0") is None and R(
    {"pb.attacker_strength": "-", "pb.defender_strength": "-"}) is None)

print("--- 2. setup, posture, no withdraw")
tmp = tempfile.mkdtemp()


def pre(**kv):
    with open(os.path.join(tmp, CRN.FILE), "w", encoding="utf-8") as h:
        h.write("\n".join("%s=%s" % (k.replace("__", "."), v) for k, v in kv.items()) + "\nend\n")


class Tac:
    def __init__(self, kind="field", ai="defender"):
        self.battle, self.plan, self.phase, self.logs = {"kind": kind, "ai": ai, "battle_type": "land_normal", "text": "T"}, None, "hold", []
        self.log = self.logs.append

    def set_phase(self, p, st):
        self.phase = p


def tac(**k):
    t = Tac(**k)
    CRN.setup(t, tmp, t.log)
    return t


pre(defender__retreated="true")
t = tac()
check("second battle in the field: cornered, one line, Claude is told", CRN.cornered(t) and len(t.logs) == 1
      and "nobody withdraws" in t.battle["text"], (t.logs, t.battle))
check("the engine's default posture is attack", PS.posture(t, {}, "defend") == "attack")
check("give-up profile: hold (nobody withdraws)", GU.profile(t)["after"] == "hold" and GU.hold_profile(t))
t.hopeless = True
check("hopeless: they fight on", GU.hold_now(t))
t.plan = {"posture": "defend", "intent": "x"}
CRN.keep(t, {"tick": 1})
check("a plan that says defend is turned to attack, hold ends", t.plan["posture"] == "attack" and t.phase == "advance", t.phase)
n = len(t.logs)
CRN.keep(t, {"tick": 2})
check("no second line while it attacks", len(t.logs) == n)
old = PO.ratio
PO.ratio = lambda _t, _s: 0.4
dp = {}
t.plan = {"intent": "Claude", "posture": "attack"}
check("F1 with a ratio of 0.4: attack", PO.apply(t, {}, dp) == "attack" and dp["posture"] == "attack")
t2 = tac(ai="attacker")
check("F1 for a normal army: defend as before", not CRN.cornered(t2) and PO.pick(0.4) == "defend")
PO.ratio = old
check("TWAI as the attacker: never", not CRN.cornered(t2) and t2.battle["text"] == "T")
check("siege, village and ambush: never", not any(CRN.cornered(tac(kind=k)) for k in ("siege", "settlement", "ambush", "naval")))
pre(defender__retreated="false", pb__attacker_strength="100", pb__defender_strength="80", difficulty="0")
t = tac()
p0 = dict(GU.battle_profile(t.battle)[2])
check("first battle: nothing changes", not CRN.cornered(t) and GU.profile(t)["after"] == p0["after"] != "hold", (t.logs, p0))
pre(defender__retreated="true")
os.utime(os.path.join(tmp, CRN.FILE), (1, 1))
check("an old file does not count", not CRN.cornered(tac()))
pre(defender__retreated="true")
CRN.CRN1_ON = False
check("switch off", not CRN.cornered(tac()))
CRN.CRN1_ON = True
os.remove(os.path.join(tmp, CRN.FILE))
t = tac()
check("no file: a line, no crash", not CRN.cornered(t) and "error" in t.logs[0], t.logs)

print("--- 3. the campaign script (lupa)")
try:
    from lupa import lua51 as LR
except Exception:  # noqa
    LR = None
if LR is None:
    check("lupa not installed: skipped", True)
else:
    src = open(os.path.join(os.path.dirname(os.path.abspath(CRN.__file__)), "twai_campaign3.lua"), encoding="utf-8").read()
    cwd = os.getcwd()
    os.chdir(tmp)
    try:
        w = types.SimpleNamespace(clock=0.0)

        def load():
            L = LR.LuaRuntime()
            G = L.globals()
            G.CLOCK = lambda: w.clock
            L.execute("""
os.clock = function() return CLOCK() end
CB, D, T, P = {}, {cqi = 7, x = 100, y = 50}, 12, {a = 1000, d = 300}
local function fac(n, h) return {name = function() return n end, is_human = function() return h end} end
local function char(c, f) local o = {
  cqi = function() return c.cqi end, logical_position_x = function() return c.x end, logical_position_y = function() return c.y end,
  faction = function() return f end, has_military_force = function() return false end, has_region = function() return false end}
  return o end
local PLAYER, ENEMY = fac("me", true), fac("foe", false)
PB = {has_attacker = function() return true end, has_defender = function() return true end,
  attacker = function() return char({cqi = 1, x = 99, y = 50}, PLAYER) end, defender = function() return char(D, ENEMY) end,
  seige_battle = function() return false end, battle_type = function() return "land_normal" end,
  attacker_strength = function() return P.a end, defender_strength = function() return P.d end}
local model = {pending_battle = function() return PB end, turn_number = function() return T end, difficulty_level = function() return -1 end,
  world = function() return {faction_list = function() return {num_items = function() return 1 end, item_at = function() return PLAYER end} end} end}
local ES = {game_interface = {model = function() return model end}, AddEventCallBack = function(e, f) CB[e] = f end}
package.loaded["lua_scripts.EpisodicScripting"] = ES
""")
            L.execute(src)
            return L

        def battle(L, x=100, y=50, turn=12, cqi=7, dt=60.0):
            w.clock += dt
            L.execute("D.x, D.y, D.cqi, T = %d, %d, %d, %d; CB.PendingBattle({pending_battle = function() return PB end})" % (x, y, cqi, turn))
            return dict(x.strip().split("=", 1) for x in open(CRN.FILE, encoding="utf-8") if "=" in x)

        L = load()
        kv = battle(L)
        check("first battle: not retreated; strength and difficulty are written", (kv["defender.retreated"], kv["pb.attacker_strength"],
              kv["pb.defender_strength"], kv["difficulty"]) == ("false", "1000", "300", "-1"), kv)
        kv = battle(L)
        check("the same window again: not retreated", kv["defender.retreated"] == "false")
        kv = battle(L, x=108, dt=5.0)
        check("5 s later at another place, same turn: retreated, written in spite of the 20 s gap", kv["defender.retreated"] == "true", kv)
        L = load()
        check("the script loads anew after a battle: still known", battle(L, x=108)["defender.retreated"] == "true")
        check("a save loaded again, first place: not retreated", battle(L)["defender.retreated"] == "false")
        check("another army: not retreated", battle(L, x=300, cqi=8)["defender.retreated"] == "false")
        check("next turn: not retreated", battle(L, x=108, turn=13)["defender.retreated"] == "false")
        check("old turns leave the file", open("twai_lastdef.txt").read().split() == ["foe", "7", "13|108,50"], open("twai_lastdef.txt").read())
        check("the crash marker is empty after a write", open("twai_pb_trying.txt").read() == "")
        L.execute("PB.attacker_strength = nil; PB.defender_strength = nil")
        check("a build without the strength: no crash, '-'", battle(L, turn=14)["pb.attacker_strength"] == "-")
        open("twai_pb_retreated_bad.txt", "w").write("x")
        check("crash guard: the step stays off after a crash", battle(load(), x=140, turn=14)["defender.retreated"] == "false")
    finally:
        os.chdir(cwd)
shutil.rmtree(tmp, ignore_errors=True)
print("%d checks, %d failed" % (N[0], len(fails)))
raise SystemExit(len(fails))
