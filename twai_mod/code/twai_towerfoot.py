"""twai_towerfoot.py - TFW1: the march of a follower to its docked tower (siege attack).

Owner game test 20261222_032826: A1.3 had the order up through the tower at wall piece 28116. 53 m before it the unit
turned, walked to the rear of the tower at 28079, which docked in the same seconds, and came back (75 s lost).
1. wall_only(): DG1 took the archers on the wall (centroid 76 m away, 78 m wide) for a melee and sent the march again
   every 2 s as a withdraw; the turn fell into these resends. A tower follower or TW1 walker on the ground whose contact
   enemies all stand on the wall starts no DG1 / DG1b record. One enemy on the ground among them: as before.
2. watch(): a follower that walks TFW1_AWAY_M away from its way up is logged once, with the docked towers around it.
   It settles what is not proven: does the game itself send a march to a walkway point through a newly docked tower
   (then a ground point behind the own tower first would help), or did the resends do it? Log only, no order changes.
Switches TFW1_ON (1) and TFW1_LOG_ON (2). State in the follow record (keys tfw*). Log prefix "TFW1:". Never raises."""
import math

TFW1_ON = True
TFW1_LOG_ON = True
TFW1_AWAY_M = 25.0    # chosen: this much further from the way up than its closest point: detour line
LBL = "TFW1: "


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def watch(sa, u, f, now):
    """One line for a follower that walks away from its way up: is it on the way to another docked tower?"""
    if not TFW1_LOG_ON or f.get("tfw_away"):
        return
    try:
        p = (u["x"], u["z"])
        d = _d(p, f["to"])
        oth = {k: _d(p, dk["to"]) for k, dk in sa.docked.items() if k != f["k"]}
        b = f.get("tfw_min")
        if b is None or d < b[0]:
            f["tfw_min"] = (d, now, oth)
        elif d - b[0] > TFW1_AWAY_M and u["id"] not in sa.last_up and not sa.climbing(u):
            f["tfw_away"] = True
            txt = ", ".join("%d docked %d s ago, %s > %.0f m away" % (
                k, now - sa.docked[k]["since"], "%.0f" % b[2][k] if k in b[2] else "?", v) for k, v in sorted(oth.items()))
            sa.tac.log(LBL + "%s walks away from its way up at wall piece %d: %.0f m, closest %.0f m %d s ago (%d s after "
                       "the start); at (%.0f, %.0f), width %.0f; other towers: %s" % (
                           u["id"], f["k"], d, b[0], now - b[1], b[1] - f["since"], p[0], p[1], u.get("width") or 0,
                           txt or "none"))
    except Exception as ex:  # noqa
        f["tfw_away"] = True
        _err(sa.tac, ex)


def on_wall(tac, e):
    """Enemy on the wall. tac.foe_on_wall alone misses the archers of this battle: the game gives them the height of the
    ground (711.7) while they stand on the walkway line. So a foot unit on the wall line counts too, but not in a gate."""
    import twai_tactics as T
    if e.get("kind") == "cav" or e.get("general"):
        return False
    if tac.elevated(e) is True:
        return True
    return tac.city.wall_dist(e["x"], e["z"]) <= T.SIEGE_FOE_ON_WALL_M and not tac.near_gate_outside(e)


def wall_only(com, u, foes):
    """DG1 / DG1b hook: True = tower follower or TW1 walker on the ground, all its contact enemies on the wall."""
    if not TFW1_ON:
        return False
    tac = getattr(com, "tac", None)
    sa = getattr(tac, "siege_attack", None)
    if sa is None or getattr(tac, "city", None) is None:
        return False
    try:
        uid = u["id"]
        walks = uid in (getattr(sa, "_tw1", None) or {}) and sa.phase in ("assault", "breach") and not sa.open_gates
        if not (uid in sa.follow or walks) or tac.elevated(u) is True:
            return False
        import twai_disengage as DG
        ids = set(DG.contact(u, foes))
        return bool(ids) and all(on_wall(tac, e) for e in foes if e["id"] in ids)
    except Exception as ex:  # noqa
        _err(tac, ex)
        return False


def _err(tac, ex):
    try:
        tac.log(LBL + "error %r, as before" % (ex,))
    except Exception:  # noqa
        pass
