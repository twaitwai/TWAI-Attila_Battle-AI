"""test_twai_atm1.py - ATM1: Attila settlement maps (twai_atm1, hooks in twai_village and twai_stadt) and the crop of the
loading screen map (twai_terrain). Owner game test 16.12.: village defence on nordic_city_b, VIL1 had checked 0 minor maps and
every map photo was cut at the Rome II place. Checks on the real map dump are skipped (as PASS) when the dump is missing.
Start: python twai_dev\\tests\\test_twai_atm1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import json
import os
import shutil
import tempfile
import types

from PIL import Image, ImageDraw

import twai_atm1 as ATM
import twai_game as GM
import twai_mapfp as MF
import twai_paths as P
import twai_stadt as S
import twai_tactics as T
import twai_terrain as TR
import twai_village as V

MOD_CODE = os.path.dirname(os.path.abspath(P.__file__))   # runtime code (twai_mod/code)
MOD_DATA = os.path.join(os.path.dirname(MOD_CODE), "data")
DB = T.UnitDB(os.path.join(MOD_CODE, "twai_units.json"))
TILE = "settlement_nordic_cities/nordic_city_b"
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def dump_check(name, fn):
    """A check on the real map dump; skipped as PASS without the dump."""
    if not DUMP:
        check(name + " (SKIP: no Attila map dump)", True)
        return
    try:
        r = fn()
        ok, info = r if isinstance(r, tuple) else (r, "")
    except Exception as ex:  # noqa
        ok, info = False, "%s: %s" % (type(ex).__name__, ex)
    check(name, ok, info)


def off(fn):
    ATM.ATM1_ON = False
    try:
        return fn()
    finally:
        ATM.ATM1_ON = True


KARTEN = os.path.join(MOD_DATA, "twai_karten")
DUMP = os.path.exists(os.path.join(KARTEN, "tiles4.pack", "terrain", "tiles", "battle", *TILE.split("/"), "minor",
                                   "building_list"))
TMP = tempfile.mkdtemp()

# ---------------------------------------------------------------- 1. crop of the loading screen map
MEASURED = [1474, 456, 1970, 952]
with open(os.path.join(MOD_DATA, TR.BOX_FILE), encoding="utf-8") as f:
    boxes = json.load(f)
check("remembered box 3440x1440 is the measured Attila square", boxes.get("3440x1440") == MEASURED, boxes)
check("the computed box gives the measured square", ATM.default_box(3440, 1440) == MEASURED, ATM.default_box(3440, 1440))
res = [(1920, 1080), (1920, 1200), (2560, 1440), (2560, 1080), (3840, 2160), (1600, 900)]
bx = {r: ATM.default_box(*r) for r in res}
check("other resolutions: a 496 px square inside the screen", all(
    b and b[2] - b[0] == b[3] - b[1] == 496 and b[0] >= 0 and b[1] >= 0 and b[2] <= w and b[3] <= h
    for (w, h), b in bx.items()), bx)
check("no computed box on a screen that is too small or with the switch off",
      ATM.default_box(640, 480) is None and off(lambda: ATM.default_box(3440, 1440)) is None)


def photo(size, draw):
    im = Image.new("RGB", size, (12, 12, 14))
    if draw:
        l, t, r, b = ATM.default_box(*size)
        d = ImageDraw.Draw(im)
        for i in range(0, 496, 31):
            d.rectangle([l + i, t, l + i + 15, b - 1], fill=(190, 140, 80))
    p = os.path.join(TMP, "%dx%d_%d.png" % (size[0], size[1], draw))
    im.save(p)
    return p


def analyze(path):
    """(error text, size and first pixel of the crop file) of analyze without Claude in an empty game folder."""
    asked, old = [], TR.ask_claude_image
    old_dp = P.data_path
    TR.ask_claude_image = lambda *a, **k: asked.append(1) or {}
    P.data_path = lambda gd, name, write=False: os.path.join(TMP, "empty", name)
    err = ""
    try:
        TR.analyze(path, game_dir=TMP, claude_ok=False)
    except RuntimeError as ex:
        err = str(ex)
    finally:
        TR.ask_claude_image, P.data_path = old, old_dp
    crop = os.path.splitext(path)[0] + "_map.png"
    px = None
    if os.path.exists(crop):
        with Image.open(crop) as im:
            px = (im.size[0] == im.size[1], im.convert("RGB").getpixel((4, 450)))
    return err, px, asked


e, px, asked = analyze(photo((1920, 1080), 1))
check("analyze without a remembered box cuts the computed square, Claude not asked",
      px is not None and px[0] and px[1][0] > 120 and not asked, (e, px, asked))
e, px, asked = analyze(photo((1920, 1200), 0))
check("analyze: an empty map field in the computed square is recognized, no crop, Claude not asked",
      "empty" in e and px is None and not asked, (e, px, asked))
rec, old_rec = {"ok": True, "tile": TILE, "size": "minor", "score": 0.95, "second": 0.5, "second_name": "-"}, S.recognize
S.recognize = lambda img, karten: rec
old_dp = P.data_path
P.data_path = lambda gd, name, write=False: TMP
v1, v2 = TR.try_city(None, TMP), None
rec = dict(rec, size="small")
v2 = TR.try_city(None, TMP)
S.recognize, P.data_path = old_rec, old_dp
check("try_city: a recognized village is no siege city, a walled size still is", v1 is None and v2 and v2["size"] == "small", (v1, v2))

# ---------------------------------------------------------------- 2. names
NS = types.SimpleNamespace
check("family of Attila village models, a walled size and a Rome II city have none", [V.family(NS(tile=t, size=z)) for t, z in (
    (TILE, "minor"), ("x/western_christian_port_a", "minor"), ("x/eastern_port_a", "minor"), (TILE, "small"),
    ("x/greek_port_a", "large"))] == ["nordic", "western_christian", "eastern", None, None])
check("family and culture of Rome II names unchanged", V.family("x/roman_minor_city_a") == "roman" and V.setup_family(
    {"main": "level1_rom_Roman"}) == "roman" and V.main_culture("level1_rom_Roman") == "rom_Roman")
check("main building of the battle of 16.12. -> nordic", V.setup_family(
    {"main": "level1_att_sub_cult_barbarian_germanic_west"}) == "nordic")
check("an unknown Attila culture is named but has no family", V.main_culture("level2_att_x") == "att_x" and V.setup_family(
    {"main": "level2_att_x"}) is None and V.main_culture("farm_2") is None)

# ---------------------------------------------------------------- 3. map list: both naming ways
old_all = S.all_cities
S.all_cities = lambda k: [("s/roman_minor_city_a", "large"), (TILE, "minor"), (TILE, "small"), (TILE, "medium")]
on, of = V.minor_maps("x"), off(lambda: V.minor_maps("x"))
S.all_cities = old_all
check("minor_maps: Rome II tile name and Attila size folder, no walled size", on == [("s/roman_minor_city_a", "large"),
                                                                                  (TILE, "minor")], on)
check("switch off: only the Rome II name", of == [("s/roman_minor_city_a", "large")], of)

# ---------------------------------------------------------------- 4. deployment zones
xml = os.path.join(TMP, "deployment_areas.xml")
box = "<position x='%d' y='%d'/>"


def ring(a, b):
    return "".join(box % p for p in ((a, a), (b, a), (b, b), (a, b)))


with open(xml, "w") as f:
    f.write("<ALLIANCE id='0'><boundary type='standard additive'>%s</boundary><boundary type='standard subtractive'>%s</boundary>"
            "<boundary type='guerrilla exclusion additive'>%s</boundary></ALLIANCE>" % (ring(0, 99), ring(40, 60), ring(0, 99)))
check("deployment: guerrilla exclusion boundaries left out, all others kept", len(S.deployment(xml)[0]) == 2 and len(
    off(lambda: S.deployment(xml))[0]) == 3, S.deployment(xml))
with open(xml, "w") as f:
    f.write("<ALLIANCE id='1'><boundary>%s</boundary></ALLIANCE>" % ring(0, 99))
check("deployment: a boundary without a type is read as before", len(S.deployment(xml)[1]) == 1)

# ---------------------------------------------------------------- 5. the real dump
MODELS = [V.load(KARTEN, t, z) for t, z in V.minor_maps(KARTEN)] if DUMP else []
dump_check("dump: 30 village maps load, each with 3 or more gaps, a centre and the defender's zone", lambda: (
    len(MODELS) == 30 and all(len(m.gaps) >= 3 and m.def_zone == 1 for m in MODELS),
    (len(MODELS), [m.tile for m in MODELS if len(m.gaps) < 3 or m.def_zone != 1])))
M = next((m for m in MODELS if m.tile == TILE), None)
dump_check("nordic_city_b: 6 gaps, street graph, houses, centre inside the ring", lambda: (
    len(M.gaps) == 6 and len(M.streets) > 10 and len(M.houses) > 20 and M.is_inside(*M.plaza) is True, M.text()))


def sample(m):
    """What the bridge writes for this map: every n-th building with its name."""
    bl = m.city.buildings
    step = max(1, len(bl) // 150)
    out = []
    for i in range(0, len(bl), step):
        g = S.to_game(bl[i]["x"], bl[i]["y"])
        out.append((i + 1, g, g, bl[i]["key"]))
    return out[:150]


def fingerprint():
    with open(os.path.join(TMP, MF.MAPFP_FILE), "w") as f:
        its = sample(M)
        f.write("count=%d\ngetters=name position central_position\n" % len(M.city.buildings))
        f.write("".join("b=%d,%.1f,%.1f,%.1f,%.1f,%s\n" % (k, p[0], p[1], c[0], c[1], n) for k, p, c, n in its))
        f.write("end=%d\n" % len(its))
    m, line = MF.match(MODELS, TMP, wait_s=0)
    return m is M, line


dump_check("the building fingerprint of nordic_city_b names nordic_city_b among the 30 maps", fingerprint)

# ---------------------------------------------------------------- 6. full step on the real map
D = {"A1.1": (129, -18), "A1.2": (322, -5), "A1.3": (139, -60), "A1.4": (367, -43), "A1.5": (252, -19), "A1.6": (54, -128)}


def full_step():
    logs = []
    typ = {"A1.1": ("Rom_General", "cav")}
    us = [(k, p) for k, p in D.items()] + [("E1.%d" % i, (20 + 30 * i, 220)) for i in range(1, 12)]
    units = [{"id": k, "side": k[0], "type": typ.get(k, ("Gre_Hoplites", "inf"))[0], "kind": typ.get(k, ("", "inf"))[1],
              "x": float(x), "z": float(z), "bearing": 0.0, "men": 150, "routing": False, "moving": False, "visible": True,
              "ammo": None, "general": k == "A1.1", "width": None, "hidden": False, "under_fire": False, "range": None,
              "idle": False, "ctl": True, "spear": False} for k, (x, z) in us]
    t = T.Tactician(DB, log=logs.append)
    t.anchor, t.face = (200.0, -60.0), (200.0, 250.0)
    t.plan = {"intent": "x", "posture": "defend"}
    t.roles = {k: "general" if k == "A1.1" else "line1" for k in D}
    t.phase, t.phase_since, t.step_since = "form", 0, 0
    t.battle = {"kind": "siege", "ai": "defender", "battle_type": "settlement_unfortified"}
    t.gabil.avail, t.gabil.known = {}, True
    V.state(t)["model"] = M
    for tick in (100, 101, 102):
        t.step({"tick": tick, "phase": "battle", "units": units, "by_id": {u["id"]: u for u in units}, "buildings": {}})
    hold = [g["name"] for g in t.last_groups if g["name"].startswith("VIL1 ")]
    bad = [x for x in logs if "VIL1 error" in x]
    return bool(hold) and not bad, (hold, bad, [x for x in logs if "VIL1" in x][:5])


dump_check("full step: the defenders get VIL1 groups on the real Attila map, no VIL1 error", full_step)

shutil.rmtree(TMP, ignore_errors=True)
print("\n%s (%d fails)" % ("ALL PASS" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
raise SystemExit(len(fails))
