"""twai_barricade.py - BAR1 (owner 22.12.2026): street barricades of a city or village.

Owner: the defender has one or more road blocks in the streets. Nobody gets through, his own units neither. Breaking one
takes long, so walking round is always better.

What the map gives: the building list holds `occupiable_barricade` items on the streets (118 of 140 city maps, 3 to 11
each, at most 6 m off a street line). They are places where a barricade CAN stand ("toggleable"; the game text says
"barricades available / remaining"): in 9 sessions of 21. and 22.12. units ran straight over such places. So a street is
closed only on evidence, never from the map alone:
  closed  the game lists some of the places and not the others (or without health): the listed ones stand;
          a listed one loses health;
          an own unit with a move across the place stands still in front of it for STUCK_S, no enemy near.
  open    a unit ran across it (final for this battle); not listed or no health (never built, or broken).
All places listed alike and untouched: no verdict, routes as before, one log line.

Reading: `watch` writes twai_barr_watch.txt once per battle (places and the few item numbers they can have, worked out from
the building sample of twai_mapfp). The bridge (section BAR1) reads only those items and answers with barr= state lines.
Routes: twai_streets.path leaves closed streets out; start, end and shortcut helpers keep a way from crossing a barricade.
No order is written here. Never raises. Log "BAR1:"."""
import math
import os
import time

BAR1_ON = True
KEY = "occupiable_barricade"
FILE = "twai_barr_watch.txt"
ON_EDGE_M = 10.0      # a place this close to a street line closes that street
HALF_MAX_M = 15.0     # half length of the blocked line across the street, at most (else half the street width plus 2 m)
WINDOW_PAD = 2        # item numbers read beyond the window the sample gives
ITEMS_MAX = 150       # never more items than the building sample reads (WSC1: a mass scan stopped the bridge)
ANCHOR_M = 0.5
PASS_SIDE_M = 12.0    # a unit centre this close to the street line at the place ...
PASS_LONG_M = 45.0
PASS_MOVE_M = 12.0    # ... that changes the side by at least this much has run across
PASS_S = 8
STUCK_S = 20
STUCK_M = 3.0
STUCK_NEAR_M = 22.0   # chosen: the centre of a unit whose front stands at the barricade
STUCK_BEYOND_M = 10.0
STUCK_FOE_M = 40.0
HEALTH_DROP = 0.02

_B = {"tac": None, "spots": [], "edges": {}, "sent": False, "said": set(), "hist": {}, "stamp": None, "some": None}


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def reset():
    _B.update(tac=None, spots=[], edges={}, sent=False, said=set(), hist={}, stamp=None, some=None)


def _say(tac, key, text):
    if key not in _B["said"]:
        _B["said"].add(key)
        try:
            tac.log("BAR1: " + text)
        except Exception:  # noqa
            pass


# ---------------------------------------------------------------- places

def model(tac):
    """The street net map of this battle: the village map, else the city map, else None."""
    s = (getattr(tac, "__dict__", None) or {}).get("_vil1") or {}
    m = s.get("model") if isinstance(s, dict) else None
    if m is None or not getattr(m, "nodes", None):
        m = getattr(tac, "city", None)
    return m if m is not None and getattr(m, "nodes", None) else None


def _near_edge(c, p):
    import twai_streets as STR
    es = [e for e in STR.edges(c) if e.get("kind") == "street" and len(e.get("line") or ()) >= 2]
    return min(es, key=lambda e: STR.edge_dist(e, p)) if es else None


def find(c):
    """[{i, k (map number), x, z, eid, dir (unit vector along the street), half, state, why}] of a map model."""
    import twai_stadt as S
    import twai_streets as STR
    out = []
    for n, b in enumerate(getattr(getattr(c, "city", None), "buildings", None) or []):
        if b.get("key") != KEY:
            continue
        p = S.to_game(b["x"], b["y"])
        e = _near_edge(c, p)
        if e is None or STR.edge_dist(e, p) > ON_EDGE_M:
            continue
        a, q = min(zip(e["line"], e["line"][1:]), key=lambda s: STR._seg_d(p, s[0], s[1]))
        L = _d(a, q) or 1.0
        out.append({"i": len(out) + 1, "k": n + 1, "x": p[0], "z": p[1], "eid": e["id"],
                    "dir": ((q[0] - a[0]) / L, (q[1] - a[1]) / L), "state": None, "why": "", "h0": None, "ran": False, "stuck": False,
                    "half": min(HALF_MAX_M, (e.get("width") or 20.0) / 2.0 + 2.0)})
    return out


