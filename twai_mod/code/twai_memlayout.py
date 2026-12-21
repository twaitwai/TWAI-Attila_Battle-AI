# -*- coding: utf-8 -*-
"""twai_memlayout.py - ATT7: memory layout of soldier and unit objects per game, for the read-only memory readers
twai_fatmem (FM1b), twai_moralemem (MOR1/MOR2) and twai_formmem (FORM1).

LAYOUTS[game] holds the values for one build of empire.retail.dll (PE date "dll_ts"). "trusted" is True only after a
game test confirmed the values. An untrusted layout holds CANDIDATES (found offline, see Nachtrag_ATT7): the reader
refuses it with status "no_layout" unless it is started with --candidates, and then writes status "candidate", which
TWAI never uses (fatsync, MM.parse and FMM.parse accept status "ok" only).
RVAs are module base + RVA (no RTTI for these classes in either DLL). Offsets are bytes from the object start.
No TWAI import besides twai_game. Only locate() reads, through the reader's own read-only handle."""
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
        # DPL4: deployables item layout (twai_dplmem), Nachtrag_DPL3a, game test 20261219_163739 (placed bit)
        "dpl": {
            "dll": "empire.retail.dll", "dll_ts": 0x69CE2041, "base": 0x10000000,
            "item_vt": 0x17C6A04, "vt2": 0x17C6A08, "comp": 0x178408C, "def_key": 0x44,
            "it_def": 0x10, "it_id": 0x1C, "it_flags": 0x34, "it_pos": 0x38, "it_rot": 0x5C, "it_hp": 0x84,
            "placed": 0x00010000, "prefix": "deployable_",
        },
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
        "dpl": None,                # DPL4: no deployables layout yet (twai_dplmemprobe.py --game attila finds it)
    },
}
# ATTB: one layout per further build of the game (ids "att_b", "att_c"). "ptr" = pointer size in bytes (default 4).
# The readers attach to such a build only when its layout is trusted. "att_c" has no values yet (status no_layout).
# "att_b": values confirmed by a game test 21.12. (points, level, morale, rout flag, formation, places, dead riders; the
# deployable items as placed), but no foot soldier died in it. Untrusted until a snapshot shows dead foot soldiers.
# Its o_live is the first word of the object (never 0): no separate live field, the dead byte alone decides. Riders are
# soldier objects like foot soldiers here.
# "locate": find_module() uses locate() with the img_* values: img_base = usual base, img_head = first bytes, img_id =
# offset of the build id (compared with dll_ts), img_words = fixed (RVA, value) pairs, the second way to know the image.
_IMG_B = {"locate": True, "dll": "main image", "title": "main image", "dll_ts": 0x53D76950, "ptr": 8,
          "img_base": 0x400000, "img_head": bytes.fromhex("7f454c460201"), "img_id": 0x284,
          "img_words": ((0x33CE978, 0x37D3170), (0x3394428, 0x3796BE0), (0x34876A8, 0x388BD10))}
LAYOUTS["att_b"] = dict(
    _IMG_B, trusted=False,
    soldier_vt=0x33CE980, unit_vt=0x3394430, obj_size=0xAC8,
    o_pos=0x78, o_unit=0x2F0, o_dead=0xA03, dead_mask=0xFF, o_fat=0x5B8, o_live=0x0,
    u_level=0x38B8, u_pts=0x38BC, morale=0x3848, rout=0x3844, form=0x32D4, form_bit=0,
    probe_lo=0x3200, probe_hi=0x3B80,
    # o_vt2, o_comp: places of the second and third vtable word (default 0x0c and 0x20)
    dpl=dict(_IMG_B, base=0x400000, item_vt=0x34876B0, vt2=0x34877E0, comp=0x34932B0, o_vt2=0x40, o_comp=0x60,
             def_key=0x60, it_def=0x48, it_id=0x5C, it_flags=0x80, it_pos=0x84, it_rot=0xA8, it_hp=0xD0,
             placed=0x00010000, prefix="deployable_"))
LAYOUTS["att_c"] = dict({k: None for k in KEYS}, trusted=False, ptr=8, dpl=None)
BUILDS = {"att_b": getattr(GM, "PROCESS64", None), "att_c": getattr(GM, "PROCESSEE", None)}   # id -> process


def get(game=None):
    """The layout dict of the game (default twai_game.GAME), or None."""
    return LAYOUTS.get(game or GM.GAME)


def dpl(game=None):
    """DPL4: the deployables layout dict of the game (default twai_game.GAME), or None (reader: status no_layout)."""
    return (get(game) or {}).get("dpl")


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


