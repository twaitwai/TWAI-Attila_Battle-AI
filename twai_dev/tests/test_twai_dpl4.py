"""test_twai_dpl4.py - DPL4: deployables reader (twai_dplmem) with its layout per game in twai_memlayout, the Attila
probe (twai_dplmemprobe.py --game attila), the build guard (twai_fatmem, twai_start3.ps1). Offline, no game process.
Start: python twai_dev\\tests\\test_twai_dpl4.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\code, the tests folder and twai_dev\tools on sys.path)
import os
import tempfile
import time

import twai_dplmem as D
import twai_fatmem as FM
import twai_game as GM
import twai_memlayout as ML

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def text(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class Src:
    """Fake process memory: counts every access."""
    def __init__(self):
        self.calls = 0

    def regions(self):
        self.calls += 1
        return []

    def read(self, addr, size):
        self.calls += 1
        return None

    def modules(self):
        self.calls += 1
        return []


R2 = ML.LAYOUTS["rome2"]["dpl"]
# ---- 1. layouts
check("rome2 layout has the exact DPL3b values", R2["item_vt"] == 0x17C6A04 and R2["vt2"] == 0x17C6A08
      and R2["comp"] == 0x178408C and R2["def_key"] == 0x44 and R2["dll_ts"] == 0x69CE2041
      and (R2["it_flags"], R2["it_pos"], R2["it_rot"], R2["it_hp"], R2["it_id"]) == (0x34, 0x38, 0x5C, 0x84, 0x1C)
      and R2["placed"] == 0x10000, R2)
check("attila layout is None (reader: no_layout)", "dpl" in ML.LAYOUTS["attila"] and ML.LAYOUTS["attila"]["dpl"] is None)
check("ML.dpl: rome2 dict, attila None, default game = twai_game.GAME (attila here), unknown game None",
      ML.dpl("rome2") is R2 and ML.dpl("attila") is None and ML.dpl() is None and ML.dpl("nope") is None
      and GM.GAME == "attila")
check("dpl is no soldier layout key: missing() of the attila layout is unchanged",
      "dpl" not in ML.KEYS and ML.check(ML.LAYOUTS["attila"])[1] == "no_layout")
# ---- 2. module constants follow the layout
check("module defaults equal the rome2 layout", (D.DLL_TS, D.ITEM_VT, D.ITEM_VT2, D.ITEM_COMP, D.DEF_KEY, D.IT_FLAGS,
      D.IT_POS, D.IT_ROT, D.IT_HP, D.IT_ID, D.PLACED, D.CLASSIC_BASE, D.PREFIX) == (
      R2["dll_ts"], R2["item_vt"], R2["vt2"], R2["comp"], R2["def_key"], R2["it_flags"], R2["it_pos"], R2["it_rot"],
      R2["it_hp"], R2["it_id"], R2["placed"], R2["base"], R2["prefix"]))
fake = dict(R2, item_vt=0x1234, dll_ts=0x69CE1786, def_key=0x48)
D.set_layout(fake)
check("set_layout moves every value into the module constants", D.ITEM_VT == 0x1234 and D.DLL_TS == 0x69CE1786
      and D.DEF_KEY == 0x48 and D.ITEM_VT2 == R2["vt2"])
D.set_layout(R2)
check("set_layout(rome2) restores the defaults", D.ITEM_VT == 0x17C6A04 and D.DLL_TS == 0x69CE2041 and D.DEF_KEY == 0x44)
# ---- 3. no layout: status no_layout, nothing else
tmp = tempfile.mkdtemp()
out, lines, src, t = os.path.join(tmp, "dpl.json"), [], Src(), [1000.0]
r = D.DplMem(src, lambda: t[0], lambda: (True, "battle"), out, lines.append, has_layout=False)
for _ in range(4):
    r.step()
    t[0] += 3.0
doc = D.json.load(open(out, encoding="utf-8"))
check("no layout: status no_layout, empty list, file written", doc["status"] == "no_layout" and doc["items"] == [], doc)
check("no layout: the process memory is never touched (no region, module or read call)", src.calls == 0, src.calls)
check("no layout: one log line only", sum(1 for ln in lines if "no_layout" in ln) == 1 and len(lines) == 1, lines)
check("no layout: no scan and no battle state", r.scans == 0 and not r.active)


class Core:
    src = Src()

    @staticmethod
    def clock():
        return time.time()

    @staticmethod
    def battle(_):
        return False


lg = []
d = D.attach(Core, tmp, lg.append, True, layout_game="attila")
check("attach for attila: thread started with has_layout False", d is not None and d.has_layout is False, d)
d.stop.set()
d2 = D.attach(Core, tmp, lg.append, True, layout_game="rome2")
check("attach for rome2: has_layout True", d2 is not None and d2.has_layout is True)
d2.stop.set()
check("attach with the switch off does nothing", D.attach(Core, tmp, lg.append, False) is None)
D.set_layout(R2)
# ---- 4. build guard
check("fatmem refuses attila64 and ATTILA_EE names, not Attila.exe",
      FM.refuse64(GM.PROCESS64 + ".exe") and FM.refuse64(GM.PROCESSEE + ".exe") and FM.refuse64("ATTILA_EE.EXE")
      and not FM.refuse64(GM.GAME_EXE))
check("find_pid for a second build returns None without any process query", FM.find_pid("attila64.exe") is None
      and FM.find_pid(GM.PROCESSEE + ".exe") is None)
fsrc = text("twai_mod", "code", "twai_fatmem.py")
check("fatmem: DPL.attach once, guard in main, at most 421 lines", fsrc.count("DPL.attach(") == 1
      and "if refuse64(GM.GAME_EXE):" in fsrc and fsrc.count("\n") <= 421, fsrc.count("\n"))
ps = [ln for ln in text("twai_mod", "start", "twai_start3.ps1").splitlines() if "$memRead -and" in ln]
check("starter: the memory helper start condition excludes the other builds", len(ps) == 1 and "-not $use64" in ps[0], ps)
# ---- 5. probe, menu, doc
import twai_dplmemprobe as P  # noqa: E402
P.set_game("attila")
check("probe attila: DLL date 0x69CE1786, soldier vtable from the layout, no item class yet",
      P.DLL_TS == 0x69CE1786 and P.SOLDIER_VT == ML.LAYOUTS["attila"]["soldier_vt"] and P.ITEM_VT is None
      and P.ITEM_LAYOUT is None)
P.set_game("rome2")
check("probe rome2 values: item class and DLL date from the layout", P.ITEM_VT == 0x17C6A04 and P.DLL_TS == 0x69CE2041
      and P.ITEM_COMP == 0x178408C)
P.set_game("attila")
psrc = text("twai_dev", "tools", "twai_dplmemprobe.py")
check("probe reads only the game exe of twai_game: no --pid, find_pid without argument", '"--pid"' not in psrc
      and "pid = FMEM.find_pid()" in psrc and "attila64" not in psrc.replace("attila64 or ATTILA_EE", ""))
check("probe: items without a layout falls back to the class search and logs N items and watch starts",
      "running the class search instead" in psrc and "DPL4: %s items after scan" in psrc and "DPL4: watch starts now" in psrc)
bat = text("twai_dev", "tools", "twai_memprobe_attila.bat")
check("menu: items 10 (no watch) and 11 (watch 600 s) call the probe with --placed", 'call :dpl 0' in bat
      and 'call :dpl 600' in bat and "twai_dplmemprobe.py items --placed %PL%" in bat and "dpl items" in bat
      and "dpl watch" in bat)
doc_t = text("twai_dev", "docs", "MEMPROBE_ATTILA.md")
check("doc: Battle 3 deployables section with the placement, the wait lines and the zip", "Battle 3: deployables" in doc_t
      and "spiketrap=2,barricade=2" in doc_t and "watch starts" in doc_t and "50 m" in doc_t)
check("zip takes the dpl_ output folders along", 'startswith("dpl_")' in text("twai_dev", "tools", "twai_memprobe_attila.py"))
print("RESULT dpl4: %s (%d failed)" % ("OK" if not fails else "FAIL", len(fails)))
raise SystemExit(len(fails))
