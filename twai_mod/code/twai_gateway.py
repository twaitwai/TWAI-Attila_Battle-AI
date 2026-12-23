"""twai_gateway.py - GAW1: which part of a gate the attack order must name, and free riders burn a second gate.

Owner 22.12.: "isn't there a rule that lets units set another gate on fire? here it would be good to burn the other gate with
the riders, who only stand around"; and: a ram always rams when the attack order on the gate comes in melee mode.
Cause: the rule was there (Z13z4 burn_step, SCV1 rh_burn), its order never worked. In every recorded Attila battle
attack_building(b) moved units with towers to their wall piece, but on a gate item it did nothing (20261221_134418 to
20261222_143026: riders 0 to 3 m in 240 s, no ram moved, no damage; it did not even replace an old move order). The bridge
kept the first form that raised no error, "(b)", so no other form was ever tried on a gate.
Fix 22.12. (session 20261222_150618): (b,true) answered "building piece index out of range", so the second argument is the
number of a part of the building. A "form" is now attack_building(b, n) with part n = 1, 2, ... The trial of that session
was void: the executor drops unknown group fields, the riders got the plain order; the form now goes by _ST["unit"].

1. Trial (GAW1_PROBE_ON): one free melee rider unit far from the gate halts GAW1_HALT_S, then gets one form for
   GAW1_TRY_S. GAW1_MOVED_M nearer to the gate: this form works, it is used for every gate order of the battle (ram,
   burners: way(), read by twai_exec.unit_order). An enemy within GAW1_FOE_M stops the trial, it starts that form again.
   A form that is refused or does nothing is only passed over. attack_location is not tried (it crashed the game, LND2probe).
   GAW1_KNOWN (22.12., after three battles with the same winner): that form counts from the start, no trial; when the
   burners do no damage with it, the trial runs after all.
2. Burn (GAW1_BURN_ON), only with a form that works: at most GAW1_UNITS free melee riders, one free rider unit stays back
   for the general, go to the closed gate with the lowest health that has no ram, once no tower or ladder is under way any
   more (docked, or GAW1_WAIT_S after the first step: an open gate must not pull their crews along the wall, SOG1).
   No health lost for GAW1_IDLE_S at the gate, or GAW1_MAX_S in all: they come back, that gate is not tried again.
   Owner 22.12. (20261222_171248: they set off 2:40 into the assault, the attack order only walks, the ram's gate broke
   first and they were called back): GAW1_EARLY_ON sends them at once at the run to a point GAW1_STAND_M in front of the
   gate; when the assault reaches the wall they gallop to it, and the attack order comes there. Within GAW1_FINISH_M they
   finish their gate although another one is open.
   SGB1 runs before: riders that help the general are not taken.
3. The ram (RGH1) tries the forms itself, one per attack order, while the trial has no result: ram_way().
The bridge gets the form as ,way=<n> (twai_battle4f.lua, twai_gwy; crash guard twai_gateway<n>_bad.txt per form).
Log "GAW1:". State sa._gaw1 and the module level _ST (one battle). Never raises.
"""
import twai_siegegenbox as SGB
from twai_unitq import dist_pt as _d
from twai_unitq import xz_pos as _p

GAW1_ON = True          # switch (owner 22.12.)
GAW1_PROBE_ON = True
GAW1_BURN_ON = True
GAW1_WAYS = (1, 2, 3, 4, 5, 6)      # part numbers, twai_battle4f.lua twai_gwy takes 1 to 8
NAMES = {n: "part %d" % n for n in GAW1_WAYS}
GAW1_KNOWN = 2           # this form moved units to a gate in 165134, 170338 and 171248: used from the start; None: trial first
GAW1_EARLY_ON = True     # owner 22.12.: the burners ride out at once, wait out of reach and gallop to the gate
GAW1_STAND_M = 235.0     # out of tower range (220 m, unit data of 171248)
GAW1_NEAR_M = 30.0       # chosen: gallop to this far before the gate, then the attack order (it only walks)
GAW1_FINISH_M = 150.0    # chosen: this near to their gate they finish it although another gate is open
GAW1_TOWER_M = 60.0     # chosen: a tower this near to its wall piece docks before riders burn a gate open
GAW1_HALT_S = 4         # chosen: stands before each form (an old move order must not look like a success)
GAW1_TRY_S = 12         # chosen: riders turn and start within this
GAW1_MOVED_M = 8.0      # chosen: this much nearer to the gate
GAW1_FAR_M = 60.0       # chosen: the trial unit stands at least this far from the gate
GAW1_FOE_M = 90.0       # chosen: no trial with an enemy this near
GAW1_UNITS = 2          # as ATT_BURN_UNITS
GAW1_WAIT_S = 420       # as SOG1: towers under way hold the burners back at most this long
GAW1_AT_M = 45.0        # chosen: at the gate (unit middle)
GAW1_IDLE_S = 30        # chosen: within GAW1_AT_M, no step nearer and no damage (the walk itself does not count, 182025)
GAW1_GATE_M = 15.0      # chosen: right at the gate (182025: the first damage came at 5 m)
GAW1_BURN_S = 60        # chosen: right at the gate without damage
GAW1_START_S = 15       # chosen: this long after the assault begins the towers may still have no job (182025: 1 to 2 s)
GAW1_MAX_S = 300        # chosen: in all, while the gate took no damage
GAW1_FREE_M = 60.0      # as ATT_BURN_FREE_M, enemies outside the walls only
LBL = "GAW1: "
MELEE = ("shock_cav", "melee_cav")

