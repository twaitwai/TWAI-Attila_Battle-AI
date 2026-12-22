"""twai_dockmore.py - DCK1 (owner siege test 20261222_124227): every tower and ladder gets a dock.

Finding: four towers, but choose_sector found only 2 docking pieces (it widens the search only when it finds none). Two
crews waited "for a free dock or gate" for over two minutes, one tower never moved.

Rule: in the assault, when the tower and ladder crews (not the ram) are more than the docks of the sector, the search is
widened in steps with the existing constants (170 m gap 28, 170/20, 260/28, 260/20; spacing ATT_DOCK_SPACING_M). Taken:
the choice with a dock for every crew, among those first one with all docks on the gate's side of the wall, then the
smallest total way of the crews. None has enough: the one with the most. Never fewer docks than before. Pieces with a job
or a docked tower stay. With enough docks nothing changes at all.

The new pieces are handed out by the smallest total way (pick), so the towers do not cross (the first picks run before the
vehicle kinds are known, TWX1 cannot order them yet).

Hooks: twai_siege._new_jobs (widen before the free docks, pick at the dock choice). Switch DCK1_ON. State sa._dck1.
Log "DCK1:". Never raises.
"""
import itertools
import math

DCK1_ON = True
DCK1_SIDE_COS = 0.7     # guessed: a dock whose outward direction differs more than 45 degrees from the gate's lies round a corner
DCK1_SEARCH_MAX = 7     # guessed: more crews than this: the assignment is greedy (the permutations grow too fast)
_CREW = ("tower", "ladder", "engine")
LBL = "DCK1: "


def _sg():
    return __import__("twai_siege")


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _mem(sa):
    return sa.__dict__.setdefault("_dck1", {"key": None, "want": {}, "err": False})


def _norm(x, z):
    n = math.hypot(x, z)
    return (x / n, z / n) if n else (0.0, 0.0)


def _gate_dir(sa, gate):
    o = gate.get("outside")
    if o:
        return _norm(o[0] - gate["pos"][0], o[1] - gate["pos"][1])
    army = sa.sector.get("army") or (0.0, 0.0)
    return _norm(army[0] - gate["pos"][0], army[1] - gate["pos"][1])


def _round_corner(dock, gdir):
    p, front = dock
    n = _norm(front[0] - p["pos"][0], front[1] - p["pos"][1])
    return n[0] * gdir[0] + n[1] * gdir[1] < DCK1_SIDE_COS


def crews(sa, foot, gate):
    """The foot units with a tower or ladder that have no job yet. Without a ram the first engine goes to the gate."""
    out = [u for u in foot if sa.kinds.get(u["id"]) in _CREW and u["id"] not in sa.no_equip and u["id"] not in sa.jobs]
    gate_taken = any(j.get("what") == "gate" for j in sa.jobs.values()) or any(
        sa.kinds.get(u["id"]) == "ram" and u["id"] not in sa.no_equip for u in foot)
    if not gate_taken:
        e = next((u for u in sorted(out, key=lambda u: _d((u["x"], u["z"]), gate["pos"]))
                  if sa.kinds.get(u["id"]) == "engine"), None)
        if e is not None:
            out.remove(e)
    return out


def _assign(units, docks, gdir):
    """(docks used, docks used round a corner, total way, {uid: k}) of the best assignment of units to docks."""
    k = min(len(units), len(docks))
    if not k:
        return 0, 0, 0.0, {}
    cost = lambda u, d: (1 if _round_corner(d, gdir) else 0, _d((u["x"], u["z"]), d[1]))   # noqa: E731
    best = None
    if len(units) > DCK1_SEARCH_MAX:
        left, pairs = list(docks), []
        for u in units[:k]:
            d = min(left, key=lambda d: cost(u, d))
            left.remove(d)
            pairs.append((u, d))
        best = pairs
    else:
        key = None
        for us in itertools.combinations(units, k):
            for ds in itertools.permutations(docks, k):
                cs = [cost(u, d) for u, d in zip(us, ds)]
                c = (sum(a for a, _b in cs), sum(b for _a, b in cs))
                if key is None or c < key:
                    key, best = c, list(zip(us, ds))
    cs = [cost(u, d) for u, d in best]
    return k, sum(a for a, _b in cs), sum(b for _a, b in cs), {u["id"]: d[0]["k"] for u, d in best}


