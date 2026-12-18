"""test_twai_att4.py - ATT4: leftovers of the Attila port (data folder never in the game folder, scriptcheck entry
file, game name in the packlocal message), the locally built pack and the unit data built from the Attila setup.
The pack and unit checks are skipped (counted as PASS) when the generated files do not exist on this PC."""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import glob
import json
import os
import shutil
import sys
import tempfile

import twai_game as GM
import twai_paths as P
import twai_scriptcheck as SC

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MOD = os.path.join(ROOT, "twai_mod")
sys.path.insert(0, os.path.join(MOD, "start"))
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


# 1-5 data folder
old = os.environ.pop("TWAI_DATA", None)
fakegame = tempfile.mkdtemp(prefix="twai_att4_")
try:
    mod_data = os.path.normpath(os.path.join(P.CODE_DIR, os.pardir, "data"))
    check("data_dir uses twai_mod\\data when the folder exists, even without twai_karten",
          os.path.isdir(mod_data) and os.path.normpath(P.data_dir(fakegame)) == mod_data, P.data_dir(fakegame))
    check("data_dir is not below the game folder", not P.data_dir(fakegame).startswith(fakegame), P.data_dir(fakegame))
    os.environ["TWAI_DATA"] = os.path.join(fakegame, "envdata")
    check("TWAI_DATA still wins", P.data_dir(fakegame) == os.path.join(fakegame, "envdata"), P.data_dir(fakegame))
    del os.environ["TWAI_DATA"]
    check("data_path of a new file (write) lands in the mod data folder",
          os.path.normpath(os.path.dirname(P.data_path(fakegame, "twai_unitsets.json", write=True))) == mod_data)
    kp = P.data_path(fakegame, "twai_karten")
    check("twai_karten path is in the mod data folder (built there by the installer, missing: consumers degrade)",
          os.path.normpath(os.path.dirname(kp)) == mod_data, kp)
finally:
    if old is not None:
        os.environ["TWAI_DATA"] = old
    shutil.rmtree(fakegame, ignore_errors=True)

# 6-7 autobuild out folder
import twai_autobuild as AB  # noqa: E402
c = AB.config(P.game_dir() or os.path.join(tempfile.gettempdir(), "nogame"))
check("autobuild writes into twai_mod\\data (config out)", os.path.normpath(c["out"]) == mod_data, c["out"])
check("autobuild dump folder is not in the game folder",
      not (P.game_dir() and os.path.normcase(c["dump"]).startswith(os.path.normcase(P.game_dir()))), c["dump"])

# 8-9 scriptcheck
check("scriptcheck ENTRY_FILES has Attila's campaigns\\main_attila\\scripting.lua",
      "campaigns\\main_attila\\scripting.lua" in SC.ENTRY_FILES)
sw = SC.use_pack([("movies.pack", "m"), (GM.PACK_NAME, "old"), ("data.pack", "d")], "x.pack")
check("scriptcheck swaps the game module's pack name", sw[1][0] == GM.PACK_NAME and len(sw) == 3, sw)

# 10-11 packlocal message
import twai_packlocal as PL  # noqa: E402
src = open(os.path.join(MOD, "start", "twai_packlocal.py"), encoding="utf-8").read()
check("packlocal has no hard-coded 'Rome 2' in code lines",
      not [ln for ln in src.splitlines() if "Rome 2" in ln and not ln.lstrip().startswith("#")
           and '"""' not in ln], [ln for ln in src.splitlines() if "Rome 2" in ln][:2])
check("packlocal uses the game module name", "GM.GAME_NAME" in src and GM.GAME_NAME == "Total War: Attila")

