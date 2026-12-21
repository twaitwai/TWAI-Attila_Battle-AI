"""test_twai_attb3.py - ATTB: live men by the dead byte (riders too), a sweep with unreadable memory keeps the men, the
fatigue points are mapped with the thresholds of the load order. No game process.
Run: python twai_dev\\tests\\test_twai_attb3.py"""
import _twaipath  # noqa: F401
import struct

import twai_fatigue as FA
import twai_fatmem as FM
import twai_fatsync as FS
import twai_memlayout as ML
import twai_moralemem as MM

fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  %s" % (info,)))
    if not ok:
        fails.append(name)


B, R2 = ML.LAYOUTS["att_b"], ML.LAYOUTS["rome2"]
HEAP, PAGE, BASE = 0x20000000000, 4096, B["img_base"]


class Mem:
    """Fake process: one heap block. bad = unreadable pages: a read that touches one fails as a whole."""
    def __init__(self, size):
        self.heap, self.bad, self.reads = bytearray(size), set(), 0

    def regions(self):
        return [(HEAP, len(self.heap))]

    def allocations(self):
        return [BASE]

    def read(self, addr, size):
        self.reads += 1
        if addr == BASE:
            h = bytearray(0x1000)
            h[:6] = B["img_head"]
            struct.pack_into("<I", h, B["img_id"], B["dll_ts"])
            return bytes(h[:size])
        o = addr - HEAP
        if o < 0 or o + size > len(self.heap) or any(p in self.bad for p in range(o // PAGE, (o + size - 1) // PAGE + 1)):
            return None
        return bytes(self.heap[o:o + size])


def world():
    """Foot unit of 6 men (pages 0..5) and rider unit of 4 men (pages 8..11). Riders have 0 in the word at 0x5d0."""
    m = Mem(64 * PAGE)
    units = [HEAP + 40 * PAGE, HEAP + 48 * PAGE]
    for k, (first, n) in enumerate(((0, 6), (8, 4))):
        for i in range(n):
            a = (first + i) * PAGE
            struct.pack_into("<Q", m.heap, a, BASE + B["soldier_vt"])
            struct.pack_into("<fff", m.heap, a + B["o_pos"], 100.0 * (k + 1), 0.0, 50.0)
            struct.pack_into("<Q", m.heap, a + B["o_unit"], units[k])
            struct.pack_into("<Q", m.heap, a + 0x5D0, 0 if k else HEAP + 0x500)
        struct.pack_into("<Q", m.heap, units[k] - HEAP, BASE + B["unit_vt"])
        struct.pack_into("<ii", m.heap, units[k] - HEAP + B["u_level"], 4, 24000)
    return m


def alive(doc):
    return [u["alive"] for u in sorted(doc["units"], key=lambda u: u["x"])]


# ---- 1. live men
t = [100.0]
m = world()
core = FM.FatMem(m, lambda: t[0], lambda: t[0], layout=B, status="ok")
check("foot and riders are both counted", alive(core.cycle()) == [6, 4], core.doc("ok", ""))
for page in (8, 9, 10, 1):
    m.heap[page * PAGE + B["o_dead"]] = 1
t[0] += 5
d = core.cycle()
check("the dead byte alone removes a man, rider or foot", alive(d) == [5, 1], d)
one = bytes(m.heap[11 * PAGE:11 * PAGE + B["obj_size"]])
check("a living rider is live for the layout tuple the helpers get", ML.is_live(one, ML.live_tuple(B)))
seen = []
old = MM.add_morale, MM.MOR1_OFFSET
try:
    MM.MOR1_OFFSET = B["morale"]
    MM.add_morale = lambda src, units, known, objs, o_unit, is_live: seen.append(sum(map(is_live, objs)))
    MM.helper_step(core, t[0], [], core.read_objects()[0], core.live)
finally:
    MM.add_morale, MM.MOR1_OFFSET = old
check("the morale helper counts the same living men", seen == [6], seen)
check("Rome II keeps its live field", R2["o_live"] == 0x26C and R2["dead_mask"] == 0x80, R2["o_live"])

# ---- 2. sweep with unreadable memory
m = world()
m.bad = {6, 7, 20}
got = FM.sweep_objects(m, BASE + B["soldier_vt"], 8)
check("unreadable pages lose only themselves: all 10 men found", len(got) == 10, len(got))
m.bad = {3}
check("a man on an unreadable page is the only one missing", len(FM.sweep_objects(m, BASE + B["soldier_vt"], 8)) == 9)
parts = ML.read_parts(m, HEAP, 5 * PAGE + 100)
check("read_parts: the parts are in order, do not overlap and leave out only the bad page",
      sum(len(x) for _, x in parts) == 4 * PAGE + 100 and [a for a, _ in parts] == sorted(a for a, _ in parts)
      and all(a + len(x) <= HEAP + 3 * PAGE or a >= HEAP + 4 * PAGE for a, x in parts), [(a - HEAP, len(x)) for a, x in parts])
m.bad, m.reads = set(), 0
check("readable memory: one read, as before", len(ML.read_parts(m, HEAP, 32 * PAGE)) == 1 and m.reads == 1, m.reads)

m, t = world(), [100.0]
core = FM.FatMem(m, lambda: t[0], lambda: t[0], layout=B, status="ok")
core.cycle()
real, FM.sweep_objects = FM.sweep_objects, lambda src, value, width=4: real(src, value, width)[:3]   # a short sweep
try:
    t[0] += 61
    d = core.cycle()
finally:
    FM.sweep_objects = real
check("a later sweep that finds fewer men keeps the known ones", core.sweeps == 2 and alive(d) == [6, 4], d)
struct.pack_into("<Q", m.heap, 0, 0)
t[0] += 5
check("a known object that is gone is still dropped", alive(core.cycle()) == [5, 4])

# ---- 3. fatigue points -> level
saved = FS.KV_OVERRIDE, FS._TH


def use(kv):
    FS.KV_OVERRIDE, FS._TH = kv, None


try:
    use(dict(zip(["threshold_" + k for k in FS.TH_KEYS], (0.0, 6000.0, 12000.0, 18000.0, 24000.0, 36000.0))))
    check("level is whole at each threshold", [FS.level_at(p) for p in (0, 6000, 12000, 18000, 24000, 36000)] == [0, 1, 2, 3, 4, 5])
    check("game test 21.12.: the points give the level the unit reached", [int(FS.level_at(p)) for p in
          (7677, 9289, 15034, 17176, 20440, 24000)] == [1, 1, 2, 2, 3, 4])
    check("linear between two thresholds, capped at 5", FS.level_at(30000) == 4.5 and FS.level_at(40000) == 5.0
          and FS.level_at(-5) == 0.0)
    use({})
    check("no fatigue table: the even DeI steps", FS.thresholds() == tuple(18000.0 * i for i in range(6))
          and abs(FS.level_at(39495) - 39495 / 18000.0) < 1e-9 and FA.DEI_EXHAUSTED == 90000.0)
    use({"threshold_fresh": 0.0, "threshold_active": 9000.0, "threshold_winded": 8000.0})
    check("an incomplete table: the even DeI steps", FS.thresholds()[1] == 18000.0)
finally:
    FS.KV_OVERRIDE, FS._TH = saved

# ---- 4. switch
check("att_b stays untrusted, the starter does not start the reader for it", B["trusted"] is False
      and not ML.allowed(ML.BUILDS["att_b"] + ".exe"))

print("RESULT attb3: %s" % ("OK (0 errors)" if not fails else "%d FAILED: %s" % (len(fails), "; ".join(fails))))
raise SystemExit(len(fails))
