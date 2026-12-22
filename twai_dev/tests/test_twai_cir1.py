"""test_twai_cir1.py - CIR1 (owner 22.12.): mounted missiles keep the Cantabrian circle on while they shoot.
Scene: owner test 20261222_150618 (horse archers before the wall, "fights E1.20, who came out of the city").
Start: python twai_dev\\tests\\test_twai_cir1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import types

import twai_circle as C
import twai_tactics as T

fails, N = [], [0]
C.enemy_range = lambda tac, u: 150.0


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def tac(role="missile_cav"):
    logs = []
    return types.SimpleNamespace(db=types.SimpleNamespace(role_of=lambda u: role), ability_on={}, ability_t={}, abil_bad=set(),
                                 log=logs.append, logs=logs)


U = {"id": "A1.14", "x": 0.0, "z": 0.0, "ammo": 2000, "men": 90}
ATT = {"task": "attack", "target": "E1.20"}
LINE = "o=A1.14,ability,cantabrian_circle"


def foe(d, **k):
    return dict({"id": "E1.20", "x": float(d), "z": 0.0, "men": 100}, **k)


def go(t, now, g=ATT, d=100, u=None, keys=("cantabrian_circle", "quick_reload"), foes=None):
    out = []
    r = C.step(t, dict(U, **(u or {})), g, set(keys), [foe(d)] if foes is None else foes, now, out)
    return r, out


def move(d):
    return {"task": "move", "to": [d, 0], "positions": [{"unit": "A1.14", "x": float(d), "z": 0.0}]}


t = tac()
check("an attack order without a kept range (sally): circle on, one log line", go(t, 10) == (True, [LINE])
      and t.ability_on == {"A1.14": C.KEY} and len(t.logs) == 1, t.logs)
check("it stays on, no further line", all(go(t, 10 + i)[1] == [] for i in range(1, 30)))
check("cover fire: a step of 20 m to a better spot keeps it on", go(t, 41, move(20))[1] == [] and t.ability_on)
check("a march of 80 m: off", go(t, 42, move(80))[1] == [LINE] and not t.ability_on, t.logs)
check("on again at the earliest 6 s later", go(t, 45)[1] == [] and go(t, 48)[1] == [LINE])
check("target 10 m out of range: stays on; 20 m: off", go(t, 60, d=160)[1] == [] and go(t, 61, d=170)[1] == [LINE])
check("nothing in range: stays off", go(t, 70, d=155)[1] == [])
check("an enemy at 35 m: it does not start", go(t, 80, d=35)[1] == [])
go(t, 90)
check("once on it stays until contact (30 m on, 20 m off)", go(t, 100, d=30)[1] == [] and go(t, 101, d=20)[1] == [LINE])
t = tac()
check("no ammo: never on", go(t, 10, u={"ammo": 0})[1] == [] and go(t, 20, u={"ammo": None})[1] == [])
go(t, 30)
check("ammo spent: off", go(t, 40, u={"ammo": 0})[1] == [LINE])
go(t, 50)
check("withdraw: off", go(t, 60, {"task": "withdraw"})[1] == [LINE])
check("holding without an order group while enemies are in range: on", go(t, 70, {"task": "halt"})[1] == [LINE])
check("routing: off", go(t, 80, u={"routing": True})[1] == [LINE])
t = tac()
check("only routing or unseen enemies: off", go(t, 10, foes=[foe(80, routing=True), foe(90, visible=False)])[1] == [])
check("a unit without the ability: the old rules", go(t, 10, keys=("form_wedge",)) == (False, []))
check("a melee rider or a general with the ability: the old rules", go(tac("general"), 10)[0] is False)
t.abil_bad.add(("A1.14", C.KEY))
check("the game refused it for the unit: the old rules", go(t, 10) == (False, []))
t = tac()
t.ability_on["A1.14"] = "form_wedge"
check("another formation is on: the old rules end it first", go(t, 10) == (False, []))
C.CIR1_ON = False
check("switch off: the old rules", go(tac(), 10) == (False, []))
C.CIR1_ON = True
t = tac()
t.db = None
check("an error: the old rules, one line", go(t, 10) == (False, []) and "CIR1: error" in t.logs[0], t.logs)
src = open(T.__file__, encoding="utf-8").read()
check("hook at the top of abilities, before the rules that skip units", src.index('"twai_circle").step') < src.index("circ = [k for k in CIRCLE"))

print("%d checks, %d failed" % (N[0], len(fails)))
raise SystemExit(len(fails))
