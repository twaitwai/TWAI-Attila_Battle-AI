"""twai_arcshot.py - ARC1 (owner 22.12.): archers shoot in a high arc when they shoot into a city from outside.

Owner: "everything stays, only the flight path changes", for every bow, only when shooting into a city.
Cause: all bow projectiles of the game and of MK1212 have trajectory_sight "low": the flat path (about 9 degrees at 140 m),
so the arrows hit the wall. No script function sets the path.
Found in the game program (22.12.): with trajectory_sight "fixed" the angle is
max_elevation in degrees and the game works out the launch speed for each distance (muzzle_velocity is not read). So a
steep shot is aimed at any distance.

1. Pack (tables(), called by twai_packbuild.build_local): each bow gets one more projectile, a byte copy of its default one;
   only key, shot_type, trajectory_sight and max_elevation differ. It is one more ammunition type in
   missile_weapons_to_projectiles. The shot types are fixed in the game program, so each bow takes one it does not use yet.
   Read from the packs of the active mod list on this PC (derived data: only in the local pack, never in git or a release).
   The mod list is part of the pack stamp (stamp()): other mods, new pack at the next start of TWAI.
2. Battle (option(), want(), called by twai_artillery.Ammo): shooter outside and not on the wall, target on the wall or in the
   city: high arc. All else: the normal arrow. Fire arrows against siege equipment go first.
Bows only, see bow(): no crossbows, javelins, plumbata (fix 22.12., the game lists them as arrows too).
The player's bows get the same extra ammunition button. Log "ARC1:". Never raises.
"""
import json
import os
import re
import struct

import twai_game as GM
import twai_paths as P

ARC1_ON = True             # switch: tables in the pack and the change of ammunition in battle
ARC1_DEG = 50              # launch angle: 140 m: top about 42 m, 5.8 s; lands about 8 m behind a 10 m wall
ARC1_KEEP_S = 8            # the target must be out of the arc case this long before the normal arrow comes back
ARC1_VER = 2               # part of the pack stamp: a new number builds the pack again on every PC
ARC1_NOT = re.compile(r"crossb|arbalest|ballist|javelin|plumbata|precursor|pilum|dart|sling|throw")   # words in the keys
ARC1_BOW_MS = 68.0         # the category "arrow" also holds bolts and thrown weapons: bows shoot with 50 to 65,
ARC1_BOW_M = 100           # crossbows with 70 to 75; bows reach 135 m and more, thrown weapons 80
ARC1_TYPES = ("small_arm_extended", "small_arm_whistling", "small_arm_poison", "small_arm_heavy", "small_arm_default")
KEY = "twai_arc_"
MAP_NAME = "twai_arc.json"
MAP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pack", "local")
LIST64 = "used_mods_64.txt"        # the second mod list file, written at the game start
T_PROJ, T_ALT, T_MW = "projectiles_tables", "missile_weapons_to_projectiles_tables", "missile_weapons_tables"
T_LU, T_MU = "land_units_tables", "main_units_tables"
GUID = "7a1c0a5e-0000-4000-8000-74776169a001"     # every table file of the game carries one
LBL = "ARC1: "


# --- 1. the tables -------------------------------------------------------------------------------------------------
def _parse(data, table, schema):
    """(version, field names, {name: type}, rows as {name: raw bytes})."""
    import twai_db as DB
    r = DB.Reader(data)
    if data[:4] == DB.GUID_MARK:
        r.i = 4
        n = r.take("<H")
        r.i += 2 * n
    ver = 0
    if data[r.i:r.i + 4] == DB.VER_MARK:
        r.i += 4
        ver = r.take("<I")
    r.u8()
    n, start = r.take("<I"), r.i
    defs = schema.get(table, {})
    for v in ([ver] if ver in defs else []) + [x for x in sorted(defs, reverse=True) if x != ver]:
        r.i, rows = start, []
        try:
            for _ in range(n):
                row = {}
                for name, typ, _k in defs[v]:
                    a = r.i
                    r.field(typ)
                    row[name] = data[a:r.i]
                rows.append(row)
        except (ValueError, struct.error, IndexError):
            continue
        if r.i == len(data):
            return ver, [f[0] for f in defs[v]], {f[0]: f[1] for f in defs[v]}, rows
    raise ValueError("%s: no table layout fits" % table)


def _s(raw, typ="StringU8"):
    import twai_db as DB
    return DB.Reader(raw).field(typ)


