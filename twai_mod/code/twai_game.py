# -*- coding: utf-8 -*-
"""twai_game.py - ATT2: the one place for everything that names the game (Total War: Attila).

Every module that needs the game folder name, exe, process, Steam app id, APPDATA folder, pack names, update repo or the
game name in a Claude prompt imports this module instead of hard-coding a Rome II value. Plain constants, no imports of
other TWAI modules, so it can be imported from twai_mod\\code, twai_mod\\start and twai_dev\\tools alike.

CLI (for twai_start3.ps1): python twai_game.py <KEY> prints the value of one constant (a tuple is printed one item per
line, a bool as 1 or 0). An unknown key prints nothing and exits 2.
"""
import sys

GAME = "attila"
GAME_NAME = "Total War: Attila"
GAME_SUBDIR = "Total War Attila"          # folder under <steam library>\steamapps\common
GAME_EXE = "Attila.exe"
PROCESS = "Attila"                        # process name without .exe (Get-Process)
# Second builds of the game, each in its own subfolder of the game folder (twai_att64.py). The starter asks once per build
# whether to start it. Paths are relative to the game folder; process names are without .exe.
# ATT64: the attila64 build.
GAME64_EXE = r"attila64\attila64.exe"      # the starter starts it directly (working folder = the exe's folder)
PROCESS64 = "attila64"                    # its process name without .exe
USED_MODS64 = r"attila64\mod_list.txt"     # its mod list (same format as used_mods.txt)
ATT64_ON = True                           # ATT64 switch: offer this build and read its mod list (off: the main game only)
# ATTEE: the attila_ee build. Started with one extra argument, working folder = the exe's folder (<game>\attila_ee).
GAMEEE_EXE = r"attila_ee\ATTILA_EE.exe"
GAMEEE_ARGS = ("--no-launcher",)          # arguments of its start (one item per line in the CLI)
PROCESSEE = "ATTILA_EE"                   # its process name without .exe
USED_MODSEE = r"attila_ee\profiles\default\mods.script.txt"   # its mod list, UTF-8 (twai_paths.mod_list_text reads both formats)
ATTEE_ON = True                           # ATTEE switch: offer this build and read its mod list
STEAM_APP_ID = 325610
APPDATA_SUB = "Attila"                    # %APPDATA%\The Creative Assembly\<APPDATA_SUB>
PROMPT_GAME = "Total War: Attila (often with the mod Medieval Kingdoms 1212 AD)"   # game name in every Claude prompt

# TWAI pack of this game (installed into <game>\data)
PACK_NAME = "TWAI_Claude_Attila.pack"
PACK_PNG = "TWAI_Claude_Attila.png"       # picture next to the pack (twai_mod\pack, copied into <game>\data)
PACK_NEW = "TWAI_Claude_Attila_new.pack"  # freshly built pack waiting for the game to close
PACK_STEM = "TWAI_Claude_Attila"
ICO_NAME = "TWAI_Attila.ico"            # logo icon (own name: Windows caches icons by path)
LINK_NAME = "TWAI Attila.lnk"           # desktop shortcut (Rome II uses TWAI.lnk: own name, no clash)
OVERLAY_SIDE = "left"                   # owner 17.12.: the battle overlay sits at the left screen edge (Rome II: right)

# Game packs. Attila has no "_rome2" suffix files: data.pack is the base pack, the other names are plain.
VANILLA_PACKS = ("data.pack",)            # fallback order when no pack header can be read
BASE_DB_ORDER = ("data.pack",)            # db tables, highest priority first (header scan finds the rest)
WALL_PACKS = ("models2.pack",)            # building models
FORT_PACKS = ("tiles.pack",)              # encampment tiles
STADT_PACKS = ("tiles4.pack",)            # city tiles
SCRIPT_PACKS = ("data.pack",)             # scripts
TECH_PACKS = ("models2.pack",)            # tech models
TILE_DB_NAMES = ("_tile_database", "_ak_bf_tile_database")   # Attila names its tile database with the ak_bf prefix

