"""twai_ramfirst.py - RFT1: the ram works on the gate before towers and ladders dock.

Owner 22.12. (session 20261222_150618): own units that came in over the wall flee out through the gate, it can then not be
rammed any more; the ramming must start before the ladders dock. The logs agree: in five battles on that map the ram did
damage only in 20261222_133930, the one without own men on the wall when it reached the gate; in the others the towers
docked 1.5 to 3 minutes before the ram.
Rule (convoy, owner 22.12.: a ram that goes alone is shot to pieces; the few losses in the logs came from the player's
archers being pulled back): while a living ram crew is on its way and nothing has docked, every tower and ladder keeps
behind the ram: it halts when its way to the wall is less than RFT1_STOP_M longer than the ram's way to the gate and goes
on at RFT1_RESUME_M. So all come into reach together and share the fire. When the ram needs RFT1_LEAD_S less than the
nearest of them (the ram's own measured speed) they all drive through without a stop and dock just after the ram works.
With RFT1_NEAR_ON they wait again RFT1_NEAR_M before the wall until the gate takes damage, at most RFT1_WAIT_S.
They go without the ram when: its crew routs or dies, it came no nearer in RFT1_STUCK_S, a gate is open, something docked,
or RFT1_MAX_S are over. A tower with the game AI is never touched.
Hooks in twai_siege: step() next to TS1, hold() in _carrier_group before TS1. The timers of a held job start again by TS1's
flag j["ts1"]. Switch RFT1_ON. State sa._rft1. Log "RFT1:". Never raises.
"""
import twai_engineroute as ER
import twai_ramswap as RSW
from twai_unitq import dist_pt as _d
from twai_unitq import xz_pos as _p

RFT1_ON = True           # switch (owner 22.12.)
RFT1_LEAD_S = 20         # the ram is at the gate this long before the first tower docks (measured: first damage after 20 s)
RFT1_STOP_M = 20.0       # chosen: a tower only this much behind the ram halts
RFT1_RESUME_M = 45.0     # chosen: ... and goes on from here (moves about 40 s, halts about 30 s)
RFT1_NEAR_ON = False     # owner 22.12.: no stop before the wall, they are shot at there (True: the second wait below)
RFT1_RAM_MS = 0.87       # measured 20261222_150618: ram 195 m in 225 s, until its own speed is known
RFT1_TOWER_MS = 1.48     # measured 20261222_150618: towers 230 m in 155 s
RFT1_AT_M = 8.0          # measured: a ram at the gate stands 8 m from its middle
RFT1_NEAR_M = 45.0       # chosen: the second wait, this far from the wall piece
RFT1_WAIT_S = 90         # chosen: longest second wait
RFT1_DONE_M = 5.0        # chosen: the ram has arrived, nobody halts any more
RFT1_STUCK_S = 60        # chosen: the ram came no nearer (MPW1 needs about 25 s to get it moving)
RFT1_STUCK_M = 3.0
RFT1_MAX_S = 400         # chosen: longest wait in all (SOG1 and GAW1 wait 420 s)
RFT1_JOB_S = 30          # the ram's gate job may come a little later than the towers' jobs
RFT1_HIT = 0.004         # gate health lost that counts as damage
LBL = "RFT1: "


def _go(sa, m, why):
    if not m["go"]:
        m["go"] = True
        sa.tac.log(LBL + "towers and ladders go on: %s" % why)


def _ram(sa, st):
    """(crew, its gate job or None) of a living ram crew, the one nearest to its gate; (None, None) without one."""
    own = [u for u in sa.tac.own(st) if sa.kinds.get(u["id"]) == "ram" and not u.get("routing") and (u.get("men") or 0) > 0]
    js = [(u, sa.jobs[u["id"]]) for u in own if (sa.jobs.get(u["id"]) or {}).get("what") == "gate"]
    if js:
        return min(js, key=lambda x: _d(_p(x[0]), tuple(x[1]["pos"])))
    return (own[0], None) if own else (None, None)


def step(sa, st):
    """Once per siege step: does the ram lead, do the towers wait? Never raises."""
    if not RFT1_ON:
        return
    try:
        _step(sa, st)
    except Exception as ex:  # noqa
        m = sa.__dict__.setdefault("_rft1", {})
        m["go"] = True
        sa.tac.log(LBL + "error %r, the towers do not wait" % (ex,))