def _raw(val, typ):
    if typ == "StringU8":
        b = val.encode("utf-8")
        return struct.pack("<H", len(b)) + b
    if typ == "I32":
        return struct.pack("<i", val)
    if typ == "F32":
        return struct.pack("<f", val)
    raise ValueError("field type %s" % typ)


def _table(ver, names, rows):
    head = b"\xfd\xfe\xfc\xff" + struct.pack("<H", len(GUID)) + GUID.encode("utf-16-le")
    head += (b"\xfc\xfd\xfe\xff" + struct.pack("<I", ver)) if ver else b""
    return head + b"\x01" + struct.pack("<I", len(rows)) + b"".join(r[n] for r in rows for n in names)


def mod_list(game):
    """Mod packs in load order without the TWAI pack: the newest list, the second list file included."""
    p, p64 = P.used_mods_path(game), os.path.join(game, LIST64)
    if os.path.isfile(p64) and (not os.path.isfile(p) or os.path.getmtime(p64) > os.path.getmtime(p)):
        p = p64
    names = re.findall(r'(?:^|;)\s*mod\s+"([^"]+)"', P.mod_list_text(p), re.M)
    return [n for n in names if n.lower() != GM.PACK_NAME.lower()], p


def _packs(game):
    """[[name, size, mtime]] and {name: (where, path)} of the active mods and the game packs."""
    import twai_autobuild as AB
    c = AB.config(game)
    mods, c["used_mods"] = mod_list(game)
    return AB.fingerprint(game, mods, c) + (c,)


def stamp(game):
    """What the pack's tables depend on, for twai_packlocal; None when switched off or without a mod list."""
    if not ARC1_ON:
        return None
    try:
        return [ARC1_DEG, ARC1_VER] + _packs(game)[0]
    except Exception:  # noqa
        return None


def _load(game):
    """{table: rows} merged as the game does it: same file name replaced, then the first row of a key wins."""
    import twai_db as DB
    from twai_packdump import pack_index
    fp, locs, c = _packs(game)
    schema = DB.load_schema(c["schema"])
    want = (T_PROJ, T_ALT, T_MW, T_LU, T_MU)
    out, seen, keys = {t: [] for t in want}, set(), {t: set() for t in want}
    meta = {}
    for n, _size, _t in fp:
        if n not in locs:
            continue
        try:
            ents = pack_index(locs[n][1])[0]
        except Exception:  # noqa: a pack format without tables
            continue
        take = sorted(((e[0].replace("\\", "/").lower(), e[1], e[2]) for e in ents), key=lambda e: e[0])
        with open(locs[n][1], "rb") as f:
            for name, off, size in take:
                part = name.split("/")
                if len(part) != 3 or part[0] != "db" or part[1] not in want or name in seen:
                    continue
                seen.add(name)
                f.seek(off)
                t = part[1]
                try:
                    ver, names, types, rows = _parse(f.read(size), t, schema)
                except ValueError as ex:
                    if t in (T_LU, T_MU):       # only the unit list: those units keep the normal arrows
                        print(LBL + "%s in %s not read" % (name, n))
                        continue
                    raise ValueError("%s (%s)" % (ex, n))
                if t not in meta or ver > meta[t][0]:
                    meta[t] = (ver, names, types)
                kf = [x[0] for x in schema[t].get(ver, ()) if x[2]] or names[:1]
                for r in rows:
                    k = tuple(r[x] for x in kf)
                    if k not in keys[t]:
                        keys[t].add(k)
                        out[t].append((ver, r))
    return out, meta


def bow(weapon, projectile, speed, reach):
    """A real bow (owner 22.12.: a high arc makes no sense for crossbows). By the words in the keys and by the values."""
    return not ARC1_NOT.search((weapon + " " + projectile).lower()) and speed <= ARC1_BOW_MS and reach >= ARC1_BOW_M


