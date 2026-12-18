"""test_twai_vil1full.py - VIL1 fix 16.12. (owner game test 20261216_184550): the village defence counted only the 12 of 18
enemies in sight (power 1.72, really 0.95), went out of the village and the field step built "Line W" groups. Guard: full
Tactician steps on the real units, places and sight of that battle start, with a control run (switch off = old fault).
The full steps need the Attila map dump and unit data of this PC; without them they print PASS with SKIP."""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import math
import os

import twai_fullarmy as FAR
import twai_paths as P
import twai_tactics as T
import twai_village as V

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


ROWS = [x.split() for x in open(os.path.join(HERE, "testdata", "att_village_start.txt"), encoding="utf-8")
        if x.strip() and x[0] != "#"]
RANGE = {"bows": 150, "hunters": 150, "brigands": 80, "hurlers": 80}
DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "twai_mod", "data")
UNITS, KARTEN = os.path.join(DATA, "twai_units_vanilla.json"), os.path.join(DATA, "twai_karten")
TILE = "settlement_nordic_cities/nordic_city_b"
check("scene: 17 own units, 18 enemies, 12 of them in sight", len(ROWS) == 35
      and sum(r[0][0] == "E" for r in ROWS) == 18 and sum(r[0][0] == "E" and r[5] == "1" for r in ROWS) == 12)
check("switch on by default", V.VIL1_FULL_ON is True and FAR.ARMY1_ON is True)


def units():
    out = []
    for uid, kind, typ, x, z, vis in ROWS:
        rng = next((v for w, v in RANGE.items() if w in typ), None)
        out.append({"id": uid, "side": uid[0], "type": typ, "kind": "ranged" if rng and kind == "inf" else kind,
                    "x": float(x), "z": float(z), "bearing": 180.0 if uid[0] == "E" else 0.0,
                    "men": 80 if kind == "cav" else 40 if "onager" in typ else 160, "routing": False, "moving": False,
                    "visible": vis == "1", "ammo": 1900 if rng else None, "range": rng, "general": uid in ("A1.1", "E1.1"),
                    "gen_set": True, "gen_flag": False, "width": None, "hidden": False, "under_fire": False, "idle": False,
                    "ctl": True, "spear": "spear" in typ or "levy" in typ, "alt": 740.0, "ability": None, "sa_read": True})
    return out


def battle(full, ticks, move=False):
    """Full Tactician steps; move: own units walk to their order (3 m/s), his army marches at the village (2 m/s)."""
    logs, us = [], units()
    t = T.Tactician(T.UnitDB(UNITS), log=logs.append)
    t.anchor, t.face = (230.0, -42.0), (230.0, 230.0)
    t.plan, t.phase, t.phase_since, t.step_since = {"intent": "x", "posture": "defend"}, "form", 0, 0
    t.roles = {u["id"]: "general" if u["id"] == "A1.1" else "missile" if u["kind"] == "ranged" else
               "hammer_left" if u["kind"] == "cav" else "line1" for u in us if u["side"] == "A"}
    t.battle = {"kind": "siege", "ai": "defender", "battle_type": "settlement_unfortified"}
    t.gabil.avail, t.gabil.known = {}, True
    V.state(t)["model"] = V.load(KARTEN, TILE, "minor")
    hist = []
    old, V.VIL1_FULL_ON = V.VIL1_FULL_ON, full
    try:
        for tick in range(8, 8 + ticks):
            t.step({"tick": tick, "phase": "battle", "units": us, "by_id": {u["id"]: u for u in us}, "buildings": {}})
            goal = {i: g["to"] for g in t.last_groups if g.get("to") for i in g.get("units") or ()}
            hist.append(({g["name"]: list(g.get("units") or ()) for g in t.last_groups}, goal))
            if move:
                us = [dict(u) for u in us]
                for u in us:
                    to, v = (goal.get(u["id"]), 3.0) if u["side"] == "A" else ((175.0, 60.0), 2.0)
                    d = math.hypot(to[0] - u["x"], to[1] - u["z"]) if to else 0.0
                    if d > v:
                        u["x"], u["z"] = u["x"] + (to[0] - u["x"]) * v / d, u["z"] + (to[1] - u["z"]) * v / d
    finally:
        V.VIL1_FULL_ON = old
    return t, V.state(t), logs, hist


if not (os.path.isfile(UNITS) and os.path.isdir(KARTEN)):
    print("PASS  SKIP: no Attila unit data or map dump on this PC, the full steps are left out")
