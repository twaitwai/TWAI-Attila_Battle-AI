"""twai_circle.py - CIR1: mounted missiles keep the Cantabrian circle on while they shoot.

Owner 22.12.: mounted missiles shall use the Cantabrian circle: they shoot faster and it blocks more missiles.
Before: the circle was on only with an attack order that keeps a range (twai_tactics.abilities). Session 20261222_150618:
two cover fire units had it on for 6 to 11 s, during "fights ..., who came out of the city" (most of the battle) nobody.
Rule for a missile rider with the ability and ammo: on while an enemy is within its missile range and it stands or shoots
(no march of more than CIR1_MARCH_M), no enemy within CIR1_CLOSE_M; off on a march, a withdrawal, without ammo or a
target, or with an enemy in contact. One switch per CIR1_GAP_S. The ability toggles and the game does not tell whether it is
on (PH4 reads "none" for every formation), so TWAI keeps its own note (tac.ability_on), as for the other formations.
Hook at the top of twai_tactics.abilities. Switch CIR1_ON. Never raises (False: the old rule).
"""
from twai_unitq import dist_pt as _d
from twai_unitq import enemy_range
from twai_unitq import xz_pos as _p

CIR1_ON = True          # switch (owner 22.12.)
KEY = "cantabrian_circle"
CIR1_MARCH_M = 30.0     # chosen: a move order farther than this is a march
CIR1_CLOSE_M = 40.0     # owner 22.12. (general, missiles): enemies nearer than this are close
CIR1_CONTACT_M = 25.0   # as twai_tactics.CONTACT: the circle ends
CIR1_KEEP_M = 15.0      # chosen: once on, the target may be this much out of range
CIR1_GAP_S = 6          # as ABILITY_GAP
OUT = ("withdraw", "release", "occupy", "zone", "assault", "defend")


def _want(tac, u, g, foes, on):
    if u.get("routing") or not (u.get("ammo") or 0) > 0 or g.get("task") in OUT:
        return False
    if g.get("task") == "move":
        p = next((x for x in g.get("positions") or [] if x.get("unit") == u["id"]), None)
        to = (p["x"], p["z"]) if p else g.get("to")
        if to and _d(_p(u), (to[0], to[1])) > CIR1_MARCH_M:
            return False
    r = enemy_range(tac, u)
    ds = [_d(_p(u), _p(e)) for e in foes if not e.get("routing") and e.get("visible") is not False and (e.get("men") or 0) > 0]
    if not ds or r <= 0:
        return False
    near = min(ds)
    if near < (CIR1_CONTACT_M if on else CIR1_CLOSE_M):
        return False
    return near <= r + (CIR1_KEEP_M if on else 0.0)


def step(tac, u, g, keys, foes, now, out):
    """True: this unit's circle is decided here (the line, if any, is in out). False: the old rules."""
    if not CIR1_ON or KEY not in keys:
        return False
    try:
        if tac.db.role_of(u) != "missile_cav":
            return False
        uid = u["id"]
        cur = tac.ability_on.get(uid)
        if cur not in (None, KEY) or (uid, KEY) in tac.abil_bad:
            return False
        on = cur == KEY
        want = _want(tac, u, g or {}, foes, on)
        if want != on and now - tac.ability_t.get(uid, -99) >= CIR1_GAP_S:
            out.append("o=%s,ability,%s" % (uid, KEY))
            tac.ability_t[uid] = now
            if want:
                tac.ability_on[uid] = KEY
            else:
                tac.ability_on.pop(uid, None)
            tac.log("CIR1: Ability %s: %s %s" % ("on" if want else "off", uid, KEY))
        return True
    except Exception as ex:  # noqa
        tac.log("CIR1: error %r, the old rule" % (ex,))
        return False