def read_parts(src, addr, size, least=4096):
    """[(address, bytes)] of the readable parts of addr..addr+size. A failed read is tried again in halves down to least
    bytes, so one unreadable page loses only itself and not the whole block."""
    data = src.read(addr, size)
    if data is not None and len(data) == size:
        return [(addr, data)]
    if size <= least:
        return []
    half = max(least, size // 2 // least * least)
    return read_parts(src, addr, half, least) + read_parts(src, addr + half, size - half, least)


def apply_helpers(layout, mm, fmm):
    """Reader process only (twai_fatmem.main): the morale and formation offsets of this layout into the helpers."""
    mm.MOR1_OFFSET, mm.MOR2_ROUT_OFFSET = layout["morale"], layout["rout"]
    mm.PROBE_LO, mm.PROBE_HI = layout["probe_lo"], layout["probe_hi"]
    fmm.FORM1_OFFSET, fmm.FORM1_BIT = layout["form"], layout["form_bit"]
    mm.PTR_FMT = fmm.PTR_FMT = ptr_fmt(layout)


# ---------------------------------------------------------------- ATTB: pointer size and builds
def ptr(layout):
    """Pointer size of the layout in bytes: 4 (default) or 8."""
    return (layout or {}).get("ptr") or 4


def ptr_fmt(layout):
    """struct format of one pointer: "<I" (4 bytes) or "<Q" (8 bytes)."""
    return "<Q" if ptr(layout) == 8 else "<I"


def ptr_mask(layout):
    """Mask of one pointer value (module base + RVA wraps at this width)."""
    return (1 << (8 * ptr(layout))) - 1


def list_flag(layout):
    """EnumProcessModulesEx filter for the layout: 0x01 (LIST_MODULES_32BIT) for 4-byte pointers, else 0x03 (all)."""
    return 0x03 if ptr(layout) == 8 else 0x01


def title(layout):
    """Name of the game image for log lines."""
    return (layout or {}).get("title", "Empire.Retail.dll")


# ---------------------------------------------------------------- ATTB: the game image of a layout
def find_module(src, layout):
    """The module entry {name, base, ts} of the layout's game image, or None: from the module list, or by locate()."""
    if layout.get("locate"):
        return locate(src, layout)
    return next((m for m in src.modules() if m["name"].lower() == layout["dll"]), None)


def _allocations(src):
    """Start addresses of the committed allocations (read-only query; a test source brings its own allocations())."""
    if hasattr(src, "allocations"):
        return src.allocations()
    if not getattr(src, "h", None):
        return []
    import ctypes
    query, out, addr = src.k32.VirtualQueryEx, [], 0
    mbi = query.argtypes[2]._type_()              # the reader's own MBI structure
    while query(src.h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)) and mbi.RegionSize:
        base = mbi.BaseAddress or 0
        if mbi.State == 0x1000 and base == (mbi.AllocationBase or 0):
            out.append(int(base))
        addr = base + mbi.RegionSize
        if addr >= 0x7FFFFFFFFFFF:
            break
    return out


def _image_id(src, layout, base):
    """Build id of an image that starts at base (first bytes img_head), or None."""
    head, o = src.read(base, layout["img_id"] + 4), layout["img_id"]
    if not head or len(head) < o + 4 or not head.startswith(layout["img_head"]):
        return None
    return int.from_bytes(head[o:o + 4], "little")


def _words_fit(src, layout, base):
    n, words = ptr(layout), layout.get("img_words") or ()
    return bool(words) and all(src.read(base + rva, n) == v.to_bytes(n, "little") for rva, v in words)


def locate(src, layout):
    """{name, base, ts} of the image the img_* values describe, or None. The usual base first (another build id
    there is returned as it is: status wrong_dll), else the allocation that carries the expected build id."""
    base, want = layout["img_base"], layout["dll_ts"]
    ts = _image_id(src, layout, base)
    if ts is None and _words_fit(src, layout, base):
        ts = want
    if ts is None:
        base = next((b for b in _allocations(src) if _image_id(src, layout, b) == want), None)
        ts = want
    return None if base is None else {"name": layout["dll"], "base": base, "ts": ts}


def _stem(exe):
    s = str(exe or "").replace("\\", "/").rsplit("/", 1)[-1]
    return (s[:-4] if s.lower().endswith(".exe") else s).lower()


def build_of(exe):
    """Layout id of a process or exe name: "att_b" / "att_c" for the further builds, else None (main game)."""
    return next((b for b, p in BUILDS.items() if p and _stem(p) == _stem(exe)), None)


def allowed(exe):
    """True when the readers may attach to this process: the main game, or a further build with a trusted layout."""
    b = build_of(exe)
    return b is None or bool((LAYOUTS.get(b) or {}).get("trusted"))


def exes():
    """Process names the reader looks for, in this order: the main exe, then the further builds that are allowed."""
    return [GM.GAME_EXE] + ["%s.exe" % BUILDS[b] for b in sorted(BUILDS) if BUILDS[b] and allowed(BUILDS[b])]