def closed():
    return [s for s in _B["spots"] if s["state"] == "closed"] if BAR1_ON else []


def _of(c):
    """{edge id: [closed places]} for the street net of c."""
    out = {}
    for s in closed():
        out.setdefault(s["eid"], []).append(s)
    return out


def _side(s, p):
    """(metres along the street from the place, metres beside its line)."""
    dx, dz = p[0] - s["x"], p[1] - s["z"]
    return dx * s["dir"][0] + dz * s["dir"][1], abs(dz * s["dir"][0] - dx * s["dir"][1])


def _hits(s, a, b):
    """True when the straight line a to b runs over the blocked line of the place s."""
    la, lb = _side(s, a)[0], _side(s, b)[0]
    if la * lb > 0 or la == lb:
        return False
    f = la / (la - lb)
    return _side(s, (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))[1] <= s["half"]


def cross(a, b):
    """The closed place the straight line a to b runs over, or None."""
    try:
        return next((s for s in closed() if _hits(s, a, b)), None)
    except Exception:  # noqa
        return None


def cross_way(pts):
    pts = [tuple(p[:2]) for p in pts or ()]
    return next((s for s in (cross(a, b) for a, b in zip(pts, pts[1:])) if s), None)


# ---------------------------------------------------------------- street net (twai_streets, twai_vil5, twai_streetcav)

def shut(c, avoid):
    """avoid plus the closed streets (avoid itself when none is closed)."""
    try:
        cl = closed()
        return set(avoid or ()) | {s["eid"] for s in cl} if cl else avoid
    except Exception:  # noqa
        return avoid


def end_ok(c, e, n, p):
    """False when a closed place on the street e lies between its end at the node n and the point p on it."""
    try:
        for s in _of(c).get(e["id"], ()):
            ln = e["line"]
            q = min((ln[0], ln[-1]), key=lambda x: _d(x, c.nodes[n]["c"]))
            if _side(s, q)[0] * _side(s, p)[0] < 0:
                return False
        return True
    except Exception:  # noqa
        return True


def src(c, p, nodes):
    """Start nodes of a unit at p without the end of its street that lies behind a closed place."""
    try:
        if not nodes or len(nodes) < 2 or not closed():
            return nodes
        import twai_streets as STR
        k = STR.locate(c, p)
        e = next((x for x in STR.edges(c) if k and k[0] == "e" and x["id"] == k[1]), None)
        return nodes if e is None else {n: d for n, d in nodes.items() if end_ok(c, e, n, p)}
    except Exception:  # noqa
        return nodes


def dst(c, e, p, n):
    """End node n of the street e for the point p on it, or the other end when a closed place lies between."""
    try:
        o = e["b"] if n == e["a"] else e["a"]
        return o if not end_ok(c, e, n, p) and end_ok(c, e, o, p) else n
    except Exception:  # noqa
        return n


# ---------------------------------------------------------------- the few item numbers to read

