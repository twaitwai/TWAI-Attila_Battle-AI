"""twai_noequip.py - NEQ1 (owner 22.12.2026, player report): a siege attack without siege equipment.

Player (MK1212, he defends Hamburg, Denmark has only infantry): "refused to attack the city, just stayed for 23 minutes in
front". Cause: with no narrow formation three foot units at a time tried a wall piece or the gate; up to 0.1.7 the plain
attack order on a gate did nothing in the game (see GAW1), all units were filed as "no equipment" and the army waited at
the staging line for a gate nobody opened. SG1 city.11 (twai_cityatt) only knew equipment that was LOST.
Owner: (1) city.11 counts for an army that never had equipment too: at least 2 times his power: open a gate, else
withdraw. (2) At most two melee units destroy the gate; all missiles give covering fire on the enemy missiles there; the
army waits behind until the gate is open; then one unit after another goes in (GQ1, unchanged).

bare()    no vehicle in the state, no narrow unit, no job: nobody tries a wall piece on suspicion any more.
never()   bare() and nobody else opens a gate: no artillery with ammunition, no riders burning one (GAW1).
start()   called by twai_cityatt.burn in place of its old choice (missile foot first): the job sa._neq1. The sector gate
          first, the army stands before it.
step()    hook in SiegeAttack.step: the missiles get NEQ1_COVER_S to take their spots, then the pair runs to the gate and
          gets the attack order in melee mode. A unit that routs or dies is replaced. Neither damage nor a
          step nearer for NEQ1_IDLE_S (melee stops the clock): the next gate. Every gate failed: hopeless(), city.11 withdraws.
place()   the gate as a place of CVF1 / SGM1 (cover fire); prefer() puts enemy missiles first there.
NEQ2 (owner 22.12., after his question whether 2.0 times fits an army that chose to come without equipment): need() 1.5
times his power for one gate; from 2.0 times with NEQ2_FOOT melee units a second gate at the same time (sa._neq1b, two
units of its own), the army enters where it opens first (GQ1). Under 1.5: shoot() while it has more missile men than he
has, until the ammunition is gone or 1.5 is reached; else city.11 withdraws. An army that LOST its equipment keeps 2.0
times and one gate.
Log "NEQ1:". Never raises."""
import twai_gateround as GWR
import twai_gateway as GW
from twai_unitq import dist_pt as _d
from twai_unitq import xz_pos as _p

NEQ1_ON = True
NEQ1_UNITS = 2          # owner 22.12.: at most two units
NEQ1_COVER_S = 45       # chosen: at most this long the pair waits for the missiles
NEQ1_COVER_M = 25.0     # as SGM1_ARRIVED_M
NEQ1_RUN_M = 45.0       # chosen: farther away they run, nearer the attack order leads (it only walks)
NEQ1_NEAR_M = 30.0      # as GAW1_NEAR_M
NEQ1_IDLE_S = 60        # as GAW1_BURN_S
NEQ1_BLIND_S = 240      # as ATT_BURN_MAX_S: the state names no health for this gate
NEQ1_KEEP_K = 0.75      # chosen: a dead burner is replaced down to this share of the ratio the job needed to start
NEQ2_ON = True
NEQ2_RATIO = 1.5        # owner 22.12.: one gate from here
NEQ2_TWO_RATIO = 2.0    # owner 22.12.: two gates from here
NEQ2_FOOT = 8           # owner 22.12.: the second gate only with this many melee foot units
NEQ2_GATE_M = 450.0     # chosen: a gate farther from the staging line than this is no second gate
NEQ2_WAIT_S = 240       # chosen: at most this long one pair waits for the other to come round
NEQ2_FIRST_S = 240      # chosen: the first shot at the latest (walk from the staging line)
NEQ2_DRY_S = 120        # chosen: no shot for this long ends the shooting
LBL = "NEQ1: "
EQUIP = ("tower", "ram", "engine", "ladder")


def _job(sa):
    return getattr(sa, "_neq1", None) if NEQ1_ON else None


def _jobs(sa):
    return [j for j in (getattr(sa, "_neq1", None), getattr(sa, "_neq1b", None)) if j] if NEQ1_ON else []


def _busy(sa):
    return {x for j in _jobs(sa) for x in j["units"]}


def gates(sa):
    """The numbers of the gates that have a pair (twai_gateway: the riders take another one)."""
    return {j["k"] for j in _jobs(sa)}


def active(sa):
    return _job(sa) is not None


def burner(sa, uid):
    return uid in _busy(sa)


