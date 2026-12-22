"""twai_allyrole.py - ALR1 (owner 22.12.): TWAI knows its side when the player fights as an ally.

Session 20261222_184131 (region Belz, fort battle): the player's faction joined the attacker as an ally, so it is neither the
attacker nor the defender of twai_prebattle.txt. The role stayed "unknown", the city map search (CFP1) needs a role and did
not start, and SO1 took the city for open ground: "field battle".

The bridge's line ai=<n> names the alliance TWAI leads: 1 is the attacker, 2 the defender. Checked on all sessions of both
games with a known role: 151 of 151 agree. fix() puts the main faction of the player's side into the player_faction line of the
file (the real one stays as player_faction_real), so every reader of the file gets the role. The file keeps its time: its age
decides whether it belongs to the battle. A known role is never changed. Log "ALR1:". Never raises.
"""
import os
import re

ALR1_ON = True
FILE = "twai_prebattle.txt"
STATE = "twai_state.txt"


def ai_side(game_dir):
    """1 (TWAI attacks), 2 (TWAI defends) or None, from the head of the bridge's state file."""
    try:
        with open(os.path.join(game_dir, STATE), "r", encoding="utf-8", errors="replace") as f:
            m = re.search(r"^ai=([12])\s*$", f.read(400), re.M)
    except OSError:
        return None
    return int(m.group(1)) if m else None


def fix(game_dir, st, log):
    """Called by the Commander before the battle type is read. True when the file was changed."""
    if not ALR1_ON or not st:
        return False
    try:
        p = os.path.join(game_dir, FILE)
        if not os.path.isfile(p):
            return False
        with open(p, "r", encoding="utf-8", errors="surrogateescape", newline="") as f:
            txt = f.read()
        kv = dict(x.rstrip("\r").split("=", 1) for x in txt.split("\n") if "=" in x)
        pl, att, dfn = (kv.get(k, "").strip() for k in ("player_faction", "attacker.faction", "defender.faction"))
        none = ("", "nil", "-")
        if pl in none or att in none or dfn in none or pl in (att, dfn):
            return False
        ai = ai_side(game_dir)
        if ai is None:
            return False
        lead = dfn if ai == 1 else att          # the player's side: the one TWAI does not lead
        new, n = re.subn(r"(?m)^player_faction=[^\r\n]*", lambda _m: "player_faction=%s\nplayer_faction_real=%s" % (lead, pl), txt, count=1)
        if n != 1:
            return False
        t = os.stat(p)
        with open(p + ".tmp", "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
            f.write(new)
        os.utime(p + ".tmp", (t.st_atime, t.st_mtime))
        os.replace(p + ".tmp", p)
        log("ALR1: the player (%s) fights as an ally of the %s %s: TWAI %s" % (
            pl, "defender" if ai == 1 else "attacker", lead, "attacks" if ai == 1 else "defends"))
        return True
    except Exception as ex:  # noqa
        log("ALR1: error: %r" % ex)
        return False
