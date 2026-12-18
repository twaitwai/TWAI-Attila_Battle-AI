"""test_twai_nga1.py - NGA1 (Attila port, owner game test 16.12.): Attila answers can_perform_special_ability
("com_shock_and_awe") with true for every unit, so TWAI took all 17 units as generals. Guard: the real Attila state of
that battle (testdata/att_allgen_state.txt) gives exactly one general per army (A1.1 nobles, E1.1 warlord); with the
switch off the old fault shows (control). A selective flag (Rome II style) is still the proof."""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import os

import twai_exec as E
import twai_genfind as GF
import twai_tactics as T

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "testdata", "att_allgen_state.txt")
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def fresh():
    GF._cache.clear()
    GF._seen.clear()


def parse():
    fresh()
    with open(STATE, encoding="utf-8") as f:
        return E.parse_state(f.read())


def gens(st, side=None):
    return sorted(u["id"] for u in st["units"] if u["general"] and (side is None or u["id"].startswith(side)))


st = parse()
check("state of the Attila battle parses", st is not None and len(st["units"]) == 35, st and len(st["units"]))
check("bridge cap gen_sa is set (the ability check answered)", GF.ABIL_CAP in (st.get("caps") or ()), st.get("caps"))
check("raw bridge flag is on every unit (the fault input)", all(u["gen_flag"] for u in st["units"]))
check("A1 has exactly one general: A1.1", gens(st, "A1.") == ["A1.1"], gens(st, "A1."))
check("E1 has exactly one general: E1.1", gens(st, "E1.") == ["E1.1"], gens(st, "E1."))
check("A1.1 is the nobles unit", st["by_id"]["A1.1"]["type"] == "att_ger_germanic_nobles")
check("every unit was decided (gen_set)", all(u.get("gen_set") for u in st["units"]))
check("tactician is_general agrees", [u["id"] for u in st["units"] if T.Tactician.is_general(u)] == ["A1.1", "E1.1"]
      or sorted(u["id"] for u in st["units"] if T.Tactician.is_general(u)) == ["A1.1", "E1.1"])
check("no army counted as without a general", st["nogen_armies"] == [], st["nogen_armies"])

# control: switch off shows the old fault (all 17 of A1 are generals)
GF.NGA1_ON = False
try:
    st0 = parse()
    check("control: NGA1 off gives the old fault (17 generals in A1)", len(gens(st0, "A1.")) == 17, len(gens(st0, "A1.")))
finally:
    GF.NGA1_ON = True


def us_of(n, flagged, key="A1"):
    return [{"id": "%s.%d" % (key, i), "type": "unit_%d" % i} for i in range(1, n + 1)], \
           {"%s.%d" % (key, i): (i in flagged) for i in range(1, n + 1)}


fresh()
us, ab = us_of(17, {5})
check("one flagged unit (Rome II style) is the proof", GF.decide("A1", us, {}, ab)[0] == {"A1.5"})
us, ab = us_of(17, {1, 9})
check("two flagged (reinforcement general) stay", GF.decide("A1", us, {}, ab)[0] == {"A1.1", "A1.9"})
us, ab = us_of(17, {1, 2, 3})
check("three flagged still trusted (GEN_ABIL_MAX)", GF.decide("A1", us, {}, ab)[0] == {"A1.1", "A1.2", "A1.3"})
us, ab = us_of(17, {1, 2, 3, 4})
g, how = GF.decide("A1", us, {}, ab)
check("four flagged = noise: unit 1", g == {"A1.1"} and "ignored" in how, (g, how))
us, ab = us_of(2, {1, 2})
check("two-unit army fully flagged = noise: unit 1", GF.decide("A1", us, {}, ab)[0] == {"A1.1"})
us, ab = us_of(1, {1})
check("one-unit army with the flag keeps it", GF.decide("A1", us, {}, ab)[0] == {"A1.1"})
us, ab = us_of(5, set())
g, how = GF.decide("A1", us, {}, ab)
check("ATTFIX2: no flag in a working check: unit 1 rule (a fresh Attila general may lack every att_gen_* ability)",
      g == {"A1.1"} and how == "unit 1 (fallback)", (g, how))
GF.NGA1_EMPTY_ON = False
check("ATTFIX2 switch off: no flag in a working check: no general (old NG1 rule)", GF.decide("A1", us, {}, ab)[0] == set())
GF.NGA1_EMPTY_ON = True
us_g = [{"id": "A1.%d" % i, "type": ("att_general_guard" if i == 4 else "unit")} for i in range(1, 6)]
check("ATTFIX2: no flag but a general by name: that unit", GF.decide("A1", us_g, {}, {})[0] == {"A1.4"})
us, ab = us_of(5, {2})
check("ATTFIX2: one real flag still wins over unit 1", GF.decide("A1", us, {}, ab) == ({"A1.2"}, "rally/inspire ability"))
us = [{"id": "A1.%d" % i, "type": "gar_spear_%d" % i} for i in range(1, 5)]
ab = {u["id"]: True for u in us}
check("garrison with noisy flag: no general", GF.decide("A1", us, {}, ab)[0] == set())
us = [{"id": "A1.%d" % i, "type": ("att_general_guard" if i == 3 else "unit")} for i in range(1, 6)]
ab = {u["id"]: True for u in us}
check("noisy flag but a general by name: that unit", GF.decide("A1", us, {}, ab)[0] == {"A1.3"})

if fails:
    print("RESULT nga1: %d FAILED: %s" % (len(fails), "; ".join(fails)))
    raise SystemExit(len(fails))
print("RESULT nga1: OK (0 errors)")