_ST = {"sa": None, "gates": frozenset(), "win": None, "unit": {}, "sure": False}


def _mem(sa, now):
    m = getattr(sa, "_gaw1", None)
    if m is None:
        m = sa._gaw1 = {"t0": now, "i": 0, "try": None, "burn": None, "done": set()}
        gates = getattr(getattr(sa.tac, "city", None), "gates", None) or []
        _ST.update(sa=id(sa), gates=frozenset(g["k"] for g in gates if g.get("k") is not None), win=GAW1_KNOWN, unit={}, sure=False)
    return m


def way(k, uid=None):
    """Form number for an attack order on building k (twai_exec), or None: the old order. Never raises."""
    if not GAW1_ON or k not in _ST["gates"]:
        return None
    return (None if _ST["sure"] else _ST["unit"].get(uid)) or _ST["win"]


def won():
    return _ST["win"] if GAW1_ON else None


def ram_way(uid, n):
    """RGH1: the form of the n-th attack order of ram crew uid; returns its name for the log ("" when switched off)."""
    if not GAW1_ON or not _ST["gates"]:
        return ""
    if _ST["win"] is None or not _ST["sure"]:      # GAW1_KNOWN is not proven in this battle: it comes first, then the others
        ws = sorted(GAW1_WAYS, key=lambda w: w != _ST["win"])
        _ST["unit"][uid] = ws[n % len(ws)]
    return NAMES[way(next(iter(_ST["gates"])), uid)]


def has_ram(sa, st):
    """A living, not routing crew with a ram: the sector gate is the ram's (SCV1 rh_burn then leaves it alone)."""
    if __import__("twai_ramswap").pending(sa):       # RSW1: the ram changes its crew, it still has the gate
        return True
    return bool(GAW1_ON and [u for u in sa.tac.own(st) if sa.kinds.get(u["id"]) == "ram" and not u.get("routing")
                             and (u.get("men") or 0) > 0      # a crew about to rout (SCV1 foot_out) holds no gate for the ram
                             and __import__("twai_siegecav").foot_out(sa.tac, st, u) not in ("about to rout", "broken")])


def groups(sa, st, foes, cav, busy, now):
    """Hook in SiegeAttack.step right after SGB1: [(group, why)]; the used units are added to busy."""
    if not GAW1_ON:
        return []
    try:
        return _groups(sa, st, foes, cav, busy, now)
    except Exception as ex:  # noqa
        sa.tac.log(LBL + "error %r, no trial and no burning" % (ex,))
        return []


def _groups(sa, st, foes, cav, busy, now):
    m = _mem(sa, now)
    if (sa.open_gates and not _finish(sa, st, m)) or sa.phase not in ("assault", "breach", "city"):
        _stop(sa, st, m, "a gate is open" if sa.open_gates else "phase %s" % sa.phase)
        m["try"] = None
        return []
    gates = [g for g in sa.tac.city.gates if g.get("k") is not None and not sa.gate_open(st, g)]
    riders = [u for u in SGB._free_riders(sa, st, cav, busy, foes) if not sa.tac.contacts(u, foes)]
    mel = [u for u in riders if sa.tac.eff_role(u) in MELEE]
    if not gates:
        return []
    if _ST["win"] is None:
        return _trial(sa, m, foes, gates, mel, busy, now) if GAW1_PROBE_ON else []
    return _burn(sa, st, m, foes, gates, riders, mel, cav, busy, now) if GAW1_BURN_ON else []


def _order(u, g):
    return {"name": "GAW1 gate %s" % u["id"], "units": [u["id"]], "task": "assault", "building": g["k"],
            "building_pos": list(g["pos"]), "run": True, "melee": True}


def _halt(u):
    return {"name": "GAW1 halt %s" % u["id"], "units": [u["id"]], "task": "halt", "pure": True}


