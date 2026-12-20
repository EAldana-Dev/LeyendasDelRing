"""La CPU: decide qué hacer según su estilo y aprende los patrones del rival.
"""

import math
import random

from .config import RING_D, RING_W
from .data import FOOTWORK, PUNCHES, STYLES
from .damage import blind


def weighted_choice(opts, weights):
    tot = sum(weights.get(o, 1.0) for o in opts)
    r = random.random() * tot
    for o in opts:
        r -= weights.get(o, 1.0)
        if r <= 0:
            return o
    return opts[-1]


class AI:
    def __init__(self, me, op, diff):
        self.f = me
        self.o = op
        self.d = diff
        self.s = STYLES[me.prof.style]
        self.think = 0.5
        self.break_dirty = None        # en este break, ¿le pega a la mala? (se decide una vez por break)
        self.plan = []
        self.seen = -1
        self.seen_fw = -1
        self.guard_hold = 0.0
        self.retreat = 0.0
        self.circle = 0.0
        self.circle_dir = 1
        self.mx = 0.0
        self.mz = 0.0
        # lectura de patrones del rival: qué suele hacer después de cada acción
        self.hist = []
        self.trans = {}
        self.last_pid = op.punch_id
        self.last_fid = op.fw_id
        self.reads = 0
        self.reads_round = 0
        self.frozen = False          # entrenamiento: costal, no hace nada
        self.allowed = None          # golpes permitidos (None = todos)

    def observe(self):
        """Registra la acción nueva del rival; devuelve (acción, confianza si la vi venir)."""
        o = self.o
        act = None
        if o.punch_id != self.last_pid:
            self.last_pid = o.punch_id
            act = o.cur
        if o.fw_id != self.last_fid:
            self.last_fid = o.fw_id
            if o.fw:                 # (al cambiar de round se borra el movimiento en curso)
                act = o.fw + ('+' if o.fw_th > 0 else ('-' if o.fw_th < 0 else ''))
        if not act:
            return None, 0.0
        conf = 0.0
        if self.hist:
            prev = self.hist[-1]
            nxt = self.trans.get(prev)
            if nxt:
                tot = sum(nxt.values())
                best = max(nxt, key=nxt.get)
                if tot >= 4 and best == act:
                    conf = nxt[best] / tot
            row = self.trans.setdefault(prev, {})
            row[act] = row.get(act, 0) + 1
        # repetir lo mismo una y otra vez también se lee
        if len(self.hist) >= 3 and all(h == act for h in self.hist[-3:]):
            conf = max(conf, 0.75)
        self.hist = (self.hist + [act])[-40:]
        if 'tempo' in o.mods:
            conf *= 0.5                # cambia el ritmo: cuesta leerlo
        return act, (conf if conf >= 0.45 else 0.0)

    def on_read(self, act, conf):
        f, o, d = self.f, self.o, self.d
        if random.random() > conf * d['read']:
            return
        hit = False
        if act in PUNCHES and o.state == 'punch' and o.phase == 'startup':
            self.seen = o.punch_id
            if f.state == 'idle':
                # sabía lo que venía: lo esquiva y le responde
                if PUNCHES[act]['target'] == 'head' and f.stamina > 8 and random.random() < 0.8:
                    f.try_slip()
                    self.plan = [random.choice(['cross', 'hook', 'upper'])]
                elif PUNCHES[act]['target'] == 'head':
                    f.guard_on = True
                    self.guard_hold = 0.5
                else:
                    f.request('stepback')
                    self.plan = ['stepin', 'cross']
                hit = True
        elif act[:-1] in ('pivot', 'dpivot') or act in ('pivot', 'dpivot'):
            f.lost_t *= 0.25           # sabía que ibas a pivotear para ese lado
            self.circle_dir = 1 if act.endswith('+') else -1
            hit = True
        elif act == 'feint':
            self.seen_fw = o.fw_id     # no muerde la finta
            hit = True
        if hit:
            self.reads += 1
            self.reads_round += 1
            if f.match is not None and hasattr(f.match, 'on_read'):
                f.match.on_read(f, o, act)

    def react_head(self):
        f, s = self.f, self.s
        if f.state == 'idle' and f.stamina > 12 and random.random() < s['slip']:
            f.try_slip()
            if random.random() < s['counter']:
                self.plan = [random.choice(['cross', 'hook', 'upper'])]
        elif f.state == 'idle' and f.stamina > 15 and random.random() < s['feet'].get('pivot', 0) * 0.10:
            f.request('pivot', 0)                      # se zafa pivoteando
            self.plan = ['hook'] if random.random() < s['counter'] else []
        elif f.state == 'idle' and f.stamina > 15 and random.random() < s['feet'].get('stepback', 0) * 0.15:
            f.request('stepback')
            self.plan = ['stepin', 'cross'] if random.random() < s['counter'] else []
        else:
            f.guard_on = True
            self.guard_hold = 0.55

    def may_punch(self, k):
        """¿Puede tirar este golpe ahora? (entrenamiento y break del réferi)"""
        if self.allowed is not None and k not in self.allowed:
            return False
        m = self.f.match
        if m is not None and getattr(m, 'break_t', 0) > 0:
            if self.break_dirty is None:
                self.break_dirty = random.random() < self.s['dirty'] * (0.3 if self.f.fouls else 1.0)
            return self.break_dirty        # respeta el break... casi siempre
        self.break_dirty = None
        return True

    def update(self, dt):
        f, o, s, d = self.f, self.o, self.s, self.d
        if self.frozen:
            f.mx = f.mz = 0
            f.guard_on = False
            self.plan = []
            return
        if f.state in ('down', 'rise', 'ko', 'win', 'lose', 'clinch', 'hurt'):
            f.mx = f.mz = 0
            self.plan = []
            return
        m = f.match
        if (m is not None and hasattr(m, 'sw_available') and f.health < 20 and m.sw_available(f)
                and random.random() < dt * 0.9):
            m.second_wind(f)
        self.guard_hold -= dt
        self.retreat -= dt
        self.circle -= dt
        dist, ux, uz = f.to(o)
        act, conf = self.observe()
        if act and conf > 0:
            self.on_read(act, conf)
        lost = f.lost_t > 0          # me sacaron de ángulo con un pivote
        if not lost and o.state == 'punch' and o.phase == 'startup' and o.punch_id != self.seen:
            self.seen = o.punch_id
            p = PUNCHES[o.cur]
            if o.in_reach(f, o.cur, 0.1, 0.15 * o.angle() + 0.1):
                bl = blind(f, f.hit_side(o, o.cur))      # por el lado del ojo cerrado (o con sangre) no lo ve
                if random.random() < d['react'] * (0.55 + 0.05 * f.prof.defense) * (1 - 0.6 * bl):
                    if p['target'] == 'head':
                        self.react_head()
                    elif f.state == 'idle' and random.random() < 0.4:
                        f.request('stepback')
                    else:
                        self.retreat = 0.4
        # las fintas se ven como un golpe real... salvo que la lea
        if not lost and o.state == 'foot' and o.fw == 'feint' and o.fw_id != self.seen_fw:
            self.seen_fw = o.fw_id
            if o.in_reach(f, 'cross', 0.2, 0.1):
                reads = random.random() < 0.03 * f.prof.defense * (0.5 + d['react'])
                bite = 0.15 + (0.15 if 'feint' in o.mods else 0.0)
                if not reads and random.random() < d['react'] * (0.55 + 0.05 * f.prof.defense) + bite:
                    f.reacted_fw = o.fw_id
                    self.react_head()
        if (not lost and o.state == 'punch' and o.phase == 'recovery' and not self.plan
                and f.aim_off(o) < 0.4 and random.random() < d['react'] * s['counter'] * dt * 8):
            opts = [k for k in ('cross', 'hook', 'upper', 'jab') if f.in_reach(o, k, -0.02)]
            if opts:
                self.plan = [opts[0]]
        self.think -= dt
        if self.think <= 0:
            self.think = d['think'] * random.uniform(0.7, 1.4)
            self.decide(dist, ux, uz)
        if self.plan:
            if f.state == 'idle':
                k = self.plan.pop(0)
                if k in PUNCHES and not self.may_punch(k):
                    pass
                elif k in FOOTWORK:
                    f.request(k, self.circle_dir if k in ('pivot', 'dpivot') else 0)
                elif f.in_reach(o, k, 0.05, 0.15 * f.angle()):
                    f.guard_on = False
                    f.request(k)
                elif PUNCHES[k]['cone'] < f.aim_off(o) < 1.3:
                    self.plan.insert(0, k)       # aún girando hacia el rival: espera
                    if len(self.plan) > 4:
                        self.plan = []
            elif f.state == 'punch' and f.phase == 'recovery' and not f.queued and self.plan[0] in PUNCHES:
                k = self.plan.pop(0)
                if f.in_reach(o, k, 0.05, 0.1) and self.may_punch(k):
                    f.request(k)
        if f.state == 'foot':
            f.mx = f.mz = 0
        else:
            k = 0.35 if lost else 1.0
            f.mx = self.mx * k
            f.mz = self.mz * k

    def eye_side_dir(self):
        """Sentido del pivote que me lleva al lado del ojo más cerrado del rival (0 si no hay)."""
        f, o = self.f, self.o
        sl, sr = blind(o, -1), blind(o, 1)
        if max(sl, sr) < 0.2 or random.random() > 0.4 + 0.6 * self.d['read']:
            return 0
        side = 1 if sr > sl else -1
        rx, rz = -math.sin(o.ang) * side, math.cos(o.ang) * side     # su lado ciego
        tx, tz = -(f.z - o.z), f.x - o.x
        return 1 if tx * rx + tz * rz >= 0 else -1

    def corner_choice(self, opts):
        """La esquina de la CPU elige según lo que más necesita."""
        return max(opts, key=lambda o: o['score'] + random.uniform(0, 0.3))['id']

    def decide(self, dist, ux, uz):
        f, o, s, d = self.f, self.o, self.s, self.d
        tired = f.stamina < 28 or f.health < 25
        hurt = o.health < 30 or o.state == 'stagger' or o.stamina < 15
        want = s['dist'] + (0.45 if tired else 0.0) - (0.12 if hurt else 0.0)
        if self.retreat > 0:
            want = 1.7
        err = dist - want
        radial = 1 if err > 0.08 else (-1 if err < -0.10 else 0)
        px, pz = -uz, ux                         # perpendicular: rodear al rival
        # ¿contra las cuerdas o en una esquina?
        m = 0.75
        wx = (1 if f.x < m else 0) - (1 if f.x > RING_W - m else 0)
        wz = (1 if f.z < m else 0) - (1 if f.z > RING_D - m else 0)
        trapped = (wx or wz) and (radial < 0 or self.retreat > 0 or tired)
        if trapped and self.circle <= 0:
            # sale rodeando hacia el centro (y a veces con un pivote)
            self.circle = 0.7
            cx, cz = RING_W / 2 - f.x, RING_D / 2 - f.z
            self.circle_dir = 1 if px * cx + pz * cz >= 0 else -1
            if f.state == 'idle' and f.stamina > 15 and dist < 1.6 and random.random() < 0.45 + 0.1 * (wx != 0 and wz != 0):
                f.request('pivot', self.circle_dir)
        lat = 0.0
        if self.circle > 0:
            lat = self.circle_dir
        elif random.random() < s['circle'] * 0.18 and not hurt:
            self.circle = random.uniform(0.3, 0.7)
            self.circle_dir = random.choice((-1, 1))
            lat = self.circle_dir
        elif abs(uz) > 0.72 and not trapped:
            # alineados con la cámara (uno tapa al otro): rodea para abrir la vista
            lat = (1 if ux * uz > 0 else -1) if abs(ux) > 0.05 else self.circle_dir
            lat *= 0.7
        if radial > 0:
            # los presionadores cortan el ring: caminan hacia el lado del rival que da al centro
            cut = 0.45 if s['circle'] < 0.3 else 0.0
            cx, cz = RING_W / 2 - o.x, RING_D / 2 - o.z
            cn = math.hypot(cx, cz)
            if cut and cn > 0.6:
                tx = o.x + cx / cn * min(0.7, dist * 0.35) * cut * 2 - f.x
                tz = o.z + cz / cn * min(0.7, dist * 0.35) * cut * 2 - f.z
                tn = math.hypot(tx, tz) or 1.0
                mx, mz = tx / tn, tz / tn
            else:
                mx, mz = ux, uz
        else:
            mx, mz = ux * radial, uz * radial
        mx += px * lat * (0.9 if radial == 0 else 0.6)
        mz += pz * lat * (0.9 if radial == 0 else 0.6)
        # empujón suave para no pegarse a las cuerdas
        mx += wx * 0.6 * (1 if radial <= 0 else 0.3)
        mz += wz * 0.6 * (1 if radial <= 0 else 0.3)
        n = math.hypot(mx, mz)
        if n > 1:
            mx, mz = mx / n, mz / n
        self.mx, self.mz = mx, mz
        if f.lost_t > 0:
            return
        # lastimado o sin aire: amarra para respirar (sin pasarse, que es falta)
        m = f.match
        if (m is not None and hasattr(m, 'try_clinch') and f.state == 'idle' and dist < 0.95
                and (f.health < 30 or f.stamina < 14 or o.sw_t > 0)
                and (f.clinches_round < 2 or (f.health < 15 and f.fouls == 0))   # con faltas encima, no se arriesga
                and random.random() < 0.10 * s['clinch'] * (0.6 + d['react'])):
            if m.try_clinch(f):
                return
        if self.guard_hold <= 0:
            f.guard_on = random.random() < min(0.95, s['guard'] + (0.3 if tired else 0) - (0.2 if hurt else 0))
        aggr = s['aggr'] * d['aggr'] * (1.5 if hurt else 1.0) * (0.35 if tired else 1.0) * 0.45
        # si el rival quedó de costado (lo pivotearon o se descuidó), ¡a castigar!
        if o.aim_off(f) > 0.6 and dist < 1.3:
            aggr *= 2.2
        if not self.plan and f.state == 'idle' and f.stamina > 10 and f.aim_off(o) < 0.5:
            # ¿abrir con juego de pies? (entrada desde lejos, pivote/finta en corto)
            feet = None
            if f.stamina > 30 and random.random() < s['fwp'] * d['aggr'] * 0.45:
                fo = [k for k, w in s['feet'].items() if k != 'stepback'
                      and (k != 'stepin' or 0.75 < dist < 1.45)
                      and (k not in ('pivot', 'dpivot') or dist < 1.1)]
                if fo:
                    feet = weighted_choice(fo, s['feet'])
            eff = dist - (FOOTWORK[feet]['dx'] if feet else 0.0)
            opts = [k for k in PUNCHES if eff <= f.max_range(k) - 0.04
                    and (self.allowed is None or k in self.allowed)]
            if opts and (feet or random.random() < aggr):
                n = random.randint(*s['combo'])
                if f.stamina < 35:
                    n = 1
                if feet in ('pivot', 'dpivot'):
                    self.circle_dir = self.eye_side_dir() or random.choice((-1, 1))
                    # desde el ángulo, ganchos y uppercuts
                    opts = [k for k in opts if k != 'jab'] or opts
                plan = [weighted_choice(opts, s['mix']) for _ in range(n)]
                if feet:
                    plan = [feet] + plan
                    if feet == 'feint' and random.random() < 0.35:
                        plan = ['feint', 'pivot'] + plan[1:]     # finta + pivote + golpe
                self.plan = plan
