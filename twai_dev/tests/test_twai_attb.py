"""test_twai_attb.py - ATTB: memory layouts per game build (twai_memlayout "att_b", "att_c"), pointer size from the
layout in the reader core (twai_fatmem) and the probe (twai_memprobe_attila, twai_dplmemprobe). Fake memory, no game.
Start: python twai_dev\\tests\\test_twai_attb.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import json
import os
import struct
import subprocess

import twai_fatmem as FM
import twai_formmem as FMM
import twai_game as GM
import twai_memlayout as ML
import twai_moralemem as MM
import twai_memprobe_attila as MP
import twai_dplmemprobe as DP

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def text(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


EXE_B, EXE_C = GM.PROCESS64 + ".exe", GM.PROCESSEE + ".exe"

# ---- 1. layouts
B, C, R2, AT = ML.LAYOUTS["att_b"], ML.LAYOUTS["att_c"], ML.LAYOUTS["rome2"], ML.LAYOUTS["attila"]
check("att_b and att_c: untrusted, pointer size 8; att_c has every value None and no deployables layout",
      all(not L["trusted"] and L["ptr"] == 8 for L in (B, C)) and C["dpl"] is None and ML.missing(C) == list(ML.KEYS))
check("att_b (candidates) and att_c (empty) give status no_layout, att_c also with --candidates",
      ML.check(B)[1] == "no_layout" and ML.check(C, candidates=True)[1] == "no_layout")
check("rome2 and attila keep pointer size 4: <I, mask 0xffffffff, WOW64 module list",
      all(ML.ptr(L) == 4 and ML.ptr_fmt(L) == "<I" and ML.ptr_mask(L) == 0xFFFFFFFF and ML.list_flag(L) == 0x01
          for L in (R2, AT)) and "ptr" not in R2 and "ptr" not in AT and "ptr" not in ML.KEYS)
check("att_b: <Q, full-width mask, full module list",
      ML.ptr_fmt(B) == "<Q" and ML.ptr_mask(B) == (1 << 64) - 1 and ML.list_flag(B) == 0x03)

# ---- 2. builds and the attach rule
check("build_of: main exe None, process names (any case, with folder) give att_b and att_c",
      ML.build_of(GM.GAME_EXE) is None and ML.build_of(EXE_B) == "att_b" and ML.build_of(GM.GAMEEE_EXE) == "att_c"
      and ML.build_of(EXE_C.upper()) == "att_c" and ML.build_of(GM.GAME64_EXE) == "att_b")
check("today only the main exe is allowed, refuse64 unchanged",
      ML.exes() == [GM.GAME_EXE] and FM.refuse64(EXE_B) and FM.refuse64(EXE_C) and not FM.refuse64(GM.GAME_EXE))

calls, real_run = [], subprocess.run


class Done:
    def __init__(self, out):
        self.stdout = out.encode("latin-1")


def fake_run(running):
    def run(cmd, capture_output=True):
        name = cmd[2].split("eq ", 1)[1]
        calls.append(name)
        return Done("".join('"%s","%d","Console","1","1 K"\n' % (n, p) for n, p in running if n.lower() == name.lower()))
    return run


try:
    FM.subprocess.run = fake_run([(EXE_B, 4242)])
    check("find_pid for a second build: None and no process query", FM.find_pid(EXE_B) is None
          and FM.find_pid(EXE_C) is None and calls == [])
    FM.FOUND[0] = "x"
    check("find_pid() with only an untrusted build running: None, only the main exe queried",
          FM.find_pid() is None and calls == [GM.GAME_EXE], calls)
    FM.subprocess.run = fake_run([(GM.GAME_EXE, 1111), (EXE_B, 4242)])
    check("find_pid() finds the main exe first, FOUND = main exe", FM.find_pid() == 1111 and FM.FOUND[0] == GM.GAME_EXE)
    B["trusted"] = True
    FM.subprocess.run = fake_run([(EXE_B, 4242)])
    check("trusted att_b: allowed, in exes(), find_pid() finds it and FOUND names it",
          ML.allowed(EXE_B) and ML.exes() == [GM.GAME_EXE, EXE_B] and FM.find_pid() == 4242 and FM.FOUND[0] == EXE_B
          and not FM.refuse64(EXE_B) and FM.refuse64(EXE_C))
finally:
    B["trusted"] = False
    FM.subprocess.run = real_run
    FM.FOUND[0] = GM.GAME_EXE

# main(): an untrusted main layout does not stop the search when a build has a trusted layout
import tempfile  # noqa: E402
saved_h = (MM.MOR1_OFFSET, MM.MOR2_ROUT_OFFSET, MM.PROBE_LO, MM.PROBE_HI, FMM.FORM1_OFFSET, FMM.FORM1_BIT)
real_find, real_game, tmp = FM.find_pid, FM.Game, tempfile.mkdtemp(prefix="twai_attb_")


def stub_find():
    FM.FOUND[0] = EXE_B
    return 4242


def stub_game(pid):
    raise OSError(5, "denied")


try:
    ML.LAYOUTS["att_b"] = dict(AT, trusted=True, ptr=8)
    FM.find_pid, FM.Game = stub_find, stub_game
    rc = FM.main(["--dir", tmp, "--once"])
    with open(os.path.join(tmp, FM.OUT_NAME), encoding="utf-8") as f:
        mdoc = json.load(f)
    check("main with a trusted build layout: searches, takes that build and reaches the open step",
          rc == 1 and mdoc["status"] == "error" and "Cannot open" in mdoc["msg"], (rc, mdoc))
finally:
    ML.LAYOUTS["att_b"], FM.find_pid, FM.Game, FM.FOUND[0] = B, real_find, real_game, GM.GAME_EXE
    (MM.MOR1_OFFSET, MM.MOR2_ROUT_OFFSET, MM.PROBE_LO, MM.PROBE_HI, FMM.FORM1_OFFSET, FMM.FORM1_BIT) = saved_h
    MM.PTR_FMT = FMM.PTR_FMT = "<I"


# ---- 3. reader core with 8-byte pointers (fake memory)
class Mem:
    def __init__(self, base, size, mods):
        self.base, self.buf, self.mods = base, bytearray(size), mods

    def regions(self):
        return [(self.base, len(self.buf))]

    def chunks(self):
        return self.regions()

    def read(self, addr, size):
        o = addr - self.base
        return bytes(self.buf[o:o + size]) if 0 <= o and o + size <= len(self.buf) else None

    def modules(self):
        return self.mods


MOD, RB = 0x7FF600000000, 0x120000000
L8 = dict(AT, trusted=True, ptr=8, dll="game.dll", dll_ts=0x1234)
mem = Mem(RB, 0x5000, [{"name": "game.dll", "base": MOD, "ts": 0x1234}])
SVT, UVT, UNIT = MOD + L8["soldier_vt"], MOD + L8["unit_vt"], RB + 0x2000
for i, a in enumerate((0x0, 0x800)):
    struct.pack_into("<Q", mem.buf, a, SVT)
    struct.pack_into("<fff", mem.buf, a + L8["o_pos"], 10.0 + i, 0.0, 20.0)
    struct.pack_into("<Q", mem.buf, a + L8["o_unit"], UNIT)
    struct.pack_into("<I", mem.buf, a + L8["o_live"], 1)
    struct.pack_into("<i", mem.buf, a + L8["o_fat"], 100 * (i + 1))
struct.pack_into("<Q", mem.buf, 0x2000, UVT)
struct.pack_into("<ii", mem.buf, 0x2000 + L8["u_level"], 2, 1500)
check("sweep_objects width 8 finds both soldiers, the 4-byte default cannot match it",
      FM.sweep_objects(mem, SVT, 8) == [RB, RB + 0x800] and FM.sweep_objects(mem, SVT) == [], hex(SVT))
core = FM.FatMem(mem, lambda: 100.0, lambda: 100.0, layout=L8)
doc = core.cycle()
u = doc["units"][0] if doc["units"] else {}
check("FatMem with an 8-byte layout: one unit, 2 alive, level 2, 1500 points, mean 150",
      doc["status"] == "ok" and len(doc["units"]) == 1 and u.get("alive") == 2 and u.get("level") == 2
      and u.get("pts") == 1500 and u.get("mean_alive") == 150 and u.get("ptr") == "0x%x" % UNIT, doc)
check("FatMem default (Rome II) and attila layouts keep 4-byte pointers",
      FM.FatMem(mem, None, None).pw == 4 and FM.FatMem(mem, None, None, layout=AT).pw == 4)

# ---- 4. helpers: unit pointer format follows the layout, restored afterwards
saved = (MM.MOR1_OFFSET, MM.MOR2_ROUT_OFFSET, MM.PROBE_LO, MM.PROBE_HI, FMM.FORM1_OFFSET, FMM.FORM1_BIT)
try:
    defaults = MM.PTR_FMT == "<I" and FMM.PTR_FMT == "<I"
    ML.apply_helpers(L8, MM, FMM)
    wide = MM.PTR_FMT == "<Q" and FMM.PTR_FMT == "<Q"
    ML.apply_helpers(R2, MM, FMM)
    check("morale and formation helpers: <I by default, <Q for an 8-byte layout, <I again for rome2",
          defaults and wide and MM.PTR_FMT == "<I" and FMM.PTR_FMT == "<I")
finally:
    (MM.MOR1_OFFSET, MM.MOR2_ROUT_OFFSET, MM.PROBE_LO, MM.PROBE_HI, FMM.FORM1_OFFSET, FMM.FORM1_BIT) = saved
    MM.PTR_FMT = FMM.PTR_FMT = "<I"

# ---- 5. probe
import numpy as np  # noqa: E402
check("probe: build exe per layout id, a build without values is not ready",
      MP.build_exe("attila") == GM.GAME_EXE and MP.build_exe("att_b") == EXE_B and MP.build_exe("att_c") == EXE_C
      and MP.ready(AT) and MP.ready(B) and not MP.ready(C))
hits = MP.sweep_many(np, mem, [SVT, UVT], 8)
check("probe sweep_many width 8: soldiers and the unit by their 8-byte vtables",
      hits[SVT] == [RB, RB + 0x800] and hits[UVT] == [UNIT], {hex(k): v for k, v in hits.items()})
s_blob = np.zeros((3, 0x300), np.uint8)
s_blob[:2, 0x260:0x268] = np.frombuffer(struct.pack("<Q", UNIT), np.uint8)
snap = {"meta": json.dumps({"ptr": 8}), "s_blob": s_blob, "u_addr": np.array([UNIT], np.uint64)}
b4 = np.zeros((2, 0x300), np.uint8)
b4[:, 0x104:0x108] = np.frombuffer(struct.pack("<I", 0x2345678), np.uint8)
snap4 = {"meta": json.dumps({}), "s_blob": b4, "u_addr": np.array([0x2345678], np.uint64)}
check("probe unit_ptr_offsets: 8-byte unit pointer at 0x260 in 2 soldiers; a snap without ptr reads 4 bytes",
      MP.unit_ptr_offsets(np, snap) == [(0x260, 2)] and MP.unit_ptr_offsets(np, snap4) == [(0x104, 2)],
      (MP.unit_ptr_offsets(np, snap), MP.unit_ptr_offsets(np, snap4)))
txt = MP.info_text("att_c", EXE_C, 4242, C, [{"name": "game.dll", "base": MOD, "size": 0x1000, "ts": 0x1234}],
                   [(RB, 0x5000, 0x1000, 0x04, 0x20000)])
check("probe info file: build, pointer size 8, missing values, module and region lines",
      txt.startswith("build att_c") and "ptr 8" in txt and "missing layout values: dll" in txt and "game.dll" in txt
      and "0x%012x" % RB in txt, txt)
try:
    MP.main(["which", "--build", "nope"])
    bad = False
except SystemExit:
    bad = True
check("probe --build refuses an unknown id", bad and MP.BUILD[0] == "attila")
DP.set_game("att_c")
dp_c = DP.SOLDIER_VT is None and DP.DLL_TS is None and DP.ITEM_VT is None
DP.set_game("attila")
check("deployables probe: att_c has no values, attila keeps its own", dp_c and DP.SOLDIER_VT == AT["soldier_vt"])

# ---- 6. menu and wording
bat = text("twai_dev", "tools", "twai_memprobe_attila.bat")
snaps = [ln for ln in bat.splitlines() if "twai_memprobe_attila.py snap" in ln or "twai_memprobe_attila.py record" in ln]
check("menu: build found by the which mode, every snap and record with --build, dpl with --game",
      "twai_memprobe_attila.py which" in bat and len(snaps) == 8 and all("--build %BUILD%" in ln for ln in snaps)
      and "--game %BUILD%" in bat and '"att_b"' in bat and '"att_c"' in bat, snaps)
words = (GM.PROCESS64.lower(), GM.PROCESSEE.lower())
srcs = [text("twai_mod", "code", "twai_memlayout.py"), bat, text("twai_dev", "docs", "MEMPROBE_ATTILA.md")]
check("layout module, menu and probe doc name no build process", not any(w in s.lower() for s in srcs
                                                                                   for w in words))
check("reader stays at most 421 lines and keeps the main guard", text("twai_mod", "code", "twai_fatmem.py").count("\n")
      <= 421 and "if refuse64(GM.GAME_EXE):" in text("twai_mod", "code", "twai_fatmem.py"))

if fails:
    print("RESULT attb: %d FAILED: %s" % (len(fails), "; ".join(fails)))
    raise SystemExit(1)
print("RESULT attb: OK (0 errors)")
