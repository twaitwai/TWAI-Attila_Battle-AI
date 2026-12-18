# -*- coding: utf-8 -*-
"""twai_memlayout.py - ATT7: memory layout of soldier and unit objects per game, for the read-only memory readers
twai_fatmem (FM1b), twai_moralemem (MOR1/MOR2) and twai_formmem (FORM1).

LAYOUTS[game] holds the values for one build of empire.retail.dll (PE date "dll_ts"). "trusted" is True only after a
game test confirmed the values. An untrusted layout holds CANDIDATES (found offline, see Nachtrag_ATT7): the reader
refuses it with status "no_layout" unless it is started with --candidates, and then writes status "candidate", which
TWAI never uses (fatsync, MM.parse and FMM.parse accept status "ok" only).
RVAs are module base + RVA (no RTTI for these classes in either DLL). Offsets are bytes from the object start.
No TWAI import besides twai_game. Nothing here touches a process."""
import twai_game as GM

KEYS = ("dll", "dll_ts", "soldier_vt", "unit_vt", "obj_size", "o_pos", "o_unit", "o_dead", "dead_mask", "o_fat",
        "o_live", "u_level", "u_pts", "morale", "rout", "form", "form_bit", "probe_lo", "probe_hi")

LAYOUTS = {
    # Rome II, Empire.Retail.dll 0x69ce2041: FM1a, MOR2, FORM1 (game tests G-FM1, G-MOR1).
    "rome2": {
        "trusted": True, "dll": "empire.retail.dll", "dll_ts": 0x69CE2041,
        "soldier_vt": 0x17B5628, "unit_vt": 0x179508C, "obj_size": 1832,
        "o_pos": 0x50, "o_unit": 0x200, "o_dead": 0x1D6, "dead_mask": 0x80, "o_fat": 0x264, "o_live": 0x26C,
        "u_level": 0x944, "u_pts": 0x948, "morale": 0x8F0, "rout": 0x8EC, "form": 0x49C, "form_bit": 0,
        "probe_lo": 0x000, "probe_hi": 0x1000,
    },
    # Attila, Empire.Retail.dll 0x69ce1786: ATT7 offline CANDIDATES (constructor and vtable comparison with the
    # Rome II DLL). Confidence per value in Nachtrag_ATT7. Confirm with twai_memprobe_attila.bat (MEMPROBE_ATTILA.md).
    "attila": {
        "trusted": False, "dll": "empire.retail.dll", "dll_ts": 0x69CE1786,
        "soldier_vt": 0x1B2EDF0,    # high: neighbour vtable lengths, constructor, 25 exact function matches
        "unit_vt": 0x1B0C174,       # high: same constructor shape and sub-vtables (+0xc, +0x10)
        "obj_size": 0x750,          # read size only (covers the dead byte 0x6b7); the real size and stride are unknown
        "o_pos": 0x50,              # medium: same base class, 8 votes in matched vtable functions
        "o_unit": 0x25C,            # medium-high: constructor argument 3 and 16 votes
        "o_dead": 0x6B7, "dead_mask": 0xFF,   # high: the die function writes 1 where Rome II sets bit 0x80 of 0x1d6
        "o_fat": 0x3F8,             # low-medium: getter in vtable slot 106 (Rome II slot 102 reads 0x264)
        "o_live": 0x40C,            # high: getter slots 101/102 (Rome II 97/98 read 0x26c), -100.0f anchor in the ctor
        "u_level": 0x1F88, "u_pts": 0x1F8C,   # medium-high: constructor block shift +0x1644, 21 votes for 0x1f8c
        "morale": 0x1F30,           # medium-high: 55 votes
        "rout": 0x1F2C,             # low: inferred from the morale shift only
        "form": 0x1ACC, "form_bit": 0,        # medium-high: 14 votes, twin 0x1b0c at the Rome II spacing
        "probe_lo": 0x1800, "probe_hi": 0x2400,
        # probe fallback only: the other vtables of the same entity family (160 to 180 functions) in this DLL
        "alt_soldier_vts": (0x1B1A154, 0x1B1A474, 0x1B1DE24, 0x1B21528, 0x1B218FC, 0x1B21C1C, 0x1B21F94, 0x1B22304,
                            0x1B22668, 0x1B2298C, 0x1B22DD0, 0x1B23270, 0x1B23534, 0x1B238C8, 0x1B28DB0, 0x1B290D0,
                            0x1B293F0, 0x1B296B0, 0x1B29970, 0x1B29C30, 0x1B29EF0, 0x1B40A60, 0x1B4226C, 0x1B492A4,
                            0x1B50E8C, 0x1B51574),
    },
}


def get(game=None):
    """The layout dict of the game (default twai_game.GAME), or None."""
    return LAYOUTS.get(game or GM.GAME)


def missing(layout):
    """Keys without a value (None or absent)."""
    return [k for k in KEYS if (layout or {}).get(k) is None]


def check(layout, candidates=False):
    """(usable, status, message). status "ok" (trusted), "candidate" (untrusted, --candidates) or "no_layout"."""
    if not layout:
        return False, "no_layout", "no memory layout for game %s" % GM.GAME
    gone = missing(layout)
    if gone:
        return False, "no_layout", "memory layout incomplete (%s)" % ", ".join(gone)
    if layout.get("trusted"):
        return True, "ok", "memory layout trusted"
    if candidates:
        return True, "candidate", "memory layout CANDIDATES (untested, TWAI ignores this file)"
    return False, "no_layout", "memory layout has untested candidates only (start with --candidates to test them)"


def values(layout):
    """The twai_fatmem module constants: dll, dll_ts, soldier_vt, unit_vt, obj_size, o_pos, o_unit, o_dead, o_fat,
    o_live, u_level, u_pts."""
    return tuple(layout[k] for k in ("dll", "dll_ts", "soldier_vt", "unit_vt", "obj_size", "o_pos", "o_unit",
                                     "o_dead", "o_fat", "o_live", "u_level", "u_pts"))


def select(game=None, candidates=False, mm=None, fmm=None):
    """twai_fatmem.main: (layout or None, status, message). A usable layout also goes into the helpers mm, fmm."""
    layout = get(game)
    usable, status, msg = check(layout, candidates)
    if not usable:
        return None, status, msg
    if mm is not None and fmm is not None:
        apply_helpers(layout, mm, fmm)
    return layout, status, msg


def live_tuple(layout):
    """(o_unit, o_live, o_dead, dead_mask) for MM.helper_step and FMM.helper_step."""
    return layout["o_unit"], layout["o_live"], layout["o_dead"], layout["dead_mask"]


def is_live(data, layout_tuple):
    """True when the soldier bytes are a living man. Accepts the old 3-tuple (dead mask 0x80, Rome II)."""
    o_unit, o_live, o_dead = layout_tuple[:3]
    mask = layout_tuple[3] if len(layout_tuple) > 3 else 0x80
    return int.from_bytes(data[o_live:o_live + 4], "little") != 0 and not data[o_dead] & mask


def apply_helpers(layout, mm, fmm):
    """Reader process only (twai_fatmem.main): the morale and formation offsets of this layout into the helpers."""
    mm.MOR1_OFFSET, mm.MOR2_ROUT_OFFSET = layout["morale"], layout["rout"]
    mm.PROBE_LO, mm.PROBE_HI = layout["probe_lo"], layout["probe_hi"]
    fmm.FORM1_OFFSET, fmm.FORM1_BIT = layout["form"], layout["form_bit"]