# 12-15 locally built pack
pk = os.path.join(MOD, "pack", "local", GM.PACK_NAME)
if os.path.isfile(pk):
    import twai_packbuild as PB
    t, ents = PB.read_pack(pk)
    names = [n for n, _b in ents]
    d = dict(ents)
    with open(pk, "rb") as f:
        head = f.read(4)
    check("local pack has the PFH4 header and type 3", head == b"PFH4" and t == 3, (head, t))
    need = ["lua_scripts\\twai_boot.lua", "lua_scripts\\twai_campaign3.lua", "lua_scripts\\twai_keys.lua",
            "twai\\twai_battle4f.lua", "lua_scripts\\campaign_script_header.lua", "lua_scripts\\all_scripted.lua"]
    check("local pack carries the TWAI entry files", all(n in names for n in need), names)
    a = d["lua_scripts\\all_scripted.lua"].decode("utf-8", "replace")
    check("all_scripted.lua is Attila's get_events() file plus the TWAI line",
          "get_events()" in a and "export_missions" not in a and a.rstrip().endswith('pcall(require, "data.lua_scripts.twai_boot")'))
    check("check_pack (luacheck of every Lua) passes", PB.check_pack(pk, personal=False) == [])
else:
    for n in range(4):
        check("local pack not built here: skipped", True)

# 16-20 unit data
ut = sorted(glob.glob(os.path.join(MOD, "data", "twai_units_auto_*.json")))
if ut:
    import twai_tactics as T
    with open(ut[-1], encoding="utf-8") as f:
        data = json.load(f)
    db = T.UnitDB(path=ut[-1])
    check("Attila unit json: thousands of units, all with a class", len(data) > 3000 and all(v.get("class") for v in data.values()), len(data))
    cl = {v["class"] for v in data.values()}
    check("classes pike, cavalry, missile, elephant, siege exist", {"inf_pik", "cav_shk", "cav_mis", "inf_mis", "elph", "art_siege"} <= cl, cl)
    check("tac.db.get: Alani Horse Archers are missile cavalry with a missile weapon",
          db.get("att_alan_alani_horse_archers").get("class") == "cav_mis" and db.get("att_alan_alani_horse_archers").get("missile"))
    check("tac.db.get: Desert Pikes are inf_pik with spear", db.get("att_des_es_desert_pikes").get("class") == "inf_pik"
          and db.get("att_des_es_desert_pikes").get("spear"))
    sh = ut[-1].replace("twai_units_", "twai_ships_")
    with open(sh, encoding="utf-8") as f:
        ships = json.load(f)
    check("ships file: ships present, naval_fire_junctions missing is handled (empty fire table)",
          len(ships["ships"]) > 100 and ships["fire"] == {} and all(k in data for k in ships["ships"]), len(ships["ships"]))
else:
    for n in range(5):
        check("unit data not built here: skipped", True)

# PNG2: the mod manager picture is put next to the pack at every start (missing or outdated), not only by the installer
import twai_packlocal as PL   # noqa: E402
import twai_install as TI     # noqa: E402
tmpg = tempfile.mkdtemp(prefix="twai_png2_")
try:
    os.makedirs(os.path.join(tmpg, "data"))
    msgs = []
    r1 = PL.ensure_png(tmpg, say=msgs.append)
    dst = os.path.join(tmpg, "data", GM.PACK_PNG)
    check("PNG2: start copies a missing picture next to the pack", r1 == "copied" and os.path.isfile(dst)
          and any("PNG2:" in m for m in msgs), (r1, msgs))
    with open(dst, "wb") as f:
        f.write(b"old picture")
    check("PNG2: start replaces an outdated picture", PL.ensure_png(tmpg, say=msgs.append) == "updated"
          and open(dst, "rb").read() == open(TI.png_sources()[0], "rb").read())
    n = len(msgs)
    check("PNG2: an equal picture stays, no message", PL.ensure_png(tmpg, say=msgs.append) == "present" and len(msgs) == n)
    check("PNG2: no game folder gives no error", PL.ensure_png(None, say=msgs.append) == "no game")
finally:
    shutil.rmtree(tmpg, ignore_errors=True)

if fails:
    print("RESULT att4: %d FAILED: %s" % (len(fails), "; ".join(fails)))
    raise SystemExit(len(fails))
print("RESULT att4: OK (0 errors)")
