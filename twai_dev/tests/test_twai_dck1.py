"""test_twai_dck1.py - DCK1 (owner siege test 20261222_124227): every tower and ladder gets a dock. The search is
widened only when the crews are more than the docks. Real SiegeAttack._new_jobs on a stub city; the map checks at the end
run only where the (untracked) map data of eastern_city_a is there. Start: python twai_dev\\tests\\test_twai_dck1.py"""
import _twaipath  # noqa: F401,E402

import os

import twai_dockmore as DK
import twai_siege as SG
from _siegescene import World, unit

fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def piece(k, x, z, out=(10.0, 0.0)):
    return (abs(z), {"k": k, "pos": (float(x), float(z))}, (x + out[0], z + out[1]))


# the wall runs along z at x = 0, the gate is at the origin and faces +x; a corner piece faces -z
P = {k: piece(k, 0, z) for k, z in ((200, 60), (201, 120), (199, 40), (202, 80), (203, 160), (204, 200))}
C = piece(300, -20, 140, (0.0, 15.0))
NARROW = [P[200], P[201]]
WIDE = [P[199], P[202], P[201], C]
FAR = [P[199], P[202], P[201], P[203], C]
SEARCH = {(170.0, 28.0): NARROW, (170.0, 20.0): WIDE, (260.0, 28.0): NARROW + [C], (260.0, 20.0): FAR}
TOWERS = {"A1.2": 150, "A1.3": 60, "A1.4": 180, "A1.5": 30}


def scene(kinds, search=SEARCH, docks=NARROW, pos=TOWERS):
    units = [unit(uid, "spear", 60, pos.get(uid, 100), 7) for uid in kinds]
    w = World(units, {})
    sa = w.sa
    sa.sector = {"gate": w.tac.city.gates[0], "stage": (250.0, 0.0), "army": (200.0, 60.0),
                 "docks": [(p, f) for _d, p, f in docks]}
    sa.kinds, sa.phase = dict(kinds), "assault"
    sa.dock_candidates = lambda gate, ac, s, g: list(search[(s, g)])
    return w


def jobs(w):
    w.sa._new_jobs(w.units, w.tac, w.sa.sector["gate"], w.state(), 1)
    return {uid: j["k"] for uid, j in w.sa.jobs.items()}


def docks(w):
    return [p["k"] for p, _f in w.sa.sector["docks"]]


FOUR = {u: "tower" for u in TOWERS}

w = scene({"A1.2": "tower", "A1.3": "tower"})
j = jobs(w)
check("A1 enough docks: the list stays as it is, no DCK1 line", docks(w) == [200, 201] and not w.said("DCK1") and len(j) == 2,
      (docks(w), j))
w = scene(FOUR)
j = jobs(w)
check("B1 four towers, two docks: every tower gets a dock", len(j) == 4 and len(set(j.values())) == 4
      and not w.errors(), (j, w.errors()))
check("B2 the step with a dock for every crew on the gate side is taken, not the corner piece", 300 not in docks(w)
      and sorted(j.values()) == [199, 201, 202, 203], (docks(w), j))
order = [j[u] for u in sorted(TOWERS, key=TOWERS.get)]
z = {k: p[1]["pos"][1] for k, p in P.items()}
check("B3 the towers go side by side: no crossing", [z[k] for k in order] == sorted(z[k] for k in order), order)
check("B4 one log line with the crews and the pieces", len(w.said("DCK1: 4 tower and ladder crews, 2 docking pieces")) == 1,
      w.said("DCK1"))
jobs(w)
check("B5 the next tick changes nothing and logs nothing", len(w.said("DCK1:")) == 1 and len(w.sa.jobs) == 4)

w = scene(FOUR, {(170.0, 28.0): NARROW, (170.0, 20.0): WIDE, (260.0, 28.0): NARROW, (260.0, 20.0): WIDE})
j = jobs(w)
check("C1 only the corner piece gives a fourth dock: it is used", sorted(j.values()) == [199, 201, 202, 300], j)
w = scene(FOUR, {(170.0, 28.0): NARROW, (170.0, 20.0): [P[199], P[202], P[201]], (260.0, 28.0): NARROW,
                 (260.0, 20.0): NARROW})
j = jobs(w)
check("C2 no step has enough: the one with the most", sorted(j.values()) == [199, 201, 202] and w.said("still 1 short"),
      (j, w.said("DCK1")))
w = scene(FOUR, {k: [P[199]] for k in SEARCH})
j = jobs(w)
check("C3 a wider search with fewer docks changes nothing", docks(w) == [200, 201] and len(j) == 2, (docks(w), j))