else:
    t0, s0, l0, h0 = battle(False, 3)
    check("control (switch off): the old fault, field fight at 1.72", s0["mode"] == "field" and abs(s0["ratio"] - 1.72) < 0.03,
          (s0["mode"], s0["ratio"]))
    check("control: the anchor left the village", t0.anchor[1] > 250, t0.anchor)
    check("control: the field step leads, no gap holder", not any(n.startswith("VIL1 hold") for n in h0[-1][0]), list(h0[-1][0]))
    t, s, logs, h = battle(True, 3)
    check("fix: his full army counts, ratio about 0.95", 0.85 < s["ratio"] < 1.05, s["ratio"])
    check("fix: village defence (hold)", s["mode"] == "hold", s["mode"])
    check("fix: the anchor stays in the village", tuple(round(v) for v in t.anchor) == (230, -42), t.anchor)
    held = [n for n in h[-1][0] if n.startswith("VIL1 hold")]
    check("fix: all 6 entrances are held (VIL6: a gap or a street block, more than one holder on the hot ones)", len(held) >= 6, held)
    check("fix: every one of the 17 units has a village group", len({i for n, v in h[-1][0].items() if n.startswith("VIL1 ") for i in v}) == 17)
    check("fix: no field line group at all", not [n for n in h[-1][0] if not n.startswith("VIL1 ")], list(h[-1][0]))
    check("log names the reason", any("stay and block the gaps" in x for x in logs))
    check("no VIL1 error", not [x for x in logs if "VIL1 error" in x])
    t, s, logs, h = battle(True, 60, move=True)
    check("60 s with his army marching in: still village defence", s["mode"] == "hold")
    first = {n: v for n, v in h[2][0].items() if n.startswith("VIL1 hold")}
    flips = sum(1 for a, b in zip(h[2:], h[3:]) for i in set(a[1]) & set(b[1])
                if math.hypot(a[1][i][0] - b[1][i][0], a[1][i][1] - b[1][i][1]) > 40)
    field = sorted({n for x in h for n in x[0] if not n.startswith("VIL1 ")})
    print("      info: goal jumps over 40 m in 60 s: %d, other group names: %s" % (flips, field[:12]))
    check("60 s: no 'Line' group of the field step", not [n for n in field if n.lower().startswith("line")], field)
    check("60 s: calm orders, at most one goal jump per unit", flips <= 17, flips)
    check("60 s: no error line", not [x for x in logs if "VIL1 error" in x])

# ---------------------------------------------------------------- owner rule 16.12.: the count is known, the place is not
US = units()
ST = {"tick": 8, "units": US, "by_id": {u["id"]: u for u in US}}
SEEN = [u for u in US if u["side"] == "E" and u["visible"]]
check("rule: all 18 enemies are counted, 12 in sight", len(FAR.all_his(ST, SEEN)) == 18 and len(SEEN) == 12)
dead = [dict(u, routing=True) if u["id"] == "E1.3" else dict(u, men=0) if u["id"] == "E1.8" else u for u in US]
check("rule: routing and dead units do not count", len(FAR.all_his({"units": dead}, SEEN)) == 16)
FAR.ARMY1_ALL_ON = False
check("switch off: the visible view", FAR.all_his(ST, SEEN) is SEEN)
FAR.ARMY1_ALL_ON = True
if os.path.isfile(UNITS):
    import twai_defattack as DA
    import twai_river as RIV

    def ratios(shift):
        """foot ratio and river (men) numbers, the hidden units moved by shift metres."""
        us = [dict(u, x=u["x"] + shift, z=u["z"] + shift) if not u["visible"] else u for u in US]
        st = {"tick": 8, "units": us, "by_id": {u["id"]: u for u in us}}
        t = T.Tactician(T.UnitDB(UNITS), log=lambda x: None)
        t.battle = {"kind": "field", "ai": "defender"}
        m = {"mode": None, "cpm": None, "men": None}
        RIV.army_mode(t, st, m)
        return round(DA.foot_ratio(t, st), 3), m["mode"], m["men"], round(V.power_ratio(t, st), 3)
    a, b = ratios(0), ratios(500)
    check("river check counts all his men (2760, not only the seen ones)", a[2][1] == 2760, a)
    check("moving the hidden units changes nothing: no place leaks into the checks", a == b, (a, b))

if fails:
    print("RESULT vil1full: %d FAILED: %s" % (len(fails), "; ".join(fails)))
    raise SystemExit(len(fails))
print("RESULT vil1full: OK (0 errors)")