def _step(sa, st):
    now = st["tick"]
    m = sa.__dict__.get("_rft1")
    if sa.phase not in ("assault", "breach"):
        return
    walls = [j for j in sa.jobs.values() if j.get("what") == "wall piece" and j.get("pos")]
    if m is None:
        if not walls:
            return
        m = sa.__dict__["_rft1"] = {"t0": now, "go": False, "off": False, "h0": None, "hist": [], "best": None, "near": None, "halt": {}}
    if m["go"]:
        return
    if sa.open_gates or sa.docked:
        return _go(sa, m, "a gate is open" if sa.open_gates else "one has docked")
    u, j = _ram(sa, st)
    if RSW.pending(sa):       # RSW1: a spear unit walks to the ram, the towers wait behind it
        m.update(d=1e9, now=now, t0=now, best=None, hist=[], halt={})
        return
    if u is None:
        return _go(sa, m, "no ram crew (left)")
    if now - m["t0"] >= RFT1_MAX_S:
        return _go(sa, m, "waited %d s" % RFT1_MAX_S)
    if j is None:
        if now - m["t0"] >= RFT1_JOB_S:
            _go(sa, m, "the ram has no gate")
        return
    h = ((st.get("buildings") or {}).get(j.get("k")) or {}).get("health")
    if h is not None:
        if m["h0"] is None:
            m["h0"] = h
        if h <= m["h0"] - RFT1_HIT:
            return _go(sa, m, "the ram %s damages the gate (health %.3f)" % (u["id"], h))
    i = next((k for k, c in sa.veh_crew.items() if c == u["id"]), None)
    v = (st.get("vehicles") or {}).get(i)
    d = max(0.0, ER.left(j, _p(v or u)) - RFT1_AT_M)      # VWP1: along its waypoints
    if m["best"] is None or d <= m["best"][0] - RFT1_STUCK_M:
        m["best"] = (d, now)
    elif not m["off"] and now - m["best"][1] >= RFT1_STUCK_S:
        return _go(sa, m, "the ram %s came no nearer in %d s (%.0f m left)" % (u["id"], RFT1_STUCK_S, d))
    m["hist"] = [x for x in m["hist"] if now - x[0] <= 30] + [(now, d)]
    t1, d1 = m["hist"][0]
    ms = (d1 - d) / (now - t1) if now - t1 >= 20 else 0.0
    eta = d / (ms if ms >= 0.3 else RFT1_RAM_MS)
    if not m["off"] and walls:
        own = {x["id"]: x for x in sa.tac.own(st)}
        ds = [ER.left(w, _p(own[k])) for k, w in sa.jobs.items() if w in walls and k in own]
        if ds and (d <= RFT1_DONE_M or eta + RFT1_LEAD_S <= min(ds) / RFT1_TOWER_MS):
            m["off"] = True
            sa.tac.log(LBL + "the ram %s is %.0f m from its gate (about %d s): towers and ladders drive through (%.0f m)" % (
                u["id"], d, eta, min(ds)))
        elif not m.get("said"):
            m["said"] = True
            sa.tac.log(LBL + "the ram %s goes first (%.0f m, about %d s): towers and ladders keep behind it" % (u["id"], d, eta))
    if m["near"] is not None and now - m["near"] >= RFT1_WAIT_S:
        _go(sa, m, "waited %d s before the wall, the gate takes no damage" % RFT1_WAIT_S)
    m["d"], m["now"] = d, now


def hold(sa, j, u, add):
    """_carrier_group: True when the wall job j of u waits for the ram (a pure halt keeps its vehicle). Never raises."""
    if not RFT1_ON or j.get("what") != "wall piece" or j.get("game") or j.get("gallery") or j.get("docked"):
        return False
    try:
        m = sa.__dict__.get("_rft1")
        if not m or m["go"] or m.get("now") is None:
            return False
        if m["off"]:
            if not RFT1_NEAR_ON or _d(_p(u), tuple(j["pos"])) > RFT1_NEAR_M:
                return False
            if m["near"] is None:
                m["near"] = m["now"]
                sa.tac.log(LBL + "%s waits before the wall until the ram damages the gate" % u["id"])
        else:      # convoy: not nearer to the wall than the ram to its gate
            gap = ER.left(j, _p(u)) - m["d"]
            if gap >= (RFT1_RESUME_M if m["halt"].get(u["id"], True) else RFT1_STOP_M):
                m["halt"][u["id"]] = False
                return False
            m["halt"][u["id"]] = True
        j["ts1"] = True
        add({"name": "Carrier %s" % u["id"], "units": [u["id"]], "task": "halt", "pure": True},
            "keeps behind the ram (RFT1)")
        return True
    except Exception:  # noqa
        return False