def _trial(sa, m, foes, gates, mel, busy, now):
    if m["i"] >= len(GAW1_WAYS):
        return []
    t = m["try"]
    ok = [u for u in mel if not [e for e in foes if _d(_p(e), _p(u)) < GAW1_FOE_M]
          and min(_d(_p(u), g["pos"]) for g in gates) >= GAW1_FAR_M]
    u = next((u for u in ok if t and u["id"] == t["u"]), None)
    if u is None:       # first step, or the unit is needed elsewhere: this form from the start with another one
        if not ok:
            m["try"] = None
            return []
        u = ok[0]
        t = m["try"] = {"u": u["id"], "t": now, "d": None, "k": min(gates, key=lambda g: _d(_p(u), g["pos"]))["k"]}
    g = next((g for g in gates if g["k"] == t["k"]), None)
    if g is None:
        m["try"] = None
        return []
    busy.add(u["id"])
    w, d = GAW1_WAYS[m["i"]], _d(_p(u), g["pos"])
    if now - t["t"] < GAW1_HALT_S:
        return [(_halt(u), "stands for a trial of the attack order on a gate (GAW1)")]
    if t["d"] is None:
        t["d"], t["t1"] = d, now
    if t["d"] - d >= GAW1_MOVED_M:
        _ST["win"], _ST["sure"], m["try"] = w, True, None
        sa.tac.log(LBL + "attack order form %d %s works on %s: %s came %.0f m nearer in %d s; every gate order uses it" % (
            w, NAMES[w], g["name"], u["id"], t["d"] - d, now - t["t1"]))
        return [(_halt(u), "trial of the attack order done (GAW1)")]
    if now - t["t1"] >= GAW1_TRY_S:
        sa.tac.log(LBL + "attack order form %d %s on %s: %s moved %.0f m nearer in %d s, no effect" % (
            w, NAMES[w], g["name"], u["id"], t["d"] - d, now - t["t1"]))
        m["i"] += 1
        t.update(t=now, d=None)
        if m["i"] >= len(GAW1_WAYS):
            m["try"] = None
            sa.tac.log(LBL + "no form of the attack order moves riders to a gate: no burning in this battle")
        return [(_halt(u), "trial of the attack order (GAW1)")]
    _ST["unit"][u["id"]] = w      # read by twai_exec.unit_order through way()
    return [(_order(u, g), "trial: attack order form %d on %s (GAW1)" % (w, g["name"]))]


def _health(st, k):
    return ((st.get("buildings") or {}).get(k) or {}).get("health")


def _stop(sa, st, m, why):
    b = m["burn"]
    if b is None:
        return
    m["burn"] = None
    h = _health(st, b["k"])
    sa.tac.log(LBL + "%s leave %s: %s, gate health %s (%s at the start)" % (
        ", ".join(b["units"]), b["name"], why, "?" if h is None else "%.3f" % h, "?" if b["h0"] is None else "%.3f" % b["h0"]))


def _finish(sa, st, m):
    """Another gate is open: burners that are already close to theirs go on."""
    b = m["burn"]
    if not (GAW1_EARLY_ON and b and b.get("go")):
        return False
    g = next((x for x in sa.tac.city.gates if x.get("k") == b["k"]), None)
    return g is not None and any(u["id"] in b["units"] and _d(_p(u), g["pos"]) <= GAW1_FINISH_M for u in sa.tac.own(st))


def _ahead(g, dist, n=0):
    """The point dist m in front of gate g (outer side), the n-th unit 45 m beside the first."""
    o = g.get("outside") or g["pos"]
    x, z = o[0] - g["pos"][0], o[1] - g["pos"][1]
    ln = (x * x + z * z) ** 0.5 or 1.0
    x, z = x / ln, z / ln
    side = 45.0 * n if dist > 60.0 else 12.0 * n
    return g["pos"][0] + x * dist - z * side, g["pos"][1] + z * dist + x * side


def _ride(u, p, g):
    return {"name": "GAW1 ride %s" % u["id"], "units": [u["id"]], "task": "move", "to": list(p), "shape": "free",
            "positions": [{"unit": u["id"], "x": p[0], "z": p[1]}], "face": list(g["pos"]), "run": True}


def _under_way(sa, st, m, now):
    """Towers or ladders still far from their wall piece, or the assault has just begun and they have no job yet."""
    if now - m.setdefault("ta", now) < GAW1_START_S:
        return True
    own = {u["id"]: u for u in sa.tac.own(st)}
    return now - m["t0"] < GAW1_WAIT_S and any(
        j.get("what") != "gate" and j.get("k") not in sa.docked
        and not (j.get("pos") and uid in own and _d(_p(own[uid]), tuple(j["pos"])) <= GAW1_TOWER_M) for uid, j in sa.jobs.items())