def need(nev, old):
    """The ratio city.11 asks for: nev = the army never had equipment, old = the ratio after a loss."""
    return NEQ2_RATIO if nev and NEQ1_ON and NEQ2_ON else old


def hopeless(sa):
    return bool(NEQ1_ON and getattr(sa, "_neq1_dead", False))


def _alive(u):
    return (u.get("men") or 0) > 0 and not u.get("routing")


def bare(sa, st):
    """True: this army has no siege equipment and never had any."""
    return bool(NEQ1_ON and not (st.get("vehicles") or sa.jobs or sa.docked or sa.reocc
                                 or any(k in EQUIP for k in sa.kinds.values())))


def never(sa, st):
    """bare() and neither artillery nor riders are opening a gate."""
    try:
        if not bare(sa, st):
            return False
        if (getattr(sa, "_gaw1", None) or {}).get("burn"):
            return False
        return not any(sa.tac.eff_role(u) == "artillery" and _alive(u) and u.get("ammo") != 0 for u in sa.tac.own(st))
    except Exception:  # noqa
        return False


def _by_armour(sa, g):
    """Rank for missile foot: shield, then armour (as the missile ram crew, MRM1)."""
    d = lambda u: sa.tac.db.get(u["type"]) or {}   # noqa: E731
    return lambda u: (0 if (d(u).get("shield_def") or 0) > 0 else 1, -(d(u).get("armour") or 0), _d(_p(u), g["pos"]))


def _rank(sa, g):
    d = lambda u: sa.tac.db.get(u["type"]) or {}   # noqa: E731
    return lambda u: (0 if (d(u).get("shield_def") or 0) > 0 else 1, d(u).get("cost") or 9999, _d(_p(u), g["pos"]))


def _pool(sa, us, missiles=False):
    """Free melee foot (or missile foot): no general, no artillery, no siege job."""
    from twai_tactics import is_missile
    tac = sa.tac
    return [u for u in us if u.get("kind") in ("inf", "ranged") and _alive(u) and not tac.is_general(u)
            and tac.eff_role(u) != "artillery" and is_missile(tac.eff_role(u)) == missiles
            and u["id"] not in sa.jobs and u["id"] not in sa.follow and u["id"] not in sa.reocc]


def _pick(sa, g, free, own, n, skip=()):
    """The n best free melee foot units; missile foot only when the army has no melee foot left at all."""
    us = [u for u in free if u["id"] not in skip]
    if _pool(sa, [u for u in own if u["id"] not in skip]):
        return sorted(_pool(sa, us), key=_rank(sa, g))[:n]
    return sorted(_pool(sa, us, True), key=_by_armour(sa, g))[:n]


def start(sa, st, free, gates, stage, why, ratio=2.0, nev=False):
    """twai_cityatt.burn: the job on the sector gate, else the nearest closed gate not tried yet. True when it runs."""
    done = sa.__dict__.setdefault("_neq1_done", set())
    left = [g for g in gates if g["name"] not in done]
    if not left:
        sa._neq1_dead = True
        return False
    main = ((sa.sector or {}).get("gate") or {}).get("k")
    g = min(left, key=lambda q: (q.get("k") != main, _d(q["pos"], stage)))
    own = sa.tac.own(st)
    us = _pick(sa, g, free, own, NEQ1_UNITS)
    if not us:      # busy for a moment (a sally), or nobody left who could do it: withdraw
        sa._neq1_dead = not _pool(sa, own) and not _pool(sa, own, True)
        return False
    sa._neq1, sa._neq1b, sa._neq1_shoot = _new(sa, st, g, us, need(nev, 2.0)), None, None
    sa.tac.log(LBL + "%s: %s destroy %s, the missiles cover them, the army waits behind" % (
        why, " and ".join(sa._neq1["units"]), g["name"]))
    if NEQ2_ON and nev and ratio >= NEQ2_TWO_RATIO and len(_pool(sa, own)) >= NEQ2_FOOT:
        more = [q for q in left if q is not g and _d(q["pos"], stage) <= NEQ2_GATE_M]
        g2 = min(more, key=lambda q: _d(q["pos"], stage), default=None)
        us = _pick(sa, g2, free, own, NEQ1_UNITS, _busy(sa)) if g2 else []
        if us:
            sa._neq1b = _new(sa, st, g2, us, NEQ2_RATIO)
            sa.tac.log(LBL + "%.1f times his power: %s destroy %s at the same time" % (
                ratio, " and ".join(sa._neq1b["units"]), g2["name"]))
    return True


