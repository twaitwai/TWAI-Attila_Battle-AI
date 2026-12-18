"""test_twai_pbg1.py - PBG1 18.12. (owner crash report, Attila with MK1212: attacking a city killed the game after the
panel move_options, no "prebattle written" line). twai_campaign3.lua guards every risky prebattle step with the marker
twai_pb_trying.txt (a step that killed the game is off at the next load) and runs the ATTFIX2 key probe only when
twai_keyprobe_on.txt exists. Source checks plus the Lua syntax check. Start: python twai_dev\\tests\\test_twai_pbg1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import os
import re

import twai_luacheck as LC

MOD_CODE = os.path.dirname(os.path.abspath(__import__("twai_paths").__file__))
PATH = os.path.join(MOD_CODE, "twai_campaign3.lua")
SRC = open(PATH, encoding="utf-8", errors="replace").read()
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def body(name):
    m = re.search(r"\nlocal function %s\(.*?\n(.*?)\nend\r?\n" % name, SRC, re.S)
    return m.group(1) if m else ""


W = body("write_prebattle")
_err = LC.check(open(PATH, "rb").read())
check("the Lua syntax check passes", _err is None, _err)
check("key probe off by default", re.search(r"^local KEYPROBE_DEFAULT_ON = false", SRC, re.M) is not None)
check("the key probe runs only with twai_keyprobe_on.txt", 'pbg_file("twai_keyprobe_on.txt")' in SRC
      and "keyprobe_on()" in W)
check("a probe that is off says how to turn it on", "twai_keyprobe_on.txt turns it on" in W)
for step in ("battle_key", "pb_calls", "context_character", "player_faction"):
    check("step %s is guarded" % step, 'pbg_on("%s")' % step in W)
check("describe and probe per side are guarded", 'pbg_on("describe_" .. sd[1])' in W and 'pbg_on("probe_" .. sd[1])' in W)
check("probe_char is called only behind the guard", W.count("pcall(probe_char") == 1
      and W.index('pbg_on("probe_"') < W.index("pcall(probe_char"))
check("the marker is emptied before the prebattle file is written",
      'pbg_mark("")' in W and W.index('pbg_mark("")') < W.index('open("twai_prebattle.txt"'))
S = body("pbg_setup")
check("setup: a marker that is not empty turns that step off", 'twai_pb_" .. t .. "_bad.txt' in S and 'pbg_mark("")' in S)
check("setup: the step name is cleaned to a file name", '[^%w_]' in S)
O = body("pbg_on")
check("pbg_on: a _bad file keeps the step off", 'twai_pb_" .. step .. "_bad.txt' in O and "return false" in O)
check("pbg_on marks the step before it runs", "pbg_mark(step)" in O)
check("setup runs at load, before the version line", SRC.index("pbg_setup()   -- PBG1") < SRC.index("version 3g"))
check("AI vs AI battles never touch the marker", W.index("if not human_involved") < W.index("pbg_on("))
check("the version line names PBG1", "version 3g 2026-12-18 PBG1" in SRC)

print("RESULT pbg1: %d FAILED: %s" % (len(fails), "; ".join(fails)) if fails else "RESULT pbg1: OK (0 errors)")
raise SystemExit(len(fails))
