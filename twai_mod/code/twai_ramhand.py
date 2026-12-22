"""twai_ramhand.py - RGH1 (owner 22.12., siege test 20261222_124227): TWAI steers the ram and hands it to the game AI
about 50 m before the gate.

Finding: the crew A1.6 pushed its ram with TWAI to the gate and stood there under attack_building until the end, gate health
1.000. In no recorded test did a ram crew commanded by TWAI damage a gate, the game AI's rams did. The old hand-over after
30 s at the gate measured the crew centre (25 m); the crew stood 30 m from the gate when its ram touched it.

Rules, every ram crew (melee and missile); with the switch on no ram crew is left "with the game AI from the start":
1. TWAI leads the ram: it waits for the towers and ladders (TS1), then attack_building or the MPW1 push. It never gives a
   ram to the game AI farther out: where an older rule would, TWAI pushes on with a move order (again).
2. Once the RAM (vehicle position; the crew centre only without one) is within RGH1_HAND_M of the gate and the crew is on
   it: melee mode off and fire at will on, then one release line. From then on no order for the crew (tac.hands_off).
3. Fallbacks: the ram goes RGH1_AWAY_M farther away, or comes no nearer for RGH1_SLOW_S while still RGH1_AT_M from the
   gate: TWAI takes it back, pushes it to the gate and hands it over again there. At the gate without damage for
   RGH1_STALL_S: the next of RGH1_WAYS, each followed by the release again. Damage keeps the current way.
   order: attack_building in melee mode for RGH1_ORDER_S, each time in another form (twai_gateway, owner 22.12.);
   occupy: occupy by script, a short push, release (this order of commands came before the only ramming of a crew TWAI
   had led, 20261222_133930); through: a move order through the gate for RGH1_ORDER_S. Session 20261222_143026: the crew stayed on its ram and stood 6 minutes at the
   gate, neither the release nor attack_building did damage. The log names the way with the first damage.
4. The crew routs or loses the ram: the normal take-over rules; a new crew is led by TWAI and handed over the same way.
   Fix 22.12. (sessions 20261222_133930 and _140541: released 47 to 49 m out, the archers walked back to shoot; the second
   time the occupy order did not move them for 3 minutes): a missile crew released before the gate keeps its fire off; a
   crew that falls RGH1_GAP_M behind its ram is taken back at once; an occupy order that does not move the crew for
   RGH1_OCC_S is replaced by a move order to the ram, then occupy again.
5. Gate broken (or stably open): TWAI takes the crew back first, then the MRM1 and gate rules.
Also: a narrow crew that moves together with its ram is on it, even when its centre trails more than 30 m behind (RM1 saw
"off its ram" and sent an occupy order, 30 s lost each time).

Hooks: twai_siege (step, _carrier_group, _job_gate, _job_ram_direct, the two "game AI from the start" places),
twai_mapwait (rams, push_failed), twai_ramkeep (tend), twai_tactics.siege_attack_finish (lines). Switch RGH1_ON.
State sa._rgh1 and j["rgh"]. Log "RGH1:". Never raises.
"""
import math

