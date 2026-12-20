"""El gimnasio de verdad: tú, el costal y tu entrenador (carrera de promesa).

Dos sesiones:

- LECCIÓN: el entrenador te enseña un golpe nuevo como una secuencia de pasos
  (teclas sueltas, dos teclas JUNTAS, ráfagas, golpes al ritmo y reflejos contra
  la manopla). Primero te dice cada tecla (MIRA Y COPIA), luego la haces DE
  MEMORIA y al final CONTRA EL RELOJ. Solo las repeticiones limpias cuentan.
- COSTAL: te canta combinaciones de lo que ya sabes; cada vez más largas y más
  rápidas mientras sostengas la racha.

Sesion es la lógica (sin pantalla, se puede probar sola); CostalScene la dibuja.
"""

import math
import random

from .config import C_BAD, C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_RED, C_WARN, C_WHITE
from .controls import ACTIONS, key, label
from .data import FOOTWORK, PUNCHES, Boxer
from .surface import Surface
from .arena import menu_bg
from .fighter import DummyMatch, Fighter
from .fighter_gfx import draw_fighter
from .util import clamp
from . import promesa as P

DIRS = {'left': "Atrás", 'right': "Adelante", 'up': "Arriba", 'down': "Abajo"}


def act_name(a):
    if a in DIRS:
        return DIRS[a]
    if a == 'guard':
        return "Guardia"
    return P.move_name(a)


def act_key(a):
    return label(a)


# ── pasos ────────────────────────────────────────────────────────────────────
def T(a, say):
    return dict(t='tap', a=a, say=say)


def CH(a, b, say):
    return dict(t='chord', a=(a, b), say=say)


def MASH(a, n, secs, say):
    return dict(t='mash', a=a, n=n, secs=secs, say=say)


def BEAT(a, say):
    return dict(t='beat', a=a, say=say)


def REACT(a, say):
    return dict(t='react', a=a, say=say)


# lo que te enseña el entrenador de cada golpe (las teclas salen de tu configuración)
TECNICAS = {
    'hook': dict(intro="Hoy aprendes el gancho. El golpe no sale del brazo: sale de la cadera.", pasos=[
        T('guard', "Guardia arriba, mentón abajo"),
        T('right', "Pie de adelante bien plantado"),
        CH('left', 'hook', "¡Gira la cadera Y suelta el gancho, las dos JUNTAS!"),
        BEAT('hook', "Otro gancho... ¡cuando el costal regrese!"),
    ]),
    'bcross': dict(intro="Recto al cuerpo: se baja con las piernas, nunca con la cintura.", pasos=[
        T('down', "Dobla las rodillas"),
        T('down', "Más abajo, espalda derecha"),
        CH('down', 'bcross', "¡Clávalo abajo sin levantarte, JUNTAS!"),
        T('up', "Sube"),
        T('guard', "Y cierra la guardia"),
    ]),
    'stepin': dict(intro="La entrada: el que entra y pega al mismo tiempo, pega doble.", pasos=[
        MASH('right', 3, 1.1, "Tres pasitos rápidos al frente"),
        CH('stepin', 'jab', "¡Entra y suelta el jab EN EL MISMO tiempo!"),
        BEAT('cross', "Remata con el recto... ¡al tiempo!"),
        T('left', "Y sal de ahí"),
    ]),
    'slip': dict(intro="Te voy a tirar con la manopla. No adivines: mírame los hombros.", manoplas=True, pasos=[
        T('guard', "Guardia arriba"),
        REACT('slip', "Cuando tire... ¡ESQUIVA!"),
        T('cross', "¡Contra con el recto!"),
        REACT('slip', "Otra vez, espera a que tire"),
        BEAT('jab', "Jab para salir... ¡al tiempo!"),
    ]),
    'stepback': dict(intro="Salir es un arte: que se le vaya el golpe al aire y lo castigas.", manoplas=True, pasos=[
        T('guard', "Guardia arriba"),
        REACT('stepback', "Cuando tire... ¡SAL de su alcance!"),
        T('right', "Vuelve a entrar"),
        CH('jab', 'cross', "¡Jab y recto JUNTOS, castígalo!"),
    ]),
    'body': dict(intro="El gancho al hígado. Primero arriba para que suba la guardia, y luego abajo.", pasos=[
        T('jab', "Jab arriba, que suba los brazos"),
        T('down', "Baja el hombro"),
        CH('down', 'body', "¡Clávalo en el hígado, JUNTAS!"),
        BEAT('hook', "Y sube con el gancho a la cabeza... ¡al tiempo!"),
    ]),
    'upper': dict(intro="El uppercut sale de las piernas. Agáchate, carga y explota hacia arriba.", pasos=[
        T('down', "Agáchate bajo su jab"),
        T('down', "Carga las piernas"),
        CH('up', 'upper', "¡Sube empujando Y suelta el uppercut, JUNTAS!"),
        BEAT('hook', "Gancho de remate... ¡al tiempo!"),
    ]),
    'bupper': dict(intro="Uppercut al plexo: corto, adentro, con todo el cuerpo.", pasos=[
        CH('down', 'guard', "Abajo y guardia cerrada, JUNTAS"),
        MASH('bupper', 3, 1.3, "¡Tres cortitos al plexo, rápido!"),
        BEAT('upper', "Y arriba al mentón... ¡al tiempo!"),
        T('left', "Sal"),
    ]),
    'feint': dict(intro="La finta: lo engañas con el hombro y le pegas por donde abre.", manoplas=True, pasos=[
        T('feint', "Amaga con el hombro"),
        T('feint', "Otra vez, que se lo crea"),
        REACT('cross', "Cuando abra la guardia... ¡MÉTELE EL RECTO!"),
        T('left', "Sal antes de que conteste"),
    ]),
    'pivot': dict(intro="El pivote: giras sobre el pie de adelante y le pegas desde donde no te ve.", pasos=[
        T('jab', "Jab para medir"),
        T('up', "Paso al costado"),
        CH('pivot', 'right', "¡Gira sobre el pie de adelante, JUNTAS!"),
        BEAT('hook', "¡Pega desde el ángulo... al tiempo!"),
    ]),
    'dpivot': dict(intro="El pivote dinámico: avanzas girando. Es lo más difícil que te voy a enseñar.", pasos=[
        T('stepin', "Entra"),
        CH('pivot', 'up', "Gira y abre el ángulo, JUNTAS"),
        CH('dpivot', 'right', "¡Y avanza girando, JUNTAS!"),
        BEAT('hook', "Gancho... ¡al tiempo!"),
        BEAT('cross', "Y recto... ¡al tiempo!"),
    ]),
}

