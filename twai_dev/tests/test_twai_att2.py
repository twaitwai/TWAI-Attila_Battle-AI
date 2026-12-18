"""test_twai_att2.py - ATT2: the game module twai_mod/code/twai_game.py is the one place for the game names (Total War:
Attila). Checks: the constants, the CLI for start3.ps1, the game folder (config and auto-detect with both games installed:
Attila wins), the pack name in install, uninstall, packlocal, update, packbuild and release, uninstall touches only Attila
files, update with no release published, the prompt string, the memory readers off. Offline, temp folders only.
Start: python twai_dev\\tests\\test_twai_att2.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error

import twai_game as GM
import twai_paths as P

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CODE = os.path.join(ROOT, "twai_mod", "code")
sys.path.insert(0, os.path.join(ROOT, "twai_mod", "start"))
import twai_install as TI      # noqa: E402
import twai_packlocal as PL    # noqa: E402
import twai_uninstall as U     # noqa: E402
import twai_update as UP       # noqa: E402
import twai_packbuild as PB    # noqa: E402
import twai_release as R       # noqa: E402

fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def put(path, text="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def cli(*args):
    r = subprocess.run([sys.executable, os.path.join(CODE, "twai_game.py")] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


# ---------------------------------------------------------------- 1. constants
check("01 game, name, folder, exe, process", GM.GAME == "attila" and GM.GAME_NAME == "Total War: Attila"
      and GM.GAME_SUBDIR == "Total War Attila" and GM.GAME_EXE == "Attila.exe" and GM.PROCESS == "Attila")
check("02 Steam app id 325610 and APPDATA folder Attila", GM.STEAM_APP_ID == 325610 and GM.APPDATA_SUB == "Attila")
check("03 pack, picture, _new and stem names", GM.PACK_NAME == "TWAI_Claude_Attila.pack"
      and GM.PACK_PNG == "TWAI_Claude_Attila.png" and GM.PACK_NEW == "TWAI_Claude_Attila_new.pack"
      and GM.PACK_STEM == "TWAI_Claude_Attila")
check("04 vanilla packs: data.pack only, no _rome2 suffix packs", GM.VANILLA_PACKS == ("data.pack",)
      and GM.BASE_DB_ORDER == ("data.pack",)
      and not any("rome2" in p for p in GM.WALL_PACKS + GM.FORT_PACKS + GM.STADT_PACKS + GM.SCRIPT_PACKS + GM.TECH_PACKS))
check("05 battle map folders main_attila_map", GM.CAMPAIGN_FOLDER == {"main_attila": "main_attila_map"}
      and GM.DEFENDER_FOLDER == "main_attila_map" and GM.DEFAULT_CAMPAIGN == "main_attila_map")
check("06 update repo and release top folder", GM.UPDATE_REPO == "twaitwai/TWAI-Attila_Battle-AI"
      and GM.RELEASE_TOP == "TWAI_Attila")
strs = [v for k, v in vars(GM).items() if k.isupper() and isinstance(v, str)]
check("07 no Rome II name in any string constant", not any("rome" in s.lower() or "214950" in s for s in strs), strs)

# ---------------------------------------------------------------- 2. CLI for start3.ps1
rc, out = cli("STEAM_APP_ID")
check("08 CLI: one value", rc == 0 and out == "325610", (rc, out))
rc, out = cli("MEMREAD_ON")
check("09 CLI: a bool prints 0 or 1", rc == 0 and out == "0", (rc, out))
rc, out = cli("VANILLA_PACKS")
check("10 CLI: a tuple prints one item per line", rc == 0 and out == "data.pack", (rc, out))
rc, out = cli("NO_SUCH_KEY")
check("11 CLI: unknown key prints nothing and exits 2", rc == 2 and out == "", (rc, out))

# ---------------------------------------------------------------- 3. game folder
tmp = tempfile.mkdtemp(prefix="att2_")
saved = {k: os.environ.get(k) for k in ("TWAI_GAME", "TWAI_CONFIG", "TWAI_DATA", "APPDATA")}
saved_steam = P.STEAM_DEFAULT
try:
    att = os.path.join(tmp, "a")
    rom = os.path.join(tmp, "r")
    put(os.path.join(att, GM.GAME_EXE))
    put(os.path.join(rom, "Rome2.exe"))
    put(os.path.join(rom, "data", "data.pack"))
    bare = os.path.join(tmp, "b")
    put(os.path.join(bare, "data", "data.pack"))
    check("12 is_game_dir: Attila.exe yes, bare data.pack yes, Rome2.exe folder no, empty/None no",
          P.is_game_dir(att) and P.is_game_dir(bare) and not P.is_game_dir(rom) and not P.is_game_dir(tmp)
          and not P.is_game_dir(None))
    check("13 GAME_SUBDIR and XDIR1_SUB come from the game module",
          P.GAME_SUBDIR == os.path.join("steamapps", "common", "Total War Attila")
          and P.XDIR1_SUB == ("The Creative Assembly", "Attila", "twai"))
    os.environ["APPDATA"] = os.path.join(tmp, "Roaming")
    check("14 exchange_dir under APPDATA\\The Creative Assembly\\Attila\\twai",
          P.exchange_dir() == os.path.join(tmp, "Roaming", "The Creative Assembly", "Attila", "twai"), P.exchange_dir())
    check("15 uninstall exchange_dir is the same folder", U.exchange_dir() == P.exchange_dir(), U.exchange_dir())

    # config.json game_dir
    os.environ.pop("TWAI_GAME", None)
    cfg = os.path.join(tmp, "config.json")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write('{"game_dir": %s}' % __import__("json").dumps(att))
    os.environ["TWAI_CONFIG"] = cfg
    P.STEAM_DEFAULT = os.path.join(tmp, "nosteam")
    check("16 config.json game_dir with Attila.exe is taken", P.game_dir() == att, P.game_dir())
    with open(cfg, "w", encoding="utf-8") as f:
        f.write('{"game_dir": %s}' % __import__("json").dumps(rom))
    check("17 config.json pointing at a Rome II folder is not taken (no game found)", P.game_dir() is None, P.game_dir())

    # auto-detect with both games installed in one Steam library
    steam = os.path.join(tmp, "Steam")
    r2 = os.path.join(steam, "steamapps", "common", "Total War Rome II")
    at = os.path.join(steam, "steamapps", "common", GM.GAME_SUBDIR)
    put(os.path.join(r2, "Rome2.exe"))
    put(os.path.join(r2, "data", "data.pack"))
    put(os.path.join(at, GM.GAME_EXE))
    put(os.path.join(at, "data", "data.pack"))
    os.environ["TWAI_CONFIG"] = os.path.join(tmp, "missing.json")
    P.STEAM_DEFAULT = steam
    check("18 both games installed, no config: auto-detect finds Attila", P.game_dir() == at, P.game_dir())
    shutil.rmtree(at)
    check("19 only Rome II installed: no game found (never the Rome II folder)", P.game_dir() is None, P.game_dir())
finally:
    P.STEAM_DEFAULT = saved_steam
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

# ---------------------------------------------------------------- 4. pack name everywhere
check("20 install, uninstall, packlocal, update, packbuild use the game module pack name",
      TI.PACK == U.PACK == PL.PACK == UP.PACK == PB.PACK_NAME == GM.PACK_NAME
      and TI.PNG == U.PNG == GM.PACK_PNG and PB.NEW_NAME == GM.PACK_NEW, (TI.PACK, U.PACK, PL.PACK, UP.PACK, PB.PACK_NAME))
check("21 release: zip top folder, pack and picture paths", R.TOP == GM.RELEASE_TOP == UP.TOP.rstrip("/")
      and R.PACK_DEST.endswith("/" + GM.PACK_NAME) and R.PACK_SRC.endswith("/" + GM.PACK_NEW)
      and R.PNG_REL.endswith("/" + GM.PACK_PNG) and PB.VANILLA_PACKS == GM.VANILLA_PACKS and UP.REPO == GM.UPDATE_REPO)
check("22 the mod manager picture is in twai_mod/pack", os.path.isfile(os.path.join(ROOT, "twai_mod", "pack", GM.PACK_PNG)))
check("23 uninstall tool: game process and name from the game module", U.GAME_EXE == GM.GAME_EXE)

with tempfile.TemporaryDirectory(prefix="att2_inst_") as t2:
    game = os.path.join(t2, "game")
    src = os.path.join(t2, "src.pack")
    put(src, "PACK")
    put(os.path.join(game, "data", "data.pack"))
    put(os.path.join(game, "data", "TWAI_Claude_Rome2.pack"), "ROME")
    res = TI.copy_pack(game, [src])
    check("24 install copies the pack under the Attila name and leaves a Rome II pack alone",
          res == "copied" and os.path.isfile(os.path.join(game, "data", GM.PACK_NAME))
          and open(os.path.join(game, "data", "TWAI_Claude_Rome2.pack")).read() == "ROME", res)

    # uninstall: only Attila files
    root = os.path.join(t2, "docs", "TWAI_Attila")
    put(os.path.join(root, "twai_mod", "code", "twai_paths.py"), "# fake\n")
    put(os.path.join(game, "data", GM.PACK_PNG))
    items, _notes = U.collect(root, game, None, None)
    names = [os.path.basename(p) for p, _w in items]
    check("25 uninstall lists the Attila pack and picture, never the Rome II pack or data.pack",
          GM.PACK_NAME in names and GM.PACK_PNG in names and "TWAI_Claude_Rome2.pack" not in names
          and "data.pack" not in names, names)

    # ---------------------------------------------------------------- 5. update with no release
    uroot = os.path.join(t2, "upd", GM.RELEASE_TOP)
    put(os.path.join(uroot, "twai_mod", "version.txt"), "0.1.0\n")
    put(os.path.join(uroot, "twai_mod", "code", "twai_tactics.py"), "# t\n")

    def snap():
        out = {}
        for d, _ds, fs in os.walk(uroot):
            for fn in fs:
                p = os.path.join(d, fn)
                out[p] = open(p, "rb").read()
        return out

    def run_update(fetch):
        lines, asked = [], []
        rc = UP.main(["--root", uroot, "--game", game], fetch=fetch, ask=lambda p: asked.append(p) or "y",
                     download_fn=lambda *a, **k: asked.append("download"), say=lines.append)
        return rc, lines, asked

    def not_found(url):
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

    before = snap()
    rc, lines, asked = run_update(not_found)
    check("26 update: repo answers 404: clear 'no release' message, exit 0, nothing asked, nothing changed",
          rc == 0 and lines == [UP.NO_RELEASE] and not asked and snap() == before and "Attila" in UP.NO_RELEASE,
          (rc, lines, asked))
    rc, lines, asked = run_update(lambda url: [])
    check("27 update: empty release list: same message, nothing changed",
          rc == 0 and lines == [UP.NO_RELEASE] and not asked and snap() == before, (rc, lines, asked))
    rc, lines, asked = run_update(lambda url: [{"tag_name": "v9.0.0", "draft": True}])
    check("28 update: only a draft release counts as no release", rc == 0 and lines == [UP.NO_RELEASE] and snap() == before,
          (rc, lines))

    def offline(url):
        raise OSError("offline")
    rc, lines, asked = run_update(offline)
    check("29 update: offline keeps the old 'skipped' line", rc == 0 and lines == [UP.SKIPPED] and snap() == before, lines)
    check("30 update API url points at the Attila repo", UP.API_URL == "https://api.github.com/repos/twaitwai/TWAI-Attila_Battle-AI/releases?per_page=10",
          UP.API_URL)

# ---------------------------------------------------------------- 6. prompts, memory readers
import twai_general as G1       # noqa: E402
import twai_general2 as G2      # noqa: E402
import twai_quickask as QA      # noqa: E402
import twai_startplan as SP     # noqa: E402
import twai_terrain as TE       # noqa: E402

check("31 prompt game string names Attila and MK1212, no Rome II",
      GM.PROMPT_GAME.startswith("Total War: Attila") and "Medieval Kingdoms 1212 AD" in GM.PROMPT_GAME
      and "Rome" not in GM.PROMPT_GAME)
check("32 the four Claude prompts use it and no longer say Rome II or Divide et Impera",
      all(GM.PROMPT_GAME in t and "Rome II" not in t and "Divide et Impera" not in t
          for t in (G1.INSTRUCTIONS, G2.INSTRUCTIONS, SP.INSTRUCTIONS, QA.SYSTEM_PROMPT)))
check("33 terrain prompts name the game and still format", "Total War: Attila" in TE.LOCATE_PROMPT.format(name="x.png", game=GM.GAME_NAME, w=1, h=1)
      and "Rome II" not in TE.LOCATE_PROMPT)
check("34 memory readers off: MEMREAD_ON False, fatmem finds the Attila exe", GM.MEMREAD_ON is False)
import twai_fatmem as FM        # noqa: E402
check("35 fatmem.find_pid default exe is the game exe", FM.find_pid.__defaults__ == (GM.GAME_EXE,), FM.find_pid.__defaults__)

ps1 = open(os.path.join(ROOT, "twai_mod", "start", "twai_start3.ps1"), encoding="utf-8").read()
check("36 start3.ps1: no Rome II name, app id and process come from the game module, admin reader only with MEMREAD_ON",
      "214950" not in ps1 and "Rome2" not in ps1 and "Total War Rome II" not in ps1 and "twai_game.py" in ps1
      and "$memRead -and" in ps1 and "$gameApp" in ps1 and "$procNames = @($gameProc)" in ps1 and "Get-Process -Name $procNames" in ps1)   # ATT64: the process list starts from PROCESS

shutil.rmtree(tmp, ignore_errors=True)
if fails:
    print("RESULT att2: %d FAILED: %s" % (len(fails), "; ".join(fails)))
    raise SystemExit(len(fails))
print("RESULT att2: OK (0 errors)")