RGH1_ON = True
RGH1_HAND_M = 50.0      # owner: hand over about 50 m before the gate
RGH1_AT_M = 15.0        # the ram is at the gate
RGH1_STOP_M = 40.0      # after a take-back: a ram that stopped this close counts as at the gate
RGH1_STOP_S = 10        # guessed: ... stopped this long
RGH1_AWAY_M = 15.0      # the ram is this much farther from the gate than at the hand-over: take it back
RGH1_SLOW_S = 30        # ... or no nearer this long while not at the gate
RGH1_STALL_S = 25       # at the gate without damage this long: the next way (the ramming of 20261222_133930 showed after 20 s)
RGH1_WAYS = ("order", "occupy", "order", "through", "order")   # owner 22.12.: attack order in melee mode rams; GAW1: its form changes
RGH1_THRU_M = 25.0      # guessed: way through: the point this far behind the gate
RGH1_SETTLE_S = 5       # a push at the gate lasts at least this long before the release
RGH1_ORDER_S = 20       # ... for this long, then the release again
RGH1_LOG_S = 10
RGH1_TRAIL_M = 45.0     # guessed: a narrow crew this close to its ram may be on it (the column trails behind)
RGH1_MOVE_M = 2.0       # guessed: ram and crew moved this far in the same direction ...
RGH1_MOVE_S = 8         # guessed: ... over at least this long: they move together
RGH1_DRIFT_M = 8.0      # guessed: and stay "together" while the gap has not grown more than this since (the v= lines
#                          are refreshed every 5 ticks only)
RGH1_GONE_S = 8         # the ram is gone after this long without its v= line
RGH1_OFF_S = 10         # as RM_HANDS_GRACE_S: a released crew off its ram and out of melee this long is taken back
RGH1_GAP_M = 10.0       # guessed: a released crew this much farther behind its ram than at the hand-over walks off
RGH1_OCC_S = 10         # guessed: the crew did not move RGH1_OCC_M under the occupy order for this long: walk to the ram
RGH1_OCC_M = 4.0
RGH1_PUSH_S = 20        # guessed: TWAI pushes but the ram comes no nearer for this long: the crew left it, back to the ram
RGH1_BESIDE_M = 12.0    # guessed: this close to the ram the occupy order goes out again
RGH1_DROP = 0.001       # any fall of the gate health is damage (a ram takes some 0.006 a second)
LBL = "RGH1: "


def _sg():
    return __import__("twai_siege")


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _p(o):
    return (o["x"], o["z"])


def _mem(sa):
    return sa.__dict__.setdefault("_rgh1", {"lines": [], "passed": [], "wait": False, "now": 0, "hist": {}, "tog": {},
                                            "held": set(), "said": {}, "err": False})


def _fail(sa, ex, what):
    try:
        m = _mem(sa)
        if not m["err"]:
            m["err"] = True
            sa.tac.log(LBL + "error %r (%s)" % (ex, what))
    except Exception:  # noqa
        pass


def _narrow(u):
    return (u.get("width") or 99) < _sg().EQUIP_WIDTH_M


def _gone(u):
    return u is None or u.get("routing") or (u.get("men") or 0) <= 0


def handed(sa, uid):
    """True: the ram crew uid is with the game AI now (RGH1)."""
    return uid in (getattr(sa, "_rgh1", None) or {}).get("held", ())


def _ram_of(sa, st, uid):
    return __import__("twai_ramkeep").ram_vehicle(sa, st, uid)


# ---------------------------------------------------------------- the crew and its ram
def together(sa, st, u, i):
    """True: the narrow crew u moved with ram i (or has not drifted from it since): it is on its ram, however far its
    centre trails behind."""
    if not RGH1_ON:
        return False
    try:
        v = (st.get("vehicles") or {}).get(i)
        if v is None or not _narrow(u):
            return False
        m, gap = _mem(sa), _d(_p(u), _p(v))
        if gap > RGH1_TRAIL_M:
            return False
        now = st["tick"]
        old = [h for h in m["hist"].get((i, u["id"]), ()) if now - h[0] >= RGH1_MOVE_S]
        if old:
            _t, vx, vz, cx, cz = old[-1]
            dv, dc = (v["x"] - vx, v["z"] - vz), (u["x"] - cx, u["z"] - cz)
            if math.hypot(*dv) >= RGH1_MOVE_M and math.hypot(*dc) >= RGH1_MOVE_M and dv[0] * dc[0] + dv[1] * dc[1] > 0:
                m["tog"][(i, u["id"])] = gap
        g0 = m["tog"].get((i, u["id"]))
        if g0 is None or gap > g0 + RGH1_DRIFT_M:
            return False
        if gap > _sg().ATT_VEH_CREW_M and m["said"].get(("trail", u["id"])) is None:
            m["said"][("trail", u["id"])] = now
            sa.tac.log(LBL + "%s is %.0f m behind its ram (vehicle %d) but narrow and moving with it: still its crew" % (
                u["id"], gap, i))
        return True
    except Exception as ex:  # noqa
        _fail(sa, ex, "together")
        return False