# Battle maps
CAMPAIGN_FOLDER = {"main_attila": "main_attila_map"}
DEFENDER_FOLDER = "main_attila_map"
DEFAULT_CAMPAIGN = "main_attila_map"

# ATM1: settlement maps. Attila keeps the unwalled village map of a settlement tile in the size folder "minor"
# (settlement_nordic_cities/nordic_city_b/minor); Rome II names the tile itself (roman_minor_city_a).
VILLAGE_SIZE = "minor"
# Main building culture of the battle setup -> tile family. Only proven pairs (a battle whose map the building fingerprint named).
VILLAGE_FAMILY = {"att_sub_cult_barbarian_germanic_west": "nordic"}   # game test 16.12.: nordic_city_b
# Map square of the loading screen: left, top, right, bottom in pixels from the screen centre (None: no computed crop).
# Measured at 3440x1440 ([1474, 456, 1970, 952]); the game's layout ui\loading_ui\battle gives the radar as 496x496 pixels.
LOADMAP_BOX = (-246, -264, 250, 232)

DEFENDER_CAMPAIGNS = ("main_attila",)   # campaign names the defender rule of twai_battlemap knows

# CITY-ATT 18.12. (owner game test 20261218_121926, MK1212 city krakau small): city and fort maps of Attila
# (twai_attmaps; Rome II has no twai_game: the getattr defaults there change nothing).
CITY_MOD_PACKS_ON = True                  # also the mod packs of the map dump (load order of used_mods.txt) before STADT_PACKS
BASE_TILE_PACKS = ("tiles.pack", "tiles2.pack", "tiles3.pack", "tiles4.pack")   # base game tile packs (not mods)
CITY_SETS = ("settlement_", "assembly_kit")   # tile sets with city maps (assembly_kit = mod maps, <set>/<name>/<size>)
# The game lists the buildings of the escalation file first (live item 1 = its first gate), then building_list. Gates,
# towers and capture points of many Attila cities live only there (nordic_city_b small, MK1212 custom cities).
CITY_ESCALATION = "bmd_data_escalation1.xml"
GATE_KEY_WORDS = ("gateway",)             # Attila files towers under the category gate: a gate piece needs one of these
FORT_WALL_KEYS = ("siege_barricade_wall_1_encampment", "siege_barricade_wall_2_encampment")   # encampment palisade
FORT_AXIS_TOL_DEG = 5.0                   # palisade pieces this near the fitted axes make the lines (the rest: corner curves)
FORT_CURVE_GAP_M = 10.0                   # a curved corner piece this near a gap (beyond half its width) closes it
FORT_TILES = ("encampments/att_encampment_roman_west_8x8", "encampments/att_encampment_eastern_8x8",
              "encampments/att_encampment_barbarian_8x8")
GO_OUTLINES_BLOCK = False                 # go_outlines.xml are area outlines in Attila (band along the wall, whole town)
MAPFP_REPEAT_MAX = 5                      # a sample line (name, position) seen more often is a bridge filler, not a building
CAT_VARIANT_RE = r"_v\d+$"                 # a building key without a category row: the key without this suffix (MK1212 _v1, _v2)

# The memory readers (twai_fatmem, twai_moralemem, twai_formmem) use Rome II exe offsets only: off for Attila
MEMREAD_ON = False

# RCH1 (owner decision 18.12.): the charge bonus of a rider needs this many seconds to recharge after it left the melee. It is the
# _kv_rules value charge_cool_down_time (Attila 30 s; Rome II vanilla 10 s, DeI 7 s). A rider that pulled out waits this long
# (counted from leaving the melee) before the next charge order (twai_recharge). Rome II has no twai_game.py: no wait there.
CHARGE_RECHARGE_S = 30