def _new(sa, st, g, us, ratio):
    return {"k": g["k"], "name": g["name"], "pos": tuple(g["pos"]), "units": [u["id"] for u in us], "t": st["tick"],
            "go": False, "h": GW._health(st, g["k"]), "at": st["tick"], "near": 1e9, "keep": NEQ1_KEEP_K * ratio, "start": None}


def _together(sa, st, now):
    """GWR1 (owner 23.12.): the pair with the shorter way sets off later, so that both reach their gates together."""
    import twai_gatequeue as GQ
    own, eta = {u["id"]: u for u in sa.tac.own(st)}, {}
    for j in _jobs(sa):
        us = [own[x] for x in j["units"] if x in own]
        eta[j["name"]] = max([GWR.length(sa, _p(u), j["pos"]) / max(0.5, GQ._speeds(sa.tac, u)[1]) for u in us] or [0.0])
    for j in _jobs(sa):
        j["start"] = now + min(NEQ2_WAIT_S, int(max(eta.values()) - eta[j["name"]]))
        if j["start"] > now:
            sa.tac.log(LBL + "%s wait %d s more, so that both pairs arrive together" % (" and ".join(j["units"]), j["start"] - now))


def shoot(sa, st):
    """twai_cityatt.step, too weak for a gate: True while the missiles thin him out from their cover spots at the gate."""
    if not (NEQ1_ON and NEQ2_ON) or hopeless(sa) or getattr(sa, "_neq1_shot", False):
        return False
    from twai_tactics import is_missile
    tac, now, s = sa.tac, st["tick"], getattr(sa, "_neq1_shoot", None)

    def ms(us):
        return [u for u in us if u.get("kind") != "ship" and _alive(u) and is_missile(tac.eff_role(u))]
    mine = [u for u in ms(tac.own(st)) if not tac.is_general(u)]
    his = sum(e["men"] for e in ms(e for e in st["units"] if (e.get("side") or e["id"][:1]) == "E"))
    ammo = sum(u.get("ammo") or 0 for u in mine)
    end = None
    if ammo <= 0:
        end = "no ammunition left"
    elif sum(u["men"] for u in mine) <= his:
        end = "not more missile men than he has (%d against %d)" % (sum(u["men"] for u in mine), his)
    elif s and now - s["t"] >= (NEQ2_DRY_S if s["shot"] else NEQ2_FIRST_S):
        end = "no shot for %d s" % (now - s["t"])
    if end:
        if s:
            tac.log(LBL + "the shooting ends: %s" % end)
            sa._neq1_shoot, sa._neq1_shot = None, True
        return False
    if s is None:
        g = (sa.sector or {}).get("gate")
        if not g:
            return False
        s = sa._neq1_shoot = {"pos": tuple(g["pos"]), "name": g["name"], "ammo": ammo, "t": now, "shot": False}
        tac.log(LBL + "too weak for a gate, but more missile men (%d against %d): they shoot at %s first" % (
            sum(u["men"] for u in mine), his, g["name"]))
    elif ammo < s["ammo"]:
        s.update(ammo=ammo, t=now, shot=True)
    return True


def _end(sa, j, why, failed=False):
    if sa._neq1 is j:
        sa._neq1, sa._neq1b = getattr(sa, "_neq1b", None), None
    else:
        sa._neq1b = None
    if failed:
        sa.__dict__.setdefault("_neq1_done", set()).add(j["name"])
    sa.tac.log(LBL + "%s: the job at %s ends" % (why, j["name"]))


def _covered(sa, st, j):
    """The missile units with ammunition stand at their cover spots (or shoot), or their time is up."""
    if st["tick"] - j["t"] >= NEQ1_COVER_S:
        return True
    from twai_tactics import is_missile
    m = getattr(sa, "_cvf1", None) or {}
    spot, tgt = m.get("spot") or {}, m.get("tgt") or {}
    ms = [u for u in sa.tac.own(st) if _alive(u) and u.get("ammo") and is_missile(sa.tac.eff_role(u))
          and not sa.tac.is_general(u) and u["id"] not in _busy(sa)]
    return all(tgt.get(u["id"]) or (u["id"] in spot and _d(_p(u), spot[u["id"]]["pos"]) <= NEQ1_COVER_M) for u in ms)