def on_ram(sa, st, u, i):
    """update_jobs claim test: u is the known crew of ram i, narrow and within the trailing distance."""
    v = (st.get("vehicles") or {}).get(i)
    if (((sa.jobs.get(u["id"]) or {}).get("rgh") or {}).get("occ") or {}).get("walk"):
        return False      # it walks back to its ram first
    return bool(RGH1_ON and v is not None and sa.veh_kind.get(i) == "ram" and sa.veh_crew.get(i) == u["id"] and _narrow(u)
                and _d(_p(u), _p(v)) <= RGH1_TRAIL_M)


# ---------------------------------------------------------------- lines to the bridge
def _queue(sa, uid, name, val):
    if getattr(sa.tac, "cap", None) and sa.tac.cap(name):
        _mem(sa)["lines"].append("o=%s,%s,%d" % (uid, name, val))


def lines(tac):
    """Tactician.siege_attack_finish, after all other lines: the hand-over lines of this tick; they pass hands_off."""
    sa = getattr(tac, "siege_attack", None)
    m = getattr(sa, "_rgh1", None)
    if not m or not m["lines"]:
        return []
    out, m["lines"] = list(m["lines"]), []
    lp = getattr(tac, "line_pass", None)
    if lp is None:
        lp = tac.line_pass = set()
    lp.update(out)
    m["passed"] = out
    return out


# ---------------------------------------------------------------- per step
def step(sa, st):
    """SiegeAttack.step after gate_update, before MRM1: history, the TS1 wait, and every take-back that must happen before
    another rule gives an order (gate done, crew routed or gone, ram gone)."""
    m = _mem(sa)
    lp = getattr(sa.tac, "line_pass", None)
    if lp is not None:
        lp.difference_update(m["passed"])
    m["passed"] = []
    if not RGH1_ON and not m["held"]:
        return
    try:
        now = m["now"] = st["tick"]
        own = {u["id"]: u for u in sa.tac.own(st)}
        veh = st.get("vehicles") or {}
        m["veh"] = {i: _p(v) for i, v in veh.items()}
        for i, uid in sa.veh_crew.items():
            u, v = own.get(uid), veh.get(i)
            if u is not None and v is not None and sa.veh_kind.get(i) == "ram":
                h = m["hist"].setdefault((i, uid), [])
                h.append((now, v["x"], v["z"], u["x"], u["z"]))
                while h and now - h[0][0] > 2 * RGH1_MOVE_S:
                    h.pop(0)
        m["wait"] = _waits(sa, st)
        for uid in list(m["held"]):
            _check_held(sa, st, uid, own.get(uid))
    except Exception as ex:  # noqa
        _fail(sa, ex, "step")


def _waits(sa, st):
    import twai_towersync as TS
    if __import__("twai_missram")._waits(sa, st):
        return True
    t0 = getattr(sa, "phase_t", None)
    ts = getattr(sa, "_ts1", None) or {}
    # as TS1 itself: in the first seconds the vehicle list may be missing, a tower crew means wait
    return bool(TS.TS1_ON and sa.phase in ("approach", "assault") and not ts.get("go") and t0 is not None
                and st["tick"] - t0 < TS.TS1_FIRST_S and "tower" in sa.kinds.values())


def _done(sa, st, g):
    if g is None:
        return False
    if sa.gate_broken(st, g):
        return True
    if _sg().RAMKEEP_ON:
        return __import__("twai_ramkeep").stably_open(sa, st, g)
    return sa.gate_open(st, g)


