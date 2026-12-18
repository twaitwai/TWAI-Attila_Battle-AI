"""test_twai_att7.py - ATT7: memory layout per game (twai_memlayout.py), the readers with the Attila candidates
(twai_fatmem no_layout / candidate), the probe tools for Attila (twai_fatigue_probe.py, twai_memprobe_attila.py).
Offline: fake memory and a synthetic PE, no game process is touched. Start: python twai_dev\\tests\\test_twai_att7.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import contextlib
import io
import json
import os
import struct
import tempfile
import types

import twai_fatigue_probe as FP
import twai_fatmem as FM
import twai_formmem as FMM
import twai_game as GM
import twai_memlayout as ML
import twai_memprobe_attila as MP
import twai_moralemem as MM

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def quiet(fn, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            rc = fn(*a)
        except SystemExit as e:
            rc = e
    return rc, buf.getvalue()


# ---------------------------------------------------------------- layout table
R2, AT = ML.LAYOUTS["rome2"], ML.LAYOUTS["attila"]
OLD = {"dll": "empire.retail.dll", "dll_ts": 0x69CE2041, "soldier_vt": 0x17B5628, "unit_vt": 0x179508C,
       "obj_size": 1832, "o_pos": 0x50, "o_unit": 0x200, "o_dead": 0x1D6, "dead_mask": 0x80, "o_fat": 0x264,
       "o_live": 0x26C, "u_level": 0x944, "u_pts": 0x948, "morale": 0x8F0, "rout": 0x8EC, "form": 0x49C, "form_bit": 0}
check("1 Rome II layout keeps the FM1a/MOR2/FORM1 values and is trusted",
      all(R2[k] == v for k, v in OLD.items()) and R2["trusted"] is True, {k: R2[k] for k in OLD})
check("2 twai_fatmem module constants are the Rome II values (old tests)",
      (FM.DLL, FM.DLL_TS, FM.SOLDIER_VT, FM.UNIT_VT, FM.OBJ_SIZE, FM.O_POS, FM.O_UNIT, FM.O_DEADBYTE, FM.O_FAT,
       FM.O_LIVE, FM.U_LEVEL, FM.U_PTS) == ML.values(OLD) and FM.LAYOUT == (0x200, 0x26C, 0x1D6))
check("3 the shipped helper offsets equal the Rome II layout (apply_helpers changes nothing there)",
      (MM.MOR1_OFFSET, MM.MOR2_ROUT_OFFSET, FMM.FORM1_OFFSET, FMM.FORM1_BIT) == (0x8F0, 0x8EC, 0x49C, 0))
check("4 default layout follows twai_game.GAME; Attila is untrusted with all keys set",
      ML.get() is ML.LAYOUTS[GM.GAME] and GM.GAME == "attila" and AT["trusted"] is False and not ML.missing(AT))
st = [ML.check(R2)[1], ML.check(AT)[1], ML.check(AT, True)[1], ML.check(None)[1], ML.check(dict(AT, o_fat=None), True)]
check("5 check: rome2 ok, attila no_layout, attila --candidates candidate, none/incomplete no_layout",
      st[:4] == ["ok", "no_layout", "candidate", "no_layout"] and st[4][1] == "no_layout" and "o_fat" in st[4][2], st)
mm, fmm = types.SimpleNamespace(), types.SimpleNamespace()
lay0 = ML.select("attila", False, mm, fmm)
lay1 = ML.select("attila", True, mm, fmm)
check("6 select: untrusted attila changes no helper; with candidates the Attila offsets go in",
      lay0[0] is None and lay1[0] is AT and lay1[1] == "candidate" and (mm.MOR1_OFFSET, mm.MOR2_ROUT_OFFSET,
      mm.PROBE_LO, mm.PROBE_HI, fmm.FORM1_OFFSET) == (0x1F30, 0x1F2C, 0x1800, 0x2400, 0x1ACC), vars(mm))
d = bytearray(0x750)
struct.pack_into("<I", d, 0x26C, 1)
d[0x1D6] = 0x01
r2_live = ML.is_live(bytes(d), FM.LAYOUT)
d[0x1D6] = 0x80
r2_dead = not ML.is_live(bytes(d), FM.LAYOUT)
struct.pack_into("<I", d, AT["o_live"], 1)
at_live = ML.is_live(bytes(d), ML.live_tuple(AT))
d[AT["o_dead"]] = 1
check("7 is_live: Rome II bit 0x80 (3-tuple), Attila whole byte 0x6b7 (4-tuple)",
      r2_live and r2_dead and at_live and not ML.is_live(bytes(d), ML.live_tuple(AT)))

# ---------------------------------------------------------------- reader with the Attila candidates (fake memory)
BASE = 0x10000000


class Mem:
    def __init__(self):
        self.regs = {}

    def add(self, start, size):
        self.regs[start] = bytearray(size)

    def put(self, addr, data):
        for s, b in self.regs.items():
            if s <= addr < s + len(b):
                b[addr - s:addr - s + len(data)] = data
                return
        raise KeyError(hex(addr))

    def regions(self):
        return sorted((s, len(b)) for s, b in self.regs.items())

    def read(self, addr, n):
        for s, b in self.regs.items():
            if s <= addr and addr + n <= s + len(b):
                return bytes(b[addr - s:addr - s + n])
        return None

    def modules(self):
        return [{"name": "empire.retail.dll", "base": BASE, "ts": AT["dll_ts"]}]


mem = Mem()
mem.add(0x02000000, 0x40000)
mem.add(0x30000000, 0x4000)
UA = 0x30000100
mem.put(UA, struct.pack("<I", BASE + AT["unit_vt"]))
mem.put(UA + AT["u_level"], struct.pack("<ii", 1, 20000))
mem.put(UA + AT["morale"], struct.pack("<i", 55))


def soldier(addr, fat, dead=False):
    mem.put(addr, struct.pack("<I", BASE + AT["soldier_vt"]))
    mem.put(addr + AT["o_pos"], struct.pack("<fff", 10.0, 1.0, 20.0))
    mem.put(addr + AT["o_unit"], struct.pack("<I", UA))
    mem.put(addr + AT["o_fat"], struct.pack("<i", fat))
    mem.put(addr + AT["o_live"], struct.pack("<I", 1))
    mem.put(addr + AT["o_dead"], b"\x01" if dead else b"\x00")


for i in range(6):
    soldier(0x02000100 + i * 0x800, 3000 + 100 * i, dead=(i == 5))
core = FM.FatMem(mem, lambda: 1000.0, lambda: 999.5, None, 5, AT, "candidate")
doc = core.cycle()
u = doc["units"][0] if doc["units"] else {}
check("8 FatMem with the Attila layout: status candidate, 6 objects, 5 alive (dead byte), points from 0x1f8c",
      doc["status"] == "candidate" and u.get("objs") == 6 and u.get("alive") == 5 and u.get("pts") == 20000
      and u.get("mean_alive") == 3200 and doc["dll_ts"] == "0x69ce1786", doc)
check("9 TWAI ignores the candidate file (MM.parse and fatsync want status ok)",
      MM.parse(json.dumps(dict(doc, time=1000.0)), 1001.0) == (None, None))

tmp = tempfile.mkdtemp(prefix="twai_att7_")
called = []
old_find = FM.find_pid
FM.find_pid = lambda *a, **k: called.append(1)
try:
    rc, out = quiet(FM.main, ["--once", "--dir", tmp])
    j = json.load(open(os.path.join(tmp, FM.OUT_NAME), encoding="utf-8"))
finally:
    FM.find_pid = old_find
check("10 reader main for Attila: no_layout, exit 0, the game is never looked for",
      rc == 0 and j["status"] == "no_layout" and j["units"] == [] and not called and "candidates" in j["msg"], (rc, j))

# ---------------------------------------------------------------- probe tools
check("11 probe GAMES: Attila.exe first, Rome II stride 1832, Attila read size covers the dead byte",
      list(FP.GAMES) == ["attila", "rome2"] and FP.GAMES["rome2"]["size"] == 1832
      and FP.GAMES["attila"]["size"] == AT["obj_size"] > AT["o_dead"])
old_run = FP.subprocess.run
FP.subprocess.run = lambda cmd, **k: types.SimpleNamespace(stdout=(
    b'"Attila.exe","4242","Console","1","900.000 K"\r\n' if "Attila.exe" in cmd[2] else b"INFO: no tasks\r\n"))
try:
    FP.GAME["key"] = None
    pid = FP.find_pid()
    key = FP.GAME["key"]
    pid_r2 = FP.find_pid(args=["--game", "rome2"])
finally:
    FP.subprocess.run = old_run
check("12 probe find_pid: finds Attila.exe by itself, --game rome2 looks for Rome2.exe only",
      pid == 4242 and key == "attila" and pid_r2 is None and FP.game_exe(["--game", "rome2"]) == "Rome2.exe")
old_open = FP.open_game
FP.open_game = lambda args, need64=True: types.SimpleNamespace(chunks=lambda: [], pid=1)
try:
    FP.GAME["key"] = "attila"
    rc, out = quiet(FP.run_find, [])
finally:
    FP.open_game = old_open
check("13 probe find refuses Attila without --stride (the 1832 pairing is Rome II only)",
      isinstance(rc, SystemExit) and "stride" in str(rc), rc)
rc, out = quiet(FP.run_selftest, [])
check("14 twai_fatigue_probe selftest passes", rc == 0 and "0 failed" in out, out[-200:])
rc, out = quiet(MP.run_selftest, [])
check("15 twai_memprobe_attila selftest passes (synthetic PE, vtable, RTTI)", rc == 0, out[-300:])

# ---------------------------------------------------------------- RTTI parser on a synthetic buffer
IB = 0x10000000
img = {0x500 - 4: IB + 0x600, 0x600: 0, 0x604: 0, 0x608: 0, 0x60C: IB + 0x700, 0x610: 0}
names = {0x708: ".?AVbattle_unit@@"}
u32 = img.get
cstr = names.get
check("16 RTTI: COL -> TypeDescriptor name", MP.rtti_name(u32, cstr, IB, 0x500) == ".?AVbattle_unit@@")
img[0x600] = 1
check("17 RTTI: signature not 0 or a code pointer at vtable-4 = no name",
      MP.rtti_name(u32, cstr, IB, 0x500) is None and MP.rtti_name({0x4FC: 0x1234}.get, cstr, IB, 0x500) is None)

# ---------------------------------------------------------------- snap analysis on a synthetic snapshot
import numpy as np  # noqa: E402
S = AT["obj_size"]
sb = np.zeros((4, S), np.uint8)
for i in range(4):
    row = bytearray(S)
    struct.pack_into("<I", row, AT["o_unit"], UA)
    struct.pack_into("<I", row, AT["o_live"], 1)
    struct.pack_into("<i", row, AT["o_fat"], 1000 * (i + 1))
    row[AT["o_dead"]] = 1 if i == 3 else 0
    sb[i] = np.frombuffer(bytes(row), np.uint8)
ub = np.zeros((1, MP.UNIT_WIN), np.uint8)
urow = bytearray(MP.UNIT_WIN)
struct.pack_into("<ii", urow, AT["u_level"], 2, 41000)
struct.pack_into("<i", urow, AT["morale"], 60)
urow[AT["form"]] = 1
ub[0] = np.frombuffer(bytes(urow), np.uint8)
snap = {"s_blob": sb, "s_addr": np.arange(4, dtype=np.uint64) * 0x800, "u_addr": np.array([UA], np.uint64),
        "u_blob": ub}
off = MP.unit_ptr_offsets(np, snap)
rows = MP.unit_table(np, snap, AT)
check("18 snap: the unit pointer offset is found from the unit sweep (0x25c, 4 men)", off[:1] == [(0x25C, 4)], off)
check("19 snap table: 4 men, 3 alive, fatigue mean 2000, level 2, points 41000, morale 60, form 1",
      rows and (rows[0]["objs"], rows[0]["alive"], rows[0]["fat"], rows[0]["level"], rows[0]["pts"],
                rows[0]["morale"], rows[0]["form"]) == (4, 3, 2000, 2, 41000, 60, 1), rows)
sb2 = sb.copy()
sb2[:, AT["o_fat"]:AT["o_fat"] + 4] = np.frombuffer(struct.pack("<i", 9000), np.uint8)
ch = MP.changed_offsets(np, snap["s_addr"], sb, snap["s_addr"], sb2)
check("20 compare: the changed soldier dword is the top offset", ch and ch[0][0] == AT["o_fat"] and ch[0][1] == 1.0, ch[:2])

mem2 = Mem()
mem2.add(0x02000000, 0x20000)
mem2.add(0x30000000, 0x4000)
mem2.chunks = mem2.regions
ALT = AT["alt_soldier_vts"][3]
for i in range(6):
    a = 0x02000100 + i * 0x800
    mem2.put(a, struct.pack("<I", BASE + ALT))
    mem2.put(a + AT["o_unit"], struct.pack("<I", UA))
old_state = MP.state_text
MP.state_text = lambda *a: ""
try:
    snap2 = MP.take_snap(np, mem2, AT)
finally:
    MP.state_text = old_state
meta2 = json.loads(snap2["meta"])
check("24 snap fallback: no hit for the candidate soldier vtable, the family vtable with hits is used, the unit is "
      "read through the soldiers' pointer", len(snap2["s_addr"]) == 6 and meta2["soldier_vt_used"] == ALT
      and snap2["u_addr"].tolist() == [UA] and meta2["units_by_pointer"] == 1, meta2)

# ---------------------------------------------------------------- switches, docs, starter
src_mm = open(MM.__file__, encoding="utf-8").read()
src_fmm = open(FMM.__file__, encoding="utf-8").read()
check("21 MEMREAD_ON stays off; helpers accept the 4-tuple with the dead mask",
      GM.MEMREAD_ON is False and src_mm.count("layout[3] if len(layout) > 3 else 0x80") == 1
      and src_fmm.count("layout[3] if len(layout) > 3 else 0x80") == 1)
bat = open(os.path.join(ROOT, "twai_dev", "tools", "twai_memprobe_attila.bat"), encoding="utf-8").read()
doc_md = os.path.join(ROOT, "twai_dev", "docs", "MEMPROBE_ATTILA.md")
check("22 starter bat: admin, snap/record/zip of the probe; owner steps file exists",
      "RunAs" in bat and all(m in bat for m in ("snap fresh", "snap run", "record 180", " zip")) and os.path.exists(doc_md))
at_dll = MP.dll_paths()[1]
if os.path.exists(at_dll):
    with open(at_dll, "rb") as f:        # read only
        pe = MP.PEFile(f.read())
    vts = MP.vtables(pe)
    check("23 installed Attila DLL: date = layout dll_ts, candidate vtables 167 and 6 functions",
          pe.ts == AT["dll_ts"] and len(vts.get(AT["soldier_vt"], [])) == 167 and len(vts.get(AT["unit_vt"], [])) == 6,
          (hex(pe.ts), len(vts.get(AT["soldier_vt"], [])), len(vts.get(AT["unit_vt"], []))))
else:
    check("23 installed Attila DLL not found: check skipped", True)

if fails:
    print("RESULT att7: %d FAILED: %s" % (len(fails), "; ".join(fails)))
    raise SystemExit(1)
print("RESULT att7: OK (0 errors)")
