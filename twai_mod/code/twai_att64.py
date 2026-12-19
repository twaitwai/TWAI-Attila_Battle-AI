"""twai_att64.py - ATT64, ATTEE: TWAI with a second or third build of the game ("attila64" in <game>\\attila64, "attila_ee"
in <game>\\attila_ee).

Licence rule: those builds are closed source under their own licences. TWAI only starts the exe, waits for its process and
reads plain text it writes (the mod lists, see twai_paths.used_mods_path and twai_paths.mod_list_text). It never opens,
copies or loads their code or packs, and it never writes into their folders.

The starter (twai_start3.ps1) asks this module:
  names   --game G              the process names to wait for, one per line (the main game, and every build that is switched on)
  list    --game G [--ask]      one line "<id> <state>" per switched-on build: state none (exe not there, a kept answer is
                                dropped), ask (ask the player now), yes or no (remembered answer). Order: attila64, attila_ee
  remember --value yes|no [--build ID]   keeps the answer in twai_mod\\config.json ("use64" for attila64, "useee" for attila_ee)
  launch  --game G [--build ID] exe, working folder (= the exe's folder) and then the start arguments, one per line
                                (nothing when the build is not there). Default build: attila64
  choice  --game G [--ask] [--build ID]   the state of one build (as in list)
The starter asks per build that is there, in that order, and takes the first yes (a remembered yes is not asked again). The
answer is asked once. It is asked again with --ask, or after the build's exe was gone (the remembered answer is dropped).
Everything comes from twai_game.py (GAME64_EXE, PROCESS64, ATT64_ON; GAMEEE_EXE, GAMEEE_ARGS, PROCESSEE, ATTEE_ON); without
it (Rome II) the module offers nothing.
"""
import argparse
import json
import os
import sys

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
if CODE_DIR not in sys.path:
    sys.path.insert(0, CODE_DIR)
import twai_paths as P   # noqa: E402

try:
    import twai_game as GM   # noqa: E402
except ImportError:          # Rome II has no twai_game.py
    GM = None

KEY = "use64"            # config.json key of the attila64 answer (kept for old config files)
KEY_EE = "useee"         # config.json key of the attila_ee answer
FIRST = "attila64"       # build used when a command gets no --build


def _gv(name, default):
    return getattr(GM, name, default) if GM is not None else default


def builds():
    """The builds that are switched on and have an exe entry in twai_game.py, in asking order: dicts with id, key (config.json),
    exe (relative to the game folder), args (list), process (name without .exe)."""
    out = []
    if bool(_gv("ATT64_ON", True)) and _gv("GAME64_EXE", ""):
        out.append({"id": "attila64", "key": KEY, "exe": _gv("GAME64_EXE", ""), "args": [],
                    "process": _gv("PROCESS64", "")})
    if bool(_gv("ATTEE_ON", True)) and _gv("GAMEEE_EXE", ""):
        out.append({"id": "attila_ee", "key": KEY_EE, "exe": _gv("GAMEEE_EXE", ""),
                    "args": [str(x) for x in _gv("GAMEEE_ARGS", ())], "process": _gv("PROCESSEE", "")})
    return out


def build(bid=None):
    """The entry of build bid (default attila64) when it is switched on, else None."""
    bid = bid or FIRST
    for b in builds():
        if b["id"] == bid:
            return b
    return None


def enabled():
    """True when this game has an attila64 entry and the switch ATT64_ON is on."""
    return build(FIRST) is not None


def build_exe(b, game):
    """Path of the exe of build b in the game folder, None when the build is None, the game folder is unknown or the file is missing."""
    if not b or not game:
        return None
    p = os.path.join(game, b["exe"])
    return p if os.path.isfile(p) else None


def exe64(game):
    """Path of the attila64 exe in the game folder, None when the switch is off, the game has none or the file is missing."""
    return build_exe(build(FIRST), game)


def process_names():
    """Process names (without .exe) the starter waits for: the main game, plus every build that is switched on."""
    names = [_gv("PROCESS", "Rome2")]
    for b in builds():
        if b["process"]:
            names.append(b["process"])
    return names


def launch_spec(game, bid=None):
    """(exe, working folder) to start a build directly, as its desktop shortcut does; None when not available.
    The working folder is the folder of the exe. Default build: attila64 (see launch_args for the start arguments)."""
    exe = build_exe(build(bid), game)
    return (exe, os.path.dirname(exe)) if exe else None


def launch_args(bid=None):
    """Start arguments of a build (a list, empty for attila64)."""
    b = build(bid)
    return list(b["args"]) if b else []


def config_file():
    return P.config_path() or os.path.join(os.path.dirname(CODE_DIR), "config.json")


def _load(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(path, d):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=2)
        f.write("\n")


def _key(bid):
    b = build(bid)
    return b["key"] if b else (KEY_EE if bid == "attila_ee" else KEY)


def remember(value, path=None, bid=None):
    """Keeps the answer ("yes" or "no") of a build in config.json next to the other keys. Returns True when written."""
    if value not in ("yes", "no"):
        return False
    path = path or config_file()
    d = _load(path)
    d[_key(bid)] = value
    try:
        _save(path, d)
    except OSError:
        return False
    return True


def forget(path=None, bid=None):
    path = path or config_file()
    d = _load(path)
    k = _key(bid)
    if k in d:
        del d[k]
        try:
            _save(path, d)
        except OSError:
            pass


def choice(game, ask=False, path=None, bid=None):
    """none: nothing to offer. ask: ask the player (first time, or ask=True). yes / no: the remembered answer.
    A remembered answer is dropped when the build's exe is gone, so the question comes back when it returns."""
    path = path or config_file()
    b = build(bid)
    if not build_exe(b, game):
        if b and _key(bid) in _load(path):
            forget(path, bid)
        return "none"
    if ask:
        return "ask"
    v = _load(path).get(b["key"])
    return v if v in ("yes", "no") else "ask"


def states(game, ask=False, path=None):
    """[(build id, state)] of every build that is switched on, in asking order (state as in choice)."""
    return [(b["id"], choice(game, ask, path, b["id"])) for b in builds()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="ATT64, ATTEE: start a second build of the game")
    ap.add_argument("cmd", choices=("names", "choice", "list", "remember", "launch"))
    ap.add_argument("--game", default="")
    ap.add_argument("--ask", action="store_true")
    ap.add_argument("--value", default="")
    ap.add_argument("--build", default="")
    a = ap.parse_args(argv)
    if a.cmd == "names":
        print("\n".join(process_names()))
    elif a.cmd == "choice":
        print(choice(a.game, a.ask, bid=a.build or None))
    elif a.cmd == "list":
        for bid, st in states(a.game, a.ask):
            print("%s %s" % (bid, st))
    elif a.cmd == "remember":
        print("ok" if remember(a.value, bid=a.build or None) else "failed")
    else:
        s = launch_spec(a.game, a.build or None)
        if s:
            print(s[0])
            print(s[1])
            for x in launch_args(a.build or None):
                print(x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