COACH_NAMES = ["Don Chucho", "El Profe Benítez", "El Maestro Arredondo"]

PHASES = [("MIRA Y COPIA", "te dice cada tecla"), ("DE MEMORIA", "ya no te dice las teclas"),
          ("CONTRA EL RELOJ", "de memoria y rápido")]
PHASE_NEED = (2, 3)            # repeticiones limpias para pasar de fase 1→2 y 2→3
PHASE_REPS = (0.0, 0.25, 0.5)  # cuánto cuenta cada repetición limpia en cada fase

BEAT_T = 1.4                   # el costal tarda esto en regresar
BEAT_AT = 0.78                 # dónde está el «¡ahora!» en la barra (0-1)

SCOLD = {
    'wrong': ["¡No! Esa no es.", "¡Esa no te la pedí!", "¡Pon atención!", "¡Otra tecla! Concéntrate."],
    'slow': ["¡Despierta!", "¡Muy lento!", "¡Más rápido, que te duermes!"],
    'chord': ["¡Las dos JUNTAS, no una y luego la otra!", "¡Juntas! Al mismo tiempo."],
    'mash': ["¡Más rápido esas manos!", "¡Suéltalas, no las pienses!"],
    'early_beat': ["¡Te adelantaste! Espera a que regrese.", "¡Muy pronto!"],
    'late_beat': ["¡Tarde! Ya se te fue.", "¡Se te pasó el tiempo!"],
    'early': ["¡Te adelantaste! No adivines.", "¡Espera a que tire!"],
    'late': ["¡Tarde! Te conectó la manopla.", "¡Pum! Muy tarde."],
    'clock': ["¡Se acabó el tiempo! Más rápido.", "¡Lento! En la pelea no te esperan."],
}
PRAISE = ["¡Eso!", "¡Así se hace!", "¡Bien!", "¡Ahí está!", "¡Muy bien, otra!", "¡Eso es boxeo!"]