w = scene(FOUR)
w.sa.jobs["A1.3"] = {"what": "wall piece", "k": 200, "pos": (0.0, 60.0), "since": 0, "start_d": 60.0}
j = jobs(w)
check("D1 a piece that has a job stays in the list and keeps its job, no two docks closer than the spacing",
      200 in docks(w) and j["A1.3"] == 200 and len(set(j.values())) == len(j) and all(
          SG.dist(a["pos"], b["pos"]) >= SG.ATT_DOCK_SPACING_M for a, _f in w.sa.sector["docks"]
          for b, _g in w.sa.sector["docks"] if a["k"] != b["k"]), (docks(w), j))
w = scene(FOUR)
w.sa.docked[200] = {"to": (0.0, 60.0)}
w.sa.no_equip.add("A1.3")
j = jobs(w)
check("D2 a piece with a docked tower stays in the list", 200 in docks(w) and len(j) == 3, (docks(w), j))
w = scene({"A1.2": "tower", "A1.3": "tower", "A1.6": "ram"})
j = jobs(w)
check("E1 the ram does not count: two towers and a ram keep the two docks", docks(w) == [200, 201]
      and j["A1.6"] == 100 and len(j) == 3, (docks(w), j))
w = scene({"A1.2": "tower", "A1.3": "tower", "A1.4": "engine"})
j = jobs(w)
check("E2 without a ram the engine goes to the gate and needs no dock", docks(w) == [200, 201] and j.get("A1.4") == 100,
      (docks(w), j))
w = scene(FOUR)
w.sa.phase = "breach"
jobs(w)
check("E3 in the breach the docks stay", docks(w) == [200, 201] and not w.said("DCK1"), docks(w))
DK.DCK1_ON = False
w = scene(FOUR)
j = jobs(w)
DK.DCK1_ON = True
check("E4 switch off: two docks, two jobs, as before", docks(w) == [200, 201] and len(j) == 2, (docks(w), j))

w = scene({"A1.2": "tower", "A1.3": "tower", "A1.4": "ladder", "A1.5": "ladder"})
j = jobs(w)
check("E5 ladders count like towers: all four get a dock", len(j) == 4 and len(set(j.values())) == 4, (docks(w), j))
SIX = dict(FOUR, **{"A1.7": "tower", "A1.8": "tower"})
P.update({k: piece(k, 0, z) for k, z in ((205, 240), (206, 280))})
MANY = [P[k] for k in (199, 201, 203, 204, 205, 206)]
w = scene(SIX, {k: MANY for k in SEARCH}, pos=dict(TOWERS, **{"A1.7": 90, "A1.8": 120}))
j = jobs(w)
check("E6 more crews than 5: the piece limit grows with them", len(j) == 6 and len(set(j.values())) == 6, (docks(w), j))

maps = os.path.join(_twaipath.MOD_CODE, os.pardir, "data", "twai_karten")
if not os.path.exists(os.path.join(maps, "tiles.pack")):
    print("SKIP  map checks (no map data)")
else:
    import twai_cityfp as CF
    city = CF.build(CF.Cand(maps, "settlement_eastern_cities/eastern_city_a", "small"))
    gate = next(g for g in city.gates if g["k"] == 10)
    pos = {"A1.2": (48, 241), "A1.3": (28, 239), "A1.4": (69, 243), "A1.5": (8, 237)}
    units = [unit(uid, "spear", x, z, 7) for uid, (x, z) in pos.items()] + [unit("A1.6", "bow", -11, 243, 9)]
    w = World(units, {})
    w.tac.city, sa = city, w.sa
    sa.sector = {"gate": gate, "stage": (53.0, 250.0), "army": (30.0, 250.0), "docks": []}
    real = SG.SiegeAttack.dock_candidates
    seen = []
    for _d, p, f in sorted(real(sa, gate, (30.0, 250.0), SG.ATT_SECTION_M, SG.ATT_GATE_GAP_M), key=lambda c: c[0]):
        if all(SG.dist(p["pos"], q["pos"]) >= SG.ATT_DOCK_SPACING_M for q, _f in seen):
            seen.append((p, f))
    sa.sector["docks"] = seen
    sa.dock_candidates = lambda g, a, s, gp: real(sa, g, a, s, gp)
    before = sorted(round(p["pos"][0]) for p, _f in seen)
    sa.kinds, sa.phase = {"A1.2": "tower", "A1.3": "tower", "A1.4": "tower", "A1.5": "tower", "A1.6": "ram"}, "assault"
    sa._new_jobs(units, w.tac, gate, w.state(), 1)
    j = {uid: round(sa.jobs[uid]["pos"][0]) for uid in pos if uid in sa.jobs}
    check("F1 map of the test: the start search finds only two docks (83 and 143)", before == [83, 143], before)
    check("F2 all four towers get a dock (63, 103, 143, 203)", sorted(j.values()) == [63, 103, 143, 203], j)
    check("F3 west to east as the crews stand: no crossing", [j[u] for u in ("A1.5", "A1.3", "A1.2", "A1.4")]
          == [63, 103, 143, 203], j)

print("%d checks, %d failed" % (N[0], len(fails)))
raise SystemExit(len(fails))
