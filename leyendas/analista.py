"""El analista: un segundo comentarista que explica qué te está fallando (y qué te funciona).

Cada ~12 s de pelea revisa lo que pasó en ese tramo y dice lo más importante,
sin repetir el mismo consejo seguido. Solo habla de ti (el jugador).
"""

import collections

from .controls import label
from .data import PUNCHES

WINDOW = 12.0        # segundos de pelea que analiza cada vez
COOLDOWN = 45.0      # no repite el mismo consejo antes de esto
SHOW = 7.0           # segundos que se ve el consejo


class Analyst:
    def __init__(self, m):
        self.m = m
        self.t = 0.0
        self.next = 9.0
        self.cool = {}
        self.line = ''
        self.good = False
        self.line_t = 0.0
        self.reset()

    def reset(self):
        self.ev = collections.Counter()
        self.kinds = collections.Counter()        # tus golpes por tipo (lanzados)
        self.kinds_land = collections.Counter()   # tus golpes por tipo (conectados)

    # ── lo que pasa en la pelea ──
    def event(self, name, att, dfn, kind=None, head=True, counter=False, guard=False):
        p = self.m.p
        ev = self.ev
        if att is p:
            if kind:
                self.kinds[kind] += 1
            if name == 'land':
                ev['p_land'] += 1
                if kind:
                    self.kinds_land[kind] += 1
                if counter:
                    ev['p_counter'] += 1
            elif name == 'block':
                ev['p_blocked'] += 1
            else:
                ev['p_miss'] += 1
        elif dfn is p:
            if name == 'land':
                ev['r_land'] += 1
                if head:
                    ev['r_head'] += 1
                    if not guard:
                        ev['r_open'] += 1
                else:
                    ev['r_body'] += 1
                if counter:
                    ev['r_counter'] += 1
            elif name in ('miss', 'slip', 'whiff'):
                ev['c_miss'] += 1
            elif name == 'block':
                ev['p_guarded'] += 1

    def update(self, dt):
        m = self.m
        p = m.p
        self.t += dt
        self.line_t = max(0.0, self.line_t - dt)
        if p.ropes:
            self.ev['ropes_t'] += dt
        if p.stamina < 25:
            self.ev['tired_t'] += dt
        self.next -= dt
        if self.next <= 0:
            self.analyze()
            self.reset()
            self.next = WINDOW

    # ── el análisis ──
    def candidates(self):
        m = self.m
        p, c = m.p, m.c
        ev = self.ev
        opp = c.short
        thrown = sum(self.kinds.values())
        out = []                                       # (prioridad, clave, texto, ¿bueno?)
        if c.health < 35 and thrown < 6 and c.state not in ('down', 'ko'):
            out.append((95, 'rematar', f"¡{opp} está lastimado y no lo estás presionando! Ve por él ahora.", False))
        if ev['r_counter'] >= 2:
            out.append((90, 'contras', "Te están contragolpeando: después de pegar, muévete o cúbrete. "
                                       "No te quedes parado frente a él.", False))
        if ev['r_open'] >= 4:
            out.append((85, 'guardia', f"Te conectan a la cara con la guardia abajo: súbela ({label('guard')}) "
                                       "cuando no estés pegando.", False))
        if ev['ropes_t'] > 5:
            out.append((80, 'cuerdas', f"Pasas mucho tiempo en las cuerdas: sal pivoteando ({label('pivot')}) "
                                       "antes de que te encierre.", False))
        if ev['tired_t'] > 4 and thrown >= 6:
            out.append((78, 'aire', f"Te estás quedando sin aire: menos golpes al vacío. Respira, sal de distancia "
                                    f"o amarra ({label('clinch')}).", False))
        if ev['r_body'] >= 4 and ev['r_body'] > ev['r_head']:
            out.append((72, 'cuerpo', f"{opp} te está trabajando al cuerpo: la guardia alta no lo cubre. "
                                      "Cambia de distancia y contesta.", False))
        if thrown >= 8 and ev['p_land'] < 0.25 * thrown:
            pct = int(100 * ev['p_land'] / thrown)
            out.append((70, 'fallas', f"Fallas mucho ({pct}% de conectes): acércate antes de soltar o entra con "
                                      f"un paso ({label('stepin')}).", False))
        if thrown >= 7:
            kind, n = self.kinds.most_common(1)[0]
            if n >= 0.7 * thrown:
                out.append((65, 'repites', f"Estás tirando puro {PUNCHES[kind]['name'].lower()}: {opp} ya lo espera. "
                                           "Mezcla cabeza y cuerpo.", False))
        if ev['c_miss'] >= 3 and ev['p_counter'] == 0:
            out.append((60, 'castiga', f"{opp} está fallando mucho: esquiva ({label('slip')}) y castiga el error "
                                       "con un contragolpe.", False))
        if ev['p_blocked'] >= 5 and ev['p_land'] < ev['p_blocked']:
            out.append((58, 'muro', f"Le pegas a la guardia: ve al cuerpo ({label('body')}) o ábrele ángulo con un "
                                    f"pivote ({label('pivot')}).", False))
        if c.liver > 25 and not self.cool.get('higado'):
            out.append((55, 'higado', f"El cuerpo de {opp} ya resiente: un gancho al hígado ({label('body')}) "
                                      "puede doblarlo.", True))
        for kind, n in self.kinds_land.most_common(2):
            tot = self.kinds[kind]
            if n >= 3 and n >= 0.6 * tot:
                out.append((50, 'bien_' + kind, f"Tu {PUNCHES[kind]['name'].lower()} está entrando limpio "
                                                 f"({n} de {tot}). Sigue por ahí.", True))
                break
        if ev['p_counter'] >= 2:
            out.append((48, 'bien_contra', "¡Buen contragolpe! Así se castiga cada error.", True))
        if ev['p_guarded'] >= 4 and ev['r_land'] <= 1:
            out.append((40, 'bien_def', "Muy buena defensa: casi nada te entra limpio.", True))
        return out

    def analyze(self):
        for prio, key, text, good in sorted(self.candidates(), key=lambda x: -x[0]):
            last = self.cool.get(key)
            if last is not None and self.t - last < COOLDOWN:
                continue
            self.cool[key] = self.t
            self.line = text
            self.good = good
            self.line_t = SHOW
            return text
        return None
