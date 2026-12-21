"""test_twai_attb2.py - ATTB: the "att_b" candidate values (consistency), locate() on a fake memory image, the soldier
reader, the deployables reader and the probe with these values. No game process.
Run: python twai_dev\\tests\\test_twai_attb2.py"""
import _twaipath  # noqa: F401
import json
import os
import struct
import tempfile

import numpy as np
import twai_dplmem as DPL
import twai_dplmemprobe as DP
import twai_fatmem as FM
import twai_formmem as FMM
import twai_memlayout as ML
import twai_memprobe_attila as MP
import twai_moralemem as MM

fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  %s" % (info,)))
    if not ok:
        fails.append(name)


B, D, R2 = ML.LAYOUTS["att_b"], ML.LAYOUTS["att_b"]["dpl"], ML.LAYOUTS["rome2"]
BASE, HEAP = B["img_base"], 0x20000000000

# ---- 1. consistency of the values
check("every key has a value, still untrusted: no_layout, candidate only with --candidates",
      not ML.missing(B) and not B["trusted"] and ML.check(B)[1] == "no_layout" and ML.check(B, True)[1] == "candidate")
check("vtable values are 8-byte aligned RVAs, not addresses that already hold the base",
      all(v % 8 == 0 and 0x3000000 < v < 0x4000000 for v in (B["soldier_vt"], B["unit_vt"], D["item_vt"], D["vt2"], D["comp"])))
check("img_words are the words right before the three main vtables",
      [r + 8 for r, _ in B["img_words"]] == [B["soldier_vt"], B["unit_vt"], D["item_vt"]])
check("pointer fields are 8-byte aligned, number fields 4-byte aligned",
      all(v % 8 == 0 for v in (B["o_unit"], B["o_live"], D["it_def"], D["def_key"], D["o_vt2"], D["o_comp"]))
      and all(v % 4 == 0 for v in (B["o_pos"], B["o_fat"], B["u_level"], B["u_pts"], B["morale"], B["rout"], B["form"],
                                   D["it_id"], D["it_flags"], D["it_pos"], D["it_rot"], D["it_hp"])))
check("same neighbours as Rome II: points = level + 4, rout = morale - 4",
      all(L["u_pts"] - L["u_level"] == 4 and L["morale"] - L["rout"] == 4 for L in (B, R2)))
check("soldier offsets lie inside the read size, unit offsets inside the probe window",
      max(B[k] for k in ("o_pos", "o_unit", "o_dead", "o_fat", "o_live")) + 12 <= B["obj_size"]
      and all(B["probe_lo"] <= B[k] < B["probe_hi"] - 4 for k in ("form", "morale", "rout", "u_level", "u_pts")))
rd = R2["dpl"]
check("deployables: same distances flags to position, rotation and hit points as Rome II, all inside the read size",
      all(D[k] - D["it_flags"] == rd[k] - rd["it_flags"] for k in ("it_pos", "it_rot", "it_hp"))
      and D["it_hp"] + 4 <= DPL.ITEM_SIZE and all(k in D for k in DPL._LAYOUT_MAP))


# ---- 2. locate() on a fake image
class Img:
    """Fake process: blocks {base: bytearray}, heap = the only writable region."""
    def __init__(self, blocks, mods=()):
        self.b, self.mods = blocks, list(mods)

    def allocations(self):
        return sorted(self.b)

    def regions(self):
        return [(a, len(x)) for a, x in sorted(self.b.items()) if a >= HEAP]

    def chunks(self):
        return self.regions()

    def read(self, addr, size):
        for a, x in self.b.items():
            if a <= addr and addr + size <= a + len(x):
                return bytes(x[addr - a:addr - a + size])
        return None

    def modules(self):
        return self.mods


def head(bid):
    x = bytearray(0x1000)
    x[:6] = B["img_head"]
    struct.pack_into("<I", x, B["img_id"], bid)
    return x


m = ML.find_module(Img({BASE: head(B["dll_ts"])}), B)
check("image at the usual base: base and build id", m == {"name": "main image", "base": BASE, "ts": B["dll_ts"]}, m)
m = ML.find_module(Img({0x10000: bytearray(0x1000), 0x7000000: head(1), 0x9000000: head(B["dll_ts"])}), B)
check("image at another base: found by its build id, a foreign image is skipped", m and m["base"] == 0x9000000, m)
src = Img({BASE: head(0x99)})
check("another build id at the usual base: status wrong_dll",
      FM.FatMem(src, lambda: 1.0, lambda: 1.0, layout=B).check_dll()[0] == "wrong_dll")
check("nothing there: None, the reader says no_game", ML.find_module(Img({0x7000000: head(1)}), B) is None
      and FM.FatMem(Img({}), lambda: 1.0, lambda: 1.0, layout=B).check_dll()[0] == "no_game")
words = {BASE + r: bytearray(v.to_bytes(8, "little")) for r, v in B["img_words"]}
m = ML.find_module(Img(words), B)
check("first page unreadable: the fixed words identify the image", m and m["base"] == BASE and m["ts"] == B["dll_ts"], m)
words[BASE + B["img_words"][0][0]][0] ^= 1
check("one wrong fixed word: not identified", ML.find_module(Img(words), B) is None)
old = Img({}, [{"name": "Empire.Retail.dll", "base": 0x10000000, "ts": R2["dll_ts"]}])
check("Rome II and vanilla layouts still use the module list only", ML.find_module(old, R2) is old.mods[0]
      and ML.find_module(old, ML.LAYOUTS["attila"]) is old.mods[0] and "locate" not in R2)

