"""test_twai_alr1.py - ALR1 (owner 22.12.): the role of TWAI when the player fights as an ally of the attacker or defender.
Scene: session 20261222_184131 (Belz, player Kiev with the attacker Hungary, TWAI leads Lesser Poland in the fort).
The module, battle_kind, the prebattle check and CFP1's gate are real, the game folder is a temporary one.
Start: python twai_dev\\tests\\test_twai_alr1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import inspect
import os
import shutil
import tempfile
import types

import twai_allyrole as ALR
import twai_battlefield as BF
import twai_cityfp as CFP
import twai_general2 as G2
import twai_prebattle_check as PC
import twai_tactics as T

fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else "  %s" % (info,)))
    if not ok:
        fails.append(name)


tmp = tempfile.mkdtemp(prefix="twai_alr1_")
PB, ST = os.path.join(tmp, ALR.FILE), os.path.join(tmp, ALR.STATE)
MT = __import__("time").time() - 100
SIEGE = "pb.seige_battle=true\npb.battle_type=settlement_standard\n"


def scene(player="mk_fact_kiev", ai=2, head=SIEGE, eol="\n", old=True):
    txt = "%splayer_faction=%s\nattacker.faction=mk_fact_hungary\ndefender.faction=mk_fact_lesserpoland\nlast=1\n" % (head, player)
    with open(PB, "w", encoding="utf-8", newline="") as f:
        f.write(txt.replace("\n", eol))
    os.utime(PB, (MT, MT))
    if ai is None:
        if os.path.exists(ST):
            os.remove(ST)
    else:
        with open(ST, "w", encoding="utf-8") as f:
            f.write("tick=3\nlast_seq=0\nai=%s\nphase=battle\nend" % ai)
    logs = []
    r = ALR.fix(tmp, {"tick": 3, "units": []}, logs.append)
    return r, logs, T.battle_kind(tmp)


def text():
    with open(PB, encoding="utf-8", newline="") as f:
        return f.read()


def wants(b):
    return CFP.wants(types.SimpleNamespace(battle=b))


ALR.ALR1_ON = False
r, logs, b = scene()
check("before: role unknown, no city map search", not r and b["ai"] == "unknown" and not wants(b), b)
ALR.ALR1_ON = True
r, logs, b = scene()
check("TWAI leads alliance 2: it defends the city", r and b["kind"] == "siege" and b["ai"] == "defender", b)
check("the city map search starts", wants(b))
check("one log line names the ally and the side", len(logs) == 1 and "mk_fact_kiev" in logs[0] and "ally of the attacker mk_fact_hungary: TWAI defends" in logs[0], logs)
check("the real faction stays in the file, the other lines too", "player_faction_real=mk_fact_kiev\n" in text() and "player_faction=mk_fact_hungary\n" in text()
      and text().endswith("defender.faction=mk_fact_lesserpoland\nlast=1\n"), text())
check("the file keeps its time, no temporary file stays", abs(os.path.getmtime(PB) - MT) < 1 and not os.path.exists(PB + ".tmp"))
check("a second call changes nothing", ALR.fix(tmp, {"tick": 4}, logs.append) is False and len(logs) == 1 and text().count("player_faction_real") == 1)
kv = dict(x.split("=", 1) for x in text().split("\n") if "=" in x)
check("the prebattle check knows the role now", PC.player_role(kv) == "attacker" and PC.role_reason(kv) is None, PC.player_role(kv))
r, logs, b = scene(ai=1)
check("TWAI leads alliance 1: it attacks the city", r and b["ai"] == "attacker" and "ally of the defender" in logs[0], (b, logs))
r, logs, b = scene(player="mk_fact_hungary", ai=1)
check("the player is the attacker: never changed, even against the number", not r and b["ai"] == "defender" and not logs, (b, logs))
r, logs, b = scene(player="mk_fact_lesserpoland", ai=1)
check("the player is the defender: unchanged", not r and b["ai"] == "attacker" and not logs, (b, logs))
r, logs, b = scene(ai=None)
check("no state file: unknown as before", not r and b["ai"] == "unknown" and not logs, (b, logs))
r, logs, b = scene(ai="nil")
check("a number that is not 1 or 2: unknown as before", not r and b["ai"] == "unknown", b)
r, logs, b = scene(player="nil")
check("no player faction in the file: unknown as before", not r and b["ai"] == "unknown", b)
r, logs, b = scene(head="pb.battle_type=land_normal\n")
check("a field battle gets its role too", r and b["kind"] == "field" and b["ai"] == "defender", b)
r, logs, b = scene(eol="\r\n")
check("Windows line ends", r and b["ai"] == "defender", (b, text()))
os.remove(PB)
check("no prebattle file (custom battle): nothing", ALR.fix(tmp, {"tick": 3}, logs.append) is False)
os.makedirs(PB)
check("a folder in its place: no error raised", ALR.fix(tmp, {"tick": 3}, logs.append) is False)
src = inspect.getsource(G2.Commander.setup)
check("the Commander calls it after the stale file check and before the battle type", src.index("PC.screen(") < src.index("ALR.fix(") < src.index("T.battle_kind("))
check("SO1 asks the city search before it says open ground", "CFP.so1_evidence" in inspect.getsource(BF.check))
shutil.rmtree(tmp, ignore_errors=True)       # the temporary folder of this test

print("%d checks, %d failed" % (N[0], len(fails)))
raise SystemExit(len(fails))
