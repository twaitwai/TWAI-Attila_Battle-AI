"""twai_startgate.py - SOG1 (owner siege test 20261222_133930): tower and ladder crews do not drag their equipment along
the wall to another gate.

Finding: the Northeast gate was broken from the first second (health 0.020, damage from before the battle). The siege
attack went to phase breach in the first step, there no tower gets a dock (twai_siege._new_jobs), and the gate queue led
all four crews with their equipment 280 m along the wall to that gate. They stood narrow before it until the end, nobody
got in.

Rules:
1. A gate other than the main gate that is broken in the first step does not count as open (SiegeAttack.gate_open) while
   a tower or ladder crew still has its way to the wall before it, SOG1_MAX_S at most. The assault runs as with closed
   gates: docks, TS1, ram, cover fire. Then the gate counts, for the riders and the rest.
2. A crew without a job that still holds a tower or ladder while a gate counts as open lets go of it first (drop line of
   GAL1, no other order for SOG1_WAIT_S), then the gate rules lead it as normal foot. Not at the wall and not a crew that
   docked: these climb.

Hooks: twai_siege.step (update, drops), twai_siege.gate_open (held). Switch SOG1_ON. State sa._sog1. Log "SOG1:".
Never raises.
"""
import math

SOG1_ON = True
SOG1_MAX_S = 420       # guessed: the start gate counts after this long at the latest (242 m to the wall took about 160 s)
SOG1_WAIT_S = 4        # as GAL1_WAIT_S: no order this long after the drop line
SOG1_RETRY_S = 10      # still narrow at its equipment this long after the line: once more
SOG1_TRIES = 2
SOG1_WALL_M = 25.0     # guessed: equipment this near to the wall is at the wall, its crew keeps it
_KINDS = ("tower", "ladder", "engine")
LBL = "SOG1: "


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _mem(sa):
    return sa.__dict__.setdefault("_sog1", {"t0": None, "gates": set(), "drop": {}, "err": False})


def _fail(sa, ex, what):
    try:
        m = _mem(sa)
        if not m["err"]:
            m["err"] = True
            sa.tac.log(LBL + "error %r (%s)" % (ex, what))
    except Exception:  # noqa
        pass


def held(sa, g):
    """gate_open: True = this gate was broken at the start and does not count as open yet."""
    m = getattr(sa, "_sog1", None)
    return bool(SOG1_ON and m and g.get("name") in m["gates"])


def _under_way(sa, u, now):
    """A crew with a tower or ladder that has not reached the wall yet."""
    uid = u["id"]
    return (sa.kinds.get(uid) in _KINDS and uid not in sa.no_equip and not u.get("routing") and (u.get("men") or 0) > 0
            and not any(d.get("by") == uid for d in sa.docked.values()) and not sa.is_up(u, now)
            and sa.tac.city.is_inside(u["x"], u["z"]) is not True)


def update(sa, st, foot):
    """SiegeAttack.step, before the open gates are read."""
    m = _mem(sa)
    if not SOG1_ON:
        m["gates"] = set()
        return
    try:
        now = st["tick"]
        crews = [u["id"] for u in foot if _under_way(sa, u, now)]
        if m["t0"] is None:
            m["t0"] = now
            main = sa.sector["gate"].get("k")
            names = {g["name"] for g in sa.tac.city.gates if g.get("k") != main and sa.gate_broken(st, g)}
            if names and crews:
                m["gates"] = names
                sa.tac.log(LBL + "%s broken at the start: does not count as open while %s bring towers and ladders to the "
                           "wall" % (", ".join(sorted(names)), ", ".join(crews)))
        elif m["gates"] and (not crews or now - m["t0"] >= SOG1_MAX_S):
            sa.tac.log(LBL + "%s counts as open now (%s)" % (
                ", ".join(sorted(m["gates"])), "%d s over" % SOG1_MAX_S if crews else "no tower or ladder on its way"))
            m["gates"] = set()
    except Exception as ex:  # noqa
        m["gates"] = set()
        _fail(sa, ex, "update")


def _holds(sa, st, u):
    """The tower or ladder (vehicle number) the unit still holds away from the wall, or None."""
    import twai_siege as SG
    if (u.get("width") or 99) >= SG.EQUIP_WIDTH_M:
        return None
    for i, uid in sa.veh_crew.items():
        v = (st.get("vehicles") or {}).get(i)
        if uid != u["id"] or v is None or sa.veh_kind.get(i) not in _KINDS:
            continue
        wall = sa.tac.city.wall_dist(v["x"], v["z"])
        if _d((u["x"], u["z"]), (v["x"], v["z"])) <= SG.ATT_VEH_NEAR_M and (wall is None or wall > SOG1_WALL_M):
            return i
    return None


def drops(sa, st, foot, add):
    """SiegeAttack.step, before the gate rules: the foot without the crews that let go of their equipment right now."""
    if not SOG1_ON:
        return foot
    try:
        import twai_galdrop as GD
        if not sa.open_gates or sa.phase not in ("breach", "city") or not GD.active(sa):
            return foot
        m, now, rest = _mem(sa), st["tick"], []
        for u in foot:
            uid = u["id"]
            w = m["drop"].get(uid)
            if w and now - w["t"] < SOG1_WAIT_S:
                add({"name": "Drop %s" % uid, "units": [uid], "task": "keep"}, "lets go of its tower or ladder")
                continue
            i = None
            if uid not in sa.jobs and _under_way(sa, u, now) and not (w and (
                    w["n"] >= SOG1_TRIES or now - w["t"] < SOG1_RETRY_S)):
                i = _holds(sa, st, u)
            if i is None:
                rest.append(u)
                continue
            m["drop"][uid] = {"t": now, "n": (w["n"] if w else 0) + 1}
            GD._mem(sa)["lines"].append("o=%s,drop" % uid)
            add({"name": "Drop %s" % uid, "units": [uid], "task": "keep"}, "lets go of its tower or ladder")
            sa.tac.log(LBL + "%s has no dock and %s is open: it lets go of its %s (vehicle %d) before it goes there" % (
                uid, sorted(sa.open_gates)[0], sa.kinds.get(uid), i))
        return rest
    except Exception as ex:  # noqa
        _fail(sa, ex, "drops")
        return foot