def tables(game):
    """([(path in the pack, bytes)], {unit: [projectile, shot type]}). Raises on a problem (twai_packbuild catches it)."""
    data, meta = _load(game)
    pr = {_s(r["key"]): (v, r) for v, r in data[T_PROJ]}
    alt = {}
    for _v, r in data[T_ALT]:
        alt.setdefault(_s(r["missile_weapon"]), []).append(_s(r["projectile"]))
    new, link, arc = {}, [], {}
    ver, names, types = meta[T_PROJ]
    for _v, r in data[T_MW]:
        w, d = _s(r["key"]), _s(r["default_projectile"], meta[T_MW][2]["default_projectile"])
        if d not in pr or _s(pr[d][1]["category"]) != "arrow" or pr[d][0] != ver:
            continue
        if _s(pr[d][1]["trajectory_sight"]) != "low":      # MK1212: javelins of the category arrow, already steep
            continue
        if not bow(w, d, _s(pr[d][1]["muzzle_velocity"], types["muzzle_velocity"]),
                   _s(pr[d][1]["effective_range"], types["effective_range"])):
            continue
        used = {_s(pr[p][1]["shot_type"]) for p in [d] + alt.get(w, []) if p in pr}
        st = next((s for s in ARC1_TYPES if s not in used), None)
        if st is None:
            continue
        key = KEY + d + "_" + st.replace("small_arm_", "")
        if key not in new:
            q = dict(pr[d][1])
            for f, x in (("key", key), ("shot_type", st), ("trajectory_sight", "fixed"), ("max_elevation", ARC1_DEG)):
                q[f] = _raw(x, types[f])
            new[key] = q
        aver, anames, atypes = meta[T_ALT]
        link.append({"missile_weapon": _raw(w, atypes["missile_weapon"]), "projectile": _raw(key, atypes["projectile"])})
        arc[w] = [key, st]
        if set(anames) != set(link[-1]):
            raise ValueError("%s: unknown fields" % T_ALT)
    if not new:
        raise ValueError("no bow found")
    lu = {_s(r["key"]): r for _v, r in data[T_LU]}
    pt = meta[T_LU][2]["primary_missile_weapon"]
    units = {}
    for _v, r in data[T_MU]:
        l = lu.get(_s(r["land_unit"], meta[T_MU][2]["land_unit"]))
        w = _s(l["primary_missile_weapon"], pt) if l else None
        if w in arc:
            units[_s(r["unit"])] = arc[w]
    return [("db\\%s\\twai_arc" % T_PROJ, _table(ver, names, list(new.values()))),
            ("db\\%s\\twai_arc" % T_ALT, _table(meta[T_ALT][0], meta[T_ALT][1], link))], units


def pack_entries(game, out_dir):
    """For twai_packbuild.build_local: the tables, and the unit list for the battle beside the built pack. A problem gives no
    tables (the pack is built without them, no unit list: the battle keeps the normal arrows)."""
    path = os.path.join(out_dir, MAP_NAME)
    ents, units, note = [], {}, "switched off"
    if ARC1_ON:
        try:
            ents, units = tables(game)
            note = "%d units" % len(units)
        except Exception as ex:  # noqa
            note = "no high arc arrows: %s: %s" % (type(ex).__name__, ex)
            print(LBL + note)
    os.makedirs(out_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"note": note, "deg": ARC1_DEG, "units": units}, f, indent=0, sort_keys=True)
    return ents


# --- 2. the battle ---------------------------------------------------------------------------------------------------
_MAP = None


def _units():
    global _MAP
    if _MAP is None:
        try:
            with open(os.path.join(MAP_DIR, MAP_NAME), encoding="utf-8") as f:
                _MAP = json.load(f).get("units") or {}
        except (OSError, ValueError, AttributeError):
            _MAP = {}
    return _MAP


def option(utype, shots):
    """The unit type's high arc projectile or None; its shot type goes into shots (twai_siege.shot_table())."""
    a = _units().get(utype) if ARC1_ON else None
    if not a:
        return None
    shots[a[0]] = a[1]
    return a[0]


def _into(tac, u, e):
    c = getattr(tac, "city", None)
    if c is None or e is None or c.is_inside(u["x"], u["z"]) is not False or tac.elevated(u) is True:
        return False
    return c.is_inside(e["x"], e["z"]) is True or tac.elevated(e) is True


def want(tac, st, u, target, cur):
    """Reason text for the high arc at this target, or None: the normal arrow."""
    try:
        m = tac.__dict__.setdefault("_arc1", {})
        now, e = st["tick"], st["by_id"].get(target) if isinstance(target, str) else None
        if _into(tac, u, e):
            m[u["id"]] = now
            return "%.0f m, shoots into the city" % (((u["x"] - e["x"]) ** 2 + (u["z"] - e["z"]) ** 2) ** 0.5)
        if cur == "arc" and now - m.get(u["id"], -99) < ARC1_KEEP_S and tac.city.is_inside(u["x"], u["z"]) is False:
            return "target changes"
    except Exception as ex:  # noqa
        if not getattr(tac, "_arc1_err", None):
            tac._arc1_err = True
            tac.log(LBL + "error: %r" % ex)
    return None
