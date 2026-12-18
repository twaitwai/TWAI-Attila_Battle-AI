"""test_twai_attfix1.py - ATTFIX1: three Attila port misreads (ATT_DIFF_1712 findings 1, 5, 6).
1. art_siege (onagers, siege catapults) is artillery (build map and, for old unit json, at load time).
2. General abilities: Attila's enable effects att_effect_general_ability_enable_<name>_<level> open att_gen_<family>_<level>;
   the module keeps its internal keys (com_rally, ...) and sends the wire key. Rome II keeps its rules.
3. Deployables forecast: AB1 builds twai_deployables_<set>.json from the active packs; Attila never uses the old Rome II file.
Tests that need the built Attila data or the pack dump SKIP without them. Start: python twai_dev\\tests\\test_twai_attfix1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import importlib.util
import json
import os
import shutil
import sys
import tempfile

import twai_autobuild as AB
import twai_deployables as D
import twai_exec as X
import twai_game as GM
import twai_genabil as GA
import twai_tactics as T
import twai_units_build as B

ROOT = _twaipath.TWAI
DATA = os.path.join(ROOT, "twai_mod", "data")
DUMP = os.path.join(DATA, "twai_packdump")
SCHEMA = os.path.join(DATA, "schema_rom2.ron")
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def skip(name, why):
    print("SKIP  %s (%s)" % (name, why))


def jload(name):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return None
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def fresh_rome2(modname):
    """A private copy of a module imported as if twai_game.py did not exist (Rome II)."""
    saved = sys.modules.get("twai_game", "absent")
    sys.modules["twai_game"] = None          # import twai_game -> ImportError
    try:
        spec = importlib.util.spec_from_file_location(modname + "_rom2", os.path.join(_twaipath.MOD_CODE, modname + ".py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    finally:
        if saved == "absent":
            sys.modules.pop("twai_game", None)
        else:
            sys.modules["twai_game"] = saved


# ------------------------------------------------------------------ 1. onagers are artillery
print("--- 1. art_siege is artillery ---")
check("01 ROLE_BY_CLASS maps art_siege to artillery, the old classes stay",
      B.ROLE_BY_CLASS.get("art_siege") == "artillery" and B.ROLE_BY_CLASS["art_fld"] == "artillery"
      and B.ROLE_BY_CLASS["art_fix"] == "artillery" and B.ROLE_BY_CLASS["inf_mel"] == "melee_inf", B.ROLE_BY_CLASS)
old = {"att_merc_ger_onager": {"class": "art_siege", "role": "art_siege", "range": 280},
       "rom_unit": {"class": "inf_mel", "role": "melee_inf"}, "ballista": {"class": "art_fld", "role": "artillery"}}
n = T.attfix1_roles(old)
check("02 an old unit json (raw role art_siege) is mapped at load, the rest untouched",
      n == 1 and old["att_merc_ger_onager"]["role"] == "artillery" and old["rom_unit"]["role"] == "melee_inf", old)
rome = {"a": {"class": "inf_mel", "role": "melee_inf"}, "b": {"class": "cav_shk", "role": "shock_cav"},
        "c": {"class": "com", "role": "general"}, "d": {"role": "javelin_inf"}, "e": {}}
check("03 a Rome II style json: nothing changes", T.attfix1_roles(rome) == 0 and rome["b"]["role"] == "shock_cav", rome)
db = T.UnitDB(data={"att_merc_ger_onager": {"class": "art_siege", "role": "art_siege"}})
u = {"type": "att_merc_ger_onager", "kind": "other"}
check("04 UnitDB.role_of of the onager is artillery and is_missile holds",
      db.role_of(u) == "artillery" and T.is_missile(db.role_of(u)), db.role_of(u))
txt = "tick=1\nu=E1.14,other,att_merc_ger_onager,-81.8,60.4,213.1,22,false,true,0,false,true,false,20,280,37,false,true,594.3,none\nend\n"
st = X.parse_state(txt)
check("05 the bridge's kind other with range 280 becomes ranged (the artillery paths see a ranged unit)",
      st and st["units"][0]["kind"] == "ranged", st and st["units"][0]["kind"])
res06, n06 = [], 0
for name in ("twai_units_vanilla.json", "twai_units_auto_b36450cc.json"):
    d = jload(name)
    if d is None:
        skip("06 built set %s" % name, "file missing")
        continue
    cls = {v.get("class") for v in d.values() if isinstance(v, dict)}
    n0 = sum(1 for v in d.values() if isinstance(v, dict) and v.get("class") == "art_siege")
    T.attfix1_roles(d)
    after = [v for v in d.values() if isinstance(v, dict) and v.get("class") == "art_siege"]
    other = sorted(c for c in cls if c and c not in B.ROLE_BY_CLASS and c != "art_siege")
    n06 += n0
    res06.append(n0 > 0 and all(v["role"] == "artillery" for v in after) and not other)
if res06:
    check("06 the built Attila sets (%d art_siege units): all artillery after load, no other unknown class" % n06, all(res06), res06)

# ------------------------------------------------------------------ 2. general abilities
print("--- 2. general abilities in Attila ---")
check("07 Attila prefix, scope and level rule come from twai_game",
      GA.ENABLE_PREFIX == GM.GENABIL_ENABLE_PREFIX == "att_effect_general_ability_enable_"
      and GA.ENABLE_SCOPE == "general_to_character_own" and GA.LEVEL_SUFFIX is True, (GA.ENABLE_PREFIX, GA.ENABLE_SCOPE))
GAR = fresh_rome2("twai_genabil")
check("08 Rome II (no twai_game): the old prefix, scope, no level suffix, no wire keys, same ability names",
      GAR.ENABLE_PREFIX == "rom_general_ability_enable_" and GAR.ENABLE_SCOPE == "this_general" and not GAR.LEVEL_SUFFIX
      and GAR.WIRE == {} and GAR.ABILITY_ENUM == ["battle_rhythm", "inspire", "raise_banner", "rally", "rally_and_inspire",
                                                  "second_wind", "war_cry"]
      and GAR.ENABLE["war_cry"] == ["com_war_cry_group", "com_war_cry"]
      and GAR.GenAbil().wire == {} and GAR.GenAbil().to_wire(["o=A1.1,ability,com_rally"]) == ["o=A1.1,ability,com_rally"]
      and set(GAR.GenAbil().avail) == {"com_rally", "com_inspire_unit"}, (GAR.ENABLE_PREFIX, GAR.ABILITY_ENUM))
names = ["brace", "fast_charge", "fear", "inspire", "power_oars", "presence", "raise_banner", "rally", "reconnaisance",
         "second_wind", "war_cry"]
ok = True
for nm in names:
    for lv in range(1, 6):
        ks, wk = GA._enabled(GA.ENABLE_PREFIX + "%s_%d" % (nm, lv))
        ok = ok and len(ks) == 1 and wk == GM.GENABIL_WIRE[nm][1] % lv
check("09 all 11 Attila enable effects x 5 levels give one internal key and the wire key of their level", ok)
eff = jload("twai_general_effects_vanilla.json")
if eff is None:
    skip("11 commander data", "twai_general_effects_vanilla.json missing")
    skip("12 wire keys in the abilities table", "file missing")
else:
    pb = ["attacker.faction=att_fact_langobardi", "player_faction=att_fact_saxones",
          "attacker.trait=att_trait_general_ability_all_rally_3 level=1",
          "attacker.trait=att_trait_general_ability_all_rally_1 level=1",
          "attacker.trait=att_trait_general_ability_all_war_2 level=1",
          "attacker.trait=att_trait_general_ability_all_brace_1 level=1"]
    w = {}
    k, known = GA.commander_abilities(pb, eff, w)
    check("11 the Attila traits are found in the Attila data: rally 3 and 1, war cry 2, brace 1 (keys and wire keys)",
          known and set(k) == {"com_rally", "com_war_cry_group", "com_brace"}
          and w == {"com_rally": ["att_gen_rally_03", "att_gen_rally_01"], "com_war_cry_group": ["att_gen_war_02"],
                    "com_brace": ["att_gen_brace_01"]}, (k, w))
    ab = jload("twai_abilities_vanilla.json") or {}
    miss = [fmt % n for (_k, fmt) in GM.GENABIL_WIRE.values() for n in GM.GENABIL_LEVELS if (fmt % n) not in ab]
    check("12 every wire key is an ability of the Attila table", ab and not miss, miss[:5])
if os.path.isdir(os.path.join(DUMP, "data.pack")) and os.path.exists(SCHEMA):
    from twai_dbmerge import DB
    rows = DB(DUMP, ["data.pack"], SCHEMA).rows("effect_bonus_value_unit_ability_junctions")
    link = {r["effect"]: r["unit_ability"] for r in rows if r.get("bonus_value_id") == "enable"}
    bad = [(nm, lv) for nm in names for lv in range(1, 6)
           if link.get(GA.ENABLE_PREFIX + "%s_%d" % (nm, lv)) != GM.GENABIL_WIRE[nm][1] % lv]
    check("13 the game's own table (effect_bonus_value_unit_ability_junctions) links each enable effect to our wire key", not bad, bad[:5])
else:
    skip("13 effect to ability junctions", "no pack dump or schema")
g = GA.GenAbil(abil_path=os.path.join(DATA, "twai_abilities_vanilla.json") if os.path.exists(os.path.join(DATA, "twai_abilities_vanilla.json")) else None)
check("14 no commander data: rally and inspire are probed with every level, highest first",
      g.wire.get("com_rally") == ["att_gen_rally_%02d" % n for n in (5, 4, 3, 2, 1)]
      and g.wire["com_inspire_unit"][0] == "att_gen_inspire_05" and set(g.avail) == {"com_rally", "com_inspire_unit"}
      and g.probe == {"com_rally", "com_inspire_unit"}, (g.wire, g.avail))
check("15 to_wire: the internal key becomes the wire key, other ability lines stay",
      g.to_wire(["o=A1.1,ability,com_rally", "o=A1.2,ability,form_shield_wall", "o=A1.1,ability,com_inspire_unit"])
      == ["o=A1.1,ability,att_gen_rally_05", "o=A1.2,ability,form_shield_wall", "o=A1.1,ability,att_gen_inspire_05"])
g.used["com_rally"] = 1
g.last["com_rally"] = 100.0
g.report("A1.1", "att_gen_rally_05", False, "ability failed: calling 'perform_special_ability' does not support this special ability")
g.report("A1.1", "att_gen_rally_05", False, "does not support this special ability")   # a late answer of the given up level
check("16 'does not support' for level 5 tries level 4 at once, the key stays available; a late answer changes nothing",
      g.wire["com_rally"][0] == "att_gen_rally_04" and "com_rally" in g.avail and g.used.get("com_rally", 0) == 0, g.wire)
g.report("A1.1", "att_gen_rally_04", True)
pl = GA.parse_log_line("12:00:00 [bridge] ability A1.1 att_gen_rally_04")
check("17 an accepted wire key confirms the internal key, the bridge's att_gen line is parsed, canon_key maps back",
      "com_rally" in g.confirmed and pl == ("A1.1", "att_gen_rally_04", True, "") and GA.canon_key("att_gen_war_03") == "com_war_cry_group"
      and GA.canon_key("com_rally") == "com_rally" and GA.canon_key("form_shield_wall") == "form_shield_wall", pl)
check("18 Claude may order the new Attila abilities by name",
      all(n in GA.NAMES for n in ("brace", "fear", "presence", "fast_charge", "reconnaissance", "power_oars")))
# ------------------------------------------------------------------ 3. deployables
print("--- 3. deployables from the active packs ---")
dep = None
if os.path.isdir(os.path.join(DUMP, "data.pack")) and os.path.exists(SCHEMA):
    import twai_db
    packs = [p for p in ("1-1212scripts.pack", "1212compbuild_v2.pack", "data.pack") if os.path.isdir(os.path.join(DUMP, p))]
    dep = D.build(DUMP, packs, twai_db.load_schema(SCHEMA))
    kv = {"player_faction": "att_fact_saxones", "attacker.faction": "att_fact_langobardi", "defender.faction": "att_fact_saxones",
          "defender.in_settlement": "true", "defender.has_military_force": "true", "pb.ambush_battle": "false"}
    e = D.expect(dep, kv)
    check("23 Attila data: no rom_ bundle, no rom_ stance row, the Rome II stance data is gone",
          not any(b.startswith("rom_") for b in dep["bundles"]) and not any(str(s.get("effect_bundle")).startswith("rom_")
                                                                           for s in dep["stances"]), sorted(dep["bundles"]))
    check("24 Attila garrison stance (settlement, the player defends): no deployables forecast (the bundle counts 0)",
          e["defender"]["stance"] == D.GARRISON and e["defender"]["items"] == {}, e["defender"])
    kv2 = dict(kv, **{"defender.faction": "att_fact_langobardi", "attacker.faction": "att_fact_saxones",
                      "player_faction": "att_fact_saxones", "defender.in_settlement": "false"})
    e2 = D.expect(dep, kv2, fort="defender")
    check("25 fortified camp of a barbarian faction: the barbarian fortification bundle, 2 stakes and 2 sharp stones",
          e2["defender"]["bundle"] == "att_bundle_stance_army_fortification_barbarian"
          and e2["defender"]["items"] == {"deployable_sharp_stones": 2, "deployable_stakes": 2}, e2["defender"])
else:
    skip("23 to 25 deployables built from the Attila dump", "no pack dump or schema")
tmp = tempfile.mkdtemp(prefix="twai_attfix1_")
try:
    lines = ["player_faction=att_fact_saxones", "attacker.faction=att_fact_langobardi", "defender.faction=att_fact_saxones",
             "defender.in_settlement=true", "defender.has_military_force=true"]

    class Tac(object):
        battle = {}
    logs = []
    saved = D.set_file
    D.set_file = lambda game_dir: None
    r = D.setup(Tac(), tmp, logs.append, lines=lines)
    check("26 Attila without a built set file: no forecast, the log says why, the Rome II file is not read",
          r is None and logs and "AB1 builds it" in logs[0] and "Rome II file is not used" in logs[0], logs)
    if dep is not None:
        p = os.path.join(tmp, "twai_deployables_x.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(dep, f)
        D.set_file = lambda game_dir: p
        logs2 = []
        r2 = D.setup(Tac(), tmp, logs2.append, lines=lines)
        check("27 with the set file the forecast runs (garrison of the Attila bundle: none)",
              r2 is not None and r2["defender"]["bundle"] == "att_bundle_stance_army_garrisoned" and logs2 and "DPL2:" in logs2[0], logs2)
    else:
        skip("27 forecast from a set file", "no dump")
    D.set_file = saved
finally:
    shutil.rmtree(tmp, ignore_errors=True)

DR = fresh_rome2("twai_deployables")
old_file = os.path.join(DATA, "twai_deployables.json")
if os.path.exists(old_file):
    with open(old_file, "r", encoding="utf-8") as f:
        rdata = json.load(f)
    kvr = {"player_faction": "rom_rome", "attacker.faction": "rom_rome", "defender.faction": "rom_etruscan",
           "defender.in_settlement": "true", "pb.ambush_battle": "true"}
    er = DR.expect(rdata, kvr)
    g6 = {"deployable_barricade": 2, "deployable_brimstone": 1, "deployable_caltrop": 1, "deployable_sharp_stones": 1,
          "deployable_spiketrap": 2, "deployable_stakes": 1}
    check("28 Rome II (no twai_game): PER_SET off, this_army scope, no zero filter; the forecast of the old file is as before",
          not DR.PER_SET and DR.SCOPE == "this_army" and not DR.SKIP_ZERO and er["defender"]["items"] == g6
          and er["defender"]["bundle"] == "rom_stance_army_garrisoned_rome" and er["attacker"]["items"], er)
else:
    skip("28 Rome II forecast", "twai_deployables.json missing")

# AB1 builds the file per set and rebuilds a set that lacks it
man = {"sets": {"s": {"files": {"units": "u.json"}}}}
tmp = tempfile.mkdtemp(prefix="twai_attfix1_")
try:
    miss = not AB.has_deployables(man, "s", tmp)
    open(os.path.join(tmp, "d.json"), "w").write("{}")
    man["sets"]["s"]["files"]["deployables"] = "d.json"
    check("29 AB1: a set without its deployables file is not complete, with the file it is",
          miss and AB.has_deployables(man, "s", tmp))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
if os.path.isdir(os.path.join(DUMP, "data.pack")) and os.path.exists(SCHEMA):
    out = tempfile.mkdtemp(prefix="twai_attfix1_")
    try:
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            B.main(["--dump", DUMP, "--schema", SCHEMA, "--set", "t1", "--ref", "t1", "--out", out, "--packs", "data.pack"])
        mp = json.load(open(os.path.join(out, "twai_unitsets.json"), encoding="utf-8"))
        f = mp["sets"]["t1"]["files"].get("deployables")
        built = json.load(open(os.path.join(out, f), encoding="utf-8")) if f else {}
        check("30 the set build writes twai_deployables_<set>.json and lists it in the manifest",
              f == "twai_deployables_t1.json" and "stances" in built and "bundles" in built, f)
    finally:
        shutil.rmtree(out, ignore_errors=True)
else:
    skip("30 set build writes the deployables file", "no pack dump or schema")

print("RESULT attfix1: %s" % ("OK (0 errors)" if not fails else "%d FAILED: %s" % (len(fails), "; ".join(fails))))
raise SystemExit(len(fails))