def windows(c, fp, spots):
    """([(first, last)] game item numbers the places can have, reason). The sample's items found on the map give the shift
    map number minus game number on both sides of the places (two in a row, a single one can be a double)."""
    import twai_stadt as S
    import twai_wallkey as WK
    blds, by, an = c.city.buildings, {}, []
    if not isinstance(fp, dict) or not fp.get("count"):
        return [], "no building sample (%s)" % (fp if isinstance(fp, str) else "count missing")
    for i, b in enumerate(blds):
        by.setdefault(WK.clean(b.get("key")), []).append((i + 1, S.to_game(b["x"], b["y"])))
    for gk, p, q, name in fp.get("items") or ():
        p = p or q
        hit = [k for k, g in by.get(WK.clean(name), ()) if p and _d(g, p) <= ANCHOR_M]
        if len(hit) == 1:
            an.append((gk, hit[0]))
    an.sort()
    good = [a for j, a in enumerate(an) if any(0 <= n < len(an) and an[n][1] - an[n][0] == a[1] - a[0] for n in (j - 1, j + 1))]
    good.append((fp["count"], len(blds)))   # the ends of both lists belong together
    out = []
    for s in spots:
        lo = [a for a in good if a[1] <= s["k"]]
        hi = [a for a in good if a[1] >= s["k"]]
        if not lo or not hi:
            return [], "no known building before place %d" % s["i"]
        off = [lo[-1][1] - lo[-1][0], hi[0][1] - hi[0][0]]
        out.append([max(1, s["k"] - max(off) - WINDOW_PAD), min(fp["count"], s["k"] - min(off) + WINDOW_PAD)])
    out.sort()
    join = [out[0]]
    for a, b in out[1:]:
        if a <= join[-1][1] + 1:
            join[-1][1] = max(b, join[-1][1])
        else:
            join.append([a, b])
    n = sum(b - a + 1 for a, b in join)
    if n > ITEMS_MAX:
        return [], "%d items to read, more than %d" % (n, ITEMS_MAX)
    return [tuple(w) for w in join], ""


def _ask(tac, c, spots):
    """Write the request for the bridge once the building sample of this battle is there."""
    import twai_mapfp as F
    import twai_paths as P
    if time.time() - (_B["stamp"] or 0) < 3.0:
        return
    _B["stamp"] = time.time()
    fp = F.read(P.game_dir())
    if not isinstance(fp, dict):
        _say(tac, "nofp", "the game is not asked yet: %s" % fp)
        return
    _B["sent"] = True
    w, why = windows(c, fp, spots)
    if not w:
        _say(tac, "nowin", "the game cannot be asked which places are built (%s); only what units show counts" % why)
        return
    path = os.path.join(P.game_dir(), FILE)
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write("time=%d\n" % time.time() + "".join("spot=%d,%.1f,%.1f\n" % (s["i"], s["x"], s["z"]) for s in spots)
                + "".join("items=%d,%d\n" % x for x in w) + "end\n")
    os.replace(path + ".tmp", path)
    _say(tac, "ask", "asks the game about %d places, item numbers %s" % (len(spots), ", ".join("%d to %d" % x for x in w)))


# ---------------------------------------------------------------- evidence

def _set(tac, s, state, why):
    if s["state"] == state or (s["ran"] and state == "closed"):
        return
    s["state"], s["why"] = state, why
    tac.log("BAR1: barricade place %d at (%d, %d) is %s: %s" % (s["i"], round(s["x"]), round(s["z"]), state.upper(), why))
    if state == "closed":      # running walks over it end, the next tick plans round it
        mem = (getattr(tac, "__dict__", None) or {}).get("_rtdef") or {}
        for uid in [u for u, r in mem.items() if cross_way((r.get("pts") or [])[max(0, (r.get("k") or 0) - 1):])]:
            mem.pop(uid, None)


def _from_game(tac, st, spots):
    rd = st.get("barricades")
    if not rd:
        return
    up = {}
    for s in spots:
        r = rd.get(s["i"])
        if r is None:
            return                          # the answer is not complete yet
        up[s["i"]] = bool(r.get("k")) and (r.get("health") is None or r["health"] > 0)
        h = r.get("health")
        if up[s["i"]] and h is not None:
            s["h0"] = h if s["h0"] is None else max(h, s["h0"])
    if not any((rd[s["i"]] or {}).get("k") for s in spots):   # none found: none is built, or the numbers were wrong
        _say(tac, "none", "the game lists none of the %d places: no street is closed until a unit gets stuck" % len(spots))
        return
    if _B["some"] is None:                  # judged once, on the first answer: later a broken one says nothing of the others
        _B["some"] = any(up.values()) and not all(up.values())
    some = _B["some"]
    for s in spots:
        h = (rd[s["i"]] or {}).get("health")
        if not up[s["i"]]:
            if s["stuck"] and not (rd[s["i"]] or {}).get("k"):
                continue                    # a unit showed that something stands there
            _set(tac, s, "open", "broken" if s["state"] == "closed" else "the game lists no barricade there")
        elif s["h0"] is not None and h is not None and h < s["h0"] - HEALTH_DROP:
            _set(tac, s, "closed", "it is being attacked (health %.2f)" % h)
        elif some and s["state"] is None:
            _set(tac, s, "closed", "the game lists it, others not")
    if all(up.values()) and all(s["state"] is None for s in spots):
        _say(tac, "alike", "the game lists all %d places alike (health %s): no street is closed until a unit gets stuck" % (
            len(spots), ", ".join(str((rd[s["i"]] or {}).get("health")) for s in spots)))


