"""twai_recrewdock.py - RCD1: a re-crewed tower gets occupy first, then the dock order (owner game test 20261221_195615).

Finding: the original crews (A1.5, A1.6: the game assigned their towers at the deployment) moved on TWAI's dock order
(attack_building on the wall piece) and docked. The take-over crews (A1.3 after the missile crew dropped vehicle 3, MSC1;
A1.2 on vehicle 2) got the same order, the bridge accepted it (WSH1: the item fits), but the game never started their
towers: 60 s standing, then LG1 handed them to the game AI, which drove them at once. Cause in twai_siege: direct_claim
saw the take-over crew narrow at its vehicle and logged "holds its tower since the deployment" (false for a take-over),
sent no occupy order and set j["claimed"], which also switched off the Z13z fallback (occupy after ATT_CLAIM_S). Rules G13v,
Z13z4, Z13z6: occupy first, hold ATT_CLAIM_HOLD_S at the vehicle, then one attack_building.

RCD1, wall piece jobs of take-over crews only (never the deployment crews):
1. took_over(sa, uid, i, now): update_vehicles marks the crew of a take-over (Z13x).
2. step(sa, j, u): _carrier_group, right after the TS1 hold (so the claim clock starts when the tower may go): once per
   take-over the claim j["claim"] = (vehicle, now) is set. The existing claim branch sends occupy, _update_job pops it
   after ATT_CLAIM_HOLD_S at the vehicle and the dock order follows.
3. A take-over tower that gained less than RCD1_GAIN_M in RCD1_STUCK_S after that order goes to the game AI at once
   (twai_ladgame.refuse, which drove them at once in the test) instead of after 60 s.
4. RCD1_AT_ONCE (off, fix 22.12., test 20261222_032826): the hand-over to the game AI without a dock order first never
   started the towers (both stood until the log ends). In the tests where the dock order went out before the release
   (20261221_195615, _212014) the game AI drove them at once. So steps 2 and 3 are the default path. The at-once code
   stays behind the constant.
5. Retry (RCD1_RETRY_ON): a take-over tower that is with the game AI and gained less than RCD1_GAIN_M in RCD1_STUCK_S
   after the release is taken back (j["game"] cleared), gets the dock order again and goes to the game AI again by
   step 3. At most RCD1_RETRIES per job. A tower that moved after its release is never taken back. No retry where LG1 is
   unsure (LG1 would release it in the same tick).
Switches RCD1_ON, RCD1_RETRY_ON. State sa._rcd1 (and the job keys rcd1, rcd1_rel, rcd1_n). Log "RCD1:". Never raises.
"""
import math

RCD1_ON = True
RCD1_STUCK_S = 20     # chosen (owner test 195615): the original crews moved within seconds, the re-crewed ones never
RCD1_GAIN_M = 3.0     # less progress than this towards the wall piece in RCD1_STUCK_S counts as "did not start"
RCD1_FAR_M = 30.0     # at the wall piece (EQUIP_FOOT_M scale) there is nothing to gain any more
RCD1_AT_ONCE = False  # owner 22.12. (test 20261222_032826): released without a prior dock order, the re-crewed towers
#                       never started. True: a take-over tower goes to the game AI on its first tick free of TS1, only
#                       where the wall numbers do not fit
RCD1_RETRY_ON = True  # a released take-over tower that does not move gets the dock order again, then is released again
RCD1_RETRIES = 2      # chosen: take-backs per job, after that it stays with the game AI
LBL = "RCD1: "


def _st(sa):
    m = sa.__dict__.get("_rcd1")
    if m is None:
        m = sa.__dict__["_rcd1"] = {"crew": {}}
    return m


def took_over(sa, uid, i, now):
    """update_vehicles: uid took vehicle i over (a new crew). A new take-over earns a new claim."""
    if not RCD1_ON:
        return
    try:
        m = _st(sa)
        m["crew"][uid] = i
        j = (getattr(sa, "jobs", None) or {}).get(uid)
        if j:
            for key in ("rcd1", "rcd1_rel", "rcd1_n"):
                j.pop(key, None)
    except Exception:  # noqa
        pass


def _vehicle(sa, uid):
    return next((i for i, c in (getattr(sa, "veh_crew", None) or {}).items() if c == uid), None)


def _shifted(sa):
    """Owner 21.12.: the hand-over at once only where the map's wall numbers are not the game's (Attila: WSH1 shift or LG1
    unsure); where they fit (Rome II, 5505 = 5505) TWAI drives a take-over tower itself (occupy path, 20 s fallback)."""
    try:
        import twai_ladgame as LG
        import twai_wallshift as WSH
        return bool(WSH.sure(sa.tac) or LG.unsure(sa))
    except Exception:  # noqa
        return False


def _dist(j, u):
    return math.hypot(u["x"] - j["pos"][0], u["z"] - j["pos"][1])


