# -*- coding: utf-8 -*-
"""twai_paths.py - where the game folder and the data that only Python needs are (2026-11-05 night, game folder 2026-11-12).

Game folder (game_dir): environment variable TWAI_GAME, else "game_dir" in config.json, else auto-detect (Steam default
folder and the Steam library folders from libraryfolders.vdf), else None. A game folder contains the game exe (twai_game.GAME_EXE) or data\\data.pack.
config.json is looked up at: environment variable TWAI_CONFIG, <code folder>\\..\\config.json, <code folder>\\config.json.
A missing config.json is fine. Example: {"game_dir": "D:\\\\Games\\\\Steam\\\\steamapps\\\\common\\\\Total War Attila"}

Data folder: the folder in the environment variable TWAI_DATA, else <code folder>\\..\\data if it holds twai_karten
(layout twai_mod\\code + twai_mod\\data), else <game folder>\\twai\\data (old layout). It holds
  twai_maps\\, twai_karten\\, twai_karten.zip, twai_packdump\\, twai_packindex*.txt, twai_units.json, twai_abilities.json,
  twai_general_effects.json, twai_map_calib.json, twai_map_box.json.
Everything the game (Lua) has to reach, the logs and the interface files (twai_state.txt, twai_orders.txt, twai_fight.txt,
twai_prebattle.txt, twai_stadt_ziele.txt, the on/off marker files, twai_log.txt, ...) stay in the game folder.

Fallback so that nothing breaks while the folders are moved by hand: a name is looked up in the data folder first and then
in the game folder; for writing the data folder is used as soon as it exists. Without a data folder everything stays
in the game folder as before.
"""
import json
import os
import re
import sys

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
STEAM_DEFAULT = r"C:\Program Files (x86)\Steam"
try:
    import twai_game as GM   # ATT2: the one place for game names
except ImportError:          # imported from a folder where the code folder is not on sys.path
    if CODE_DIR not in sys.path:
        sys.path.insert(0, CODE_DIR)
    import twai_game as GM
GAME_SUBDIR = os.path.join("steamapps", "common", GM.GAME_SUBDIR)


def is_game_dir(d):
    """True if d looks like the game folder (ATT2: Total War: Attila): Attila.exe or data\\data.pack inside, and no Rome2.exe
    (a Rome II folder is not accepted for Attila). PACK2 fix 09.12. (player report: game
    on D:, a leftover "Total War Rome II" folder on C: with only a data folder was taken): a bare data folder is no
    longer enough."""
    if not d or os.path.isfile(os.path.join(d, "Rome2.exe")):
        return False
    return os.path.isfile(os.path.join(d, GM.GAME_EXE)) or os.path.isfile(os.path.join(d, "data", "data.pack"))


def config_path():
    """Path of config.json: TWAI_CONFIG, then <code>\\..\\config.json, then <code>\\config.json. None if none exists."""
    env = os.environ.get("TWAI_CONFIG")
    if env:
        return env
    for p in (os.path.join(CODE_DIR, os.pardir, "config.json"), os.path.join(CODE_DIR, "config.json")):
        p = os.path.normpath(p)
        if os.path.isfile(p):
            return p
    return None


def load_config():
    """Content of config.json as a dict. Missing or broken file: empty dict."""
    p = config_path()
    if not p or not os.path.isfile(p):
        return {}
    try:
        with open(p, encoding="utf-8-sig") as f:
            c = json.load(f)
    except (OSError, ValueError):
        return {}
    return c if isinstance(c, dict) else {}


def steam_libraries(steam=None):
    """Steam folder plus the library folders listed in <steam>\\steamapps\\libraryfolders.vdf."""
    steam = steam or STEAM_DEFAULT
    libs = [steam]
    try:
        with open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return libs
    seen = {os.path.normcase(os.path.normpath(steam))}
    for m in re.finditer(r'"path"\s+"([^"]+)"', text):
        p = m.group(1).replace("\\\\", "\\")
        k = os.path.normcase(os.path.normpath(p))
        if k not in seen:
            seen.add(k)
            libs.append(p)
    return libs


def find_game(steam=None):
    """Game folder (twai_game.GAME_SUBDIR) in the Steam folder or one of its libraries, None if not found."""
    for lib in steam_libraries(steam):
        d = os.path.join(lib, GAME_SUBDIR)
        if is_game_dir(d):
            return d
    return None


def game_dir():
    """Game folder: TWAI_GAME (taken as given), then config.json "game_dir" (if it is a game folder), then auto-detect.
    None if nothing is found."""
    env = os.environ.get("TWAI_GAME")
    if env:
        return env
    c = load_config().get("game_dir")
    if isinstance(c, str) and is_game_dir(c):
        return c
    return find_game()


XDIR1_SUB = ("The Creative Assembly", GM.APPDATA_SUB, "twai")   # XDIR1: exchange folder under %APPDATA%


def exchange_dir():
    """XDIR1: the exchange folder that twai_dir.txt names (used when the game program does not run from the game folder). None without
    APPDATA."""
    a = os.environ.get("APPDATA")
    return os.path.join(a, *XDIR1_SUB) if a else None


def game_root(d):
    """XDIR1: the game folder behind a folder TWAI got with --dir. The exchange folder maps to game_dir();
    any other folder is returned as it is."""
    x = exchange_dir()
    if d and x and os.path.normcase(os.path.normpath(os.path.abspath(d))) == os.path.normcase(os.path.normpath(x)):
        return game_dir() or d
    return d