class Sesion:
    """Lógica de una sesión de costal ('bag') o de una lección ('learn').

    press(acción) por cada tecla y update(dt) cada cuadro. Deja en self.events
    lo que la pantalla tiene que animar."""

    def __init__(self, c, kind, move=None, rng=None):
        self.rng = rng or random.Random()
        self.kind = kind
        self.move = move
        self.coach = c['staff']['coach']
        self.coach_name = COACH_NAMES[self.coach - 1]
        self.known = set(c['known']) | ({move} if move else set())
        self.punches = [k for k in P.PUNCH_KEYS if k in self.known]
        self.duration = 75.0 if kind == 'learn' else 50.0
        self.t = 0.0
        self.done = False
        self.end_t = None
        self.landed = {}
        self.reps = 0.0
        self.prev_reps = c['learn'].get(move, 0.0) if move else 0.0
        self.need = P.LESSONS[move]['reps'] if move else 0
        self.cap = self.need * 0.5           # el cuerpo asimila hasta la mitad por semana: mínimo dos lecciones
        self.learned = False
        self.phase = 0
        self.clean = 0
        self.fails_row = 0
        self.hint = False
        self.mistakes = 0
        self.combos = 0
        self.streak = 0
        self.best = 0
        self.clock_k = 1.0                 # el reloj de la fase 3 se va apretando
        self.seq = []
        self.ti = 0
        self.tok = {}
        self.clock = 0.0
        self.limit = None
        self.wait = 3.0                    # pausa antes de la primera repetición
        self.events = []
        if kind == 'learn':
            self.title = f"LECCIÓN: {P.move_name(move).upper()}"
            self.manoplas = TECNICAS[move].get('manoplas', False)
            self.say = TECNICAS[move]['intro']
        else:
            self.title = "COSTAL"
            self.manoplas = False
            self.say = "Te voy a cantar combinaciones. Si me sostienes la racha, se ponen más difíciles."
        self.msg = ("", 0.0, C_WHITE)
        self.new_seq()

    # ── secuencias ──
    def new_seq(self):
        if self.kind == 'learn':
            self.seq = [dict(s) for s in TECNICAS[self.move]['pasos']]
        else:
            self.seq = self.bag_combo()
        self.limit = self.seq_limit()
        self.start_try()

    def bag_combo(self):
        rng = self.rng
        K = self.punches or ['jab']
        n = min(6, 2 + self.streak // 3 + (1 if rng.random() < 0.4 else 0))
        out = []
        while len(out) < n:
            r = rng.random()
            if r < 0.15 and len(K) >= 2:
                a, b = rng.sample(K, 2)
                out.append(CH(a, b, f"¡{act_name(a)} y {act_name(b).lower()}, JUNTOS!"))
            elif r < 0.25:
                a = rng.choice(K[:2])
                m = rng.randint(3, 5)
                out.append(MASH(a, m, 0.35 * m + 0.3, f"¡Suelta las manos! {m} de {act_name(a).lower()}"))
            elif r < 0.38:
                a = rng.choice(K)
                out.append(BEAT(a, f"{act_name(a)}... ¡cuando regrese el costal!"))
            else:
                a = rng.choice(K)
                out.append(T(a, act_name(a)))
        return out

    def seq_limit(self):
        """Tiempo para la secuencia (sin contar los pasos de ritmo y reflejos), o None si no hay reloj."""
        if self.kind == 'learn' and self.phase < 2:
            return None
        est = 0.0
        for s in self.seq:
            est += {'tap': 0.55, 'chord': 0.75}.get(s['t'], 0.0)
            if s['t'] == 'mash':
                est += s['secs'] + 0.35
        if self.kind == 'learn':
            k = self.clock_k * (1.3 + 0.1 * self.coach)
        else:
            k = max(0.65, 1.7 - 0.07 * self.streak) + 0.1 * self.coach
        return max(1.2, est * k)

    def start_try(self):
        self.ti = 0
        self.clock = 0.0
        self.start_tok()

    def start_tok(self):
        s = self.cur()
        self.tok = dict(t=0.0, first=None, ft=0.0, n=0, cue=None, fired=False)
        if s and s['t'] == 'react':
            self.tok['cue'] = self.rng.uniform(0.9, 2.6)

    def cur(self):
        return self.seq[self.ti] if 0 <= self.ti < len(self.seq) else None

    def hidden(self):
        """¿Están ocultas las teclas? (lección de memoria, salvo cuando el entrenador te repite)."""
        return self.kind == 'learn' and self.phase >= 1 and not self.hint

    def beat_pos(self):
        return self.tok['t'] / BEAT_T

    def beat_half(self):
        return 0.07 + 0.015 * self.coach + (0.03 if self.kind == 'bag' or self.phase == 0 else 0.0)

    def react_win(self):
        return (0.55 if self.phase < 2 else 0.42) + 0.05 * self.coach

    def chord_win(self):
        return 0.20 + 0.03 * self.coach + (0.10 if self.phase == 0 else 0.0)

    def idle_max(self):
        return 8.0 if (self.kind == 'learn' and self.phase == 0) else 3.5

    # ── resultado de cada paso ──
    def flash(self, txt, col, secs=1.1):
        self.msg = (txt, secs, col)

    def tok_ok(self):
        self.ti += 1
        self.events.append(('step',))
        if self.ti >= len(self.seq):
            self.seq_ok()
        else:
            self.start_tok()

    def fail(self, why):
        self.mistakes += 1
        self.fails_row += 1
        self.streak = 0
        self.events.append(('fail',))
        txt = self.rng.choice(SCOLD[why])
        self.say = txt
        self.flash(txt, C_BAD)
        self.wait = 1.2
        if self.kind == 'learn':
            if self.phase == 1 and self.fails_row >= 3:
                self.phase, self.clean, self.fails_row = 0, PHASE_NEED[0] - 1, 0
                self.say = "Vamos de nuevo desde lo básico. Mírame bien."
            elif self.phase == 2 and self.fails_row >= 2:
                self.phase, self.clean, self.fails_row = 1, PHASE_NEED[1] - 1, 0
                self.say = "Muy rápido para ti todavía. Otra vez de memoria, sin reloj."
            self.hint = self.phase == 1 and self.fails_row >= 2
            if self.hint:
                self.say = "Te lo repito una vez. Pon atención."
            self.limit = self.seq_limit()
            self.start_try()
        else:
            self.new_seq()

    def seq_ok(self):
        self.fails_row = 0
        self.events.append(('seq',))
        self.wait = 0.9
        if self.kind == 'bag':
            self.combos += 1
            self.streak += 1
            self.best = max(self.best, self.streak)
            self.say = self.rng.choice(PRAISE) + (f" ¡Racha de {self.streak}!" if self.streak >= 3 else "")
            self.flash("¡COMBO!" if self.streak < 3 else f"¡COMBO x{self.streak}!", C_GOOD)
            self.new_seq()
            return
        self.hint = False
        gained = PHASE_REPS[self.phase]
        self.reps += gained
        self.clean += 1
        self.say = self.rng.choice(PRAISE)
        if self.phase < 2 and self.clean >= PHASE_NEED[self.phase]:
            self.phase += 1
            self.clean = 0
            self.say = ("Ya lo viste. Ahora DE MEMORIA: no te voy a decir las teclas." if self.phase == 1 else
                        "Muy bien. Ahora CONTRA EL RELOJ: igual, pero rápido.")
        elif self.phase == 2:
            self.clock_k = max(0.6, self.clock_k * 0.9)
        self.flash("¡LIMPIA!" + (f"  +{gained:g}" if gained else ""), C_GOOD)
        tot = self.prev_reps + self.reps
        if not self.learned and tot >= self.need:
            self.learned = True
            self.say = f"¡Ya lo tienes! El {P.move_name(self.move).lower()} es tuyo."
            self.flash("¡LO APRENDISTE!", C_GOLD, 3.0)
            self.events.append(('learned',))
            self.end_t = self.t + 2.5
        elif self.reps >= self.cap:
            self.say = "Suficiente por hoy: el cuerpo tiene que asimilarlo. La próxima semana lo terminamos."
            self.flash("¡SESIÓN PERFECTA!", C_GOLD, 3.0)
            self.end_t = self.t + 3.0
        self.limit = self.seq_limit()
        self.start_try()

    # ── entrada ──
    def press(self, a):
        if self.done or self.wait > 0 or self.end_t is not None:
            return
        s = self.cur()
        if s is None:
            return
        tk = self.tok
        t = tk['t']
        typ = s['t']
        if typ == 'tap':
            if a != s['a']:
                return self.fail('wrong')
            self.count(a)
            return self.tok_ok()
        if typ == 'chord':
            pair = s['a']
            if a not in pair:
                return self.fail('wrong')
            if tk['first'] is None:
                tk['first'], tk['ft'] = a, t
                self.count(a)
                return None
            if a == tk['first']:
                return self.fail('chord')
            self.count(a)
            return self.tok_ok()
        if typ == 'mash':
            if a != s['a']:
                return self.fail('wrong')
            if tk['n'] == 0:
                tk['ft'] = t
            tk['n'] += 1
            self.count(a)
            if tk['n'] >= s['n']:
                return self.tok_ok()
            return None
        if typ == 'beat':
            if a != s['a']:
                return self.fail('wrong')
            d = self.beat_pos() - BEAT_AT
            if abs(d) > self.beat_half():
                return self.fail('early_beat' if d < 0 else 'late_beat')
            self.count(a)
            self.flash("¡AL TIEMPO!", C_GOOD, 0.7)
            return self.tok_ok()
        if typ == 'react':
            if tk['cue'] is not None and t < tk['cue']:
                return self.fail('early')
            if a != s['a']:
                return self.fail('wrong')
            self.count(a)
            self.flash(f"¡REFLEJO! {t - tk['cue']:.2f}s", C_GOOD, 0.8)
            return self.tok_ok()
        return None

    def count(self, a):
        if a in PUNCHES:
            self.landed[a] = self.landed.get(a, 0) + 1

    def update(self, dt):
        if self.done:
            return
        self.t += dt
        self.msg = (self.msg[0], max(0.0, self.msg[1] - dt), self.msg[2])
        if self.end_t is not None:
            if self.t >= self.end_t:
                self.done = True
            return
        if self.t >= self.duration:
            self.done = True
            self.say = "Se acabó por hoy. ¡A las regaderas!"
            return
        if self.wait > 0:
            self.wait -= dt
            return
        s = self.cur()
        if s is None:
            return
        tk = self.tok
        tk['t'] += dt
        t = tk['t']
        typ = s['t']
        if typ in ('tap', 'chord', 'mash') and self.limit is not None:
            self.clock += dt
            if self.clock > self.limit:
                return self.fail('clock')
        if typ == 'tap' and t > self.idle_max():
            return self.fail('slow')
        if typ == 'chord':
            if tk['first'] is not None and t - tk['ft'] > self.chord_win():
                return self.fail('chord')
            if tk['first'] is None and t > self.idle_max():
                return self.fail('slow')
        if typ == 'mash':
            if tk['n'] and t - tk['ft'] > s['secs']:
                return self.fail('mash')
            if not tk['n'] and t > self.idle_max():
                return self.fail('slow')
        if typ == 'beat' and self.beat_pos() - BEAT_AT > self.beat_half() + 0.05:
            return self.fail('late_beat')
        if typ == 'react':
            if not tk['fired'] and t >= tk['cue']:
                tk['fired'] = True
                self.events.append(('cue',))
            if t > tk['cue'] + self.react_win():
                return self.fail('late')
        return None

    # ── para la semana ──
    def perf(self):
        """Rendimiento de la sesión, de 0.3 a 1.6 (1 = buena sesión)."""
        if self.kind == 'learn':
            raw = self.reps / max(1.0, self.need * 0.4) - 0.03 * self.mistakes
            if self.learned or self.reps >= self.cap:
                raw = max(raw, 1.1)
        else:
            raw = (self.combos + 0.3 * self.best) / 10 - 0.02 * self.mistakes
        return clamp(raw, 0.3, 1.6)

    def grade(self):
        p = self.perf()
        return "S" if p >= 1.4 else ("A" if p >= 1.05 else ("B" if p >= 0.7 else "C"))

    def summary(self):
        if self.kind == 'learn':
            s = f"{P.move_name(self.move)}: {self.reps:g} repeticiones buenas, {self.mistakes} errores"
        else:
            s = (f"{self.combos} combinaciones limpias, mejor racha {self.best}, "
                 f"{sum(self.landed.values())} golpes")
        return f"Calificación {self.grade()}  ·  {s}"


# ── la pantalla ──────────────────────────────────────────────────────────────
def coach_profile(lvl):
    return Boxer(name=COACH_NAMES[lvl - 1], short="ENTRENADOR", nick="", country="", style='estilista',
                 height=1.70, reach=1.0, bulk=1.15, speed=5, power=5, chin=5, stamina=5, defense=5,
                 skin=(0xC9946A, 0xB27A50, 0x9A6440)[lvl - 1], hair='short', hair_c=0xA8A8A8, mustache=True,
                 trunks=0x2A2A3A, stripe=0xC41E1E, gloves=0xE8C547, shoes=0x151515, desc="")


def tok_label(s, hidden):
    """Texto corto de un paso para la fila de casillas."""
    typ = s['t']
    if typ == 'chord':
        a, b = s['a']
        return "?+?" if hidden else f"{act_key(a)}+{act_key(b)}"
    if typ == 'mash':
        return f"?×{s['n']}" if hidden else f"{act_key(s['a'])}×{s['n']}"
    k = "?" if hidden else act_key(s['a'])
    return {'beat': "♪", 'react': "!"}.get(typ, "") + k


def tok_help(s):
    typ = s['t']
    if typ == 'chord':
        a, b = s['a']
        return f"{act_name(a)} [{act_key(a)}] + {act_name(b)} [{act_key(b)}]  — las dos al mismo tiempo"
    if typ == 'mash':
        return f"{act_name(s['a'])} [{act_key(s['a'])}] × {s['n']} en {s['secs']:.1f} s"
    if typ == 'beat':
        return f"{act_name(s['a'])} [{act_key(s['a'])}]  — cuando la marca llegue a la zona"
    if typ == 'react':
        return f"{act_name(s['a'])} [{act_key(s['a'])}]  — SOLO cuando diga ¡YA!"
    return f"{act_name(s['a'])} [{act_key(s['a'])}]"


TYPE_HINT = {'tap': "una tecla", 'chord': "dos teclas JUNTAS", 'mash': "ráfaga", 'beat': "al ritmo",
             'react': "reflejo"}


class CostalScene:
    def __init__(self, app, c, kind, move=None):
        self.app = app
        self.c = c
        self.drill = Sesion(c, kind, move)
        self.paused = False
        self.bg = None
        prof = P.profile(c)
        prof.locked = set()
        self.me = Fighter(prof, 'red', 0.0, 0.0)
        self.me.lock_ang = 0.30
        self.me.guard_on = True
        self.coach = Fighter(coach_profile(self.drill.coach), 'blue', 1.2, 0.0)
        self.coach.lock_ang = math.pi - 0.45
        self.coach.guard_on = True
        self.bag_ang = 0.0
        self.bag_v = 0.0
        self.hit_id = 0
        self.guard_t = 0.0
        self.shake = 0.0
        self.keymap = {key(a): a for a, _, _ in ACTIONS if a not in ('pause', 'clinch', 'wind')}
        for d in DIRS:
            self.keymap.setdefault(d, d)        # las flechas siempre mueven
        self.animate(0.0)

    # ── bucle ──
    def update(self, dt, inp):
        d = self.drill
        if self.paused:
            if inp.pressed('esc', key('pause'), 'enter'):
                self.paused = False
            elif inp.pressed('q'):
                self.paused = False
                d.done = True
            return None
        if d.done:
            self.animate(dt)
            if inp.pressed('enter', ' '):
                return 'promesa'
            return None
        if inp.pressed('esc', key('pause')):
            self.paused = True
            return None
        for k in inp.presses:
            a = self.keymap.get(k)
            if a:
                self.act(a)
                d.press(a)
        d.update(dt)
        for ev in d.events:
            self.on_event(ev)
        d.events.clear()
        self.animate(dt)
        return None

    def act(self, a):
        """Animación de lo que apretaste (aunque esté mal)."""
        f = self.me
        if a in PUNCHES:
            f.guard_on = False
            f.request(a)
        elif a in FOOTWORK:
            f.request(a, 1)
        elif a == 'slip':
            f.try_slip()
        elif a == 'guard':
            self.guard_t = 0.5

    def on_event(self, ev):
        e = ev[0]
        if e == 'cue':
            self.coach.guard_on = False
            self.coach.request('jab')
        elif e == 'fail':
            self.app.sfx('bloqueo')
            self.shake = 0.25
        elif e == 'seq':
            self.app.sfx('golpe_fuerte')
        elif e == 'learned':
            self.app.sfx('ovacion', 0.5)

    def animate(self, dt):
        f, co = self.me, self.coach
        f.stamina = co.stamina = 100.0
        f.update(dt, co, DummyMatch())
        co.update(dt, f, DummyMatch())
        f.x, f.z, co.x, co.z = 0.0, 0.0, 1.2, 0.0
        self.guard_t = max(0.0, self.guard_t - dt)
        if f.state == 'idle':
            f.guard_on = True
        if co.state == 'idle':
            co.guard_on = True
        # el costal: cuando el golpe llega, se mece
        if f.state == 'punch' and f.phase == 'active' and f.punch_id != self.hit_id and not self.drill.manoplas:
            self.hit_id = f.punch_id
            body = f.cur in ('body', 'bjab', 'bcross', 'bupper')
            self.bag_v += 1.1 if body else 1.6
            self.app.sfx('cuerpo' if body else 'golpe')
        self.bag_v += (-14.0 * self.bag_ang - 1.6 * self.bag_v) * dt
        self.bag_ang += self.bag_v * dt
        self.shake = max(0.0, self.shake - dt)

    # ── dibujo ──
    def render(self, fr):
        d = self.drill
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = self.make_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        floor = self.floor_y(H)
        ppm = max(6.0, (floor - 10) / 2.6)
        sx = int(W * 0.30)
        if self.shake > 0:
            sx += int(2 * math.sin(self.shake * 60))
        cv.tint_ellipse(sx + 0.6 * ppm, floor, 2.2 * ppm, 0.35 * ppm, toward=0xFFF2C0, t=0.15)
        if d.manoplas:
            bag_x, coach_x = sx + 2.6 * ppm, sx + 1.15 * ppm
        else:
            bag_x, coach_x = sx + 0.95 * ppm, sx + 2.0 * ppm
        self.draw_bag(cv, bag_x, floor, ppm, H)
        draw_fighter(cv, self.coach, coach_x, floor, ppm)
        draw_fighter(cv, self.me, sx, floor, ppm)
        fr.blit(cv, 0, 0)
        # encabezado
        head = f" GIMNASIO · {d.title} "
        fr.text(cols // 2 - len(head) // 2, 0, head, C_GOLD, 0x000000, True)
        left = max(0.0, d.duration - d.t)
        info = f"Entrenador: {d.coach_name}  ·  {int(left) // 60}:{int(left) % 60:02d}"
        fr.text(cols // 2 - len(info) // 2, 1, info, C_WHITE, 0x000000)
        self.draw_bubble(fr, coach_x, floor, ppm)
        self.draw_panel(fr, int(floor / 2) + 1)
        if self.paused:
            self.modal(fr, ["PAUSA", "", "[ESC] Seguir entrenando", "[Q] Terminar la sesión ahora (cuenta lo que hiciste)"])
        elif d.done:
            self.modal(fr, ["¡SESIÓN TERMINADA!", "", d.summary(), "", "[ENTER] Volver al gimnasio"])

    def floor_y(self, H):
        return int(H * 0.56)

    def make_bg(self, W, H):
        cv = menu_bg(W, H)
        floor = self.floor_y(H)
        for y in range(floor - 2, H):
            k = (y - floor) / max(1, H - floor)
            cv.rect(0, y, W, y + 1, 0x3A2818 if (y // 3) % 2 else 0x34241A)
            if k > 0.5:
                cv.rect(0, y, W, y + 1, 0x2A1C12)
        cv.rect(0, 3, W, 5, 0x2A2A30)            # la viga del techo
        # una pared con cartel y espejo, de fondo
        cv.rect(int(W * 0.62), int(H * 0.12), int(W * 0.95), int(H * 0.40), 0x1E1E2A)
        cv.rect(int(W * 0.63), int(H * 0.13), int(W * 0.94), int(H * 0.39), 0x2C3442)
        return cv

    def draw_bag(self, cv, x, floor, ppm, H):
        top = 5
        a = self.bag_ang
        hang = floor - 2.15 * ppm
        L = hang - top
        bx0 = x + math.sin(a) * L
        by0 = top + math.cos(a) * L
        cv.line(x, top, bx0, by0, 0x8A8A90)
        ln = 1.35 * ppm
        bx1 = bx0 + math.sin(a) * ln
        by1 = by0 + math.cos(a) * ln
        r = 0.22 * ppm
        cv.capsule(bx0, by0 + r * 0.6, bx1, by1 - r * 0.4, r + 1, 0x1A0C0A)
        cv.capsule(bx0, by0 + r * 0.6, bx1, by1 - r * 0.4, r, 0x8A2018)
        cv.capsule(bx0 - r * 0.35, by0 + r * 0.9, bx1 - r * 0.35, by1 - r * 0.7, r * 0.35, 0xB03A2C)
        for k in (0.22, 0.78):
            yy = by0 + (by1 - by0) * k
            xx = bx0 + (bx1 - bx0) * k
            cv.rect(xx - r, yy - 1, xx + r, yy + 1, 0x2A1A14)

    def draw_bubble(self, fr, cx, floor, ppm):
        d = self.drill
        text = d.say
        if not text:
            return
        lines = []
        cur = ""
        for w in text.split():
            if len(cur) + len(w) + 1 > 40:
                lines.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        lines.append(cur)
        w = max(len(x) for x in lines) + 4
        y1 = int((floor - 2.15 * ppm) / 2) - 1
        y0 = max(2, y1 - len(lines) - 1)
        x0 = int(clamp(cx - w // 2, 1, fr.cols - w - 1))
        for i in range(len(lines) + 2):
            fr.text(x0, y0 + i, ' ' * w, 0x101010, 0xF0EEE6)
        fr.text(x0 + 1, y0, d.coach_name.upper() + ":", C_RED, 0xF0EEE6, True)
        for i, l in enumerate(lines):
            fr.text(x0 + 2, y0 + 1 + i, l, 0x101010, 0xF0EEE6, True)
        fr.text(int(cx), y0 + len(lines) + 2, '▼', 0xF0EEE6)

    def draw_panel(self, fr, y0):
        d = self.drill
        cols, rows = fr.cols, fr.rows
        w = min(cols - 4, 110)
        x0 = cols // 2 - w // 2
        h = rows - y0 - 1
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        lines = []
        if d.kind == 'learn':
            name, desc = PHASES[d.phase]
            need = PHASE_NEED[d.phase] if d.phase < 2 else None
            dots = (" " + "●" * d.clean + "○" * (need - d.clean)) if need else ""
            lines.append((f"FASE {d.phase + 1}/3 · {name} ({desc}){dots}", C_GOLD, True))
            have = min(d.need, d.prev_reps + d.reps)
            bw = 30
            n = int(bw * have / max(1, d.need))
            lines.append((f"Aprendizaje [{'█' * n}{'░' * (bw - n)}] {have:g}/{d.need}   ·   "
                          f"errores {d.mistakes}", C_GOOD, False))
        else:
            lines.append((f"COMBINACIÓN {d.combos + 1}  ·  racha {d.streak}  ·  mejor {d.best}  ·  "
                          f"errores {d.mistakes}", C_GOLD, True))
            lines.append(("Las combinaciones crecen y el reloj se aprieta mientras sostengas la racha.", C_DIM, False))
        lines.append(("", C_WHITE, False))
        # las casillas
        hid = d.hidden()
        parts = []
        for i, s in enumerate(d.seq):
            lab = tok_label(s, hid and i >= d.ti)
            mark = "✓" if i < d.ti else ""
            parts.append((f"[{lab}]{mark}", C_GOOD if i < d.ti else (C_GOLD if i == d.ti else C_WHITE)))
        tot = sum(len(p) for p, _ in parts) + 3 * (len(parts) - 1)
        lines.append(('SLOTS', parts, tot))
        s = d.cur()
        if s is not None and d.wait <= 0 and d.end_t is None:
            if hid:
                lines.append((f"Paso {d.ti + 1}: {TYPE_HINT[s['t']]}... ¿qué sigue? (de memoria)", C_INFO, True))
            else:
                lines.append((f"Ahora: {s['say']}", C_WHITE, True))
                lines.append(("→ " + tok_help(s), C_INFO, True))
            lines.append(self.timing_line(d, s, min(60, w - 10)))
        else:
            lines.append(("Prepárate...", C_DIM, False))
        if d.limit is not None:
            k = clamp(1 - d.clock / d.limit, 0, 1)
            bw = 30
            n = int(bw * k)
            lines.append((f"Reloj  [{'█' * n}{'░' * (bw - n)}]", C_WARN if k > 0.3 else C_BAD, False))
        if d.msg[1] > 0:
            lines.append((d.msg[0], d.msg[2], True))
        y = y0 + 1
        for ln in lines:
            if y >= y0 + h - 1:
                break
            if ln[0] == 'SLOTS':
                xx = cols // 2 - ln[2] // 2
                for i, (p, col) in enumerate(ln[1]):
                    fr.text(xx, y, p, col, C_PANEL, True)
                    xx += len(p) + 3
                    if i < len(ln[1]) - 1:
                        fr.text(xx - 2, y, "→", C_DIM, C_PANEL)
            else:
                t, col, b = ln
                fr.text(cols // 2 - len(t) // 2, y, t[:w - 2], col, C_PANEL, b)
            y += 1
        hint = f"[ESC/{label('pause')}] pausa  ·  ♪ = al ritmo  ·  ! = reflejo  ·  A+B = juntas  ·  ×N = ráfaga"
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint[:cols], C_DIM, 0x000000)

    def timing_line(self, d, s, bw):
        typ = s['t']
        if typ == 'beat':
            pos = clamp(d.beat_pos(), 0, 1.05)
            half = d.beat_half()
            bar = []
            for i in range(bw):
                f = i / (bw - 1)
                bar.append('▓' if abs(f - BEAT_AT) <= half else '·')
            m = int(clamp(pos, 0, 1) * (bw - 1))
            bar[m] = '●'
            return ("Costal  │" + "".join(bar) + "│", C_GOLD, True)
        if typ == 'react':
            tk = d.tok
            if tk['fired']:
                return ("¡¡ YA !!", C_RED, True)
            return ("Espera... " + "." * (int(d.t * 4) % 4), C_DIM, False)
        if typ == 'mash':
            return (f"{d.tok['n']} / {s['n']}", C_WHITE, True)
        if typ == 'chord' and d.tok['first'] is not None:
            return (f"{act_key(d.tok['first'])} ... ¡y la otra, ya!", C_WARN, True)
        return ("", C_WHITE, False)

    def modal(self, fr, lines):
        cols, rows = fr.cols, fr.rows
        w = min(cols - 4, max(len(x) for x in lines) + 8)
        h = len(lines) + 4
        x0, y0 = cols // 2 - w // 2, rows // 2 - h // 2
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        for i, l in enumerate(lines):
            col = C_GOLD if i == 0 else (C_GOOD if l.startswith('[') else C_WHITE)
            fr.text(cols // 2 - len(l) // 2, y0 + 2 + i, l[:w - 2], col, C_PANEL, i == 0 or l.startswith('['))