def _released(j, u, now):
    """Record where and when the job went to the game AI. Returns the text for the log line."""
    d = _dist(j, u)
    j["rcd1_rel"] = {"t": now, "x": u["x"], "z": u["z"], "d": d}
    return "at (%.0f, %.0f), %.0f m from wall piece %d, tick %d" % (u["x"], u["z"], d, j["k"], now)


def _retry(sa, j, u, i, now):
    """A take-over tower with the game AI: take it back for the dock order when it did not start after the release."""
    uid = u["id"]
    if (getattr(sa, "kinds", None) or {}).get(uid) not in ("tower", "engine") or j.get("up"):   # engine: width unclear
        return
    rel = j.get("rcd1_rel")
    if rel is None:      # released by LG1 itself (its 60 s refuse, its hand-over): recorded on the first tick seen
        sa.tac.log(LBL + "%s's tower is with the game AI %s" % (uid, _released(j, u, now)))
        return
    if rel.get("done"):
        return
    d = _dist(j, u)
    # it moves (towards the piece, or anywhere: the game AI may turn it or take another piece): never taken back
    if rel["d"] - d >= RCD1_GAIN_M or math.hypot(u["x"] - rel["x"], u["z"] - rel["z"]) >= RCD1_GAIN_M:
        rel["done"] = True
        return
    if not RCD1_RETRY_ON or now - rel["t"] < RCD1_STUCK_S or d <= RCD1_FAR_M:
        return
    # the crew must still be on its tower: a wide crew would be dropped by _update_job once j["game"] is cleared
    if i in (getattr(sa, "veh_free", None) or {}) or (u.get("width") or 99) >= __import__("twai_siege").EQUIP_WIDTH_M:
        return
    LG = __import__("twai_ladgame")
    if not LG.LG1_ON or LG.unsure(sa):   # unsure: LG1.hand would release it again in this tick, no dock order goes out
        return
    n = j.get("rcd1_n", 0)
    if n >= RCD1_RETRIES:
        rel["done"] = True
        sa.tac.log(LBL + "%s's tower still stands after %d retries: it stays with the game AI" % (uid, n))
        return
    for key in ("game", "claim", "rcd1_rel"):
        j.pop(key, None)
    # fresh timers for the stuck test in step and for _update_job; claimed: no occupy order replaces the dock order
    j["since"], j["start_d"], j["claimed"], j["rcd1_n"] = now, d, True, n + 1
    sa.tac.log(LBL + "%s's tower stood %d s with the game AI at (%.0f, %.0f), %.0f m from wall piece %d, tick %d: taken "
               "back for the dock order (retry %d of %d)" % (uid, now - rel["t"], u["x"], u["z"], d, j["k"], now,
                                                             n + 1, RCD1_RETRIES))


def step(sa, j, u):
    """_carrier_group, after the TS1 hold: claim once per take-over, give a tower that did not start to the game AI, take
    it back when it does not start there either. Returns True when the job went to the game AI this tick. Never raises."""
    if not RCD1_ON or j.get("what") != "wall piece" or j.get("gallery") or j.get("docked"):
        return False
    try:
        m = _st(sa)
        uid, now = u["id"], int(getattr(sa.tac, "tick", 0) or 0)
        i = m["crew"].get(uid)
        if i is None or _vehicle(sa, uid) != i:
            return False
        if j.get("game"):
            _retry(sa, j, u, i, now)
            return False
        if "rcd1" not in j:
            j["rcd1"] = now
            if RCD1_AT_ONCE and _shifted(sa) and __import__("twai_ladgame").refuse(sa, j, uid, now,
                                                                               "is a script take-over crew"):
                sa.tac.log(LBL + "%s took vehicle %d over by script: the game AI drives its tower to wall piece %d at once "
                           "(%s)" % (uid, i, j["k"], _released(j, u, now)))
                return True
            j["claim"], j["claimed"] = (i, now), True
            sa.tac.log(LBL + "%s took vehicle %d over by script: occupy again, then the dock order on wall piece %d" % (
                uid, i, j["k"]))
            return False
        if j.get("claim"):
            return False      # the claim is running (ATT_CLAIM_HOLD_S at the vehicle), the dock order comes after it
        d = _dist(j, u)
        if (now - (j.get("since") or now) >= RCD1_STUCK_S and d > RCD1_FAR_M
                and (j.get("start_d") or d) - d < RCD1_GAIN_M):
            if __import__("twai_ladgame").refuse(sa, j, uid, now, "did not start in %d s" % RCD1_STUCK_S):
                sa.tac.log(LBL + "%s's %s did not start in %d s: to the game AI (%s)" % (
                    uid, (getattr(sa, "kinds", None) or {}).get(uid) or "tower", RCD1_STUCK_S, _released(j, u, now)))
                return True
        return False
    except Exception as ex:  # noqa
        try:
            sa.tac.log(LBL + "error %r" % (ex,))
        except Exception:  # noqa
            pass
        return False
