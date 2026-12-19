"""test_twai_attee.py - ATTEE: TWAI with a third build of the game (attila_ee): twai_att64.py (builds, names, list, launch with
its argument, remembered answers), twai_paths.mod_list_text and used_mods_path (both mod list formats, newest list wins),
the readers of the list, the uninstaller's game_running, twai_xdir.inside_game, the starter. Temp folders only: nothing is
written into a game folder. Start: python twai_dev\\tests\\test_twai_attee.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout

import twai_att64 as A
import twai_autobuild as AB
import twai_paths as P
import twai_unitset as US
import twai_units_build as UB
import twai_xdir as X

CODE = os.path.dirname(os.path.abspath(P.__file__))
START = os.path.join(os.path.dirname(CODE), "start")
sys.path.insert(0, START)
import twai_uninstall as U  # noqa: E402

fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def same(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def put(path, text="x", mtime=None, raw=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if raw is not None:
        with open(path, "wb") as f:
            f.write(raw)
    else:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    if mtime is not None:
        os.utime(path, (mtime, mtime))


class Fake:   # a twai_game.py with both second-build entries
    PROCESS = "Attila"
    GAME64_EXE = r"attila64\attila64.exe"
    PROCESS64 = "attila64"
    USED_MODS64 = r"attila64\mod_list.txt"
    ATT64_ON = True
    GAMEEE_EXE = r"attila_ee\ATTILA_EE.exe"
    GAMEEE_ARGS = ("--no-launcher",)
    PROCESSEE = "ATTILA_EE"
    USED_MODSEE = r"attila_ee\profiles\default\mods.script.txt"
    ATTEE_ON = True


class OldFake:   # a twai_game.py from before ATTEE: only attila64
    PROCESS = "Attila"
    GAME64_EXE = r"attila64\attila64.exe"
    PROCESS64 = "attila64"
    USED_MODS64 = r"attila64\mod_list.txt"
    ATT64_ON = True


real_gm = A.GM
real_um64, real_umee = P._used_mods64, P._used_modsee
tmp = tempfile.mkdtemp(prefix="twai_attee_")
game = os.path.join(tmp, "game")
e64 = os.path.join(game, "attila64", "attila64.exe")
eee = os.path.join(game, "attila_ee", "ATTILA_EE.exe")
cfg = os.path.join(tmp, "config.json")
A.config_file = lambda: cfg   # the CLI checks below must never read or write the real config.json
put(os.path.join(game, "Attila.exe"))
now = time.time()


def st(**kw):
    return dict(A.states(game, path=cfg, **kw))


# 01-05 builds, names, list, launch
A.GM = Fake
check("01 builds: attila64 then attila_ee with their config keys and the start argument",
      [(b["id"], b["key"], b["args"]) for b in A.builds()] == [("attila64", "use64", []), ("attila_ee", "useee", ["--no-launcher"])],
      A.builds())
check("02 process names: the game, attila64 and ATTILA_EE; an older twai_game (attila64 only) and Rome II are unchanged",
      A.process_names() == ["Attila", "attila64", "ATTILA_EE"] and not (setattr(A, "GM", OldFake) or 0)
      and A.process_names() == ["Attila", "attila64"] and [b["id"] for b in A.builds()] == ["attila64"]
      and not (setattr(A, "GM", None) or 0) and A.process_names() == ["Rome2"] and A.builds() == [])
A.GM = Fake
check("03 no exe at all: both none, no launch", st() == {"attila64": "none", "attila_ee": "none"}
      and A.launch_spec(game, "attila_ee") is None and A.launch_spec(game) is None)
put(e64)
check("04 only attila64 there (old behaviour): attila64 asks, attila_ee none; its launch has no argument",
      st() == {"attila64": "ask", "attila_ee": "none"} and A.launch_args() == [] and same(A.launch_spec(game)[0], e64))
os.remove(e64)
put(eee)
spec = A.launch_spec(game, "attila_ee")
check("05 only attila_ee there: it asks; exe, working folder = its own folder, argument --no-launcher",
      st() == {"attila64": "none", "attila_ee": "ask"} and spec is not None and same(spec[0], eee)
      and same(spec[1], os.path.dirname(eee)) and A.launch_args("attila_ee") == ["--no-launcher"])
buf = io.StringIO()
with redirect_stdout(buf):
    A.main(["launch", "--game", game, "--build", "attila_ee"])
    A.main(["list", "--game", game])
lines = buf.getvalue().splitlines()
check("06 CLI launch prints exe, folder, then the argument; list prints one line per build",
      len(lines) == 5 and same(lines[0], eee) and same(lines[1], os.path.dirname(eee)) and lines[2] == "--no-launcher"
      and lines[3:] == ["attila64 none", "attila_ee ask"], lines)
buf = io.StringIO()
put(e64)
with redirect_stdout(buf):
    A.main(["launch", "--game", game])
check("07 CLI launch without --build is attila64: two lines, no argument", len(buf.getvalue().splitlines()) == 2
      and same(buf.getvalue().splitlines()[0], e64))

# 08-11 remembered answers
put(cfg, json.dumps({"game_dir": "D:/g", "use64": "no"}))
check("08 an old config.json with only use64 still counts for attila64; attila_ee has no answer yet: asks",
      st() == {"attila64": "no", "attila_ee": "ask"})
check("09 remember for attila_ee writes useee next to use64 and the other keys; a wrong value is refused",
      A.remember("yes", cfg, "attila_ee") and not A.remember("maybe", cfg, "attila_ee")
      and json.load(open(cfg, encoding="utf-8")) == {"game_dir": "D:/g", "use64": "no", "useee": "yes"}
      and st() == {"attila64": "no", "attila_ee": "yes"})
check("10 --ask asks again for every build that is there", st(ask=True) == {"attila64": "ask", "attila_ee": "ask"})
os.remove(eee)
d = json.load(open(cfg, encoding="utf-8"))
check("11 attila_ee exe gone: none, only its kept answer is dropped (use64 stays); it asks again when the exe returns",
      st() == {"attila64": "no", "attila_ee": "none"} and "useee" not in json.load(open(cfg, encoding="utf-8"))
      and json.load(open(cfg, encoding="utf-8")).get("use64") == "no" and d["useee"] == "yes" and (put(eee) or True)
      and st()["attila_ee"] == "ask")

# 12-13 switches
Fake.ATTEE_ON = False
check("12 switch ATTEE_ON off: no attila_ee process, no entry, no launch, choice none",
      A.process_names() == ["Attila", "attila64"] and set(st()) == {"attila64"} and A.launch_spec(game, "attila_ee") is None
      and A.choice(game, path=cfg, bid="attila_ee") == "none")
Fake.ATTEE_ON = True
Fake.ATT64_ON = False
check("13 switch ATT64_ON off: attila_ee still offered, attila64 not",
      A.process_names() == ["Attila", "ATTILA_EE"] and set(st()) == {"attila_ee"} and A.exe64(game) is None)
Fake.ATT64_ON = True

# 14-17 mod list formats
g2 = os.path.join(tmp, "game2")
vanilla = os.path.join(g2, "vanilla.txt")
put(vanilla, 'add_working_directory "C:/w/1";\nmod "a.pack";\nmod "b.pack";\n')
plain = os.path.join(g2, "plain.txt")
put(plain, raw=b'\xef\xbb\xbf# my mods\r\n\r\nfirst.pack\r\n"second.pack";\r\n// off\r\nthird.PACK;\r\nnot a pack\r\nmod fourth.pack;\r\n'
    b'C:\\Mods\\Sub dir\\fifth.pack\r\nD:/w/sixth.pack\r\n')
check("14 mod_list_text: the vanilla format passes unchanged",
      P.mod_list_text(vanilla).splitlines() == ['add_working_directory "C:/w/1";', 'mod "a.pack";', 'mod "b.pack";'])
txt = P.mod_list_text(plain)
mods = UB.re.findall(r'(?:^|;)\s*mod\s+"([^"]+)"', txt, UB.re.M)
check("15 plain names, one per line: quotes, ;, a BOM, CRLF, upper case .PACK and 'mod name.pack' are read in order; comments, blank lines and "
      "other text are ignored",
      mods == ["first.pack", "second.pack", "third.PACK", "fourth.pack", "fifth.pack", "sixth.pack"], mods)
check("16 plain names with a folder: the folder becomes a working directory; the readers agree (autobuild, units_build)",
      AB.working_dirs(plain) == ["C:\\Mods\\Sub dir", "D:/w"] and UB.read_used_mods(plain) == mods
      and UB.read_used_mods(vanilla) == ["a.pack", "b.pack"] and AB.working_dirs(vanilla) == ["C:/w/1"], AB.working_dirs(plain))
try:
    P.mod_list_text(os.path.join(g2, "missing.txt"))
    missing = False
except OSError:
    missing = True
check("17 a missing list raises OSError (the readers answer None / [] as before)", missing and AB.working_dirs(os.path.join(g2, "missing.txt")) == [])

# 18-21 newest list, reader
P._used_mods64 = lambda: Fake.USED_MODS64
P._used_modsee = lambda: Fake.USED_MODSEE
g3 = os.path.join(tmp, "game3")
p32 = os.path.join(g3, "used_mods.txt")
p64 = os.path.join(g3, "attila64", "mod_list.txt")
pee = os.path.join(g3, "attila_ee", "profiles", "default", "mods.script.txt")
check("18 no list at all: the plain used_mods.txt path", same(P.used_mods_path(g3), p32))
put(p32, 'mod "main.pack";\n', mtime=now - 100)
put(pee, "ee_one.pack\nee_two.pack\n", mtime=now)
check("19 only attila_ee's list is newer: it wins and unitset reads the plain names",
      same(P.used_mods_path(g3), pee) and US.read_used_mods(g3) == ["ee_one.pack", "ee_two.pack"], US.read_used_mods(g3))
put(p64, 'mod "other_one.pack";\n', mtime=now + 10)
check("20 three lists: the newest wins (attila64 here); then used_mods.txt newest wins again",
      same(P.used_mods_path(g3), p64) and not os.utime(p32, (now + 50, now + 50)) and same(P.used_mods_path(g3), p32)
      and US.read_used_mods(g3) == ["main.pack"])
P._used_modsee = lambda: ""
os.utime(p32, (now - 100, now - 100))
check("21 attila_ee's list is ignored when the switch is off", same(P.used_mods_path(g3), p64))
P._used_mods64, P._used_modsee = real_um64, real_umee

# 22-25 uninstaller, xdir, starter
def fake_run(argv, **kw):
    name = argv[2].split(" ", 2)[2]

    class R:
        stdout = ('"%s","1234","Console","1","1 K"\n' % name) if name.lower() == fake_run.alive.lower() else "INFO: none\n"
    return R


fake_run.alive = "ATTILA_EE.exe"
check("22 uninstaller game_running: the ATTILA_EE process counts (Attila); nothing running is False",
      "ATTILA_EE.exe" in U.GAME_EXES and U.game_running(run=fake_run) is True
      and not setattr(fake_run, "alive", "nothing.exe") and U.game_running(run=fake_run) is False)
g4 = os.path.join(tmp, "game4")
for f in (os.path.join("attila_ee", "ATTILA_EE.exe"), os.path.join("attila_ee", "twai_log.txt"),
          os.path.join("attila_ee", "profiles", "default", "mods.script.txt"), "twai_log.txt"):
    put(os.path.join(g4, f))
root4 = os.path.join(tmp, "TWAI_x")
os.makedirs(os.path.join(root4, "twai_mod"))
items, notes = U.collect(root4, g4, None, None)
check("23 uninstaller never lists anything in the attila_ee folder",
      not any(U.inside(p, os.path.join(g4, "attila_ee")) for p, _ in items) and any(p.endswith("twai_log.txt") for p, _ in items), items)
_g, _x = tempfile.mkdtemp(), tempfile.mkdtemp()
os.makedirs(os.path.join(_g, "attila_ee"))
ee_exe = os.path.join(_g, "attila_ee", "ATTILA_EE.exe")
check("24 slow boot: a program inside <game>\\attila_ee counts as inside the game and falls back to the game folder",
      X.inside_game(ee_exe, _g) and X.pick(_g, ee_exe, xdir=_x, on=True, since=time.time() + 3600, wait=0) == _g)
ps1 = os.path.join(START, "twai_start3.ps1")
try:
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile($env:TWAI_PS1,[ref]$t,[ref]$e);"
                        " 'errors: ' + @($e).Count"], capture_output=True, text=True, timeout=120, env=dict(os.environ, TWAI_PS1=ps1))
    out = (r.stdout or "").strip()
except (OSError, subprocess.SubprocessError):
    out = "no powershell"
with open(ps1, encoding="utf-8", errors="replace") as f:
    sc = f.read()
check("25 starter: parses clean; asks per build (list, --build, both prompts); first yes wins; passes the start arguments",
      (out == "no powershell" or out.endswith("errors: 0")) and "att64 @la" in sc and "--build $bid" in sc and "--build $sel" in sc
      and "Second game build found (attila64). Start it? [Y/n]" in sc and "Another game build found ($bid). Start it? [Y/n]" in sc
      and "-ArgumentList @($spec[2..($spec.Count - 1)])" in sc, out)

import twai_autobuild as AB   # noqa: E402
_ms = os.path.join(tempfile.mkdtemp(), "mods.script.txt")
with open(_ms, "w", encoding="utf-8", newline="\n") as f:   # the real format, as the build writes it (LF, no BOM)
    f.write('add_working_directory "C:/Steam/steamapps/common/Total War Attila/attila_ee/packs/sharp_fonts";\n'
            'add_working_directory "C:/Steam/steamapps/workshop/content/325610/3293483560";\n'
            'mod "zz_attila_sharp_fonts_vanilla.pack";\nmod "mk1212_main.pack";\n')
check("26 real mods.script.txt: both mods read in load order; the build's own pack folder is no working folder (licence)",
      [m for m in __import__("re").findall(r'(?:^|;)\s*mod\s+"([^"]+)"', P.mod_list_text(_ms), __import__("re").M)]
      == ["zz_attila_sharp_fonts_vanilla.pack", "mk1212_main.pack"]
      and AB.working_dirs(_ms) == ["C:/Steam/steamapps/workshop/content/325610/3293483560"], AB.working_dirs(_ms))

print("\nRESULT: %d fail" % len(fails))
sys.exit(len(fails))