def _from_units(tac, st, spots, orders):
    now, H = st.get("tick") or 0, _B["hist"]
    foes = [u for u in st.get("units") or () if not str(u.get("id")).startswith("A") and (u.get("men") or 0) > 0]
    live = set()
    for u in st.get("units") or ():
        uid, p = u.get("id"), (u.get("x"), u.get("z"))
        if None in p or u.get("kind") == "ship" or not (u.get("men") or 0) > 0:
            continue
        live.add(uid)
        h = H.setdefault(uid, {"side": {}, "at": p, "t": now, "goal": None})
        for s in spots:
            a, w = _side(s, p)
            if w > PASS_SIDE_M or abs(a) > PASS_LONG_M:
                h["side"].pop(s["i"], None)
                continue
            old = h["side"].get(s["i"])
            if old and old[1] * a < 0 and abs(a - old[1]) >= PASS_MOVE_M and now - old[0] <= PASS_S:
                if s["state"] != "open" or not s["ran"]:
                    _set(tac, s, "open", "%s ran across it" % uid)
                    s["ran"] = True
            if not old or abs(a) >= 1.0:
                h["side"][s["i"]] = (now, a)
        o = (orders or {}).get(uid)
        goal = (o[1], o[2]) if o and o[0] == "move" else None
        if _d(p, h["at"]) > STUCK_M or goal is None or h["goal"] is None or _d(goal, h["goal"]) > 10.0:
            h.update(at=p, t=now, goal=goal)
            continue
        if now - h["t"] < STUCK_S or any(_d(p, (f["x"], f["z"])) < STUCK_FOE_M for f in foes if f.get("x") is not None):
            continue
        for s in spots:
            a, w = _side(s, p)
            if s["state"] != "closed" and not s["ran"] and w <= s["half"] and abs(a) <= STUCK_NEAR_M and _hits(s, p, goal) \
                    and abs(_side(s, goal)[0]) >= STUCK_BEYOND_M:
                s["stuck"] = True
                _set(tac, s, "closed", "%s has a way across it and stands still for %d s" % (uid, now - h["t"]))
    for uid in [k for k in H if k not in live]:
        H.pop(uid, None)


def watch(tac, st, orders):
    """Once per tick after the orders are made: which barricade places of this battle stand. Changes no order."""
    if not BAR1_ON:
        return
    try:
        if _B["tac"] is not tac:
            reset()
            _B["tac"] = tac
        c = model(tac)
        if c is None:
            return
        if not _B["edges"].get("done"):
            _B["edges"]["done"] = True
            _B["spots"] = find(c)
            if _B["spots"]:
                _say(tac, "map", "%d places where the defender can build a barricade: %s" % (len(_B["spots"]), ", ".join(
                    "(%d, %d)" % (round(s["x"]), round(s["z"])) for s in _B["spots"])))
        spots = _B["spots"]
        if not spots:
            return
        if not _B["sent"]:
            _ask(tac, c, spots)
        if st.get("phase") == "deploy":
            return                          # the defender still builds
        _from_game(tac, st, spots)
        _from_units(tac, st, spots, orders)
    except Exception as ex:  # noqa
        _say(tac, "err", "error, places not watched this tick: %r" % (ex,))
