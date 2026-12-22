"""twai_farequip.py - FGE1 (owner 22.12., game test 20261222_022538): siege equipment far from the army does not count.

Finding: the game spawns equipment on both sides of the city while the army stands on one side only (vehicles 1-5 with
the army, 6-12 at x about -413, roughly 880 m away). TWAI took the far ones for galleries.

Rule, siege attack: a vehicle that at the first evaluation at battle start is farther than FGE1_FAR_M from EVERY own foot
unit (missile foot included) is ignored for the whole battle by everything in the siege step: no tower, ram, ladder or
gallery, no take-over, no waiting (TS1), no own siege equipment (twai_cityatt), no wreck or loss logic. Decided once, on
the first step with a checked city map, vehicles in the state and own foot. Without them nothing is decided yet.

view(sa, st) is the one filter: it returns a shallow copy of the state whose "vehicles" holds only the near ones (the
numbers stay, orders use them) and keeps the raw dict as "vehicles_all". The state of the caller is not changed
(twai_deploy and the executor see everything). Hook: top of twai_siege.SiegeAttack.step. Switch FGE1_ON. State sa._fge1.
Log "FGE1:". Never raises.
"""
import math

FGE1_ON = True
FGE1_FAR_M = 300.0     # owner 22.12.
LBL = "FGE1: "
_FOOT = ("inf", "ranged")


def ignored(sa):
    """The vehicle numbers this battle ignores (empty before the decision)."""
    return (getattr(sa, "_fge1", None) or {}).get("far") or set()


def view(sa, st):
    """The state the siege step works with. Never raises: on an error the state goes through unchanged."""
    if not FGE1_ON:
        return st
    try:
        m = sa.__dict__.setdefault("_fge1", {"far": None})
        veh = st.get("vehicles") or {}
        if m["far"] is None:
            tac = sa.tac
            if not veh or getattr(tac, "city_ok", True) is not True:
                return st
            foot = [(u["x"], u["z"]) for u in tac.own(st) if u.get("kind") in _FOOT and (u.get("men") or 0) > 0]
            if not foot:
                return st
            far = {}
            for i, v in veh.items():
                d = min(math.hypot(v["x"] - x, v["z"] - z) for x, z in foot)
                if d > FGE1_FAR_M:
                    far[i] = d
            m["far"] = set(far)
            if far:
                tac.log(LBL + "%d of %d siege vehicles are more than %.0f m from every own foot unit and do not count in "
                        "this battle: %s" % (len(far), len(veh), FGE1_FAR_M,
                                             ", ".join("%d (%.0f m)" % (i, far[i]) for i in sorted(far))))
        if not m["far"]:
            return st
        out = dict(st)
        out["vehicles_all"] = veh
        out["vehicles"] = {i: v for i, v in veh.items() if i not in m["far"]}
        return out
    except Exception as ex:  # noqa
        try:
            sa.tac.log(LBL + "error %r, every vehicle counts" % (ex,))
        except Exception:  # noqa
            pass
        return st
