"""_siegescene.py - a small siege attack for full SiegeAttack.step ticks (TKH1, FGE1, MRM1 tests): a real Tactician and a
real twai_siege.SiegeAttack on a stub city (inside = x < 0, one gate at the origin), no maps, no game. Units obey their
orders roughly: move and assault walk (a crew takes its vehicle along), occupy walks to the vehicle and turns narrow."""
import math
import os

import _twaipath  # noqa: F401
import twai_siege as SG
import twai_tactics as T

GATE = {"name": "East gate", "k": 100, "pos": (0.0, 0.0), "outside": (20.0, 0.0)}
CAPS = {"drop", "loose", "fire", "skirmish", "shot", "zone", "guard", "planner", "withdraw"}
TYPES = {"spear": {"role": "melee_inf", "armour": 40, "shield_def": 30, "men": 150},
         "bow": {"role": "missile_inf", "armour": 10, "shield_def": 0, "men": 120,
                 "missile": {"range": 120, "type": "arrow"}},
         "pavise": {"role": "missile_inf", "armour": 10, "shield_def": 20, "men": 120,
                    "missile": {"range": 120, "type": "arrow"}},
         "heavybow": {"role": "missile_inf", "armour": 60, "shield_def": 0, "men": 120,
                      "missile": {"range": 120, "type": "arrow"}},
         "horse": {"role": "shock_cav", "armour": 50, "shield_def": 20, "men": 80},
         "foe": {"role": "melee_inf", "armour": 30, "shield_def": 0, "men": 150}}


class City:
    walled, tile, plaza, water, major = True, "stub", (-150.0, 0.0), None, False

    def __init__(self):
        self.gates, self.pieces, self.tower_pts, self.lines, self.buildings = [dict(GATE)], [], [], [], {}

    def is_inside(self, x, z):
        return x < 0

    def wall_dist(self, x, z):
        return abs(x)

    def place_of(self, x, z):
        return ""


def unit(uid, typ, x, z, width=25.0, kind=None, men=None, **k):
    d = TYPES[typ]
    u = {"id": uid, "side": uid[0], "kind": kind or ("cav" if typ == "horse" else "inf"), "type": typ, "x": float(x),
         "z": float(z), "men": d["men"] if men is None else men, "routing": False, "moving": False, "ctl": True,
         "hidden": False, "visible": True, "under_fire": False, "ammo": 20 if "missile" in d else None,
         "range": (d.get("missile") or {}).get("range", 0), "width": float(width), "idle": False, "alt": 2.0,
         "bearing": 270.0, "general": uid == "A1.1", "spear": typ == "spear"}
    u.update(k)
    return u


class World:
    def __init__(self, units, vehicles, foes=(), docks=4, stage=(250.0, 0.0)):
        self.logs, self.units = [], [dict(u) for u in units]
        self.veh = {i: {"x": float(p[0]), "z": float(p[1])} for i, p in vehicles.items()}
        self.foes = [dict(f) for f in foes]
        db = T.UnitDB(os.path.join(_twaipath.MOD_CODE, os.pardir, "data", "twai_units_vanilla.json"))
        db.data = TYPES
        self.tac = T.Tactician(db, log=self.logs.append)
        self.tac.battle = {"kind": "siege", "ai": "attacker", "text": "siege"}
        self.tac.city, self.tac.city_ok, self.tac.place_fn = City(), True, lambda x, z: ""
        self.tac.caps = set(CAPS)
        self.sa = SG.SiegeAttack(self.tac)
        ds = [({"k": 200 + n, "pos": (0.0, 60.0 + 30.0 * n)}, (10.0, 60.0 + 30.0 * n)) for n in range(docks)]
        sec = {"gate": self.tac.city.gates[0], "stage": stage, "docks": ds}
        self.sa.choose_sector = lambda st: sec      # the rest of the first step runs as in the game (equipment guess)
        self.tick, self.groups, self.lines, self.orders = 0, [], [], []

    def u(self, uid):
        return next(u for u in self.units + self.foes if u["id"] == uid)

    def state(self):
        units = [dict(u) for u in self.units + self.foes]
        return {"tick": self.tick, "phase": "battle", "units": units, "by_id": {u["id"]: u for u in units},
                "buildings": {100: {"health": self.health, "owner": 1}}, "vehicles": {i: dict(v) for i, v in
                                                                                  self.veh.items()},
                "caps": set(CAPS)}

    health = 1.0

    def grp(self, uid):
        return next((g for g in self.groups if uid in g.get("units", [])), None)

    def step(self, move=True):
        self.tick += 1
        st = self.state()
        self.raw = st
        self.groups = self.sa.step(st, [dict(f) for f in self.foes], set())
        d = getattr(self.sa, "gal1", None)
        new = (d or {}).get("lines") or []
        self.lines += new
        self.orders += [(self.tick, g["units"][0], g["task"], g["name"]) for g in self.groups if g.get("units")]
        if d is not None:
            d["lines"] = []
        if move:
            self._move()

    def run(self, n, **k):
        for _ in range(n):
            self.step(**k)

    def _walk(self, u, to, speed=3.0, carry=True):
        dx, dz = to[0] - u["x"], to[1] - u["z"]
        d = math.hypot(dx, dz)
        if d < 0.1:
            return
        s = min(speed, d) / d
        held = [i for i, c in self.sa.veh_crew.items() if c == u["id"] and i in self.veh and u["width"] < 10
                and math.hypot(self.veh[i]["x"] - u["x"], self.veh[i]["z"] - u["z"]) <= 10] if carry else []
        u["x"], u["z"] = u["x"] + dx * s, u["z"] + dz * s
        for i in held:
            self.veh[i]["x"], self.veh[i]["z"] = u["x"], u["z"]

    def _move(self):
        for g in self.groups:
            for uid in g.get("units", []):
                u = next((x for x in self.units if x["id"] == uid), None)
                if u is None:
                    continue
                if g["task"] == "occupy" and g["vehicle"] in self.veh:
                    v = self.veh[g["vehicle"]]
                    self._walk(u, (v["x"], v["z"]), 6.0, carry=False)
                    if math.hypot(u["x"] - v["x"], u["z"] - v["z"]) <= 8:
                        u["width"] = 8.0
                elif g["task"] == "assault":
                    p = g["building_pos"]
                    self._walk(u, (p[0] + 6.0, p[1]), 1.0)
                elif g["task"] == "move":
                    self._walk(u, g["to"], 4.0, carry=False)

    def said(self, part):
        return [s for s in self.logs if part in s]

    def errors(self):
        return [s for s in self.logs if "error" in s.lower()]