# ATTFIX1: general abilities. Attila's enable effects are att_effect_general_ability_enable_<name>_<level 1..5>, scope
# general_to_character_own; the battle abilities they open are att_gen_<family>_<level 01..05> (data: table
# effect_bonus_value_unit_ability_junctions, bonus value "enable"). twai_genabil keeps its internal keys (com_rally, ...) and
# sends the wire key. Rome II has no twai_game.py: twai_genabil uses its own defaults (rom_general_ability_enable_, this_general).
GENABIL_ENABLE_PREFIX = "att_effect_general_ability_enable_"
GENABIL_SCOPE = "general_to_character_own"     # scope prefix of an enable effect on the general
GENABIL_LEVEL_SUFFIX = True                    # effect name ends in _<level>
GENABIL_LEVELS = (1, 2, 3, 4, 5)
GENABIL_KEY_PREFIX = "att_gen_"                # every wire key starts with this (log lines, abilities json)
# effect name -> (internal key, wire key format with the level)
GENABIL_WIRE = {
    "rally": ("com_rally", "att_gen_rally_%02d"),
    "inspire": ("com_inspire_unit", "att_gen_inspire_%02d"),
    "war_cry": ("com_war_cry_group", "att_gen_war_%02d"),
    "raise_banner": ("com_raise_banner", "att_gen_raise_%02d"),
    "second_wind": ("com_second_wind_group", "att_gen_second_%02d"),
    "brace": ("com_brace", "att_gen_brace_%02d"),
    "fear": ("com_fear", "att_gen_fear_%02d"),
    "presence": ("com_presence", "att_gen_presence_%02d"),
    "fast_charge": ("com_fast_charge", "att_gen_fast_%02d"),
    "reconnaisance": ("com_reconnaissance", "att_gen_recon_%02d"),   # the game spells the effect "reconnaisance"
    "power_oars": ("com_power_oars", "att_gen_power_%02d"),
}
# name Claude may use in an ability directive -> internal keys (Attila abilities without a Rome II twin)
GENABIL_NAMES = {"brace": ["com_brace"], "fear": ["com_fear"], "presence": ["com_presence"],
                 "fast_charge": ["com_fast_charge"], "reconnaissance": ["com_reconnaissance"],
                 "power_oars": ["com_power_oars"]}

# GAP1 (owner 22.12.): rally and inspire take recharge, active time and range from the ability data row of the game (Attila:
# recharge 120 s, active 30 s, rally 50 m, inspire 100 m) instead of the Rome II owner values GA3_CD, GA3_ACTIVE_S and
# GA3_INSPIRE_RANGE_M. Rome II has no twai_game.py: twai_genabil keeps its values there.
GENABIL_DATA_TIMES = True

# ATTFIX1: deployables forecast (twai_deployables, DPL2). Attila: AB1 builds twai_deployables_<set>.json per unit set from the
# active packs (manifest key "deployables"); the old twai_deployables.json (Rome II / DeI rows) is never used. The
# effect scope of a bundle row is army_to_army_own (Rome II: this_army...); a bundle row with count 0 gives nothing.
DEPLOYABLES_PER_SET = True
DEPLOYABLES_SCOPE = "army_to_army_own"
DEPLOYABLES_SKIP_ZERO = True

# Update and release
UPDATE_REPO = "twaitwai/TWAI-Attila_Battle-AI"
RELEASE_TOP = "TWAI_Attila"


def workshop_dir(steam_lib):
    """<steam library>\\steamapps\\workshop\\content\\<app id> (mods subscribed in the Steam workshop)."""
    import os
    return os.path.join(steam_lib, "steamapps", "workshop", "content", str(STEAM_APP_ID))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1 or argv[0].startswith("_") or not argv[0].isupper():
        return 2
    v = globals().get(argv[0])
    if v is None or callable(v) or isinstance(v, dict):
        return 2
    if isinstance(v, (tuple, list)):
        print("\n".join(str(x) for x in v))
    elif isinstance(v, bool):
        print(1 if v else 0)
    else:
        print(v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