def _spaced(docks, p):
    return all(_d(p["pos"], q["pos"]) >= _sg().ATT_DOCK_SPACING_M for q, _f in docks)


def widen(sa, st, foot, gate):
    """_new_jobs, before the free docks: more docks when the crews are more than the sector has."""
    if not DCK1_ON or sa.phase != "assault" or not sa.sector:
        return
    try:
        SG = _sg()
        m = _mem(sa)
        old = list(sa.sector["docks"])
        want_crews = crews(sa, foot, gate)
        held = {j["k"] for j in sa.jobs.values() if j.get("what") == "wall piece"} | set(sa.docked)
        need = len(want_crews) + len(held)
        key = (tuple(sorted(u["id"] for u in want_crews)), tuple(sorted(held)), gate.get("k"),
               tuple(p["k"] for p, _f in old))
        if not want_crews or need <= len(old) or key == m["key"]:
            return
        m["key"] = key
        gdir = _gate_dir(sa, gate)
        army = sa.sector.get("army")
        if army is None:
            army = (sum(u["x"] for u in foot) / len(foot), sum(u["z"] for u in foot) / len(foot))
        keep = [(p, f) for p, f in old if p["k"] in held]
        best = None
        for sec_m, gap_m in ((SG.ATT_SECTION_M, SG.ATT_GATE_GAP_M), (SG.ATT_SECTION_M, SG.ATT_GATE_GAP_MIN_M),
                             (SG.ATT_SECTION_FAR_M, SG.ATT_GATE_GAP_M), (SG.ATT_SECTION_FAR_M, SG.ATT_GATE_GAP_MIN_M)):
            cands = sorted(sa.dock_candidates(gate, army, sec_m, gap_m), key=lambda c: c[0])
            docks = list(keep)
            for _dd, p, front in cands:
                if len(docks) >= max(SG.ATT_DOCK_PIECES, need):
                    break
                if _spaced(docks, p):
                    docks.append((p, front))
            free = [(p, f) for p, f in docks if p["k"] not in held]
            used, corner, way, want = _assign(want_crews, free, gdir)
            score = (-used, corner, way)
            if best is None or score < best[0]:
                best = (score, docks, want, sec_m, gap_m)
        score, docks, want, sec_m, gap_m = best
        if -score[0] <= len([1 for p, _f in old if p["k"] not in held]):
            return      # the wider search has nothing more
        m["want"] = want
        picked = set(want.values()) | held
        docks = [(p, f) for p, f in docks if p["k"] in picked or not _round_corner((p, f), gdir)]
        for p, f in old:      # never fewer docks than before
            if len(docks) >= len(old):
                break
            if _spaced(docks, p):
                docks.append((p, f))
        if len(docks) < len(old):
            return
        sa.sector["docks"] = docks
        sa.tac.log(LBL + "%d tower and ladder crews, %d docking pieces: wider search (%.0f m from the gate, %.0f m from gates "
                   "and towers): %d pieces %s%s" % (
                       need, len(old), sec_m, gap_m, len(docks),
                       ", ".join("%d (%.0f, %.0f)" % (p["k"], p["pos"][0], p["pos"][1]) for p, _f in docks),
                       "" if -score[0] >= len(want_crews) else ", still %d short" % (len(want_crews) + score[0])))
    except Exception as ex:  # noqa
        _fail(sa, ex, "widen")


def pick(sa, u, free_docks):
    """_new_jobs: the (piece, front) the widened search planned for u, or None."""
    if not DCK1_ON:
        return None
    try:
        k = (getattr(sa, "_dck1", None) or {}).get("want", {}).get(u["id"])
        return next((pf for pf in free_docks if pf[0]["k"] == k), None) if k is not None else None
    except Exception as ex:  # noqa
        _fail(sa, ex, "pick")
        return None


def _fail(sa, ex, what):
    try:
        m = _mem(sa)
        if not m["err"]:
            m["err"] = True
            sa.tac.log(LBL + "error %r (%s)" % (ex, what))
    except Exception:  # noqa
        pass