# ---- 3. readers on a fake battle
heap = bytearray(0x10000)
UNIT, REC, KEY, ITEM = HEAP + 0x8000, HEAP + 0xE000, HEAP + 0xF000, HEAP + 0xD000
for i in range(3):                               # two living men, one dead
    a = i * 0x1000
    struct.pack_into("<Q", heap, a, BASE + B["soldier_vt"])
    struct.pack_into("<fff", heap, a + B["o_pos"], 100.0 + 2 * i, 5.0, -40.0)
    struct.pack_into("<Q", heap, a + B["o_unit"], UNIT)
    struct.pack_into("<i", heap, a + B["o_fat"], 1000 * (i + 1))
    heap[a + B["o_dead"]] = 1 if i == 2 else 0
struct.pack_into("<Q", heap, 0x8000, BASE + B["unit_vt"])
struct.pack_into("<ii", heap, 0x8000 + B["u_level"], 1, 1500)
struct.pack_into("<ii", heap, 0x8000 + B["rout"], 2, -17)
struct.pack_into("<I", heap, 0x8000 + B["form"], 1)
struct.pack_into("<Q", heap, 0xD000, BASE + D["item_vt"])
struct.pack_into("<Q", heap, 0xD000 + D["o_vt2"], BASE + D["vt2"])
struct.pack_into("<Q", heap, 0xD000 + D["o_comp"], BASE + D["comp"])
struct.pack_into("<Q", heap, 0xD000 + D["it_def"], REC)
struct.pack_into("<I", heap, 0xD000 + D["it_id"], 77)
struct.pack_into("<I", heap, 0xD000 + D["it_flags"], D["placed"])
struct.pack_into("<fff", heap, 0xD000 + D["it_pos"], 12.5, 1.0, -30.0)
struct.pack_into("<ff", heap, 0xD000 + D["it_rot"], 0.0, 1.0)
struct.pack_into("<i", heap, 0xD000 + D["it_hp"], 400)
struct.pack_into("<Q", heap, 0xE000 + D["def_key"], KEY)
heap[0xF000:0xF011] = b"deployable_stakes"
src = Img({BASE: head(B["dll_ts"]), HEAP: heap})

saved = (MM.MOR1_OFFSET, MM.MOR2_ROUT_OFFSET, MM.PROBE_LO, MM.PROBE_HI, FMM.FORM1_OFFSET, FMM.FORM1_BIT)
dsaved = {n: getattr(DPL, n) for n in list(DPL._LAYOUT_MAP.values()) + ["PTR", "O_VT2", "O_COMP", "IMAGE"]}
out = tempfile.mkdtemp(prefix="twai_attb2_")
try:
    ML.apply_helpers(B, MM, FMM)
    doc = FM.FatMem(src, lambda: 100.0, lambda: 100.0, layout=B, status="candidate").cycle()
    u = doc["units"][0] if doc["units"] else {}
    check("soldier reader: one unit, 3 men, 2 alive, level, points, mean, position", len(doc["units"]) == 1
          and (u["objs"], u["alive"], u["level"], u["pts"], u["mean_alive"], u["x"], u["z"])
          == (3, 2, 1, 1500, 1500, 101.0, -40.0), doc)
    check("morale, rout flag and formation of the unit", (u.get("morale"), u.get("rflag"), u.get("form")) == (-17, 2, 1), u)

    DPL.set_layout(D)
    r = DPL.DplMem(src, lambda: 50.0, lambda: (True, "deploy"), os.path.join(out, "d.json"))
    r.step()
    it = (json.load(open(os.path.join(out, "d.json"), encoding="utf-8"))["items"] or [{}])[0]
    check("deployables reader with 8-byte pointers: kind, place, rotation, hit points, id",
          r.status == "ok" and it.get("kind", "").endswith("stakes") and (it["x"], it["z"], it["cos"], it["sin"], it["hp"])
          == (12.5, -30.0, 0.0, 1.0, 400.0) and it["id"] == 77, (r.status, it))
    DP.set_game("att_b")
    lines, t = [], [0.0]
    res = DP.run_reader(src, {"stakes": 1}, out, clock=lambda: t[0], sleep=lambda s: t.__setitem__(0, t[0] + s),
                        watch_s=2, interval=1, log=lines.append)
    check("deployables probe for this build: the reader's items, placed count",
          res["status"] == "ok" and res["placed"] == 1 and any("deployable_stakes" in ln for ln in lines), lines)
    DPL.set_layout(rd)
    check("set_layout(rome2) goes back to 4-byte pointers and the old places",
          (DPL.PTR, DPL.O_VT2, DPL.O_COMP, DPL.IMAGE, DPL.ITEM_VT) == (4, 0x0C, 0x20, None, rd["item_vt"]))
finally:
    (MM.MOR1_OFFSET, MM.MOR2_ROUT_OFFSET, MM.PROBE_LO, MM.PROBE_HI, FMM.FORM1_OFFSET, FMM.FORM1_BIT) = saved
    MM.PTR_FMT = FMM.PTR_FMT = "<I"
    for n, v in dsaved.items():
        setattr(DPL, n, v)
    DP.set_game("attila")
check("probe: attila has no item class again after att_b", DP.ITEM_VT is None)

MP.BUILD[0] = "att_b"
snap = MP.take_snap(np, src, B)
row = MP.unit_table(np, snap, B)[0]
MP.BUILD[0] = "attila"
check("probe snap: unit pointer found, the wide unit window holds every unit value",
      MP.unit_ptr_offsets(np, snap)[0] == (B["o_unit"], 3) and (row["alive"], row["pts"], row["morale"], row["form"])
      == (2, 1500, -17, 1), row)

if fails:
    print("RESULT attb2: %d FAILED: %s" % (len(fails), "; ".join(fails)))
    raise SystemExit(1)
print("RESULT attb2: OK (0 errors)")