def _burn(sa, st, m, foes, gates, riders, mel, cav, busy, now):
    c, b = sa.tac.city, m["burn"]
    if b is None:
        if sa.burn is not None or (not GAW1_EARLY_ON and _under_way(sa, st, m, now)):
            return []
        ram = {j.get("k") for j in sa.jobs.values() if j.get("what") == "gate"}
        if has_ram(sa, st):
            ram.add(sa.sector["gate"].get("k"))
        ram |= __import__("twai_noequip").gates(sa)   # NEQ1: two foot units destroy these
        out = [e for e in foes if not e.get("routing") and c.is_inside(e["x"], e["z"]) is not True
               and sa.tac.elevated(e) is not True]
        gs = [g for g in gates if g["k"] not in ram and g["name"] not in m["done"]
              and not [e for e in out if _d(_p(e), g["pos"]) < GAW1_FREE_M]]
        n = min(GAW1_UNITS, len(riders) - 1)      # one free rider unit stays back
        if not gs or n < 1 or not mel:
            return []

        def rank(g):
            h = _health(st, g["k"])
            return (1.0 if h is None else round(h, 1), min(_d(_p(u), g["pos"]) for u in mel))
        g = min(gs, key=rank)
        pick = sorted(mel, key=lambda u: _d(_p(u), g["pos"]))[:n]
        h = _health(st, g["k"])
        b = m["burn"] = {"k": g["k"], "name": g["name"], "units": [u["id"] for u in pick], "t": now, "h0": h, "h": h, "ht": None,
                             "go": not GAW1_EARLY_ON, "at": None}
        sa.tac.log(LBL + "%s go to burn %s (health %s, no ram there), melee mode, form %s" % (
            ", ".join(b["units"]), g["name"], "?" if h is None else "%.3f" % h, NAMES[_ST["win"]]))
    g = next((g for g in gates if g["k"] == b["k"]), None)
    us = [u for u in cav if u["id"] in b["units"] and u["id"] not in busy and not u.get("routing")   # right at the gate the
          and (u.get("men") or 0) > 0 and not sa.tac.contacts(u, foes)]                               # city map may say "inside"
    if g is None or not us:
        _stop(sa, st, m, "the gate is open" if g is None else "they are needed elsewhere or in melee")
        return []
    h = _health(st, g["k"])
    if h is not None and (b["h"] is None or h < b["h"] - 0.0005):
        if b["h"] is not None and b["ht"] is not None and not b.get("hit"):
            b["hit"] = _ST["sure"] = True
            sa.tac.log(LBL + "%s takes damage from the riders: health %.3f" % (g["name"], h))
        b["h"] = h
        if b["ht"] is not None:
            b["ht"] = now
    d = min(_d(_p(u), g["pos"]) for u in us)
    if d <= GAW1_AT_M and (b["ht"] is None or d < b["near"] - 1.0):      # the clock runs from the last step nearer
        b["ht"], b["near"] = now, d
    if not b["go"]:
        if _under_way(sa, st, m, now):
            for u in us:
                busy.add(u["id"])
            return [(_ride(u, _ahead(g, GAW1_STAND_M, b["units"].index(u["id"])), g),
                     "rides out to %s, waits there for the assault (GAW1)" % g["name"]) for u in us]
        b["go"], b["t"] = True, now
        sa.tac.log(LBL + "the assault reaches the wall: %s gallop to %s" % (", ".join(u["id"] for u in us), g["name"]))
    wait = GAW1_BURN_S if b["ht"] is not None and b["near"] <= GAW1_GATE_M else GAW1_IDLE_S
    idle = b["ht"] is not None and now - b["ht"] >= wait
    if idle or (now - b["t"] >= GAW1_MAX_S and not b.get("hit")):
        if _ST["sure"] or not GAW1_PROBE_ON:
            m["done"].add(g["name"])
        else:
            _ST["win"] = None       # GAW1_KNOWN did nothing here: the trial looks for another form
        _stop(sa, st, m, "no damage in %d s at the gate (%.0f m)" % (wait, b["near"]) if idle else "time")
        return []
    for u in us:
        busy.add(u["id"])
    out = []
    for u in us:
        n = b["units"].index(u["id"])
        at = b["at"] = b["at"] or set()
        if u["id"] not in at and (not g.get("outside") or _d(_p(u), g["pos"]) <= GAW1_AT_M):
            at.add(u["id"])
        out.append((_order(u, g), "sets %s on fire (GAW1)" % g["name"]) if u["id"] in at or not GAW1_EARLY_ON
                   else (_ride(u, _ahead(g, GAW1_NEAR_M, n), g), "gallops to %s to burn it (GAW1)" % g["name"]))
    return out
