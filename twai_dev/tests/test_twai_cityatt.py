"""test_twai_cityatt.py - CITY-ATT (twai_attmaps): Attila city and fort maps for the siege chain. Owner game test 18.12.
(20261218_121926, MK1212): the player stormed a walled city, TWAI knew the siege but formed field lines, because CFP1
found no city map. Guards: mod packs and assembly_kit maps of the dump are read; the escalation file brings gates, towers
and capture points (listed first, as the game does); Attila towers filed under gate are towers; go outlines do not close
the gates; the bridge's filler lines are dropped; a map turned by 180 degrees is found by the set way; the Attila
encampment palisade (fort_wall by key, curved corners) gives its gaps; Rome II (no twai_game) is unchanged; a full
Tactician step defends the city (walls, gate block, reserve) instead of field lines.
Part A is synthetic (no game data). Part B uses this PC's map dump (twai_karten) and prints PASS with SKIP without it.
Start: python twai_dev\\tests\\test_twai_cityatt.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import math
import os
import shutil
import tempfile

import twai_attmaps as AM
import twai_cityfp as C
import twai_fort as FT
import twai_mapfp as F
import twai_paths as P
import twai_stadt as S
import twai_tactics as T

MOD_CODE = os.path.dirname(os.path.abspath(P.__file__))   # runtime code (twai_mod/code)
DB = T.UnitDB(os.path.join(MOD_CODE, "twai_units.json"))
KARTEN = P.data_path(P.game_dir(), "twai_karten")
SESSION = os.path.join(os.path.dirname(MOD_CODE), os.pardir, "twai_dev", "sessions", "20261218_121926")
GM0 = AM.GM
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)[:400]))
    if not ok:
        fails.append(name)


def skip(name, why):
    print("PASS  SKIP %s: %s" % (name, why))


def rome(on):
    """Rome II mode: no twai_game module (every twai_attmaps rule falls back to its default)."""
    AM.GM = None if on else GM0
    AM._PACKS.clear()


# ---------------------------------------------------------------- A. synthetic
CATS = {"western_fort_small_wall_straight": "fort_wall", "western_fort_small_wall_gateway_a": "gate",
        "tower_western": "gate", "siege_barricade_wall_1_encampment": "generic", "house": "generic"}
GATES = {"North": (512.0, 412.0), "South": (512.0, 612.0), "West": (412.0, 512.0), "East": (612.0, 512.0)}


def esc_xml():
    """A small escalation file: 4 gates with 2 towers each, the square (major) and one minor point."""
    b = []
    for (x, y) in GATES.values():
        along_x = y in (412.0, 612.0)
        for k, dx in (("western_fort_small_wall_gateway_a", 0.0), ("tower_western", -10.0), ("tower_western", 10.0)):
            px, py = (x + dx, y) if along_x else (x, y + dx)
            b.append("<BUILDING serialise_version='3' building_key='%s' position_type='BBPT_LF_RELATIVE'>"
                     "<position x='%.1f' y='5.0' z='%.1f'/><orientation i='0' j='-0.707107' k='0' w='0.707107'/>"
                     "</BUILDING>" % (k, px, py))
    cap = ("<CAPTURE_LOCATION radius='20.0' capture_point_type='CAPTURE_LOCATION_MAJOR' database_key='victory_point_x'>"
           "<location x='512.0' y='512.0'/><building_indices/></CAPTURE_LOCATION>"
           "<CAPTURE_LOCATION radius='0.0' capture_point_type='CAPTURE_LOCATION_MINOR' database_key='capture_point_gate_and_towers'>"
           "<location x='412.0' y='512.0'/><building_indices index='6' index='7'/></CAPTURE_LOCATION>")
    return ("<BATTLE_MAP_DEFINITION_DATA><BATTLEFIELD_BUILDING_LIST serialise_version='1'><BUILDINGS>%s</BUILDINGS>"
            "</BATTLEFIELD_BUILDING_LIST><CAPTURE_LOCATION_SET><CAPTURE_LOCATION_LIST>%s</CAPTURE_LOCATION_LIST>"
            "</CAPTURE_LOCATION_SET></BATTLE_MAP_DEFINITION_DATA>" % ("".join(b), cap))


def wall_pieces():
    out = []
    for i in range(51):
        v = 412.0 + 4.0 * i
        for x, y in ((v, 412.0), (v, 612.0), (412.0, v), (612.0, v)):
            if min(math.hypot(x - gx, y - gy) for gx, gy in GATES.values()) > 6:
                out.append({"key": "western_fort_small_wall_straight", "x": x, "h": 5.0, "y": y, "dir": 0.0})
    return out


def city(tmp):
    """A bare twai_stadt.City: a square wall ring (400 m) from building_list, gates, towers and square from the escalation
    file, a go outline band over the whole wall (as on toulouse small 1), one house."""
    d = os.path.join(tmp, "city")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "bmd_data_escalation1.xml"), "w", encoding="latin1") as f:
        f.write(esc_xml())
    c = S.City(tmp, "assembly_kit/test_city", "battlefield")
    c.dirs = [d]
    eb, ecap = AM.escalation(c)
    c.buildings = eb + wall_pieces() + [{"key": "house", "x": 540.0, "y": 540.0, "h": 5.0, "dir": 0.0}]
    for b in c.buildings:
        b["cat"] = AM.cat(b["key"], CATS.get(b["key"], "?"))
    c.blocks, c.cliffs, c.capture, c.deploy, c.hints = [], [], ecap, {}, {}
    c.go = [[(404, 404), (620, 404), (620, 420), (404, 420)], [(404, 604), (620, 604), (620, 620), (404, 620)],
            [(404, 404), (420, 404), (420, 620), (404, 620)], [(604, 404), (620, 404), (620, 620), (604, 620)]]
    return c


def model(c):
    return C.TurnedCity(C.Cand(KARTEN, c.tile, c.size, city=c))


TMP = tempfile.mkdtemp(prefix="twai_cityatt_")
try:
    eb, ecap = AM.parse_escalation(esc_xml())
    check("A1 escalation: 12 buildings, 4 gates first, position x/z -> map x/y, quaternion j -> 90 deg turn",
          len(eb) == 12 and eb[0]["key"] == "western_fort_small_wall_gateway_a" and (eb[0]["x"], eb[0]["y"]) == (512.0, 412.0)
          and abs(abs(eb[0]["dir"]) - 90.0) < 0.1, eb[:2])
    check("A2 escalation: capture points with type, radius and building indices (no capture_location_list.xml needed)",
          [p["type"] for p in ecap] == ["CAPTURE_LOCATION_MAJOR", "CAPTURE_LOCATION_MINOR"] and ecap[0]["radius"] == 20.0
          and ecap[1]["buildings"] == [6, 7], ecap)
    check("A3 categories: a tower filed under gate is a tower, a gateway a gate, the encampment palisade a wall, "
          "an MK1212 _v2 variant its base key",
          (AM.cat("tower_western", "gate"), AM.cat("fort_watchtower_wood", "gate"),
           AM.cat("western_fort_small_wall_gateway_a", "gate"), AM.cat("siege_barricade_wall_1_encampment", "generic"),
           AM.cat("house", "generic"), AM.cat("mk_tower_v2", "?", {"mk_tower": "generic"}),
           AM.cat("bridge_join", "?", {"mk_tower": "generic"}))
          == ("fort_tower", "fort_tower", "gate", "fort_wall", "generic", "generic", "?"))
    items = [(k, (1.0 * k, 2.0), None, "house") for k in range(1, 51)] + [(k, (-432.0, 100.5), None, "archerytarget")
                                                                            for k in range(51, 151)]
    kept = AM.drop_repeats(items)
    check("A4 bridge sample: 100 filler lines (one name at one spot) dropped, 50 real ones kept",
          len(kept) == 50 and all(it[3] == "house" for it in kept), len(kept))
    kd = os.path.join(TMP, "karten")
    for pk in ("tiles4.pack", "tiles.pack", "Custom cities beta.pack", "Other Mod.pack"):
        os.makedirs(os.path.join(kd, pk, "terrain", "tiles", "battle"))
    check("A5 packs: active mod packs first (load order of used_mods.txt), inactive ones and base packs left out",
          AM.packs(kd, ("tiles4.pack",), mods=["Custom cities beta.pack", "Missing.pack"])
          == ("Custom cities beta.pack", "tiles4.pack"), AM.packs(kd, ("tiles4.pack",), mods=["Custom cities beta.pack"]))
    check("A6 packs: without used_mods.txt every non-base pack folder of the dump; sets settlement_* and assembly_kit",
          AM.packs(kd, ("tiles4.pack",), mods=None) == ("Custom cities beta.pack", "Other Mod.pack", "tiles4.pack")
          and AM.city_set("assembly_kit") and AM.city_set("settlement_nordic_cities") and not AM.city_set("encampments"))
    gm = os.path.join(TMP, "game")
    os.makedirs(os.path.join(gm, "data"))
    for n in ("Map Mod.pack", "Unit Mod.pack"):
        with open(os.path.join(gm, "data", n), "wb") as f:
            f.write(n.encode())
    with open(os.path.join(gm, "used_mods.txt"), "w", encoding="utf-8") as f:
        f.write('mod "Map Mod.pack";\nmod "Unit Mod.pack";\nmod "Custom cities beta.pack";\n')
    with open(os.path.join(kd, "_liste.txt"), "w", encoding="utf-8") as f:
        f.write("Custom cities beta.pack\t10\tterrain\\tiles\\battle\\x\\building_list\n")

    def idx(f):   # stand-in for twai_mapdump.read_index: the map mod holds battle tiles, the unit mod none
        return ([("terrain\\tiles\\battle\\x\\y\\building_list", 0, 0)] if b"Map" in f.read() else [("db\\x", 0, 0)]), 0
    check("A17 installer: an active mod with battle maps the dump has not read pulls the maps again (only that one)",
          AM.new_tile_packs(gm, kd, idx) == ["Map Mod.pack"], AM.new_tile_packs(gm, kd, idx))
    c = city(TMP)
    m = model(c)
    check("A7 walled city from building_list + escalation: walled, 4 gates (towers not counted), 8 towers, square",
          m.walled and len(m.gates) == 4 and m.n_towers == 8 and m.plaza == S.to_game(512.0, 512.0),
          (m.walled, len(m.gates), m.n_towers, m.plaza))
    check("A8 the gate pieces keep the bridge numbers k (escalation first: item 1 = first gate)",
          sorted(g["k"] for g in m.gates) == [1, 4, 7, 10], [g["k"] for g in m.gates])
    check("A9 go outline band over the wall closes no gate: every gate has a path to the square, inside known",
          all(g.get("route") for g in m.gates) and m.inside is not None and m.is_inside(*m.plaza),
          [(g["name"], g.get("route")) for g in m.gates])
    # Rome II mode: no twai_game (the same code, every rule off)
    rome(True)
    r_cats = (AM.cat("tower_western", "gate"), AM.cat("siege_barricade_wall_1_encampment", "generic"),
              AM.cat("mk_tower_v2", "?", {"mk_tower": "generic"}))
    r_packs = AM.packs(kd, ("tiles4_rome2.pack", "tiles4.pack"), mods=["Custom cities beta.pack"])
    r_esc = AM.escalation(c)
    r_keep = len(AM.drop_repeats(items))
    r_set = AM.set_turned([], items, 100, F)
    r_misc = (AM.go_obstacles([[1]]), AM.fort_tiles(("a",)), AM.city_set("assembly_kit"),
              AM.fort_axis_walls([1], None, None, None), AM.fort_open_gaps([1], [], None))
    r_new = AM.new_tile_packs(gm, kd, idx)
    mr = model(city(TMP))
    rome(False)
    check("A10 Rome II (no twai_game): categories, packs, escalation, sample, set way, go, fort lists all unchanged",
          r_cats == ("gate", "generic", "?") and r_packs == ("tiles4_rome2.pack", "tiles4.pack") and r_esc == ([], [])
          and r_keep == 150 and r_set == (None, "off")
          and r_misc == ([[1]], ("a",), False, ([1], []), [1]) and r_new == [], (r_cats, r_packs, r_esc, r_keep, r_set, r_misc))
    check("A11 control (Rome II rules on the Attila data): no escalation file read, no gate, open settlement",
          len(mr.gates) == 0 and not mr.walled, (len(mr.gates), mr.walled))

    # A12-A15: full Tactician steps, the AI defends the synthetic city against an army in front of the West gate
    TYPES = {"A1.1": "Rom_General", "A1.2": "Rom_Hastati_Early_Allied", "A1.3": "Rom_Hastati_Early_Allied",
             "A1.4": "Aux_Ita_Socii_Extraordinarii", "A1.5": "3c_Aux_Archers", "A1.6": "3c_Aux_Archers",
             "E1.1": "Aux_Ita_Socii_Extraordinarii", "E1.2": "3c_Ala_Alani_Axemen", "E1.3": "3c_Ala_Alani_Axemen",
             "E1.4": "Aux_Ita_Socii_Extraordinarii", "E1.5": "3c_Aux_Archers"}
    KIND = {"Rom_General": "cav", "3c_Aux_Archers": "ranged"}
    # the game AI deploys the archers on the wall near the attack (DEPLOY_SIEGE_GAME); E1.4 is narrow: a ram on its way
    # to the West gate (game (-200, 0))
    POS = {"A1.1": (0, 0), "A1.2": (30, 20), "A1.3": (-30, 20), "A1.4": (0, -40), "A1.5": (-198, 40), "A1.6": (-198, -40),
           "E1.1": (-420, 0), "E1.2": (-430, 40), "E1.3": (-430, -40), "E1.4": (-400, 0), "E1.5": (-470, 30)}

    def unit(uid):
        typ = TYPES[uid]
        x, z = POS[uid]
        rng = 150.0 if KIND.get(typ) == "ranged" else None
        return {"id": uid, "side": uid[0], "type": typ, "kind": KIND.get(typ, "inf"), "x": float(x), "z": float(z),
                "bearing": 0.0, "men": 120, "routing": False, "moving": False, "visible": True,
                "ammo": 30.0 if rng else None, "general": uid in ("A1.1",), "gen_set": True, "width": None,
                "hidden": False, "under_fire": False, "range": rng, "idle": False, "ctl": True, "spear": False}

    def defend(cm, ticks=10):
        logs = []
        t = T.Tactician(DB, log=logs.append)
        t.battle = {"kind": "siege", "ai": "defender", "battle_type": "settlement_standard"}
        t.gabil.avail, t.gabil.known = {}, True
        if cm is not None:
            t.city, t.place_fn, t.map_bounds, t.city_ok = cm, cm.place_of, cm.bounds, True
        for tick in range(10, 10 + ticks):
            us = [unit(k) for k in POS]
            ram = next(u for u in us if u["id"] == "E1.4")
            ram.update({"x": -400.0 + 4.0 * (tick - 10), "width": 4.0, "moving": True})
            t.step({"tick": tick, "phase": "battle", "units": us, "by_id": {u["id"]: u for u in us}, "buildings": {},
                    "vehicles": {}})
        return t, logs

    t, logs = defend(m)
    names = [g["name"] for g in t.last_groups]
    roles = {k: v[0] for k, v in getattr(t, "siege_roles", {}).items()}
    check("A12 full step: the city defence leads (siege_def), no field line", t.siege_def()
          and not any(n.startswith("Line") for n in names), names)
    check("A13 full step: the missile units hold the wall", roles.get("A1.5") == "wall" and roles.get("A1.6") == "wall",
          roles)
    check("A14 full step: a gate is blocked from inside, a reserve or choke stays in the streets",
          any(v == "block" for v in roles.values()) and any(v in ("reserve", "choke") for v in roles.values()), roles)
    outside = []
    for g in t.last_groups:
        for p in ([g["to"]] if g.get("to") else []) + [(q["x"], q["z"]) for q in g.get("positions") or []]:
            if m.is_inside(*p) is False and m.wall_dist(*p) > 6:
                outside.append((g["name"], p))
    check("A15 full step: no target of the defence lies in front of the walls", not outside, outside)
    t0, _l = defend(None)
    check("A16 control: without a city map the same army forms field lines (the owner's finding)",
          not t0.siege_def() and any(g["name"].startswith("Line") for g in t0.last_groups),
          [g["name"] for g in t0.last_groups])
finally:
    shutil.rmtree(TMP, ignore_errors=True)

# ---------------------------------------------------------------- B. this PC's map dump (SKIP without it)
CUSTOM = "Custom cities beta.pack"
if not os.path.isdir(os.path.join(KARTEN, "tiles4.pack")):
    skip("B1-B12", "no Attila map dump on this PC (run 1 Install TWAI.bat)")
else:
    allc = S.all_cities(KARTEN)
    cands = C.candidates(KARTEN)
    has_custom = os.path.isdir(os.path.join(KARTEN, CUSTOM)) and any(t.startswith("assembly_kit/") for t, _z in allc)
    check("B1 the dump's walled maps are read: %d candidates" % len(cands), len(cands) >= 78, len(cands))
    nb = S.CityModel(KARTEN, "settlement_nordic_cities/nordic_city_b", "small")
    check("B2 nordic_city_b small (owner question 4): walled, its 3 gates come from the escalation file",
          nb.walled and len(nb.gates) == 3 and nb.n_towers >= 1, (nb.walled, len(nb.gates), nb.n_towers))
    if not has_custom:
        skip("B3-B8", "no %s maps in the dump (MK1212 not installed)" % CUSTOM)
    else:
        check("B3 the mod pack comes before the base pack", S.City(KARTEN, "x", "y").dirs[0].split(os.sep)[-6] == CUSTOM
              or CUSTOM in S.City(KARTEN, "x", "y").dirs[0], S.City(KARTEN, "x", "y").dirs[:2])
        tl = next(cd for cd in cands if cd.tile == "assembly_kit/toulouse small 1")
        G = tempfile.mkdtemp(prefix="twai_cityatt_g_")
        try:
            pts = tl.city.buildings
            step = max(1, len(pts) // 50)
            its = []
            for i in range(0, len(pts), step):   # the game turns the map by 180 deg: game (x, z) -> (-x, -z)
                gx, gz = S.to_game(pts[i]["x"], pts[i]["y"])
                its.append((i + 1, (-gx, -gz), (-gx, -gz), pts[i]["key"]))
            its += [(k, (-432.0, 100.5), (-431.9, 100.8), "archerytarget") for k in range(7, 27000, 270)]
            its.sort()
            F.write_file(os.path.join(G, F.MAPFP_FILE), its, count=len(pts) - 55)
            r, txt = C.find(cands, G)
            twins = ("toulouse small 1", "krakau small", "western_city_c")
            ok = r is not None and any(w in r.tile for w in twins) and r.xf is not None and abs(abs(r.xf[0]) - 180) < 1
            check("B4 MK1212 city turned by 180 deg with 100 filler lines: found by the set way (%s)" % txt, ok, txt)
            cm = C.build(r) if r is not None else None
            check("B5 its model: walled, 3 gates with paths to the square, 12 towers, inside known",
                  cm is not None and cm.walled and len(cm.gates) == 3 and all(g.get("route") for g in cm.gates)
                  and cm.n_towers == 12 and cm.inside is not None,
                  cm and (cm.walled, [(g["name"], g.get("route")) for g in cm.gates], cm.n_towers))
            AM.CITYATT_ON = False
            AM._PACKS.clear()
            C._CITIES.clear()
            r0, txt0 = C.find(C.candidates(KARTEN), G)
            AM.CITYATT_ON = True
            AM._PACKS.clear()
            C._CITIES.clear()
            check("B6 control, switch off: no city map (%s), the owner's field lines" % txt0, r0 is None, txt0)
            fp = next((p for p in (os.path.join(SESSION, F.MAPFP_FILE), os.path.join(P.game_dir() or "", F.MAPFP_FILE))
                       if os.path.isfile(p) and "count=27428" in open(p, encoding="utf-8").read()), None)
            if fp is None:
                skip("B7-B8", "the building sample of session 20261218_121926 is not on this PC")
            else:
                G2 = tempfile.mkdtemp(prefix="twai_cityatt_s_")
                shutil.copy(fp, os.path.join(G2, F.MAPFP_FILE))
                F0 = F.MAPFP_MAX_AGE_S
                F.MAPFP_MAX_AGE_S = 1e12
                rs, txts = C.find(C.candidates(KARTEN), G2)
                F.MAPFP_MAX_AGE_S = F0
                check("B7 session 20261218_121926: its city is found (%s)" % txts,
                      rs is not None and any(w in rs.tile for w in twins[:2]) and abs(abs(rs.xf[0]) - 180) < 1, txts)
                sm = C.build(rs) if rs is not None else None
                check("B8 session city: gates at (-292,372), (-472,132), (188,172) as the bridge saw them",
                      sm is not None and sorted(g["pos"] for g in sm.gates) == sorted([(-292, 372), (-472, 132), (188, 172)]),
                      sm and [g["pos"] for g in sm.gates])
                stf = os.path.join(SESSION, "twai_state.txt")
                if sm is None or not os.path.isfile(stf):
                    skip("B13", "the state of session 20261218_121926 is not on this PC")
                else:
                    import twai_exec as X
                    st = X.parse_state(open(stf, encoding="utf-8").read())
                    lg = []
                    t = T.Tactician(DB, log=lg.append)
                    t.battle = {"kind": "siege", "ai": "defender", "battle_type": "settlement_standard"}
                    t.city, t.place_fn, t.map_bounds, t.city_ok = sm, sm.place_of, sm.bounds, True
                    t.game_dir = None
                    ex = X.Executor()
                    for tick in range(int(st["tick"]), int(st["tick"]) + 8):
                        s2 = dict(st, tick=tick)
                        plan, _x = t.step(s2, ex.status)
                        if plan:
                            ex.set_plan(plan, s2)
                        ex.step(s2)
                    nm = [g["name"] for g in t.last_groups]
                    rl = sorted({v[0] for v in getattr(t, "siege_roles", {}).values()})
                    check("B13 session 20261218_121926 full step: siege defence with wall and gate block, no field line",
                          t.siege_def() and "wall" in rl and "block" in rl and not any(n.startswith("Line") for n in nm),
                          (nm, rl))
                shutil.rmtree(G2, ignore_errors=True)
        finally:
            shutil.rmtree(G, ignore_errors=True)
    FT._MODELS.clear()
    forts = {}
    for tile in FT.FORT1_TILES:
        cc = FT.load_city(KARTEN, tile)
        forts[tile.split("_")[-2]] = FT.FortModel(KARTEN, tile, tile.split("/")[-1], city=cc) if cc else None
    rw, ea = forts.get("west"), forts.get("eastern")
    check("B9 FORT1 tiles are the Attila encampments and load: %s" % ", ".join(FT.FORT1_TILES),
          all(t.startswith("encampments/att_encampment_") for t in FT.FORT1_TILES) and rw is not None and ea is not None)
    check("B10 roman_west encampment: palisade 300 x 210 m with 6 gaps 30 m wide",
          rw is not None and len(rw.gaps) == 6 and abs(rw.rect[1] - rw.rect[0] - 300) < 2, rw and (rw.rect, len(rw.gaps)))
    check("B11 eastern encampment: the curved corners close, 4 gaps (N, E, S, W)",
          ea is not None and sorted(g["name"] for g in ea.gaps) == ["East gap", "North gap", "South gap", "West gap"],
          ea and [g["name"] for g in ea.gaps])
    m2 = FT.encampment(KARTEN)
    check("B12 FORT2 knows both square palisades (the round barbarian camp is not a square: open)",
          m2 is not None and len(getattr(m2, "alts", [])) == 2, m2 and [a.tile for a in m2.alts])

if fails:
    print("RESULT cityatt: %d FAILED: %s" % (len(fails), "; ".join(fails)))
else:
    print("RESULT cityatt: OK (0 errors)")
raise SystemExit(len(fails))
