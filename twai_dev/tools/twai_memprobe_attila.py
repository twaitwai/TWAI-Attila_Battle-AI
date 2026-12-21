# -*- coding: utf-8 -*-
"""twai_memprobe_attila.py - ATT7: memory probe for Total War: Attila (read only, never writes the game or its memory).

Checks the offline CANDIDATES of twai_memlayout.LAYOUTS["attila"] in a battle and saves the raw objects for analysis.
Steps for the owner: twai_dev/docs/MEMPROBE_ATTILA.md (menu: twai_memprobe_attila.bat, runs as administrator).

    python twai_memprobe_attila.py offline [--r2 DLL] [--at DLL]   vtable evidence from both empire.retail.dll files
    python twai_memprobe_attila.py snap LABEL      (battle PAUSED) soldiers and units by the candidate vtables
    python twai_memprobe_attila.py record SECONDS  (battle running) unit windows every second + twai_state.txt copy
    python twai_memprobe_attila.py compare A.npz B.npz   offsets that changed between two snaps
    python twai_memprobe_attila.py zip             all outputs into one zip on the Desktop
    python twai_memprobe_attila.py selftest        offline checks, no game needed
    python twai_memprobe_attila.py which           id of the running build: attila, att_b, att_c or none
    python twai_memprobe_attila.py info            module and memory region list of the running build
    --build ID (snap, record, info): the build to read (default attila). A build without layout values saves the
    info file instead of a snap.

Outputs: twai_dev/tools/fatigue_probe_out/attila (git ignores it). Memory access: twai_fatigue_probe.Game (0x0410)."""
import contextlib
import io
import json
import os
import struct
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.normpath(os.path.join(HERE, "..", "..", "twai_mod", "code"))
for _p in (HERE, CODE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import twai_memlayout as ML      # noqa: E402
import twai_game as GM           # noqa: E402
import twai_fatigue_probe as FP  # noqa: E402  (Game, find_pid, sweep_objects; read only)

OUT = os.path.join(HERE, "fatigue_probe_out", "attila")
GAME_KEY = "attila"
BUILD = [GAME_KEY]               # ATTB: layout id of the build to read (--build)
VALUES = ("soldier_vt", "unit_vt", "obj_size", "o_unit")   # a snap needs at least these layout values
UNIT_WIN = 0x2400                # unit window read per unit object (covers every Attila unit candidate)
MIN_SOLDIERS = 50                # fewer soldier objects by the candidate vtable: try the other family vtables
MIN_MEN = 5                      # a value at soldier+o_unit shared by this many soldiers is read as a unit too


def dll_paths():
    """(Rome II dll, Attila dll): Attila from twai_paths.game_dir(), Rome II in the same Steam common folder."""
    import twai_paths
    at = twai_paths.game_dir() or ""
    return (os.path.join(os.path.dirname(at), "Total War Rome II", "empire.retail.dll"),
            os.path.join(at, "empire.retail.dll"))


# ---------------------------------------------------------------- offline: PE file, relocations, vtables, RTTI
class PEFile:
    """Read-only view of a 32-bit PE file (bytes): image base, date, sections, HIGHLOW relocations."""
    def __init__(self, data):
        d = self.d = data
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        if d[:2] != b"MZ" or d[pe:pe + 4] != b"PE\0\0":
            raise ValueError("not a PE file")
        nsec, self.ts = struct.unpack_from("<HI", d, pe + 6)
        opt, optsz = pe + 24, struct.unpack_from("<H", d, pe + 20)[0]
        self.ib = struct.unpack_from("<I", d, opt + 28)[0]
        rel_rva, rel_size = struct.unpack_from("<II", d, opt + 96 + 5 * 8)
        self.secs, o = [], opt + optsz
        for _ in range(nsec):
            vs, va, rs, ra = struct.unpack_from("<IIII", d, o + 8)
            self.secs.append((d[o:o + 8].rstrip(b"\0").decode("latin-1"), va, vs, ra, rs))
            o += 40
        self.relocs, o = set(), self.off(rel_rva)
        end = (o or 0) + rel_size
        while o is not None and o + 8 <= end:
            page, size = struct.unpack_from("<II", d, o)
            if size < 8:
                break
            for i in range((size - 8) // 2):
                e = struct.unpack_from("<H", d, o + 8 + 2 * i)[0]
                if e >> 12 == 3:
                    self.relocs.add(page + (e & 0xFFF))
            o += size

    def off(self, rva):
        for _, va, vs, ra, rs in self.secs:
            if va <= rva < va + min(vs, rs):
                return ra + rva - va
        return None

    def sec(self, name):
        return next((s for s in self.secs if s[0] == name), None)

    def u32(self, rva):
        o = self.off(rva)
        return None if o is None else struct.unpack_from("<I", self.d, o)[0]

    def cstr(self, rva, n=200):
        o = self.off(rva)
        return None if o is None else self.d[o:o + n].split(b"\0")[0].decode("latin-1")


def _in(sec, rva):
    return sec is not None and sec[1] <= rva < sec[1] + sec[2]


def vtables(pe):
    """{vtable rva: [function rvas]}: .rdata pointers to .text that code references, cut at the next such start."""
    text, rdata = pe.sec(".text"), pe.sec(".rdata")
    starts = set()
    for r in pe.relocs:
        if _in(text, r):
            t = pe.u32(r)
            t = None if t is None else t - pe.ib
            if t is not None and _in(rdata, t) and t in pe.relocs and _in(text, (pe.u32(t) or 0) - pe.ib):
                starts.add(t)
    out = {}
    for st in starts:
        fs, a = [], st
        while a in pe.relocs and _in(text, (pe.u32(a) or 0) - pe.ib) and (a == st or a not in starts):
            fs.append(pe.u32(a) - pe.ib)
            a += 4
        out[st] = fs
    return out


def rtti_name(u32, cstr, ib, vt_rva):
    """MSVC RTTI class name of a vtable, or None. u32(rva)/cstr(rva) read the image. Vtable-4 holds the
    CompleteObjectLocator VA: signature 0, offset, cdOffset, TypeDescriptor VA (name at +8, '.?AV...@@')."""
    col = u32(vt_rva - 4)
    if col is None or col < ib:
        return None
    head = [u32(col - ib + 4 * i) for i in range(5)]
    if None in head or head[0] != 0 or head[3] < ib:
        return None
    name = cstr(head[3] - ib + 8)
    return name if name and name.startswith(".?A") else None


def neighbours(vts, rva, width=8):
    """Function counts of the vtables around rva (rva itself in brackets)."""
    ks = sorted(vts)
    i = ks.index(rva)
    return [("[%d]" if k == rva else "%d") % len(vts[k]) for k in ks[max(0, i - width):i + width + 1]]


def run_offline(args):
    r2p, atp = FP._arg(args, "--r2", dll_paths()[0]), FP._arg(args, "--at", dll_paths()[1])
    lr, la = ML.LAYOUTS["rome2"], ML.LAYOUTS["attila"]
    pes = {}
    for key, path in (("rome2", r2p), ("attila", atp)):
        with open(path, "rb") as f:           # read only
            pes[key] = PEFile(f.read())
        pe = pes[key]
        n = pe.d.count(b".?AV")
        print("%s: %s, PE date 0x%08x, %d relocations, %d RTTI type names" % (key, path, pe.ts, len(pe.relocs), n))
    print("layout dll_ts: rome2 0x%08x (file %s), attila 0x%08x (file %s)" % (
        lr["dll_ts"], "same" if pes["rome2"].ts == lr["dll_ts"] else "DIFFERENT",
        la["dll_ts"], "same" if pes["attila"].ts == la["dll_ts"] else "DIFFERENT"))
    vts = {k: vtables(pe) for k, pe in pes.items()}
    for what in ("soldier_vt", "unit_vt"):
        print("\n%s: rome2 0x%x -> attila candidate 0x%x" % (what, lr[what], la[what]))
        for key, lay in (("rome2", lr), ("attila", la)):
            pe, v = pes[key], vts[key]
            if lay[what] not in v:
                print("  %s: 0x%x is not a referenced vtable start" % (key, lay[what]))
                continue
            name = rtti_name(pe.u32, pe.cstr, pe.ib, lay[what])
            print("  %s: %d functions, RTTI %s, neighbours %s" % (key, len(v[lay[what]]), name or "none",
                                                                  " ".join(neighbours(v, lay[what]))))
    return 0


# ---------------------------------------------------------------- live: snap and record (read only)
def build_exe(build=None):
    """Process name (with .exe) of a layout id: the main game for "attila", else the build's process."""
    b = build or BUILD[0]
    return GM.GAME_EXE if b == GAME_KEY else "%s.exe" % ML.BUILDS[b]


def which():
    """Layout id of the first running build (main game first), or "none"."""
    for b in [GAME_KEY] + sorted(k for k, p in ML.BUILDS.items() if p):
        if FP.find_pid(build_exe(b)):
            return b
    return "none"


def layout_of():
    return ML.LAYOUTS[BUILD[0]]


def open_attila():
    pid = FP.find_pid(build_exe())
    if not pid:
        raise SystemExit("%s is not running. Start the battle first." % build_exe())
    if struct.calcsize("P") != 8:
        raise SystemExit("64-bit Python is needed.")
    return FP.Game(pid)


def dll_of(src, layout):
    m = ML.find_module(src, layout) if layout.get("locate") else FP.mod_find(src.modules(), layout["dll"])   # ATTB
    if not m:
        raise SystemExit("%s is not loaded in the game yet." % layout["dll"])
    return m


def state_text(max_age=10.0):
    """Copy of twai_state.txt when TWAI wrote it in the last max_age seconds, else ''."""
    try:
        import twai_paths
        p = os.path.join(twai_paths.game_dir() or "", "twai_state.txt")
        if os.path.exists(p) and time.time() - os.path.getmtime(p) <= max_age:
            with open(p, encoding="utf-8", errors="replace") as f:
                return f.read()
    except Exception:  # noqa
        pass
    return ""


def read_rows(np, src, addrs, size):
    blob, ok = np.zeros((len(addrs), size), np.uint8), np.zeros(len(addrs), bool)
    for i, a in enumerate(addrs):
        d = src.read(a, size)
        if d is not None and len(d) == size:
            blob[i], ok[i] = np.frombuffer(d, np.uint8), True
    return blob, ok


def sweep_many(np, src, values, width=4):
    """{value: [addresses]} of every aligned pointer (width 4 or 8 bytes) equal to one of values, in one pass."""
    want, hits = np.array(sorted(values), "<u%d" % width), {v: [] for v in values}
    for addr, n in src.chunks():
        data = src.read(addr, n)
        if data is None or len(data) != n:
            continue
        words = np.frombuffer(data, "<u%d" % width, n // width)
        for i in np.nonzero(np.isin(words, want))[0]:
            hits[int(words[i])].append(int(addr + width * int(i)))
    return hits


def take_snap(np, src, layout):
    """Soldier objects (soldier vtable sweep; few hits: the best vtable of the family) and unit objects (unit
    vtable sweep plus the values most soldiers hold at o_unit). Returns a dict of arrays."""
    m, pw, mask = dll_of(src, layout), ML.ptr(layout), ML.ptr_mask(layout)
    svt, uvt = (m["base"] + layout["soldier_vt"]) & mask, (m["base"] + layout["unit_vt"]) & mask
    t0 = time.time()
    s_addr, u_addr = FP.sweep_objects(src, svt, 0, pw), FP.sweep_objects(src, uvt, 0, pw)
    alt, used = {}, layout["soldier_vt"]
    if len(s_addr) < MIN_SOLDIERS and layout.get("alt_soldier_vts"):
        vals = {(m["base"] + r) & mask: r for r in layout["alt_soldier_vts"]}
        found = sweep_many(np, src, list(vals), pw)
        alt = {"0x%x" % vals[v]: len(a) for v, a in found.items()}
        best = max(found, key=lambda v: len(found[v]))
        if len(found[best]) > len(s_addr):
            s_addr, used = found[best], vals[best]
    s_blob, s_ok = read_rows(np, src, s_addr, layout["obj_size"])
    o = layout["o_unit"]
    dt = "<u%d" % pw
    ptrs = s_blob[:, o:o + pw].copy().view(dt)[:, 0] if len(s_addr) else np.zeros(0, dt)
    vals, cnt = np.unique(ptrs, return_counts=True)
    extra = sorted(set(int(v) for v, c in zip(vals, cnt) if c >= MIN_MEN and v) - set(u_addr))
    u_blob, u_ok = read_rows(np, src, u_addr + extra, max(UNIT_WIN, layout["probe_hi"]))
    meta = {"game": BUILD[0], "ptr": pw, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "dll_ts": m["ts"],
            "dll_base": m["base"],
            "svt": svt, "uvt": uvt, "layout": {k: layout[k] for k in ML.KEYS}, "sweep_s": round(time.time() - t0, 2),
            "soldier_vt_used": used, "alt_counts": alt, "units_by_vtable": len(u_addr), "units_by_pointer": len(extra)}
    u_addr = u_addr + extra
    return {"meta": json.dumps(meta), "s_addr": np.array(s_addr, np.uint64), "s_blob": s_blob, "s_ok": s_ok,
            "u_addr": np.array(u_addr, np.uint64), "u_blob": u_blob, "u_ok": u_ok, "state": state_text()}


def unit_ptr_offsets(np, snap, top=3):
    """Soldier offsets that hold the address of a swept unit object, most hits first: [(offset, soldiers)]."""
    pw = json.loads(str(snap["meta"])).get("ptr", 4) if "meta" in snap else 4
    s, units = snap["s_blob"], snap["u_addr"].astype(np.uint32 if pw == 4 else np.uint64)
    if not len(s) or not len(units):
        return []
    words = s[:, :s.shape[1] // pw * pw].view("<u%d" % pw)
    hits = np.isin(words, units).sum(axis=0)
    best = np.argsort(-hits)[:top]
    return [(int(pw * i), int(hits[i])) for i in best if hits[i]]


def unit_table(np, snap, layout):
    """Per unit object: soldiers by the candidate unit pointer, alive, mean fatigue, unit fields."""
    L, s, rows = layout, snap["s_blob"], []
    live_t, pw, dt = ML.live_tuple(L), ML.ptr(L), "<u%d" % ML.ptr(L)
    ptrs = s[:, L["o_unit"]:L["o_unit"] + pw].copy().view(dt)[:, 0] if len(s) else np.zeros(0, dt)
    for i, a in enumerate(snap["u_addr"].tolist()):
        u = bytes(snap["u_blob"][i])
        men = [bytes(r) for r in s[ptrs == (a & ML.ptr_mask(L))]]
        live = [d for d in men if ML.is_live(d, live_t)]
        fat = (sum(struct.unpack_from("<i", d, L["o_fat"])[0] for d in live) / len(live)) if live else None
        rows.append({"ptr": "0x%x" % a, "objs": len(men), "alive": len(live),
                     "fat": None if fat is None else int(round(fat)),
                     "level": struct.unpack_from("<i", u, L["u_level"])[0],
                     "pts": struct.unpack_from("<i", u, L["u_pts"])[0],
                     "morale": struct.unpack_from("<i", u, L["morale"])[0], "rflag": u[L["rout"]],
                     "form": (u[L["form"]] >> L["form_bit"]) & 1})
    rows.sort(key=lambda r: -r["objs"])
    return rows


def print_snap(np, snap, layout):
    meta = json.loads(str(snap["meta"]))
    print("dll date 0x%08x (layout 0x%08x), sweep %.1f s: %d soldier objects, %d unit objects" % (
        meta["dll_ts"] or 0, layout["dll_ts"], meta["sweep_s"], len(snap["s_addr"]), len(snap["u_addr"])))
    off = unit_ptr_offsets(np, snap)
    print("unit pointer in the soldier (candidate 0x%x): found at %s" % (
        layout["o_unit"], ", ".join("0x%x (%d men)" % o for o in off) or "nowhere"))
    if meta.get("soldier_vt_used") != layout["soldier_vt"] or meta.get("alt_counts"):
        print("soldier vtable used 0x%x; family counts %s" % (meta.get("soldier_vt_used", 0), meta.get("alt_counts")))
    print("units: %d by the unit vtable, %d more by the soldiers' unit pointer" % (
        meta.get("units_by_vtable", 0), meta.get("units_by_pointer", 0)))
    if not len(snap["s_addr"]) or not len(snap["u_addr"]):
        print("STOP: no soldier or no unit objects found. Send this window text to Claude and end the test here.")
    print("  unit         men alive   fat  level    pts  morale rflag form")
    for r in unit_table(np, snap, layout)[:40]:
        print("  %-11s %4d %5d %6s %5d %7d %6d %5d %4d" % (r["ptr"], r["objs"], r["alive"], r["fat"], r["level"],
                                                         r["pts"], r["morale"], r["rflag"], r["form"]))


def save(name, arrays):
    import numpy as np
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "%s_%s.npz" % (name, time.strftime("%Y%m%d_%H%M%S")))
    np.savez_compressed(path, **arrays)
    return path


def run_snap(args):
    label = (args[0] if args else "snap").replace(" ", "_")
    np, layout = FP._np(), layout_of()
    if not ready(layout):
        return run_info(args)
    src = open_attila()
    print("Reading %s memory (read only). Keep the battle PAUSED." % build_exe())
    snap = take_snap(np, src, layout)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print_snap(np, snap, layout)
    print(buf.getvalue(), end="")
    path = save("snap_" + label, snap)
    with open(path[:-4] + ".txt", "w", encoding="utf-8") as f:     # the table, also inside the zip
        f.write(buf.getvalue())
    print("saved: %s" % path)
    return 0


def run_record(args):
    secs = int(args[0]) if args and args[0].isdigit() else 120
    np, layout = FP._np(), layout_of()
    if not ready(layout):
        return run_info(args)
    src = open_attila()
    m = dll_of(src, layout)
    uvt = (m["base"] + layout["unit_vt"]) & ML.ptr_mask(layout)
    units = FP.sweep_objects(src, uvt, 0, ML.ptr(layout))
    lo, hi = layout["probe_lo"], layout["probe_hi"]
    print("%d unit objects. Recording %d s (window 0x%x..0x%x). Let the battle RUN." % (len(units), secs, lo, hi))
    blobs, times, states, t_end = [], [], [], time.time() + secs
    while time.time() < t_end:
        t0 = time.time()
        blobs.append(read_rows(np, src, [a + lo for a in units], hi - lo)[0])
        times.append(t0)
        states.append(state_text(3.0))
        print("\r  %3d s left " % max(0, t_end - time.time()), end="", flush=True)
        time.sleep(max(0.0, 1.0 - (time.time() - t0)))
    meta = {"game": BUILD[0], "ptr": ML.ptr(layout), "lo": lo, "hi": hi, "dll_ts": m["ts"], "uvt": uvt}
    path = save("record", {"meta": json.dumps(meta), "u_addr": np.array(units, np.uint64),
                           "blobs": np.array(blobs, np.uint8), "times": np.array(times),
                           "states": np.array(states, dtype=object)})
    print("\nsaved: %s" % path)
    return 0


# ---------------------------------------------------------------- ATTB: build check and info file
def ready(layout):
    """True when the layout has the values a snap needs."""
    return all(layout.get(k) is not None for k in VALUES) and bool(layout.get("dll"))


def region_map(src):
    """[(base, size, state, protect, type)] of every committed region of the process (read only query)."""
    addr, mbi, out = 0, FP.MBI(), []
    while src.k32.VirtualQueryEx(src.h, FP.ctypes.c_void_p(addr), FP.ctypes.byref(mbi), FP.ctypes.sizeof(mbi)):
        base, size = mbi.BaseAddress or 0, mbi.RegionSize
        if mbi.State == FP.MEM_COMMIT:
            out.append((int(base), int(size), int(mbi.State), int(mbi.Protect), int(mbi.Type)))
        addr = base + size
        if not size or addr >= 0x7FFFFFFFFFFF:
            break
    return out


def info_text(build, exe, pid, layout, mods, regions):
    """The info file: build, pointer size of the layout, modules and committed regions."""
    lines = ["build %s  exe %s  pid %s  ptr %d  time %s" % (build, exe, pid, ML.ptr(layout),
                                                            time.strftime("%Y-%m-%d %H:%M:%S")),
             "missing layout values: %s" % (", ".join(ML.missing(layout)) or "none"),
             "modules (name, base, size, date):"]
    lines += ["  %-40s 0x%012x 0x%09x %s" % (m.get("name"), m.get("base") or 0, m.get("size") or 0,
                                             "0x%08x" % m["ts"] if m.get("ts") else "-") for m in mods]
    lines.append("committed regions (base, size, protect, type):")
    lines += ["  0x%012x 0x%09x 0x%03x 0x%06x" % (b, n, p, t) for b, n, _, p, t in regions]
    return "\n".join(lines) + "\n"


def run_info(args):
    """Saves the module and region list of the running build (no layout values needed)."""
    build, exe = BUILD[0], build_exe()
    src = open_attila()
    text = info_text(build, exe, src.pid, layout_of(), src.modules(), region_map(src))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "info_%s_%s.txt" % (build, time.strftime("%Y%m%d_%H%M%S")))
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("No layout values for build %s yet. Saved its module list instead: %s" % (build, path))
    print("Make the zip (menu 9) and send it to Claude.")
    return 0


def run_which(args):
    print(which())
    return 0


# ---------------------------------------------------------------- compare and zip (offline)
def changed_offsets(np, a_addr, a_blob, b_addr, b_blob, top=25):
    """[(offset, share of matched objects whose dword changed, example a->b)], most changed first."""
    common, ia, ib = np.intersect1d(a_addr, b_addr, return_indices=True)
    if not len(common):
        return []
    n = min(a_blob.shape[1], b_blob.shape[1]) // 4 * 4
    wa, wb = a_blob[ia, :n].view("<i4"), b_blob[ib, :n].view("<i4")
    share = (wa != wb).mean(axis=0)
    out = []
    for k in np.argsort(-share)[:top]:
        if share[k] > 0:
            out.append((int(4 * k), float(share[k]), (int(wa[0, k]), int(wb[0, k]))))
    return out


def run_compare(args):
    if len(args) < 2:
        raise SystemExit("Usage: compare A.npz B.npz")
    np = FP._np()
    a, b = (np.load(p, allow_pickle=True) for p in args[:2])
    for what in ("s", "u"):
        rows = changed_offsets(np, a[what + "_addr"], a[what + "_blob"], b[what + "_addr"], b[what + "_blob"])
        print("%s objects, changed dwords (offset, share, first object a->b):" % ("soldier" if what == "s" else "unit"))
        for off, share, ex in rows:
            print("  +0x%04x  %5.1f%%  %d -> %d" % (off, 100 * share, ex[0], ex[1]))
    return 0


def desktop():
    """The Desktop folder Windows shows (also when OneDrive moved it), else ~/Desktop."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0 and buf.value:   # 0x10: Desktop
            return buf.value
    except Exception:  # noqa
        pass
    return os.path.join(os.path.expanduser("~"), "Desktop")


def run_zip(args):
    if not os.path.isdir(OUT):
        raise SystemExit("Nothing saved yet (%s)." % OUT)
    desk = desktop()
    name = "TWAI_memprobe_attila_%s.zip" % time.strftime("%Y%m%d_%H%M%S")
    path = os.path.join(desk if os.path.isdir(desk) else OUT, name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(os.listdir(OUT)):
            if n.endswith((".npz", ".txt")):
                z.write(os.path.join(OUT, n), n)
            elif n.startswith("dpl_") and os.path.isdir(os.path.join(OUT, n)):   # DPL4: twai_dplmemprobe.py output
                for f in sorted(os.listdir(os.path.join(OUT, n))):
                    if f.endswith((".txt", ".json", ".jsonl")):
                        z.write(os.path.join(OUT, n, f), n + "/" + f)
    print("zip: %s" % path)
    return 0


# ---------------------------------------------------------------- selftest (no game)
def fake_pe(ts=0x69CE1786, ib=0x10000000):
    """Small PE: .text 0x1000, .rdata 0x2000 with a vtable at 0x2010 (COL at 0x2100, type name at 0x2200),
    .reloc 0x3000. Code at 0x1000 references the vtable."""
    img = bytearray(0x4000)
    img[:2], img[0x3C:0x40] = b"MZ", struct.pack("<I", 0x80)
    img[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHI", img, 0x84, 0x14C, 3, ts)
    struct.pack_into("<H", img, 0x94, 0xE0)
    opt = 0x98
    struct.pack_into("<I", img, opt + 28, ib)
    for i, (n, va) in enumerate(((b".text", 0x1000), (b".rdata", 0x2000), (b".reloc", 0x3000))):
        o = opt + 0xE0 + 40 * i
        img[o:o + 8] = n.ljust(8, b"\0")
        struct.pack_into("<IIII", img, o + 8, 0x1000, va, 0x1000, va)
    struct.pack_into("<I", img, 0x1001, ib + 0x2010)                  # mov [ecx], vtable
    for i in range(3):
        struct.pack_into("<I", img, 0x2010 + 4 * i, ib + 0x1100 + 0x10 * i)
    struct.pack_into("<I", img, 0x200C, ib + 0x2100)                  # COL pointer at vtable-4
    struct.pack_into("<5I", img, 0x2100, 0, 0, 0, ib + 0x2200, 0)
    img[0x2208:0x2220] = b".?AVbattle_soldier@@\0"
    struct.pack_into("<IIH2x", img, 0x3000, 0x1000, 12, 0x3000 | 0x001)            # block .text: one HIGHLOW
    struct.pack_into("<II3H2x", img, 0x300C, 0x2000, 16, 0x3010, 0x3014, 0x3018)    # block .rdata: the vtable
    struct.pack_into("<II", img, opt + 96 + 40, 0x3000, 0x1C)
    return bytes(img)


def run_selftest(args):
    res = []

    def check(name, ok, info=""):
        res.append(bool(ok))
        print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  %s" % (info,)))
    pe = PEFile(fake_pe())
    v = vtables(pe)
    check("fake PE: date and relocations", pe.ts == 0x69CE1786 and len(pe.relocs) == 4, (hex(pe.ts), pe.relocs))
    check("vtable found with 3 functions", v.get(0x2010) == [0x1100, 0x1110, 0x1120], v)
    check("RTTI name read from the COL", rtti_name(pe.u32, pe.cstr, pe.ib, 0x2010) == ".?AVbattle_soldier@@")
    check("no RTTI when vtable-4 is not a COL", rtti_name(pe.u32, pe.cstr, pe.ib, 0x2014) is None)
    check("no game writes: no write API named", "Write" + "ProcessMemory" not in open(__file__).read())
    print("selftest: %d passed, %d failed" % (res.count(True), res.count(False)))
    return res.count(False)


MODES = {"offline": run_offline, "snap": run_snap, "record": run_record, "compare": run_compare, "zip": run_zip,
         "selftest": run_selftest, "which": run_which, "info": run_info}


def main(argv):
    argv = list(argv)
    if "--build" in argv:                        # ATTB: --build ID (attila, att_b, att_c)
        i = argv.index("--build")
        b = argv[i + 1] if i + 1 < len(argv) else ""
        if b != GAME_KEY and not ML.BUILDS.get(b):
            raise SystemExit("--build must be one of: %s" % ", ".join([GAME_KEY] + sorted(ML.BUILDS)))
        BUILD[0] = b
        del argv[i:i + 2]
    if not argv or argv[0] not in MODES:
        print(__doc__)
        return 2
    return MODES[argv[0]](argv[1:]) or 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
