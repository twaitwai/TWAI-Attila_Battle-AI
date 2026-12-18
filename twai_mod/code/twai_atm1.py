# -*- coding: utf-8 -*-
"""twai_atm1.py - ATM1: settlement maps and the loading screen map of Attila.

Why (owner game test 16.12., village defence): VIL1 checked 0 minor maps and the photo of the loading screen was cut at the
Rome II place, so every map field was "empty".
1. Village maps: Rome II names the tile (roman_minor_city_a), Attila has three size folders in every settlement tile:
   small and medium (walled city, 70 of 78 with ai_separator_marker.markers) and minor (the unwalled village, at most some palisade
   pieces, no separator file). Coordinates, hint types and building lists have the Rome II format, so VillageModel and
   twai_mapfp work unchanged. Hooks in twai_village: minor_maps, family, main_culture, setup_family.
   Deployment zones: Attila adds "guerrilla exclusion" boundaries (no deployment zone of the normal units) to the "standard"
   ones. Read together, the even-odd rule found no zone at all. Hook in twai_stadt.deployment (cities too).
2. Loading screen: the map square has a fixed pixel size and a fixed place from the screen centre (twai_game.LOADMAP_BOX).
   Hook in twai_terrain.analyze for a screen size without a remembered crop. Assumption for other sizes: the loading screen
   does not scale. Basis: the layout file says 496x496, the photo at 3440x1440 shows 496x496.
   Hook in twai_terrain.try_city: a recognized village map is not handed to the siege code as a city.
Switch ATM1_ON. The game values live in twai_game.py. Never raises.
"""
import re

import twai_game as GM

ATM1_ON = True


def is_village(tile, size):
    """True for a village map of the dump by its size folder (Attila)."""
    return bool(ATM1_ON and tile and size and size == getattr(GM, "VILLAGE_SIZE", None))


def family(m):
    """Tile family of an Attila village model (western_christian_port_a minor -> western_christian), else None."""
    tile = str(getattr(m, "tile", None) or "").replace("\\", "/").split("/")[-1]
    mo = re.match(r"^([a-z_]+?)_(?:city|port)_", tile) if is_village(tile, getattr(m, "size", None)) else None
    return mo.group(1) if mo else None


def culture(main):
    """Culture key of an Attila main building string (level1_att_sub_cult_x -> att_sub_cult_x), else None."""
    mo = re.match(r"^level\d+_(att_\w+)$", main) if ATM1_ON and isinstance(main, str) else None
    return mo.group(1) if mo else None


def culture_family(cu):
    """Tile family of a culture key (twai_game.VILLAGE_FAMILY, proven pairs only), else None."""
    return getattr(GM, "VILLAGE_FAMILY", {}).get(cu) if ATM1_ON else None


def zone_filter():
    """Regex part for the <boundary> tag of deployment_areas.xml: leaves out the guerrilla exclusion boundaries."""
    return r"(?![^>]*type='guerrilla)" if ATM1_ON else ""


def default_box(w, h):
    """[left, top, right, bottom] of the loading screen map for a screen of w x h pixels; None when it does not fit."""
    b = getattr(GM, "LOADMAP_BOX", None) if ATM1_ON else None
    if not b:
        return None
    cx, cy = int(w) // 2, int(h) // 2
    box = [cx + b[0], cy + b[1], cx + b[2], cy + b[3]]
    return box if box[0] >= 0 and box[1] >= 0 and box[2] <= w and box[3] <= h else None