def _check_held(sa, st, uid, u):
    m, j = _mem(sa), sa.jobs.get(uid)
    s = (j or {}).get("rgh")
    g = next((g for g in sa.tac.city.gates if j and g.get("k") == j.get("k")), None)
    why = None
    if not RGH1_ON:
        why = "RGH1 is off"
    elif j is None or s is None or s["mode"] != "game":
        why = "its ram job ended"
    elif _gone(u):
        why = "it routs or is gone"
    elif _done(sa, st, g):
        why = "%s is open: TWAI takes it back first" % g["name"]
    elif s["i"] is not None and _ram_lost(sa, st, uid, s):
        why = "its ram is gone or has another crew"
    if why is None:
        sa.hands_off(uid, True)
        return
    m["held"].discard(uid)
    sa.hands_off(uid, False)
    if j is not None and s is not None:
        j.pop("game", None)
        j.pop("rgh", None)
        j["since"] = st["tick"]
        if u is not None and j.get("pos"):
            j["start_d"] = _d(_p(u), j["pos"])
    sa.tac.log(LBL + "%s is TWAI's again: %s" % (uid, why))


def _ram_lost(sa, st, uid, s):
    """The ram of a released crew is gone (no v= line for RGH1_GONE_S) or has another crew (at once)."""
    i = s["i"]
    if sa.veh_crew.get(i) != uid:
        return True
    if i in (st.get("vehicles") or {}):
        s.pop("lost", None)
        return False
    return st["tick"] - s.setdefault("lost", st["tick"]) >= RGH1_GONE_S


def group(sa, j, u, add):
    """_carrier_group: True when the ram crew is with the game AI (no order) or waits for the towers."""
    if j.get("what") != "gate":
        return False
    try:
        s = j.get("rgh")
        if s is not None and s["mode"] == "game" and j.get("game"):
            add({"name": "Ram %s" % u["id"], "units": [u["id"]], "task": "keep"},
                "the game AI has its ram (released by RGH1, no order)")
            return True
        m = _mem(sa)
        if RGH1_ON and s is not None and s["mode"] == "through" and not j.get("claim"):
            g = next((g for g in sa.tac.city.gates if g.get("k") == j["k"]), None)
            if g is not None and g.get("outside"):
                (gx, gz), (ox, oz) = g["pos"], g["outside"]
                ln = math.hypot(ox - gx, oz - gz) or 1.0
                p = (gx - (ox - gx) * RGH1_THRU_M / ln, gz - (oz - gz) * RGH1_THRU_M / ln)
                add({"name": "Ram %s" % u["id"], "units": [u["id"]], "task": "move", "to": list(p), "shape": "free",
                     "positions": [{"unit": u["id"], "x": p[0], "z": p[1]}], "run": False, "free_form": True},
                    "rams %s by a move order through the gate (RGH1)" % g["name"])
                return True
        if RGH1_ON and s is not None and j.get("claim") and _to_ram(sa, j, s, u, m["now"], m, add):
            return True
        if (not RGH1_ON or s is not None or not m["wait"] or j.get("claim") or j.get("game") or j.get("hands") is not None
                or sa.kinds.get(u["id"]) != "ram" or __import__("twai_missram").keeps(sa, u["id"])):
            return False
        j["since"], j["start_d"] = m["now"], _d(_p(u), j["pos"])   # its no-move timers start again
        if j.get("direct") is not None:
            j["direct"] = m["now"]
        add({"name": "Ram %s" % u["id"], "units": [u["id"]], "task": "halt", "pure": True},
            "waits with its ram for the towers and ladders (TS1)")
        return True
    except Exception as ex:  # noqa
        _fail(sa, ex, "group")
        return False