def step(sa, st, foot, miss, foes, add):
    """Hook SiegeAttack.step after city.11: orders of the pair; returns (foot, missiles) without them."""
    if not _jobs(sa):
        return foot, miss
    try:
        for j in _jobs(sa):
            _step(sa, st, foot, miss, foes, add, j)
        ids = {x for j in _jobs(sa) if j["go"] for x in j["units"]}
        return [u for u in foot if u["id"] not in ids], [u for u in miss if u["id"] not in ids]
    except Exception as ex:  # noqa
        sa._neq1 = sa._neq1b = None
        sa.tac.log(LBL + "error %r, the job ends" % (ex,))
        return foot, miss


def _step(sa, st, foot, miss, foes, add, j):
    import twai_cityatt as CA
    tac, now = sa.tac, st["tick"]
    g = next((x for x in tac.city.gates if x.get("k") == j["k"]), None)
    if g is None or sa.gate_open(st, g) or sa.open_gates or sa.phase not in ("assault", "breach"):
        _end(sa, j, "a gate is open" if g is not None else "gate unknown")
        return
    live = {u["id"] for u in tac.own(st) if _alive(u)}
    gone = [x for x in j["units"] if x not in live]
    if gone:
        j["units"] = [x for x in j["units"] if x in live]
        own_p, foe_p = CA.power_ratio(tac, st)
        new = []
        if foe_p <= 0 or own_p >= j["keep"] * foe_p:
            new = _pick(sa, g, miss + foot, tac.own(st), NEQ1_UNITS - len(j["units"]), _busy(sa) | set(gone))
            j["units"] += [u["id"] for u in new]
            j["near"], j["at"] = 1e9, now
        tac.log(LBL + "%s broken or dead, %s" % (", ".join(gone), "%s takes over" % ", ".join(u["id"] for u in new)
                                                 if new else "nobody takes over"))
        if not j["units"]:
            _end(sa, j, "nobody left for the gate")
            return
    if not j["go"] and j["start"] is None and _covered(sa, st, j):
        _together(sa, st, now)
    if not j["go"] and j["start"] is not None and now >= j["start"]:
        j["go"], j["at"] = True, now
        tac.log(LBL + "%s go to %s now" % (" and ".join(j["units"]), j["name"]))
    mine = [u for u in foot + miss if u["id"] in j["units"]]
    h = GW._health(st, j["k"])
    if not j["go"]:
        return
    near = min((_d(_p(u), j["pos"]) for u in mine), default=None)
    if h is not None and (j["h"] is None or h < j["h"] - 0.001):
        j["h"], j["at"] = h, now
    out = [e for e in foes if tac.city.is_inside(e["x"], e["z"]) is not True and tac.elevated(e) is not True]   # not behind the gate
    if any(GWR.on(sa, u["id"]) for u in mine):
        j["near"], j["at"] = 1e9, now       # on its way round the city it does not get nearer to the gate
    elif near is None or (out and any(tac.contacts(u, out) for u in mine)):
        j["at"] = now
    elif near < j["near"] - 1.0:
        j["near"], j["at"] = near, now
    wait = NEQ1_IDLE_S if h is not None else NEQ1_BLIND_S
    if now - j["at"] >= wait:
        _end(sa, j, "no damage in %d s, the nearest is %.0f m away" % (wait, near), failed=True)
        return
    for u in mine:
        n = j["units"].index(u["id"])
        if _d(_p(u), j["pos"]) > NEQ1_RUN_M:
            o = GW._ride(u, GW._ahead(g, NEQ1_NEAR_M, n), g)
            o["name"] = "NEQ1 run %s" % u["id"]
        else:
            o = dict(GW._order(u, g), name="NEQ1 gate %s" % u["id"], at=__import__("twai_wallkey").at(tac, j["k"]))
        add(o, "destroys %s in melee mode (no siege equipment)" % j["name"])


# ---------------------------------------------------------------- cover fire (twai_siegemiss, twai_siegecover)

def place(sa):
    """[(point, why)] for SGM1.working: the gates the pairs destroy, or the gate to shoot at."""
    s = getattr(sa, "_neq1_shoot", None) if NEQ1_ON else None
    return [(j["pos"], "attack on %s" % j["name"]) for j in _jobs(sa)] or ([(s["pos"], "shooting at %s" % s["name"])] if s else [])


def prefer(sa, sp, near, tg):
    """CVF1 target lists (near the place, in range) with the enemy missiles alone when there are any."""
    if not any(_d(sp["place"], p) <= 30.0 for p, _w in place(sa)):
        return near, tg
    from twai_tactics import is_missile

    def ms(es):
        return [e for e in es if is_missile(sa.tac.eff_role(e))]
    return (ms(near) or ([] if ms(tg) else near)), (ms(tg) or tg)