USED_MODS_NAME = "used_mods.txt"


def _used_mods64():
    """ATT64: relative path (under the game folder) of the mod list of the second game build, "" when the game has none
    (twai_game.USED_MODS64; Rome II has no twai_game.py)."""
    try:
        import twai_game as G
    except ImportError:
        return ""
    if not getattr(G, "ATT64_ON", True):   # ATT64 switch off: the 32-bit list only
        return ""
    return getattr(G, "USED_MODS64", "") or ""


def _used_modsee():
    """ATTEE: relative path (under the game folder) of the mod list of the attila_ee build, "" when the game has none or the
    switch ATTEE_ON is off."""
    try:
        import twai_game as G
    except ImportError:
        return ""
    if not getattr(G, "ATTEE_ON", True):
        return ""
    return getattr(G, "USED_MODSEE", "") or ""


def used_mods_path(game):
    """ATT64, ATTEE: the active mod list of the game folder: the newest of <game>\\used_mods.txt (main launcher) and the lists
    of the second builds (USED_MODS64, USED_MODSEE), the plain used_mods.txt path when neither exists or there is no
    second-build list. On equal times the earlier one of that order wins."""
    p32 = os.path.join(game, USED_MODS_NAME)
    cands = [os.path.join(game, rel) for rel in (_used_mods64(), _used_modsee()) if rel]
    if not cands:
        return p32
    best, best_t = p32, None
    try:
        if os.path.isfile(p32):
            best_t = os.path.getmtime(p32)
        for p in cands:
            if os.path.isfile(p):
                t = os.path.getmtime(p)
                if best_t is None or t > best_t:
                    best, best_t = p, t
    except OSError:
        return p32
    return best


def mod_list_text(path):
    """ATTEE: the text of a mod list in the format the readers expect (lines like  mod "name.pack";  and
    add_working_directory "dir";). Besides that format it accepts plain pack names, one per line (optionally quoted, with
    a trailing ;, with or without a folder in front: the folder becomes a working directory). Blank lines and comment lines
    (#, // or --) are dropped; other lines are ignored. UTF-8 with or without a BOM. Raises OSError like open()."""
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        raw = f.read()
    out = []
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", "//", "--")):
            continue
        if re.search(r'(?:^|;)\s*(?:mod|add_working_directory)\s+"', s):   # the vanilla format: kept as it is
            out.append(s)
            continue
        s = re.sub(r"^mod\s+", "", s, flags=re.I).strip().rstrip(";").strip().strip('"').strip()
        if not s.lower().endswith(".pack"):
            continue
        i = max(s.rfind("\\"), s.rfind("/"))
        d, base = (s[:i], s[i + 1:]) if i >= 0 else ("", s)
        if d:
            out.append('add_working_directory "%s";' % d)
        out.append('mod "%s";' % base)
    return "\n".join(out) + "\n"


def data_dir(game_dir):
    env = os.environ.get("TWAI_DATA")
    if env:
        return env
    future = os.path.normpath(os.path.join(CODE_DIR, os.pardir, "data"))
    if os.path.isdir(future):   # ATT4: the twai_mod layout is used even without twai_karten (never write into the game)
        return future
    return os.path.join(game_dir, "twai", "data")


def data_path(game_dir, name, write=False):
    """Path of a data file or folder. Existing in the data folder first, then in the game folder; new things go to the
    data folder if it exists, otherwise to the game folder."""
    d = data_dir(game_dir)
    if os.path.isdir(d):
        p = os.path.join(d, name)
        if write or os.path.exists(p) or not os.path.exists(os.path.join(game_dir, name)):
            return p
    return os.path.join(game_dir, name)


def game_of(path):
    """Game folder from the path of a file in twai_maps (two folders up; in <game>\\twai\\data four up). In the mod data
    folder (<code>\\..\\data, or any twai_mod\\data) the game folder is not above it: game_dir() is used there."""
    d = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    if os.path.basename(d).lower() == "data":
        parent = os.path.dirname(d)
        mod_data = os.path.normcase(os.path.normpath(os.path.join(CODE_DIR, os.pardir, "data")))
        if os.path.normcase(d) == mod_data or os.path.basename(parent).lower() == "twai_mod":
            g = game_dir()                         # twai_mod\\data\\twai_maps\\x.png
            if g:
                return g
        d = os.path.dirname(parent)                # <game>\\twai\\data\\twai_maps\\x.png (not with TWAI_DATA: pass the game folder)
    return d


LONG_PATH_MIN = 240   # PACK2 fix 08.12.: from this length a Windows path gets the long-path prefix
BACKSLASH = chr(92)
LONG_PREFIX = 2 * BACKSLASH + "?" + BACKSLASH   # the Windows long-path prefix (two backslashes, '?', one backslash)


def long_path(path, force=False):
    """PACK2 fix 08.12.: a Windows path over LONG_PATH_MIN characters (or any with force) as an absolute path with the
    long-path prefix, so it can pass the 260-character limit (some db table names in the dump are that long). Other
    systems and short paths are returned unchanged. Never use the result as a glob pattern (the prefix holds a '?')."""
    if os.name != "nt" or not path or str(path).startswith(LONG_PREFIX):
        return path
    p = os.path.abspath(path)
    if not force and len(p) <= LONG_PATH_MIN:
        return path
    if p.startswith(2 * BACKSLASH):   # network share \\server\share
        return LONG_PREFIX + "UNC" + BACKSLASH + p[2:]
    return LONG_PREFIX + p