def _to_ram(sa, j, s, u, now, m, add):
    """The occupy order does not move the crew: a move order to the ram until it stands beside it. True = ordered."""
    v, p, w = m.get("veh", {}).get(j["claim"][0]), _p(u), s.get("occ")
    if v is None or _d(p, v) <= RGH1_BESIDE_M:
        s["occ"] = None
        return False
    if w is None or (not w["walk"] and _d(p, w["pos"]) > RGH1_OCC_M):
        s["occ"] = {"pos": p, "t": now, "walk": False}
        return False
    if not w["walk"]:
        if now - w["t"] < RGH1_OCC_S:
            return False
        w["walk"] = True
        sa.tac.log(LBL + "%s does not move under the occupy order (%.0f m from its ram): it walks to the ram first" % (
            u["id"], _d(p, v)))
    add({"name": "Crew %s" % u["id"], "units": [u["id"]], "task": "move", "to": list(v), "run": True, "shape": "free",
         "positions": [{"unit": u["id"], "x": v[0], "z": v[1]}], "free_form": True},
        "walks back to its ram (vehicle %d)" % j["claim"][0])
    return True


def again(sa, j, uid, d, now):
    """An older rule wants to give the ram to the game AI far from the gate: True = TWAI pushes on with a move order."""
    if not RGH1_ON or j.get("what") != "gate" or sa.kinds.get(uid) != "ram":
        return False
    try:
        if (j.get("rgh") or {}).get("mode") in ("order", "through"):
            return True      # one attack_building at the gate: it goes on until RGH1 releases the crew again
        for k in ("direct", "gate_t", "gate_h", "at_gate", "home"):
            j.pop(k, None)
        j["walk"] = j["pushed"] = j["since"] = now
        j["start_d"] = d
        sa.tac.kick.add(uid)
        sa.tac.log(LBL + "%s does not move its ram (%.0f m from the gate): TWAI keeps it and pushes on with a move order" % (
            uid, d))
        return True
    except Exception as ex:  # noqa
        _fail(sa, ex, "again")
        return False


def _hand(sa, st, u, j, g, i, ramd, h, at):
    uid, now, m = u["id"], st["tick"], _mem(sa)
    old = j.get("rgh") or {}
    for k in ("walk", "claim", "hands", "hands_moved", "pushed", "direct", "gate_t", "gate_h", "at_gate", "home"):
        j.pop(k, None)
    j["game"] = now
    j["rgh"] = {"mode": "game", "i": i, "k": j["k"], "at": at, "d0": ramd, "best": ramd, "bt": now, "h": h, "ht": now,
                "t": now, "log": now, "off": None}
    j["rgh"].update(n=old.get("n", 0), way=old.get("way") or "release")
    miss = __import__("twai_misscrew").missile(sa.tac, u)
    if at or ramd <= RGH1_AT_M or not miss:      # a missile crew farther out would walk back to shoot
        _queue(sa, uid, "melee", 0)
        if miss:
            _queue(sa, uid, "fire", 1)
    m["lines"].append("o=%s,release" % uid)
    m["held"].add(uid)
    sa.hands_off(uid, True)
    sa.tac.log(LBL + "%s: the ram is %.0f m from %s (building %d), gate health %s: handed to the game AI (release, no "
               "further order)" % (uid, ramd, g["name"], g["k"], _hs(h)))


def _take(sa, st, u, j, g, ramd, mode, why):
    """Back from the game AI: push (move order) or order (attack_building). The crew occupies first when it is off."""
    uid, now, s, m = u["id"], st["tick"], j["rgh"], _mem(sa)
    m["held"].discard(uid)
    sa.hands_off(uid, False)
    sa.hands_tried.add(uid)
    j.pop("game", None)
    s.update(mode=mode, at=True, t=now, bt=now, best=ramd)
    d = _d(_p(u), j["pos"])
    j["since"], j["start_d"], j["claimed"] = now, d, True
    for k in ("walk", "direct", "at_gate", "home"):
        j.pop(k, None)
    j["pushed"] = now            # the move order of RGH1, not MPW1's
    v = (st.get("vehicles") or {}).get(s["i"])
    if v is not None and not (_narrow(u) and _d(_p(u), _p(v)) <= RGH1_TRAIL_M):
        j["claim"] = (s["i"], now)     # off its ram: occupy first
    elif mode == "push":
        j["walk"] = now
    else:
        j["direct"] = now
    if __import__("twai_missram").keeps(sa, uid):
        _queue(sa, uid, "fire", 0)
    sa.tac.kick.add(uid)
    sa.tac.log(LBL + "%s %s (ram %.0f m from %s): TWAI takes it back, %s" % (
        uid, why, ramd, g["name"], {"push": "pushes it to the gate by a move order", "through": "move order through the gate"}.get(
            mode, "one attack_building on the gate")))


