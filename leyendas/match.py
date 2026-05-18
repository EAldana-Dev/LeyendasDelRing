"""La pelea: reglas, resolución de golpes, derribos, réferi, rounds y jueces.

El dibujo de la pelea (HUD y paneles) está en match_view.py.
"""

import collections
import math
import random

from .config import (
    C_BAD, C_DIM, C_GOLD, C_GOOD, C_INFO, C_RED, C_WARN, C_WHITE, DMG_SCALE, EYE_DOCTOR, LIVER_FULL, RING_D,
    RING_MIN, RING_W,
)
from .util import angdiff, clamp
from .data import DIFFICULTIES, FOOT_KEYS, FOOTWORK, PUNCHES
from .damage import eye_swell
from .fighter_gfx import fighter_pose, fighter_xf
from .people import person_pose
from .fighter import Fighter
from .ai import AI
from .corner import apply_corner, Corner
from .match_view import MatchView


SNAP_KEYS = ('x', 'z', 'ang', 'state', 'st', 'sdur', 'cur', 'phase', 'pt', 'durs', 'vis_R', 'guard_amt',
             'guard_on', 'stamina', 'anim', 'vx', 'vz', 'walk', 'hit_kind', 'fw', 'fw_th', 'face_dmg',
             'slip_side', 'reach', 'lost_t')


def snap_fighter(f):
    d = {k: getattr(f, k) for k in SNAP_KEYS}
    d['eye'] = list(f.eye)
    return d


PUNCH_KEYS = (('j', 'jab'), ('k', 'cross'), ('l', 'hook'), ('i', 'upper'), ('u', 'body'))
MASH_KEYS = ('j', 'k', 'l', 'i', 'u', 'o', ' ')


