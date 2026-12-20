"""Estado y física de un boxeador en pelea: golpes, juego de pies, aire, daño.
"""

import math
import random

from .config import RING_D, RING_MIN, RING_W
from .util import angdiff, clamp
from .data import FOOTWORK, PUNCHES
from .damage import blind
from .planes import cost_mult as plan_cost


def new_stats():
    return {'thrown': 0, 'landed': 0, 'pthrown': 0, 'planded': 0, 'dmg': 0.0, 'kd': 0, 'blocked': 0,
            'fw': 0, 'fouls': 0}


class Fighter:
    def __init__(self, prof, corner, x, z, cpu=False):
        self.prof = prof
        self.corner = corner
        self.cpu = cpu
        self.x, self.z = x, z
        self.ang = 0.0 if corner == 'red' else math.pi   # hacia dónde mira (rad, plano del ring)
        self.lock_ang = None                               # orientación fija (pantalla de selección)
        self.reach = prof.reach
        self.speed_mult = 1.25 - 0.035 * prof.speed
        self.move_speed = 1.45 + 0.09 * prof.speed
        self.power_mult = 0.62 + 0.058 * prof.power
        self.chin_mult = 1.35 - 0.05 * prof.chin
        self.cost_mult = 1.30 - 0.04 * prof.stamina
        self.regen_mult = 0.62 + 0.055 * prof.stamina
        self.dmg_mult = 1.0
        self.ts = new_stats()
        self.kd_total = 0
        self.health = 100.0
        self.cap = 100.0
        self.stamina = 100.0
        self.max_stamina = 100.0
        self.face_dmg = 0.0
        self.eye = [0.0, 0.0]          # daño en ojo izquierdo / derecho
        self.eye_warned = [False, False]
        self.body_dmg = 0.0
        self.liver = 0.0               # abdomen derecho (hígado)
        self.ribs = 0.0                # abdomen izquierdo (costillas / bazo)
        self.cut = [0.0, 0.0]          # cortes en la ceja izquierda / derecha (gravedad)
        self.bleeding = [False, False]
        self.cut_src = [None, None]    # 'punch' o 'headbutt' (cambia el resultado si el médico para)
        self.fouls = 0                 # faltas en la pelea (advertencia, -1, -1, descalificación)
        self.deducted = 0              # puntos descontados en total
        self.sw_used = False           # segundo aire (una vez por pelea)
        self.sw_t = 0.0                # segundos que le quedan de segundo aire
        self.clinch_role = None        # 'holder' (amarra) o 'held' (amarrado)
        self.clinch_cd = 0.0
        self.mods = {}                 # plan de la esquina para este round
        self.drink = 0.0
        self.punch_id = 0
        self.fw_id = 0
        self.opp = None
        self.match = None
        self.reset_round_state()

    def reset_round_state(self):
        self.state = 'idle'
        self.st = 0.0
        self.sdur = 0.0
        self.cur = None
        self.phase = None
        self.pt = 0.0
        self.durs = (0.1, 0.1, 0.1)
        self.weak = False
        self.queued = None
        self.queued_t = 0.0
        self.queued_dir = 0
        self.guard_on = False
        self.guard_amt = 0.0
        self.mx = self.mz = 0
        self.vx = self.vz = 0.0
        self.kb = 0.0
        self.walk = 0.0
        self.anim = random.random() * 10
        self.hit_kind = 'head'
        self.counter_t = 0.0
        self.since_hit = 10.0
        self.vis_R = self.reach
        self.kd_round = 0
        self.rs = new_stats()
        self.no_air = 0.0
        self.sweat_t = 0.0
        # juego de pies
        self.fw = None            # movimiento de pies en curso
        self.fw_dx = 0.0
        self.fw_th = 0.0          # giro alrededor del rival durante un pivote (rad)
        self.slip_side = 1
        self.chain = []           # cadena de movimientos de pies encadenados
        self.chain_t = 0.0        # ventana para encadenar otro movimiento o golpear
        self.feint_bit = False    # el rival mordió la finta
        self.feint_snap = None
        self.reacted_fw = -1      # id de la finta rival a la que reaccioné
        self.lost_t = 0.0         # desorientado por un pivote del rival
        self.pbonus = None        # bonus activo de la cadena de pies para los golpes
        self.bonus_t = 0.0
        self.ropes = 0            # 0 centro, 1 cuerdas, 2 esquina
        self.ropes_t = 0.0        # tiempo acorralado en este round
        self.clinches_round = 0   # amarres pedidos en este round (demasiados es falta)
        self.hurt_flag = False    # ya se avisó que está lastimado en este round

    @property
    def short(self):
        return self.prof.short

    def add(self, key, n=1):
        self.rs[key] += n
        self.ts[key] += n

    def max_range(self, kind):
        p = PUNCHES[kind]
        return p['base'] + p['k'] * self.reach + 0.22

    def fatigue(self):
        return 1.0 if self.stamina >= 30 else 0.55 + 0.45 * self.stamina / 30

    def is_guarding(self):
        if self.state == 'foot':
            return self.guard_on and self.fw in ('pivot', 'dpivot', 'stepback')
        return self.guard_on and self.state in ('idle', 'block')

    def tired(self):
        return self.stamina < 25

    # ── geometría ─────────────────────────────────────────────────────────
    def side_of(self, o):
        """Ángulo (rad) en que veo a o: >0 a mi derecha, <0 a mi izquierda."""
        return angdiff(math.atan2(o.z - self.z, o.x - self.x), self.ang)

    def hit_side(self, att, kind):
        """Qué lado de mi cara recibe el golpe de att: -1 izquierdo, +1 derecho."""
        a = self.side_of(att)
        if abs(a) > 0.25:
            return 1 if a > 0 else -1
        # de frente: la mano adelantada (izquierda) del rival cae en mi lado derecho
        return 1 if PUNCHES[kind]['arm'] == 'lead' else -1

    def to(self, o):
        """(distancia, ux, uz) hacia el rival."""
        dx, dz = o.x - self.x, o.z - self.z
        d = math.hypot(dx, dz)
        if d < 1e-6:
            return 0.0, math.cos(self.ang), math.sin(self.ang)
        return d, dx / d, dz / d

    def aim_off(self, o):
        """Cuánto está desviado el rival de mi línea de frente (rad, 0 = justo enfrente)."""
        a = math.atan2(o.z - self.z, o.x - self.x)
        return abs(angdiff(a, self.ang))

    def in_reach(self, o, kind, margin=0.0, cone_extra=0.0):
        p = PUNCHES[kind]
        d = math.hypot(o.x - self.x, o.z - self.z)
        return d <= self.max_range(kind) + margin and self.aim_off(o) <= p['cone'] + cone_extra

    def arc_sign(self, dirv):
        """Sentido del pivote alrededor del rival (+1 antihorario). dirv: ±1 o vector (mx, mz)."""
        o = self.opp
        if o is None:
            return 1
        tx, tz = -(self.z - o.z), self.x - o.x
        if isinstance(dirv, tuple):
            n = math.hypot(*dirv) * math.hypot(tx, tz)
            if n > 1e-6:
                dp = (tx * dirv[0] + tz * dirv[1]) / n
                if abs(dp) > 0.25:
                    return 1 if dp > 0 else -1
        elif dirv:
            return 1 if dirv > 0 else -1
        # sin dirección: hacia el centro del ring (salir de las cuerdas)
        cx, cz = RING_W / 2 - self.x, RING_D / 2 - self.z
        return 1 if tx * cx + tz * cz >= 0 else -1

    def arc_dest(self, o, th, dx):
        rx, rz = self.x - o.x, self.z - o.z
        r = math.hypot(rx, rz) or 1e-6
        c, s_ = math.cos(th), math.sin(th)
        nr = max(0.5, r - dx)
        return o.x + (rx * c - rz * s_) * nr / r, o.z + (rx * s_ + rz * c) * nr / r

    def angle(self):
        """Ángulo extra (por pivotes) del golpe en curso o de la cadena lista para golpear."""
        if self.state == 'punch':
            return self.pbonus['angle'] if (self.pbonus and self.bonus_t > 0) else 0
        if self.chain and (self.chain_t > 0 or self.state == 'foot'):
            return min(3, sum(FOOTWORK[k].get('angle', 0) for k in self.chain))
        return 0

    # ── acciones ──────────────────────────────────────────────────────────
    def request(self, kind, dirv=0):
        """Golpe o movimiento de pies; si estoy ocupado, se encola."""
        if self.state == 'idle':
            return self.start(kind, dirv)
        if self.state in ('punch', 'block', 'hit', 'foot'):
            self.queued = kind
            self.queued_dir = dirv
            self.queued_t = 0.40
        return False

    request_punch = request

    def start(self, kind, dirv=0):
        if kind in FOOTWORK:
            return self.start_foot(kind, dirv)
        return self.start_punch(kind)

    def start_punch(self, kind):
        p = PUNCHES[kind]
        cost = p['cost'] * self.cost_mult * plan_cost(self, kind)
        # cuántos golpes lleva seguidos (para el plan de combinaciones)
        self.combo_n = getattr(self, 'combo_n', 0) + 1 if self.anim - getattr(self, 'combo_t', -9.0) < 0.9 else 1
        self.combo_t = self.anim
        skill = getattr(self.prof, 'skill', None)
        if skill is not None:
            cost *= 1.15 - 0.05 * skill.get(kind, 0.0)        # técnica del golpe (modo promesa)
        o = self.opp
        if o is not None and o.ropes and math.hypot(o.x - self.x, o.z - self.z) < 1.4:
            cost *= 1.2           # acorralar cansa: hay que rematar
        if self.stamina < 3:
            self.no_air = 0.9
            return False
        self.weak = self.stamina < cost
        self.stamina = max(0.0, self.stamina - cost)
        sm = self.speed_mult * (1.35 if self.stamina < 25 else 1.0)
        self.durs = (p['s'] * sm, p['a'], p['r'] * sm)
        self.state = 'punch'
        self.cur = kind
        self.phase = 'startup'
        self.pt = 0.0
        self.punch_id += 1
        self.queued = None
        self.add('thrown')
        if p['power']:
            self.add('pthrown')
        # el primer golpe tras una cadena de pies se lleva el bonus
        # (y los golpes del mismo combo durante 0.7 s)
        if self.chain and self.chain_t > 0:
            self.pbonus = self.chain_bonus()
            self.bonus_t = 0.5
            self.chain = []
            self.chain_t = 0.0
            self.feint_bit = False
        return True

    def start_foot(self, kind, dirv=0):
        F = FOOTWORK[kind]
        cost = F['cost'] * self.cost_mult * plan_cost(self, kind)
        if self.stamina < cost:
            self.no_air = 0.9
            return False
        self.stamina -= cost
        if self.chain_t <= 0:
            self.chain = []
            self.feint_bit = False
        self.chain = (self.chain + [kind])[-3:]
        self.chain_t = 0.0
        self.state = 'foot'
        self.fw = kind
        self.fw_id += 1
        self.st = 0.0
        self.sdur = F['dur'] * (0.88 + 0.025 * (10 - self.prof.speed))
        self.queued = None
        self.fw_dx = F['dx']
        self.fw_th = 0.0
        o = self.opp
        if F.get('deg') and o is not None:
            r = max(0.5, math.hypot(self.x - o.x, self.z - o.z))
            th = min(math.radians(F['deg']), F['arc'] / r)
            d = self.arc_sign(dirv)
            nx, nz = self.arc_dest(o, d * th, F['dx'])
            if not (0.4 <= nx <= RING_W - 0.4 and 0.35 <= nz <= RING_D - 0.35):
                d = -d          # contra las cuerdas: pivotea hacia el otro lado
            self.fw_th = d * th
        if o is not None:
            if kind == 'feint':
                self.feint_snap = (o.guard_on, o.punch_id)
            if F.get('lost'):
                o.lost_t = max(o.lost_t, F['lost'])
        if self.match is not None:
            self.match.on_foot(self)
        return True

    def chain_bonus(self):
        ch = self.chain
        angle = min(3, sum(FOOTWORK[k].get('angle', 0) for k in ch))
        entry = 'stepin' in ch
        open_ = self.feint_bit
        variety = len(set(ch))
        mult = (1 + 0.12 * angle) * (1.10 if entry else 1.0) * (1.25 if open_ else 1.0) * (1 + 0.10 * (variety - 1))
        tags = []
        if angle:
            tags.append('ÁNGULO')
        if open_:
            tags.append('ABIERTO')
        if entry:
            tags.append('ENTRADA')
        return dict(angle=angle, open=open_, mult=mult, tags=tags, shown=False,
                    names=[FOOTWORK[k]['name'] for k in ch], n=len(ch))

    def try_slip(self):
        if self.state != 'idle':
            return False
        if self.stamina < 5:
            self.no_air = 0.9
            return False
        self.stamina -= 5 * self.cost_mult * plan_cost(self, 'slip')
        self.slip_side = random.choice((-1, 1))
        self.state = 'slip'
        self.st = 0.0
        self.sdur = 0.40 * (0.85 + 0.02 * (10 - self.prof.speed))
        return True

    # ── actualización ─────────────────────────────────────────────────────
    def update(self, dt, opp, match):
        self.opp = opp
        self.match = match
        self.anim += dt
        self.since_hit += dt
        self.counter_t = max(0.0, self.counter_t - dt)
        self.no_air = max(0.0, self.no_air - dt)
        self.lost_t = max(0.0, self.lost_t - dt)
        self.bonus_t = max(0.0, self.bonus_t - dt)
        self.sw_t = max(0.0, self.sw_t - dt)
        self.clinch_cd = max(0.0, self.clinch_cd - dt)
        if self.state != 'foot' and self.chain_t > 0:
            self.chain_t -= dt
            if self.chain_t <= 0:
                self.chain = []
                self.feint_bit = False
        if self.queued:
            self.queued_t -= dt
            if self.queued_t <= 0:
                self.queued = None
        st = self.state
        if st == 'punch':
            self.pt += dt
            s, a, r = self.durs
            if self.phase == 'startup' and self.pt >= s:
                self.phase = 'active'
                self.pt -= s
                match.resolve(self, opp)
            if self.state == 'punch' and self.phase == 'active' and self.pt >= a:
                self.phase = 'recovery'
                self.pt -= a
            if self.state == 'punch' and self.phase == 'recovery':
                if self.queued and self.pt >= r * 0.45:
                    k = self.queued
                    self.queued = None
                    self.state = 'idle'
                    self.start(k, self.queued_dir)
                elif self.pt >= r:
                    self.state = 'idle'
        elif st == 'foot':
            prev = self.st
            self.st += dt
            T = self.sdur
            a0 = min(1.0, prev / T)
            a1 = min(1.0, self.st / T)
            d = (math.cos(math.pi * a0) - math.cos(math.pi * a1)) / 2
            if self.fw_th:
                # el pivote es explosivo al inicio: te saca de la línea del golpe enseguida
                d = (1 - (1 - a1) ** 2) - (1 - (1 - a0) ** 2)
                # pivote: gira alrededor del rival (y se acerca fw_dx)
                self.x, self.z = self.arc_dest(opp, self.fw_th * d, self.fw_dx * d)
            else:
                _, ux, uz = self.to(opp)
                self.x += ux * self.fw_dx * d
                self.z += uz * self.fw_dx * d
            if self.fw == 'feint' and not self.feint_bit and self.feint_snap:
                g0, pid0 = self.feint_snap
                if (opp.reacted_fw == self.fw_id or opp.state == 'slip' or opp.punch_id != pid0
                        or (opp.state == 'foot' and opp.fw == 'stepback')
                        or (not opp.cpu and opp.guard_on and not g0)):
                    self.feint_bit = True
                    match.on_feint_bit(self, opp)
            if self.st >= T:
                self.state = 'idle'
                self.chain_t = 0.9
        elif st in ('hit', 'block', 'stagger', 'slip', 'clinch_miss', 'hurt'):
            self.st += dt
            if self.st >= self.sdur:
                self.state = 'idle'
        elif st in ('down', 'rise', 'ko', 'win', 'lose', 'clinch'):
            self.st += dt
        if self.state == 'idle' and self.queued:
            k = self.queued
            self.queued = None
            self.start(k, self.queued_dir)
        if self.state == 'punch' and self.cur:
            p = PUNCHES[self.cur]
            dist = math.hypot(opp.x - self.x, opp.z - self.z)
            if self.aim_off(opp) < p['cone'] + 0.15 * self.angle() + 0.1 and opp.state not in ('down', 'ko'):
                need = (dist - (0.20 if p['target'] == 'head' else 0.14) - p['base']) / p['k']
                self.vis_R = clamp(need, 0.3, self.reach)
            else:
                self.vis_R = self.reach
        g = 1.0 if self.is_guarding() else 0.0
        self.guard_amt += (g - self.guard_amt) * min(1.0, dt * 14)
        if self.state in ('idle', 'punch', 'block'):
            spd = self.move_speed * (0.62 if self.guard_amt > 0.5 else 1.0) * (0.7 if self.tired() else 1.0)
            if self.state == 'punch':
                spd *= 0.3
            elif self.state == 'block':
                spd *= 0.2
            n = math.hypot(self.mx, self.mz)
            n = n if n > 1.0 else 1.0
            tvx = self.mx / n * spd
            tvz = self.mz / n * spd
        else:
            tvx = tvz = 0.0
        k = min(1.0, dt * 12)
        self.vx += (tvx - self.vx) * k
        self.vz += (tvz - self.vz) * k
        ca, sa = math.cos(self.ang), math.sin(self.ang)
        self.x += (self.vx - ca * self.kb) * dt
        self.z += (self.vz - sa * self.kb) * dt
        self.kb *= max(0.0, 1 - dt * 7)
        self.x = clamp(self.x, RING_MIN, RING_W - RING_MIN)
        self.z = clamp(self.z, RING_MIN, RING_D - RING_MIN)
        self.turn(dt, opp)
        m_ = 0.62
        nx = self.x < m_ or self.x > RING_W - m_
        nz = self.z < m_ or self.z > RING_D - m_
        self.ropes = 2 if (nx and nz) else (1 if (nx or nz) else 0)
        close = math.hypot(opp.x - self.x, opp.z - self.z) < 1.8
        if self.ropes and close and self.state not in ('down', 'ko', 'win', 'lose'):
            self.ropes_t += dt
        sp = math.hypot(self.vx, self.vz)
        if sp > 0.15:
            self.walk += dt * sp * 7
        if self.state in ('punch', 'foot'):
            regen = 0.0
        elif self.state == 'idle':
            regen = 5.0 if self.guard_amt > 0.5 else (6.5 if sp > 0.3 else 9.0)
            if self.ropes and close:
                regen *= (1.0, 0.55, 0.35)[self.ropes]      # acorralado no se respira
        elif self.state in ('down', 'ko'):
            regen = 4.0
        elif self.state == 'clinch':
            regen = 14.0 if self.clinch_role == 'holder' else 5.0     # amarrar es para respirar
            if self.clinch_role == 'holder':
                self.health = min(self.cap, self.health + 2.0 * dt)
        else:
            regen = 3.0
        self.stamina = min(self.max_stamina, self.stamina + regen * self.regen_mult * dt)
        if self.since_hit > 2.5 and self.state not in ('down', 'ko'):
            self.health = min(self.cap, self.health + 1.0 * dt)

    def turn(self, dt, opp):
        """Gira hacia el rival con velocidad limitada: si te pivotean, tardas en voltear."""
        if self.lock_ang is not None:
            self.ang = self.lock_ang
            return
        st = self.state
        if st in ('down', 'ko', 'rise'):
            return
        if st == 'foot' and self.fw in ('pivot', 'dpivot'):
            rate = 14.0                         # el que pivotea gira rapidísimo
        elif st == 'punch' and self.phase in ('startup', 'active'):
            rate = 1.2                          # golpe comprometido: casi no corrige
        elif st in ('hit', 'stagger'):
            rate = 1.6
        else:
            rate = 4.2 + 0.25 * self.prof.speed + 0.1 * self.prof.defense
        if 'move' in self.mods:
            rate *= 1.25
        if self.lost_t > 0:
            rate = min(rate, 1.1)
        if st in ('win', 'lose'):
            rate = 2.0
        if math.hypot(opp.x - self.x, opp.z - self.z) < 0.05:
            return
        target = math.atan2(opp.z - self.z, opp.x - self.x)
        diff = angdiff(target, self.ang)
        sw = blind(self, 1 if diff > 0 else -1)
        if sw > 0:
            rate *= 1 - 0.5 * sw          # no ve bien de ese lado: voltea más lento
        step = rate * dt
        self.ang += clamp(diff, -step, step)
        self.ang = angdiff(self.ang, 0.0)

    def between_rounds(self):
        rec = 12 + 1.2 * self.prof.chin
        self.max_stamina = max(40.0, self.max_stamina - 3)
        self.cap = min(100.0, self.cap + 6)
        self.health = min(self.cap, self.health + rec)
        self.max_stamina = min(100.0, self.max_stamina + 10)
        self.stamina = self.max_stamina
        self.face_dmg *= 0.85
        self.eye = [e * 0.88 for e in self.eye]
        self.body_dmg *= 0.85
        self.liver *= 0.85
        self.ribs *= 0.85
        self.cut = [c * 0.9 for c in self.cut]
        self.mods = {}
        self.drink = 0.0
        self.reset_round_state()


class DummyMatch:
    def resolve(self, att, dfn):
        pass

    def on_foot(self, f):
        pass

    def on_feint_bit(self, f, o):
        pass