def _hs(h):
    return "%.3f" % h if h is not None else "?"


def tend(sa, st, u, j, g, d):
    """_job_gate after the gate-open test, before RM1: True = the crew is with the game AI (or just went there or came
    back), the old steps are skipped."""
    if not RGH1_ON or g is None or j.get("what") != "gate" or sa.kinds.get(u["id"]) != "ram":
        return False
    try:
        return _tend(sa, st, u, j, g, d)
    except Exception as ex:  # noqa
        _fail(sa, ex, "tend")
        return False


def _tend(sa, st, u, j, g, d):
    uid, now, m, SG = u["id"], st["tick"], _mem(sa), _sg()
    if _gone(u) or sa.gate_broken(st, g):
        return False
    s = j.get("rgh")
    if s is not None and s["i"] is not None and s["i"] not in (st.get("vehicles") or {}):
        return s["mode"] == "game"     # no v= line this tick: nothing changes (_ram_lost decides)
    i = _ram_of(sa, st, uid)
    v = (st.get("vehicles") or {}).get(i) if i is not None else None
    on = _narrow(u) and (v is None or _d(_p(u), _p(v)) <= RGH1_TRAIL_M)
    ramd = _d(_p(v), g["pos"]) if v is not None else d
    b = (st.get("buildings") or {}).get(g["k"]) or {}
    h = b.get("health")
    if s is None:
        if (not on or j.get("claim") or j.get("hands") is not None or j.get("game") or m["wait"] or ramd > RGH1_HAND_M):
            return False
        _hand(sa, st, u, j, g, i, ramd, h, False)
        return True
    if s["i"] is not None and i != s["i"]:
        j.pop("rgh")     # another ram or none: start again
        j.pop("game", None)
        return False
    if s["k"] != j["k"]:     # the game AI drives to another gate (RM1 follow_gate): new baselines
        s.update(k=j["k"], d0=ramd, best=ramd, bt=now, h=h, ht=now)
    damage = h is not None and s["h"] is not None and s["h"] - h > RGH1_DROP
    if damage or s["h"] is None:
        s["h"] = h
    if damage and not s.get("hit"):
        s["hit"] = True
        sa.tac.log(LBL + "%s: first damage at %s after the way \"%s\" (now %s), gate health %s" % (
            uid, g["name"], s.get("way"), {"game": "game AI", "push": "TWAI pushes"}.get(s["mode"], "TWAI order"), _hs(h)))
    ow, o0 = b.get("owner"), (sa.gate_state.get(g["name"]) or {}).get("owner0")
    held_gate = ow is not None and o0 is not None and ow >= 0 and ow != o0   # own men take the gate: a ram cannot hurt it
    rest = held_gate or __import__("twai_ramkeep").in_melee(sa, st, u)
    at = (ramd <= RGH1_AT_M if v is not None else d <= SG.ATT_RAM_AT_GATE_M) or (s["at"] and ramd <= RGH1_STOP_M)
    if ramd <= RGH1_HAND_M and now - s["log"] >= RGH1_LOG_S:
        s["log"] = now
        sa.tac.log(LBL + "%s: ram %.0f m from %s, crew %s behind it (width %.0f m), %s, gate health %s" % (
            uid, ramd, g["name"], "%.0f m" % _d(_p(u), _p(v)) if v is not None else "?", u.get("width") or 0,
            {"game": "game AI", "push": "TWAI pushes", "order": "attack_building",
             "through": "move through the gate"}[s["mode"]], _hs(h)))
    if s["mode"] == "game":
        if damage or rest:
            s["ht"] = s["bt"] = now
        if not at:
            s["ht"] = now      # the no-damage clock runs at the gate only
        gap = _d(_p(u), _p(v)) if v is not None else None
        if s.get("gap0") is None:
            s["gap0"] = gap
        if gap is not None and s["gap0"] is not None and gap > s["gap0"] + RGH1_GAP_M and not at and not rest:
            _take(sa, st, u, j, g, ramd, "push", "walks off its ram (%.0f m behind it, %.0f m at the hand-over)" % (
                gap, s["gap0"]))
            j["claim"], j["walk"] = (s["i"], now), None
            return True
        s["off"] = None if on or rest else (s["off"] if s["off"] is not None else now)
        if s["off"] is not None and now - s["off"] >= RGH1_OFF_S:
            s["off"] = None
            _take(sa, st, u, j, g, ramd, "order" if at else "push", "is off its ram with the game AI for %d s" % RGH1_OFF_S)
        elif ramd > s["d0"] + RGH1_AWAY_M and ramd > RGH1_AT_M and not rest:
            _take(sa, st, u, j, g, ramd, "push", "goes away from the gate with the game AI (%.0f m at the hand-over)" % s["d0"])
        elif at:
            if now - s["ht"] >= RGH1_STALL_S:
                way = RGH1_WAYS[s.get("n", 0) % len(RGH1_WAYS)]
                _take(sa, st, u, j, g, ramd, "push" if way == "occupy" else way,
                      "did no damage in %d s at the gate with the game AI, next way \"%s\"" % (RGH1_STALL_S, way))
                n = s.get("n", 0)
                if way == "order":   # GAW1: each attack order in another form until one works
                    nm = __import__("twai_gateway").ram_way(uid, n // len(RGH1_WAYS) * RGH1_WAYS.count("order")
                                                            + RGH1_WAYS[:n % len(RGH1_WAYS)].count("order"))
                    if nm:
                        way = "order " + nm
                        sa.tac.log(LBL + "%s: attack order in the form %s" % (uid, nm))
                s.update(n=n + 1, way=way, hit=False)
                if way == "occupy":
                    j["claim"], j["walk"] = (s["i"], now), None
        elif ramd < s["best"] - 1.0:
            s["best"], s["bt"] = ramd, now
        elif now - s["bt"] >= RGH1_SLOW_S:
            _take(sa, st, u, j, g, ramd, "push", "comes no nearer in %d s with the game AI" % RGH1_SLOW_S)
        return True
    if not on or j.get("claim"):
        s["t"] = s["bt"] = now     # first back on the ram (RM1 or the claim orders it)
        return False
    if s["mode"] == "push":
        if j.get("walk") is None and not j.get("at_gate"):     # back on the ram after the occupy: the move order
            j.pop("direct", None)
            j["walk"] = j["pushed"] = now
        if ramd < s["best"] - 1.0 or rest:
            s["best"], s["bt"] = min(ramd, s["best"]), now
        if now - s["t"] < RGH1_SETTLE_S:
            return False
        if ramd <= RGH1_AT_M or (ramd <= RGH1_STOP_M and now - s["bt"] >= RGH1_STOP_S):
            _hand(sa, st, u, j, g, i, ramd, h, True)
            return True
        if now - s["bt"] >= RGH1_PUSH_S and v is not None and ramd > RGH1_STOP_M:
            j["claim"], j["walk"], s["bt"] = (i, now), None, now
            s["occ"] = {"pos": _p(u), "t": now, "walk": True}
            sa.tac.log(LBL + "%s pushes but its ram stands %.0f m from %s: back to the ram first" % (uid, ramd, g["name"]))
        return False
    if damage or rest:
        s["t"] = now               # attack_building works (or cannot): it goes on
    if now - s["t"] >= RGH1_ORDER_S:
        _hand(sa, st, u, j, g, i, ramd, h, True)
        return True
    return s["mode"] == "through"      # its move order is RGH1's (group), the old steps are skipped