class Match(MatchView):
    def __init__(self, app, p_prof, c_prof, rounds, round_len, diff_idx, demo=False, career=False):
        self.app = app
        self.demo = demo
        self.career = career
        self.ref = dict(x=RING_W / 2, z=0.5, ang=math.pi / 2, walk=0.0, moving=False, t=0.0, count=None)
        self.break_t = 0.0
        self.clinch_t = 0.0
        self.ropes_warned = False
        self.reads_shown = 0
        self.rec = collections.deque(maxlen=110)
        self.ko_src = None
        self.replay = None
        self.corner = None
        self.params = (p_prof, c_prof, rounds, round_len, diff_idx)
        self.p = Fighter(p_prof, 'red', 1.8, RING_D / 2, cpu=False)
        self.c = Fighter(c_prof, 'blue', RING_W - 1.8, RING_D / 2, cpu=True)
        dname, dset = DIFFICULTIES[diff_idx]
        self.diff_name = dname
        self.c.dmg_mult = dset['dmg']
        self.ai_c = AI(self.c, self.p, dset)
        self.ai_p = AI(self.p, self.c, DIFFICULTIES[1][1]) if demo else None
        self.rounds = rounds
        self.round_len = round_len
        self.round = 1
        self.clock = float(round_len)
        self.phase = 'intro'
        self.pt = 0.0
        self.cards = [[], [], []]
        self.kd = None
        self.particles = []
        self.floats = []
        self.flashes = []
        self.msg_text = ''
        self.msg_col = C_WHITE
        self.msg_t = 0.0
        self.hitstop = 0.0
        self.shake = 0.0
        self.paused = False
        self.result = None
        self.banner = None
        self.arena = None
        self.advice = ''
        self.last_rs = None
        self.reset_positions()

    # ── utilidades ────────────────────────────────────────────────────────
    def reset_positions(self):
        self.p.x, self.p.z = 1.5, RING_D / 2
        self.c.x, self.c.z = RING_W - 1.5, RING_D / 2
        self.p.ang, self.c.ang = 0.0, math.pi
        if hasattr(self, 'ref'):
            self.ref.update(x=RING_W / 2, z=0.5)

    def msg(self, text, col=C_WHITE, dur=2.4):
        self.msg_text = text
        self.msg_col = col
        self.msg_t = dur

    def set_banner(self, text, col, dur, scale=None):
        self.banner = [text, col, dur, scale]

    def ai_controls(self, f):
        return f.cpu or self.demo

    def point(self, f, part):
        ar = self.arena
        if ar is None:
            return 0, 0
        sx, sy, ppm = ar.proj(f.x, f.z)
        P, rot, lift = fighter_pose(f)
        X, _ = fighter_xf(f, sx, sy, ppm, rot, lift)
        if part == 'head':
            x, y, sd = P['hd']
            p = X(x + 0.08, y, sd)
        else:
            x, y, sd = P['wa']
            p = X(x + 0.14, y + 0.18, sd)
        return p[0], p[1]

    def sparks(self, x, y, n, cols, speed=50.0):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            v = random.uniform(0.3, 1.0) * speed
            self.particles.append([x, y, math.cos(a) * v, math.sin(a) * v * 0.7 - 10,
                                   random.uniform(0.12, 0.35), random.choice(cols)])

    def float_text(self, text, x, y, col):
        self.floats.append([text, x, y, col, 1.0])

    def is_human(self, f):
        return f is self.p and not self.demo

    def on_foot(self, f):
        """Empieza un movimiento de pies: polvo en los pies y el nombre flotando."""
        if self.arena is None:
            return
        sx, sy, ppm = self.arena.proj(f.x, f.z)
        for _ in range(6):
            self.particles.append([sx + random.uniform(-0.3, 0.3) * ppm, sy - 1, random.uniform(-25, 25),
                                   -random.uniform(5, 18), random.uniform(0.2, 0.4),
                                   random.choice((0xB8B4AA, 0x9A968C, 0xD8D4CA))])
        hx, hy = self.point(f, 'head')
        name = FOOTWORK[f.fw]['name'].upper()
        if len(f.chain) > 1:
            name += f" x{len(f.chain)}"
        self.float_text(name, hx, hy - 8, C_GOLD if self.is_human(f) else C_INFO)

    def on_feint_bit(self, f, o):
        hx, hy = self.point(o, 'head')
        self.float_text("¡MORDIÓ!", hx, hy - 10, C_GOLD)
        if self.is_human(f):
            self.msg(f"¡{o.short} mordió la finta! Golpea YA: va abierto", C_GOOD, 1.6)
        elif self.is_human(o):
            self.msg(f"Caíste en la finta de {f.short}... ¡cuidado!", C_BAD, 1.6)

    # ── combate ───────────────────────────────────────────────────────────
    def resolve(self, att, dfn):
        p = PUNCHES[att.cur]
        if dfn.state in ('down', 'rise', 'ko'):
            return
        player_att = att is self.p and not self.demo
        dist = math.hypot(dfn.x - att.x, dfn.z - att.z)
        head = p['target'] == 'head'
        cost = p['cost'] * att.cost_mult
        bonus = att.pbonus if (att.pbonus and att.bonus_t > 0) else None
        angle = bonus['angle'] if bonus else 0
        # flanco: qué tan de lado (o de espaldas) quedó el defensor respecto al atacante
        flank = dfn.aim_off(att)
        if dist > att.max_range(att.cur) or att.aim_off(dfn) > p['cone'] + 0.15 * angle:
            att.stamina = max(0.0, att.stamina - cost * 0.5)
            if dfn.state == 'foot' and dfn.fw in ('stepback', 'pivot', 'dpivot') and dist < 1.8:
                # lo hiciste fallar con los pies: ventana de contragolpe
                dfn.counter_t = 0.75
                hx, hy = self.point(dfn, 'head')
                self.float_text("¡FALLÓ!", hx, hy - 10, C_INFO)
                if self.is_human(dfn):
                    self.msg("¡Lo hiciste fallar con los pies! Contragolpea YA", C_GOOD, 1.6)
                return
            if player_att and p['power']:
                self.msg(f"{p['name']} al aire... fallar cansa", C_DIM, 1.2)
            return
        if head and dfn.state == 'slip' and 0.03 <= dfn.st <= dfn.sdur * 0.85:
            dfn.counter_t = 0.75
            att.stamina = max(0.0, att.stamina - cost * 0.5)
            hx, hy = self.point(dfn, 'head')
            self.float_text("ESQUIVA", hx, hy - 6, C_INFO)
            if dfn is self.p and not self.demo:
                self.msg("¡ESQUIVA! Contragolpea YA (bonus de daño)", C_GOOD, 1.6)
            else:
                self.msg(f"{dfn.short} esquiva el {p['name'].lower()}", C_INFO, 1.4)
            return
        dmg = p['dmg'] * DMG_SCALE * att.power_mult * att.dmg_mult * dfn.chin_mult * att.fatigue()
        if att.weak:
            dmg *= 0.6
        counter = dfn.state == 'punch' and dfn.phase in ('startup', 'active')
        if att.counter_t > 0:
            counter = True
            att.counter_t = 0.0
        if counter:
            dmg *= 1.75 if 'counter' in att.mods else 1.45
        if 'press' in att.mods:
            dmg *= 1.08
        if not head and 'body' in att.mods:
            dmg *= 1.15
        dmg *= (1.0, 1.10, 1.20)[dfn.ropes]          # contra las cuerdas no hay a dónde ceder
        hs = dfn.hit_side(att, att.cur)
        sw = eye_swell(dfn, hs)
        if head and sw > 0:
            dmg *= 1 + 0.35 * sw                      # golpe que no ve venir
            if 'eye' in att.mods:
                dmg *= 1.15
        if dfn.state == 'stagger':
            dmg *= 1.15
        if bonus:
            dmg *= bonus['mult']
        side = flank > 0.55          # le pegas por el costado: no te ve venir
        if side:
            dmg *= 1 + 0.45 * clamp((flank - 0.55) / 0.9, 0, 1) + 0.10
        guarding = dfn.is_guarding()
        through = False
        blind = head and sw > 0.5 and random.random() < sw * 0.6
        if head and guarding and (side or blind or (bonus and (bonus['open'] or angle >= 2 or (angle == 1 and random.random() < 0.5)))):
            through = True          # entra por un lado de la guardia
            dmg *= 0.85
        if head and guarding and not through:
            def_k = 1.25 - 0.05 * dfn.prof.defense
            dfn.health = max(0.5, dfn.health - dmg * 0.10 * def_k)
            dfn.stamina = max(0.0, dfn.stamina - dmg * 0.55 * def_k)
            dfn.state = 'block'
            dfn.st = 0.0
            dfn.sdur = 0.14
            dfn.kb = 0.5
            att.add('blocked')
            hx, hy = self.point(dfn, 'head')
            self.sparks(hx, hy, 4, [0xBFD7FF, 0xFFFFFF], 30)
            self.hitstop = 0.02
            return
        if not head and guarding:
            dmg *= 0.65
        att.add('landed')
        if p['power']:
            att.add('planded')
        att.add('dmg', dmg)
        if bonus:
            att.add('fw')
        dfn.since_hit = 0.0
        if head:
            dfn.health -= dmg
            dfn.cap -= dmg * 0.28
            dfn.face_dmg += dmg
            ei = 0 if hs < 0 else 1
            dfn.eye[ei] += dmg * (0.34 if att.cur in ('hook', 'cross') else 0.24)
        else:
            dfn.health -= dmg * 0.5
            dfn.cap -= dmg * 0.10
            dfn.body_dmg += dmg
            liver = hs > 0             # el gancho de zurda cae en el lado derecho: el hígado
            if liver:
                dfn.liver += dmg
            else:
                dfn.ribs += dmg
            lk = 1.0 + (0.4 + 0.6 * clamp(dfn.liver / LIVER_FULL, 0, 1) if liver else 0.0)
            dfn.stamina = max(0.0, dfn.stamina - dmg * 1.6 * lk)
            dfn.max_stamina = max(35.0, dfn.max_stamina - dmg * 0.35 * lk)
        dfn.cap = max(15.0, dfn.cap)
        dfn.queued = None
        doubled = (not head and hs > 0 and dfn.liver > LIVER_FULL * 0.6
                   and random.random() < 0.35 * clamp(dfn.liver / LIVER_FULL, 0, 1))
        if (head and p['power'] and dmg >= 10 and random.random() < 0.55) or doubled:
            dfn.state = 'stagger'          # o se dobla por el golpe al hígado
            dfn.sdur = 0.55 + dmg * 0.02
        else:
            dfn.state = 'hit'
            dfn.sdur = 0.16 + dmg * 0.014
        dfn.st = 0.0
        dfn.hit_kind = 'head' if head else 'body'
        dfn.kb = 0.8 + dmg * 0.08
        self.hitstop = min(0.10, 0.03 + dmg * 0.004)
        if dmg > 9:
            self.shake = 0.16
        hx, hy = self.point(dfn, 'head' if head else 'body')
        self.sparks(hx, hy, int(5 + dmg * 0.8), [0xFFFFFF, 0xFFF1A8, 0xFFC94A], 45 + dmg * 3)
        if head and dmg > 8:
            self.sparks(hx, hy, 5, [0xCFE8FF, 0xA8D4FF], 35)
        good = att is self.p
        col = C_GOOD if good else C_BAD
        self.float_text(f"-{int(round(dmg))}", hx, hy - 4, col)
        if counter:
            self.float_text("¡CONTRA!", hx, hy - 10, C_GOLD)
        elif side and not bonus:
            self.float_text("¡DE LADO!", hx, hy - 10, C_GOLD)
        if bonus and not bonus['shown']:
            bonus['shown'] = True
            tag = " + ".join(bonus['tags']) or "COMBO"
            self.float_text(f"¡{tag}!", hx, hy - 14, C_GOLD)
            seq = " + ".join(bonus['names'] + [p['name'].lower()])
            self.msg(f"¡{att.short}: {seq}!  x{bonus['mult']:.2f}" + ("  ¡POR UN LADO DE LA GUARDIA!" if through else ""),
                     col, 2.4)
        elif counter and p['power']:
            self.msg(f"¡CONTRAGOLPE! {att.short} conecta un {p['name'].lower()} tremendo", col)
        elif side and self.is_human(att):
            self.msg(f"¡Lo agarraste de costado! {p['name']} sin que lo viera venir", col, 1.8)
        elif side and self.is_human(dfn):
            self.msg("¡Te sacó de ángulo! Gira hacia él antes de soltar las manos", col, 1.8)
        elif p['power'] and dmg >= 9:
            self.msg(f"¡{att.short} conecta un {p['name'].lower()} limpio!", col)
        elif doubled:
            self.float_text("¡AL HÍGADO!", hx, hy - 10, C_GOLD)
            self.msg(f"¡Gancho al hígado! {dfn.short} se dobla de dolor", col, 2.0)
        elif not head:
            self.msg(f"{att.short} trabaja al cuerpo — le roba el aire", col, 1.6)
        if head:
            self.check_eye(att, dfn, hs, hx, hy)
            if self.phase == 'over':
                return
        if dfn.health <= 0:
            self.start_kd(dfn, att)
        elif counter and p['power'] and dmg >= 11 and dfn.health < 35 and random.random() < 0.3:
            self.start_kd(dfn, att)

    def check_eye(self, att, dfn, hs, hx, hy):
        ei = 0 if hs < 0 else 1
        lado = "izquierdo" if hs < 0 else "derecho"
        if dfn.eye[ei] >= EYE_DOCTOR:
            self.float_text("¡MÉDICO!", hx, hy - 16, C_WARN)
            self.finish(f'TKO (el médico detiene: ojo {lado} cerrado)', att, dfn)
            return
        if eye_swell(dfn, hs) > 0.5 and not dfn.eye_warned[ei]:
            dfn.eye_warned[ei] = True
            self.float_text("¡OJO CERRÁNDOSE!", hx, hy - 16, C_WARN)
            if self.is_human(att):
                self.msg(f"¡Se le está cerrando el ojo {lado}! Pivotea hacia ese lado: no te ve venir", C_GOOD, 3.0)
            elif self.is_human(dfn):
                self.msg(f"¡Tu ojo {lado} se está cerrando! Cuida ese lado o te van a parar la pelea", C_BAD, 3.0)
            else:
                self.msg(f"¡El ojo {lado} de {dfn.short} se está cerrando!", C_WARN, 2.5)

    def start_kd(self, f, o):
        f.health = 0.0
        f.state = 'down'
        f.st = 0.0
        f.queued = None
        f.guard_on = False
        f.kd_round += 1
        f.kd_total += 1
        f.rs['kd'] += 1
        f.ts['kd'] += 1
        tko = f.kd_round >= 3
        need = 10 + 7 * f.kd_total + max(0.0, 60 - f.cap) * 0.25
        rise_at = None
        if self.ai_controls(f):
            ch = 0.97 - 0.17 * (f.kd_total - 1) - (0.15 if f.cap < 40 else 0) + 0.03 * (f.prof.chin - 8)
            if random.random() < ch:
                rise_at = random.randint(4 if f.kd_total > 1 else 2, 9)
        self.kd = dict(f=f, o=o, t=0.0, count=0, meter=0.0, need=need, rise_at=rise_at, tko=tko, rising=False)
        self.ko_src = dict(pre=list(self.rec), post=[])
        self.phase = 'kd'
        self.shake = 0.35
        self.hitstop = 0.12
        self.msg(f"¡{f.short} A LA LONA!  ¡DERRIBO!", C_WARN, 3.0)

    def update_kd(self, dt, inp):
        k = self.kd
        f, o = k['f'], k['o']
        k['t'] += dt
        if 'corner' not in k:
            cs = [(0.7, 0.7), (RING_W - 0.7, 0.7), (0.7, RING_D - 0.7), (RING_W - 0.7, RING_D - 0.7)]
            k['corner'] = max(cs, key=lambda c: math.hypot(c[0] - f.x, c[1] - f.z))
        tx, tz = k['corner'][0] - o.x, k['corner'][1] - o.z
        tn = math.hypot(tx, tz)
        o.mx, o.mz = (tx / tn, tz / tn) if tn > 0.15 else (0, 0)
        o.guard_on = False
        o.update(dt, f, self)
        f.update(dt, o, self)
        self.collide()
        if k['rising']:
            if f.st >= 0.9:
                f.state = 'idle'
                f.st = 0.0
                f.health = max(12.0, f.cap * (0.62 - 0.1 * f.kd_total))
                f.stamina = max(f.stamina, f.max_stamina * 0.5)
                f.since_hit = 0.0
                self.kd = None
                self.phase = 'fight'
                self.msg("El réferi revisa... ¡SIGUE LA PELEA!", C_WARN, 2.0)
            return
        if k['tko'] and k['t'] > 1.5:
            self.finish('TKO (3 derribos)', o, f)
            return
        if k['count'] < 10 and k['t'] >= 0.8 + (k['count'] + 1) * 1.0:
            k['count'] += 1
            self.set_banner(str(k['count']), C_WHITE, 0.9)
        if k['tko']:
            return
        if self.ai_controls(f):
            if k['rise_at'] and k['count'] >= k['rise_at']:
                self.rise(f)
        else:
            k['meter'] = max(0.0, k['meter'] - dt * 1.2)
            if k['count'] >= 1:
                for key in MASH_KEYS:
                    if inp.pressed(key):
                        k['meter'] += 1
                if k['meter'] >= k['need']:
                    self.rise(f)
        if not k['rising'] and k['count'] >= 10 and k['t'] >= 0.8 + 10 + 0.4:
            f.state = 'ko'
            self.finish('KO', o, f)

    def rise(self, f):
        self.kd['rising'] = True
        f.state = 'rise'
        f.st = 0.0
        self.banner = None
        self.msg(f"¡{f.short} SE LEVANTA!", C_WARN, 2.0)

    def collide(self):
        p, c = self.p, self.c
        MIN = 0.55
        for _ in range(3):
            dx, dz = c.x - p.x, c.z - p.z
            d = math.hypot(dx, dz)
            if d >= MIN:
                break
            if d < 1e-6:
                dx, dz, d = math.cos(p.ang), math.sin(p.ang), 1.0
            ux, uz = dx / d, dz / d
            push = (MIN - d) / 2
            p.x -= ux * push
            p.z -= uz * push
            c.x += ux * push
            c.z += uz * push
            for f in (p, c):
                f.x = clamp(f.x, RING_MIN, RING_W - RING_MIN)
                f.z = clamp(f.z, RING_MIN, RING_D - RING_MIN)

    def player_input(self, inp):
        f = self.p
        if f.state in ('down', 'ko', 'rise'):
            f.mx = f.mz = 0
            return
        mx = (1 if inp.held('d') or inp.held('right') else 0) - (1 if inp.held('a') or inp.held('left') else 0)
        mz = (1 if inp.held('s') or inp.held('down') else 0) - (1 if inp.held('w') or inp.held('up') else 0)
        f.mx, f.mz = mx, mz
        if f.state == 'foot':
            f.mx = f.mz = 0
        if inp.kitty:
            f.guard_on = inp.held(' ')
        elif inp.pressed(' '):
            f.guard_on = not f.guard_on
        for key, kind in FOOT_KEYS:
            if inp.pressed(key):
                f.request(kind, (mx, mz))
        for key, kind in PUNCH_KEYS:
            if inp.pressed(key):
                f.request(kind)
        if inp.pressed('o'):
            f.try_slip()
        if f.no_air > 0.85:
            self.msg("¡SIN AIRE! Respira: aléjate y guarda energía", C_WARN, 1.2)

    def step(self, dt, inp):
        if self.ai_p:
            self.ai_p.update(dt)
        else:
            self.player_input(inp)
        self.ai_c.update(dt)
        self.p.update(dt, self.c, self)
        if self.phase == 'fight':
            self.c.update(dt, self.p, self)
        else:
            return
        self.collide()
        self.check_clinch(dt)
        self.check_ropes()

    # ── réferi ────────────────────────────────────────────────────────────
    def update_ref(self, dt):
        r = self.ref
        p, c = self.p, self.c
        mx, mz = (p.x + c.x) / 2, (p.z + c.z) / 2
        look = (mx, mz)
        r['count'] = None
        if self.phase == 'kd' and self.kd:
            f = self.kd['f']
            tz = f.z - 0.9 if f.z > 1.3 else f.z + 0.9
            tx = f.x + (0.35 if f.x < RING_W / 2 else -0.35)
            look = (f.x, f.z)
            if self.kd['count'] >= 1 and not self.kd['rising']:
                r['count'] = (self.kd['t'] - 0.8) % 1.0
        elif self.phase == 'over' and self.result and self.result['winner']:
            w = self.result['winner']
            tx, tz = w.x + 0.55, w.z - 0.35
            look = (w.x, w.z)
        elif self.break_t > 0:
            tx, tz = mx, mz - 0.25
        else:
            d, ux, uz = p.to(c)
            px_, pz_ = -uz, ux
            best = None
            for sg in (1, -1):
                cx_, cz_ = mx + px_ * sg * 1.25, mz + pz_ * sg * 1.25
                inside = 0.45 <= cx_ <= RING_W - 0.45 and 0.45 <= cz_ <= RING_D - 0.45
                key = (not inside, cz_)          # dentro del ring y del lado del fondo
                if best is None or key < best[0]:
                    best = (key, cx_, cz_)
            tx, tz = best[1], best[2]
        tx = clamp(tx, 0.4, RING_W - 0.4)
        tz = clamp(tz, 0.4, RING_D - 0.4)
        dx, dz = tx - r['x'], tz - r['z']
        dist = math.hypot(dx, dz)
        spd = 2.6 if self.break_t > 0 or self.phase == 'kd' else 1.9
        r['moving'] = dist > 0.12
        if dist > 0.05:
            st = min(dist, spd * dt * min(1.0, dist * 2.5))
            r['x'] += dx / dist * st
            r['z'] += dz / dist * st
            r['walk'] += st * 9
        for f in (p, c):
            ex, ez = r['x'] - f.x, r['z'] - f.z
            e = math.hypot(ex, ez)
            if 1e-6 < e < 0.5:
                r['x'] += ex / e * (0.5 - e)
                r['z'] += ez / e * (0.5 - e)
        r['x'] = clamp(r['x'], 0.3, RING_W - 0.3)
        r['z'] = clamp(r['z'], 0.3, RING_D - 0.3)
        target = math.atan2(look[1] - r['z'], look[0] - r['x'])
        r['ang'] += clamp(angdiff(target, r['ang']), -6 * dt, 6 * dt)
        r['t'] += dt

    def ref_pose(self):
        r = self.ref
        over = {}
        if r.get('count') is not None:
            ph = r['count']
            up = 1.0 - min(1.0, ph / 0.35) if ph < 0.35 else 0.0
            over = {'rh': (0.35 + 0.1 * up, 1.0 + 0.85 * up, 0.25), 're': (0.15, 1.30 + 0.25 * up, 0.27)}
        elif self.break_t > 0:
            over = {'rh': (0.45, 1.30, 0.12), 'lh': (0.45, 1.30, -0.12), 're': (0.25, 1.30, 0.22),
                    'le': (0.25, 1.30, -0.22)}
        elif self.phase == 'over' and self.result and self.result['winner']:
            over = {'lh': (0.05, 2.05, -0.30), 'le': (0.0, 1.75, -0.28)}
        return person_pose(r['t'], r['walk'], r['moving'], over)

    def check_clinch(self, dt):
        p, c = self.p, self.c
        self.break_t = max(0.0, self.break_t - dt)
        d = math.hypot(p.x - c.x, p.z - c.z)
        ok = all(f.state not in ('down', 'ko', 'rise') for f in (p, c))
        if d < 0.6 and ok:
            self.clinch_t += dt
        else:
            self.clinch_t = max(0.0, self.clinch_t - dt * 2)
        if self.clinch_t > 1.8:
            self.clinch_t = 0.0
            self.break_t = 0.7
            for f in (p, c):
                f.kb = 2.4
                f.queued = None
            if self.arena:
                sx, sy, ppm = self.arena.proj(self.ref['x'], self.ref['z'])
                self.float_text("¡BREAK!", sx, sy - 2.0 * ppm, C_WHITE)
            self.msg("¡BREAK! El réferi los separa", C_WHITE, 1.5)

    def check_ropes(self):
        f = self.p
        if self.demo:
            return
        if f.ropes and not self.ropes_warned and math.hypot(f.x - self.c.x, f.z - self.c.z) < 1.6:
            self.ropes_warned = True
            where = "¡En la esquina!" if f.ropes == 2 else "¡Contra las cuerdas!"
            self.msg(f"{where} Aquí no recuperas aire y los golpes duelen más: sal pivoteando (Q)", C_WARN, 2.2)
        elif not f.ropes:
            self.ropes_warned = False

    def on_read(self, f, o, act):
        """La CPU (f) leyó el patrón de o."""
        hx, hy = self.point(f, 'head')
        if self.is_human(o):
            self.float_text("¡TE LEYÓ!", hx, hy - 12, C_WARN)
            self.reads_shown += 1
            if self.reads_shown in (1, 3) or self.reads_shown % 5 == 0:
                self.msg(f"{f.short} te está leyendo: repites lo mismo. ¡Varía golpes y ángulos!", C_WARN, 2.4)

    # ── repetición del KO ─────────────────────────────────────────────────
    def record(self):
        self.rec.append((snap_fighter(self.p), snap_fighter(self.c), dict(self.ref)))
        if self.ko_src is not None and len(self.ko_src['post']) < 50:
            self.ko_src['post'].append(self.rec[-1])

    def start_replay(self):
        src = self.ko_src
        pre = src['pre'][-75:]
        clip = pre + src['post']
        if len(clip) < 20:
            return False
        imp = min(len(clip) - 1, len(pre))
        a, b = clip[imp][0], clip[imp][1]
        self.replay = dict(clip=clip, impact=imp, t=0.0, mid=((a['x'] + b['x']) / 2, (a['z'] + b['z']) / 2),
                           flash=False)
        self.phase = 'replay'
        return True

    def update_replay(self, dt, inp):
        rp = self.replay
        i = rp['t'] * 30
        near = abs(i - rp['impact'])
        speed = 0.15 if near < 8 else (0.35 if near < 25 else 0.5)
        rp['t'] += dt * speed
        if inp.pressed('enter', ' ', 'esc') or rp['t'] * 30 >= len(rp['clip']) - 1:
            self.phase = 'over'
            self.replay = None

    # ── rounds y puntuación ──────────────────────────────────────────────
    def end_round(self):
        self.phase = 'round_end'
        self.pt = 0.0
        self.app.bell()
        for f in (self.p, self.c):
            f.mx = f.mz = 0
            f.guard_on = False
            f.queued = None
        self.ai_c.plan = []
        if self.ai_p:
            self.ai_p.plan = []
        self.set_banner("FIN DEL ROUND", C_GOLD, 2.0)
        self.msg("¡DING DING! Termina el round", C_GOLD, 2.0)

    def score_round(self):
        p, c = self.p, self.c
        pk, ck = p.kd_round, c.kd_round
        for j in range(3):
            if pk != ck:
                # quien cae pierde el round y 1 punto extra por derribo (10-8, 10-7...)
                if pk > ck:
                    a, b = max(6, 9 - (pk - ck)), 10
                else:
                    a, b = 10, max(6, 9 - (ck - pk))
            else:
                sp = p.rs['dmg'] * random.uniform(0.85, 1.15) + p.rs['landed'] * 0.6 + p.rs['planded'] * 0.4
                sc = c.rs['dmg'] * random.uniform(0.85, 1.15) + c.rs['landed'] * 0.6 + c.rs['planded'] * 0.4
                if abs(sp - sc) < 2.0 and random.random() < 0.2:
                    a, b = 10, 10
                elif sp >= sc:
                    a, b = 10, 9
                else:
                    a, b = 9, 10
            self.cards[j].append((a, b))
        self.last_rs = (dict(p.rs), dict(c.rs))

    def make_advice(self):
        p, c = self.p, self.c
        tips = []
        rs = p.rs
        pct = rs['landed'] / rs['thrown'] if rs['thrown'] else 0
        if p.max_stamina < 75 or p.stamina < 35:
            tips.append("Estás gastando mucho aire. Controla el ritmo y respira lejos de él.")
        if rs['thrown'] >= 8 and pct < 0.28:
            tips.append("Estás tirando al aire. Acorta distancia antes de soltar las manos.")
        if c.rs['landed'] > rs['landed'] + 5:
            tips.append("¡Te están conectando! Sube la guardia (ESPACIO) y esquiva con O.")
        if c.rs['blocked'] > 6:
            tips.append("Se cubre arriba: ¡ve al cuerpo con U, le bajará la guardia!")
        if c.max_stamina < 80:
            tips.append("El trabajo al cuerpo está funcionando, se está cansando. ¡Sigue!")
        if p.health < 40:
            tips.append("Estás lastimado. Amarra, muévete y sobrevive este round.")
        if rs['dmg'] > c.rs['dmg'] + 8:
            tips.append("¡Vas ganando, campeón! Mantén el jab y no te confíes.")
        if c.tired():
            tips.append("¡Está fundido! Es el momento de apretar.")
        if rs['fw'] == 0:
            tips.append("Usa los pies: pivotea con Q y suelta el gancho desde el ángulo.")
            tips.append("Fíntale con F: si muerde, entra con R y castiga.")
        if c.rs['fw'] >= 3:
            tips.append("Te está sacando de ángulo con los pies. Gira con él y pivotea tú también.")
        if not tips:
            tips.append("Jab, jab y recto. Después de esquivar, contragolpea.")
        return random.choice(tips)

    def next_round(self):
        self.round += 1
        self.clock = float(self.round_len)
        for f in (self.p, self.c):
            f.between_rounds()
        if self.corner is not None:
            co = self.corner
            apply_corner(self.p, co.chosen or co.opts[co.rec]['id'])
            apply_corner(self.c, co.c_choice)
            self.corner = None
        for ai in (self.ai_c, self.ai_p):
            if ai:
                ai.reads_round = 0
        self.reset_positions()
        self.phase = 'intro'
        self.pt = 0.0
        self.banner = None

    def decision(self):
        tp = [sum(r[0] for r in card) for card in self.cards]
        tc = [sum(r[1] for r in card) for card in self.cards]
        wp = sum(1 for j in range(3) if tp[j] > tc[j])
        wc = sum(1 for j in range(3) if tc[j] > tp[j])
        if wp >= 2:
            kind = 'unánime' if wp == 3 else ('dividida' if wc == 1 else 'mayoritaria')
            self.finish(f'Decisión {kind}', self.p, self.c)
        elif wc >= 2:
            kind = 'unánime' if wc == 3 else ('dividida' if wp == 1 else 'mayoritaria')
            self.finish(f'Decisión {kind}', self.c, self.p)
        else:
            self.finish('Empate', None, None)

    def finish(self, method, winner, loser):
        self.phase = 'over'
        self.kd = None
        self.result = dict(method=method, winner=winner, loser=loser, round=self.round,
                           time=self.round_len - self.clock)
        self.app.bell()
        for f in (self.p, self.c):
            f.mx = f.mz = 0
            f.queued = None
            f.guard_on = False
        if winner:
            winner.state = 'win'
            winner.st = 0.0
            if loser.state not in ('ko', 'down'):
                loser.state = 'lose'
                loser.st = 0.0
            elif loser.state == 'down':
                loser.state = 'ko'
        else:
            for f in (self.p, self.c):
                f.state = 'lose'
                f.st = 0.0
        if method.startswith('KO') or method.startswith('TKO'):
            self.set_banner('KO!' if method == 'KO' else 'TKO', C_RED, 99.0)
            if (method == 'KO' or method.startswith('TKO (3')) and self.ko_src:
                self.start_replay()
        elif winner is None:
            self.set_banner('EMPATE', C_GOLD, 99.0)
        else:
            self.set_banner('DECISION', C_GOLD, 99.0)

    # ── bucle ─────────────────────────────────────────────────────────────
    def tick_fx(self, dt):
        for pa in self.particles:
            pa[0] += pa[2] * dt
            pa[1] += pa[3] * dt
            pa[3] += 90 * dt
            pa[4] -= dt
        self.particles = [pa for pa in self.particles if pa[4] > 0]
        for fl in self.floats:
            fl[2] -= 9 * dt
            fl[4] -= dt
        self.floats = [fl for fl in self.floats if fl[4] > 0]
        self.msg_t -= dt
        self.shake = max(0.0, self.shake - dt)
        if self.banner:
            self.banner[2] -= dt
            if self.banner[2] <= 0:
                self.banner = None
        for f in (self.p, self.c):
            if f.stamina < 22 and f.state not in ('down', 'ko') and self.arena:
                f.sweat_t -= dt
                if f.sweat_t <= 0:
                    f.sweat_t = random.uniform(0.15, 0.45)
                    hx, hy = self.point(f, 'head')
                    self.particles.append([hx + random.uniform(-2, 2), hy - 2, random.uniform(-12, 12),
                                           -random.uniform(10, 25), 0.6, 0xA8D8FF])

    def update(self, dt, inp):
        if inp.pressed('ctrl-c'):
            return 'quit'
        if self.phase == 'replay':
            self.update_replay(dt, inp)
            self.tick_fx(dt)
            return None
        if self.phase == 'over':
            for f in (self.p, self.c):
                f.update(dt, self.c if f is self.p else self.p, self)
            self.update_ref(dt)
            self.tick_fx(dt)
            if self.career:
                if inp.pressed('enter', ' ', 'esc', 'm'):
                    return 'career'
                return None
            if inp.pressed('r'):
                return 'rematch'
            if inp.pressed('m', 'esc', 'enter'):
                return 'menu'
            if inp.pressed('q'):
                return 'quit'
            return None
        if self.paused:
            if inp.pressed('p', 'esc'):
                self.paused = False
            elif inp.pressed('q'):
                return 'menu'
            return None
        if inp.pressed('p', 'esc') and self.phase in ('fight', 'intro', 'kd', 'round_end'):
            self.paused = True
            return None
        if self.phase == 'corner':
            if self.corner.update(dt, inp) == 'done':
                self.next_round()
            return None
        if self.hitstop > 0:
            self.hitstop -= dt
            self.tick_fx(dt)
            return None
        self.pt += dt
        if self.phase == 'intro':
            first = self.round == 1
            dur = 4.2 if first else 1.8
            for f in (self.p, self.c):
                f.mx = f.mz = 0
                f.update(dt, self.c if f is self.p else self.p, self)
            if self.pt >= dur - 1.6 and (self.banner is None or not self.banner[0].startswith('ROUND')):
                self.set_banner(f"ROUND {self.round}", C_GOLD, 1.6)
                if self.pt < dur - 1.5:
                    self.app.bell()
            if self.pt >= dur or (inp.pressed('enter') and self.pt > 0.3):
                self.phase = 'fight'
                self.pt = 0.0
                self.set_banner("¡PELEA!", C_RED, 0.9)
                self.msg("¡A pelear!", C_GOLD, 1.5)
        elif self.phase == 'fight':
            self.clock -= dt
            self.step(dt, inp)
            if self.phase == 'fight' and self.clock <= 0:
                self.clock = 0.0
                self.end_round()
        elif self.phase == 'kd':
            self.update_kd(dt, inp)
        elif self.phase == 'round_end':
            for f in (self.p, self.c):
                f.mx = f.mz = 0
                f.update(dt, self.c if f is self.p else self.p, self)
            if self.pt >= 2.2:
                self.score_round()
                if self.round >= self.rounds:
                    self.decision()
                else:
                    self.advice = self.make_advice()
                    self.corner = Corner(self)
                    self.phase = 'corner'
                    self.banner = None
        if self.phase in ('intro', 'fight', 'kd', 'round_end'):
            self.update_ref(dt)
        if self.phase in ('fight', 'kd'):
            self.record()
        self.tick_fx(dt)
        return None
