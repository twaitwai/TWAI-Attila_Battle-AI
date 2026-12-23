"""twai_cornered.py - CRN1 (owner 22.12., player report): an army that cannot retreat any more goes all in.

Player: a weak army he attacks for the second time after its retreat only waits and rearranges its lines under his artillery.
Owner: such an army is always wiped out when it loses the second battle, so it does not defend, it attacks, all in.
Field battles with TWAI as the defender only (no ambush). It is cornered when
  1. the campaign script saw the same defender at another place in the same turn (defender.retreated=true), or
  2. it is so weak that the campaign AI would have retreated if it could: defender / attacker strength under the ratio of
     the game's campaign AI (cai_variables RFB_*_YES_BELOW_RATIO_NO_SETT_RETREAT, the same in the game and in MK1212).
Then: posture attack from the first plan on and whatever a later plan says (Claude, F1), and the give-up profile says
"hold": nobody withdraws, the general included. Hooks: Commander.setup (setup), Tactician.default_plan by way of
twai_engineposture.posture, Tactician.update_phase (keep), twai_giveup.profile (cornered). State tac._crn1 (the reason).
Log "CRN1:". Never raises.
"""
import os

CRN1_ON = True
CRN1_RATIO = {1: 0.2, 0: 0.3, -1: 0.4, -2: 0.45, -3: 0.45}      # by model():difficulty_level(): easy, normal, hard, very hard, legendary
CRN1_RATIO_ANY = 0.2        # difficulty unknown: the lowest one
CRN1_FRESH_S = 1800         # as battle_kind: an older file is about another battle
FILE = "twai_prebattle.txt"


def reason(kv):
    """Text why the defender cannot retreat, or None."""
    if kv.get("defender.retreated") == "true":
        return "it already retreated in this turn"
    try:
        a, d = float(kv["pb.attacker_strength"]), float(kv["pb.defender_strength"])
    except (KeyError, ValueError):
        return None
    if a <= 0 or d <= 0:
        return None
    try:
        lim = CRN1_RATIO.get(int(float(kv.get("difficulty"))), CRN1_RATIO_ANY)
    except (TypeError, ValueError):
        lim = CRN1_RATIO_ANY
    if d / a < lim:
        return "strength ratio %.2f under %.2f, the campaign AI retreats there when it can" % (d / a, lim)
    return None


def setup(tac, game_dir, log):
    """Commander.setup, after tac.battle is set and before the give-up profile. True when the army is cornered."""
    tac._crn1 = None
    b = getattr(tac, "battle", None) or {}
    if not CRN1_ON or b.get("ai") != "defender" or b.get("kind") != "field":
        return False
    try:
        import time
        p = os.path.join(game_dir, FILE)
        if time.time() - os.path.getmtime(p) > CRN1_FRESH_S:
            return False
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            kv = dict(x.strip().split("=", 1) for x in f if "=" in x)
        why = reason(kv)
        if why is None:
            log("CRN1: the army can still retreat on the campaign map (retreated %s, strength %s against %s, difficulty %s)" % tuple(
                kv.get(k, "?") for k in ("defender.retreated", "pb.defender_strength", "pb.attacker_strength", "difficulty")))
            return False
        tac._crn1 = why
        b["text"] = b.get("text", "") + (" Your army cannot retreat any more on the campaign map, a defeat destroys it: "
                                         "attack with everything, nobody withdraws.")
        log("CRN1: the army is cornered (%s): it attacks, all in, no withdraw" % why)
        return True
    except Exception as ex:  # noqa
        log("CRN1: error: %r" % ex)
        return False


def cornered(tac):
    return bool(CRN1_ON and getattr(tac, "_crn1", None))


def keep(tac, st):
    """Top of update_phase: whoever set the posture to defend, a cornered army attacks."""
    if not cornered(tac) or not isinstance(tac.plan, dict) or tac.plan.get("posture") == "attack":
        return
    tac.plan["posture"] = "attack"
    tac.log("CRN1: the plan said defend, the cornered army attacks")
    if tac.phase == "hold":
        tac.set_phase("advance", st)
