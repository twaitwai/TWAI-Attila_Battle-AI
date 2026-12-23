"""test_twai_arc1.py - ARC1 (owner 22.12.): the high arc arrows, tables in the local pack and the change in battle.
Packs are small stubs written here (real table layouts of the schema), city and tactician are stubs; the table code, the pack
writer, the pack stamp and twai_artillery.Ammo are real.
Start: python twai_dev\\tests\\test_twai_arc1.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import os
import sys
import tempfile
import types

import twai_arcshot as ARC
import twai_artillery as ART
import twai_autobuild as AB
import twai_db as DB
import twai_game as GM
import twai_packbuild as PB

import twai_unitset as US

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "twai_mod", "start"))
import twai_packlocal as PL  # noqa: E402

fails, N = [], [0]


def check(name, ok, info=""):
    N[0] += 1
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else "  %s" % (info,)))
    if not ok:
        fails.append(name)


print("--- 1. the tables")
tmp = tempfile.mkdtemp(prefix="twai_arc1_")
game = os.path.join(tmp, "game")
os.makedirs(os.path.join(game, "data"))
SCHEMA = AB.config(game)["schema"]
schema = DB.load_schema(SCHEMA)
RAW = {"StringU8": b"\0\0", "StringU16": b"\0\0", "OptionalStringU8": b"\0", "OptionalStringU16": b"\0", "Boolean": b"\0",
       "F32": b"\xcd\xcc\x8c\x3f", "I32": b"\7\0\0\0", "I16": b"\0\0", "I64": b"\0" * 8, "F64": b"\0" * 8, "ColourRGB": b"\0" * 4}


def table(name, ver, rows):
    f = schema[name][ver]
    typ = {n: t for n, t, _k in f}

    def raw(n, v):
        t = typ[n]
        return b"\1" + ARC._raw(v, "StringU8") if t == "OptionalStringU8" else ARC._raw(v, t)
    return "db\\%s\\stub_%s" % (name, name), ARC._table(ver, [n for n, _t, _k in f], [
        {n: raw(n, r[n]) if n in r else RAW[t] for n, t, _k in f} for r in rows])


def proj(key, cat="arrow", shot="small_arm_default", sight="low", v=65.0):
    return {"key": key, "category": cat, "shot_type": shot, "trajectory_sight": sight, "max_elevation": 88, "muzzle_velocity": v,
            "effective_range": 140, "damage": 27}


def newest(t):
    return max(v for v in schema[t] if v < 100)


PV = 25 if 25 in schema[ARC.T_PROJ] else newest(ARC.T_PROJ)
AV, WV, LV, MV = 0 if 0 in schema[ARC.T_ALT] else newest(ARC.T_ALT), newest(ARC.T_MW), newest(ARC.T_LU), newest(ARC.T_MU)
P1 = [proj("bow_a"), proj("bow_a_long", shot="small_arm_extended"), proj("bow_b"), proj("jav", cat="javelin"),
      proj("arrow_jav", sight="fixed"), proj("stone", cat="sling")]
W1 = [{"key": "w_a", "default_projectile": "bow_a"}, {"key": "w_b", "default_projectile": "bow_b"}, {
    "key": "w_j", "default_projectile": "jav"}, {"key": "w_aj", "default_projectile": "arrow_jav"}, {"key": "w_s", "default_projectile": "stone"}]
A1 = [{"missile_weapon": "w_a", "projectile": "bow_a_long"}]
L1 = [{"key": "l_" + w["key"], "primary_missile_weapon": w["key"]} for w in W1] + [{"key": "l_sword"}]
M1 = [{"unit": "u_" + x["key"][2:], "land_unit": x["key"]} for x in L1]
PB.write_pack(os.path.join(game, "data", "data.pack"), [table(ARC.T_PROJ, PV, P1), table(ARC.T_MW, WV, W1), table(
    ARC.T_ALT, AV, A1), table(ARC.T_LU, LV, L1), table(ARC.T_MU, MV, M1)], ptype=1)
# a mod changes bow_b, and TWAI's own old pack with an arrow table must not be read
PB.write_pack(os.path.join(game, "data", "mod_b.pack"), [("db\\projectiles_tables\\b", table(ARC.T_PROJ, PV, [proj("bow_b", v=50.0)])[1])])
PB.write_pack(os.path.join(game, "data", GM.PACK_NAME), [("db\\projectiles_tables\\twai_arc", table(ARC.T_PROJ, PV, [proj("bow_b", v=1.0)])[1])])
LIST = os.path.join(game, "used_mods.txt")


def mods(*names, path=LIST):
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join('mod "%s";\n' % n for n in names))


mods(GM.PACK_NAME, "mod_b.pack")
ents, units = ARC.tables(game)
_v, pr = DB.read_table(ents[0][1], ARC.T_PROJ, schema)
_v, al = DB.read_table(ents[1][1], ARC.T_ALT, schema)
pr = {r["key"]: r for r in pr}
check("each bow has one high arc arrow, javelins and slings none", sorted(u for u in units) == ["u_w_a", "u_w_b"] and len(pr) == 2, units)
check("fix 22.12.: no high arc for crossbows, javelins and plumbata (the game lists them as arrows)", not any(ARC.bow(*x) for x in (
    ("mk_crossbow", "mk_crossbow_early", 70.0, 135), ("att_crossbow", "att_arrow_crossbow_normal", 75.0, 125),
    ("mk_javelin_barbed", "mk_javelin_barbed", 45.0, 80), ("att_plumbata_precursor", "att_plumbata_precursor_normal", 40.0, 80))))
check("... by speed and range too, without a telling name", not ARC.bow("x1", "p1", 75.0, 130) and not ARC.bow("x2", "p2", 45.0, 80))
check("... every real bow keeps it", all(ARC.bow(*x) for x in (("mk_longbow", "mk_longbow_bodkin", 50.0, 140),
      ("mk_composite_bow_horse", "mk_composite_bow_bodkin", 65.0, 150), ("cha_reflex", "cha_arrow_reflex_normal", 55.0, 135))))
check("a shot type the bow does not use yet", units["u_w_a"][1] == "small_arm_whistling" and units["u_w_b"][1] == "small_arm_extended", units)
check("the ammunition list links both, all names exist", {(r["missile_weapon"], r["projectile"]) for r in al} == {
    ("w_a", units["u_w_a"][0]), ("w_b", units["u_w_b"][0])} and all(r["projectile"] in pr for r in al), al)
src = ARC._parse(table(ARC.T_PROJ, PV, [proj("bow_b", v=50.0)])[1], ARC.T_PROJ, schema)[3][0]
new = [r for r in ARC._parse(ents[0][1], ARC.T_PROJ, schema)[3] if ARC._s(r["key"]) == units["u_w_b"][0]][0]
check("only key, shot type, path and angle differ, the rest is equal byte for byte; the mod's row wins, TWAI's own is not read",
      {k for k in src if src[k] != new[k]} == {"key", "shot_type", "trajectory_sight", "max_elevation"}, {k for k in src if src[k] != new[k]})
check("fixed angle", {(r["trajectory_sight"], r["max_elevation"]) for r in pr.values()} == {("fixed", ARC.ARC1_DEG)}, pr)

print("--- 2. pack and stamp")
out = os.path.join(tmp, "local")
got = ARC.pack_entries(game, out)
ARC.MAP_DIR, ARC._MAP = out, None
check("the unit list lies beside the pack", len(got) == 2 and ARC.option("u_w_b", {}) == units["u_w_b"][0], got)
s1 = ARC.stamp(game)
mods(GM.PACK_NAME)
s2 = ARC.stamp(game)
check("the stamp follows the mod list", s1 and s2 and s1 != s2, (s1, s2))
mods("mod_b.pack", GM.PACK_NAME, path=os.path.join(game, ARC.LIST64))
os.utime(LIST, (1, 1))
check("the newer of the two mod lists counts", ARC.stamp(game) == s1 and ARC.mod_list(game)[0] == ["mod_b.pack"], ARC.mod_list(game))
check("TWAI's own pack is no mod for the unit data", GM.PACK_NAME not in (US.read_used_mods(game) or []), US.read_used_mods(game))
st0 = {"version": 1, "lua": PL.lua_hash(), "pack_sha": PL.sha256_file(os.path.join(game, "data", GM.PACK_NAME)), "game_fp": PL.game_fp(game)}
check("packlocal: other mods build a new pack, the same mods do not", PL.decide(game, dict(st0, arc=s2))[0] == "build"
      and PL.decide(game, dict(st0, arc=s1))[0] == "ok", (PL.decide(game, dict(st0, arc=s2)), PL.decide(game, dict(st0, arc=s1))))
os.remove(os.path.join(game, "data", "data.pack"))
e2 = ARC.pack_entries(game, os.path.join(tmp, "bad"))
check("tables that cannot be read: a pack without them, no error", e2 == [], e2)

print("--- 3. the battle")


class Scene:
    def __init__(self, **k):
        self.t, self.logs, self.foe, self.me, self.up, self.wall = 0, [], (0, -30), (0, 100), False, False
        self.__dict__.update(k)
        self.ammo = ART.Ammo()
        city = types.SimpleNamespace(is_inside=lambda x, z: z < 0)
        self.tac = types.SimpleNamespace(city=city, log=self.logs.append, game_dir=tmp, eff_role=lambda u: "missile_inf",
                                         elevated=lambda u: self.up if u["id"][0] == "E" else self.wall, foes=lambda st: [st["by_id"]["E1.1"]],
                                         own=lambda st: [st["by_id"]["A1.1"]], flaming=None,
                                         db=types.SimpleNamespace(armour_ref=lambda d: 0, role_of=lambda e: "melee_inf", get=lambda t: {"missile": {"type": "arrow", "range": 140}, "armour": 0}))

    def run(self, n=1, target=None, carriers=None):
        out = []
        for _ in range(n):
            self.t += 1
            us = [{"id": "A1.1", "side": "A", "x": self.me[0], "z": self.me[1], "type": "u_w_b", "kind": "ranged", "men": 100, "ammo": 20, "range": 140},
                  {"id": "E1.1", "side": "E", "x": self.foe[0], "z": self.foe[1], "type": "u_sword", "kind": "melee", "men": 100}]
            st = {"tick": self.t, "units": us, "by_id": {u["id"]: u for u in us}, "buildings": {}}
            gr = [{"units": ["A1.1"], "task": "attack", "target": target}] if target else []
            out += self.ammo.lines(self.tac, st, gr, carriers or {})
        return out


ARCLINE = "o=A1.1,ammo,flaming,small_arm_extended"
s = Scene()
o = s.run(20)
check("shooting into the city from outside: high arc once, one line in the log", o == [ARCLINE] and len([x for x in s.logs if "high arc" in x]) == 1, (o, s.logs))
s.foe = (0, 60)
o = s.run(30)
check("the target is outside: back to the normal arrow, after the hold time", len(o) == 1 and o[0].startswith("o=A1.1,ammo,normal,"), o)
check("the target stands on the wall: high arc", Scene(foe=(0, 1), up=True).run(9, target="E1.1") == [ARCLINE])
check("field fight in front of the city: nothing", Scene(foe=(0, 60)).run(20) == [])
check("the archers are in the city themselves: nothing", Scene(me=(0, -90)).run(20) == [])
check("the archers stand on the wall: nothing", Scene(wall=True).run(20) == [])
s = Scene()
s.tac.city = None
check("a field battle without a city: nothing, no error", s.run(20) == [] and not s.logs, s.logs)
s = Scene()
s.tac.city.is_inside = lambda x, z: 1 / 0
check("an error: normal arrows, one line", s.run(20) == [] and len([x for x in s.logs if "ARC1: error" in x]) == 1, s.logs)
ARC.ARC1_ON = False
check("switch off: no table, no stamp, no order", ARC.pack_entries(game, os.path.join(tmp, "off")) == [] and ARC.stamp(game) is None
      and Scene().run(20) == [])
ARC.ARC1_ON = True
import shutil  # noqa: E402
shutil.rmtree(tmp, ignore_errors=True)       # the temporary folder of this test

print("%d checks, %d failed" % (N[0], len(fails)))
raise SystemExit(len(fails))
