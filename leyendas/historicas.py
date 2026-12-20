"""Peleas históricas: noches reales entre las leyendas del juego, con su historia y un objetivo.

Juegas con un lado; algunas piden repetir lo que pasó y otras reescribir la historia.
El progreso se guarda en estadisticas.json ('historicas': {id: fecha}).
"""

import math
import random
import textwrap
import time

from .config import C_BAD, C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_WARN, C_WHITE
from .surface import Surface
from .data import BOXERS, DIFFICULTIES, Boxer, boxer_index
from .fighter_gfx import draw_fighter
from .arena import menu_bg
from .fighter import DummyMatch, Fighter
from . import records
from .achievements import unlock

# objetivos: (tipo, texto)
GOALS = {
    'win': "Gana la pelea",
    'stop': "Gana por KO o TKO",
    'before': "Gana por KO o TKO antes del round {n}",
    'no_kd': "Gana sin ir a la lona",
    'kd_win': "Derríbalo al menos una vez y gana",
    'decision': "Gana por decisión (aguanta todos los rounds)",
    'clear': "Gana: esta vez nada de empate",
}

SCENARIOS = [
    dict(id='jungla', name="The Rumble in the Jungle", year=1974, place="Kinshasa, Zaire",
         me='ali', opp='foreman', rounds=8, diff=2, goal='stop', opp_boost={'power': 1},
         story="Foreman llega invicto, noqueando a todos en dos rounds. Ali se recarga en las cuerdas, "
               "deja que Foreman se vacíe golpeando y en el octavo lo derriba. Repite el «rope-a-dope».",
         tip="Aguanta con guardia y amarres; cuando Foreman se canse (sin aire), ¡suelta todo!"),
    dict(id='siglo', name="La Pelea del Siglo", year=1971, place="Madison Square Garden, Nueva York",
         me='frazier', opp='ali', rounds=8, diff=2, goal='kd_win',
         story="Dos campeones invictos. En el round 15, el gancho de izquierda de Frazier manda a Ali "
               "a la lona y gana la decisión. Hazlo otra vez.",
         tip="Presión constante, al cuerpo, y busca el gancho de izquierda cuando Ali se quede en las cuerdas."),
    dict(id='manila', name="Thrilla in Manila", year=1975, place="Quezon City, Filipinas",
         me='ali', opp='frazier', rounds=8, diff=2, goal='win', heat=True,
         story="Calor de 40 grados y la pelea más brutal de la historia. Frazier no sale al round 15. "
               "«Fue lo más cerca de la muerte que he estado», dijo Ali.",
         tip="Hace un calor terrible: los dos recuperan menos aire. Administra la energía."),
    dict(id='no_mas', name="No más", year=1980, place="Superdome, Nueva Orleans",
         me='leonard', opp='duran', rounds=8, diff=2, goal='before', n=8,
         story="Cinco meses después de perder con Durán, Leonard baila, se burla y lo frustra tanto que "
               "Durán se da la vuelta en el octavo: «No más».",
         tip="Muévete, pivotea y jabea: que Durán nunca te encuentre en corto."),
    dict(id='super', name="The Super Fight", year=1987, place="Caesars Palace, Las Vegas",
         me='hagler', opp='leonard', rounds=8, diff=2, goal='win',
         story="Leonard regresa tras tres años y le gana a Hagler una decisión dividida que todavía se discute. "
               "Hagler se retira para siempre. Reescribe la historia.",
         tip="Corta el ring: no dejes que Leonard robe rounds con ráfagas al final."),
    dict(id='mordida', name="La revancha de la mordida", year=1997, place="MGM Grand, Las Vegas",
         me='holyfield', opp='tyson', rounds=8, diff=3, goal='no_kd',
         story="Holyfield ya había vencido a Tyson. En la revancha, Tyson le muerde las orejas y lo "
               "descalifican. Esta vez, gánale limpio y sin tocar la lona.",
         tip="Amarra cuando Tyson entre con todo y castígalo cuando salga."),
    dict(id='leon', name="El León contra Iron Mike", year=2002, place="Memphis, Tennessee",
         me='lewis', opp='tyson', rounds=8, diff=2, goal='stop',
         story="Lewis domina con el jab y la distancia, y noquea a Tyson en el octavo. "
               "El final de una era.",
         tip="Tu jab es más largo: mantén a Tyson afuera y remata con el recto."),
    dict(id='terrible', name="Morales vs Pacquiao I", year=2005, place="MGM Grand, Las Vegas",
         me='morales', opp='pacquiao', rounds=8, diff=2, goal='decision',
         story="El Terrible le gana por decisión unánime a Pac-Man en una guerra de doce rounds. "
               "Hasta pelea a la zurda en el último round.",
         tip="No te dejes encerrar: combina y sal. Llega de pie a la campana final."),
    dict(id='dinamita', name="Márquez vs Pacquiao IV", year=2012, place="MGM Grand, Las Vegas",
         me='marquez', opp='pacquiao', rounds=6, diff=3, goal='stop',
         story="Tras tres peleas polémicas, Márquez espera el error y conecta el contragolpe perfecto en el "
               "sexto round. Pacquiao cae de cara a la lona.",
         tip="Espera su entrada, esquiva y contragolpea: tu recto de derecha es la llave."),
    dict(id='lecciones', name="The One", year=2013, place="MGM Grand, Las Vegas",
         me='mayweather', opp='canelo', rounds=8, diff=3, goal='no_kd',
         story="Un Canelo de 23 años contra el maestro. Mayweather le da una lección de defensa y gana "
               "por decisión mayoritaria.",
         tip="Guardia, esquivas y contragolpe. Que Canelo nunca te encuentre limpio."),
    dict(id='siglo2', name="La pelea del siglo XXI", year=2015, place="MGM Grand, Las Vegas",
         me='pacquiao', opp='mayweather', rounds=8, diff=3, goal='win',
         story="Seis años de espera y la bolsa más grande de la historia. Mayweather gana por decisión. "
               "Esta vez, Pac-Man, que tu velocidad marque la diferencia.",
         tip="Entra con ángulos (pivotes) y combinaciones: no te quedes esperando."),
    dict(id='empate', name="Canelo vs GGG I", year=2017, place="T-Mobile Arena, Las Vegas",
         me='ggg', opp='canelo', rounds=8, diff=3, goal='clear',
         story="Golovkin presiona doce rounds y la pelea termina en empate dividido. Medio mundo dijo que "
               "GGG había ganado. Esta vez que no haya dudas.",
         tip="Jab de martillo y presión: corta el ring y no le regales rounds."),
    dict(id='indiscutido', name="Ring of Fire", year=2024, place="Riad, Arabia Saudita",
         me='fury', opp='usyk', rounds=8, diff=3, goal='win',
         story="El primer campeón indiscutido de peso completo del siglo: Usyk se lleva la decisión dividida. "
               "Fury, gigante, usa tu alcance y reescribe la historia.",
         tip="Usyk es zurdo y escurridizo: tu jab largo y el amarre son tus armas."),
]
SCN = {s['id']: s for s in SCENARIOS}


def wrap_text(text, w):
    return textwrap.wrap(text, max(10, w))


def goal_text(s):
    return GOALS[s['goal']].format(n=s.get('n', 0))


def done_set():
    return records.load_stats().get('historicas', {})


def player_profile(s):
    return BOXERS[boxer_index(s['me'])]


def opp_profile(s):
    b = BOXERS[boxer_index(s['opp'])]
    boost = s.get('opp_boost')
    if not boost:
        return b
    nb = Boxer(**dict(vars(b)))
    for k, v in boost.items():
        setattr(nb, k, getattr(nb, k) + v)
    return nb


def check_goal(s, m):
    """(cumplido, texto) para la pelea m del escenario s."""
    res = m.result
    if not res:
        return False, "La pelea no terminó."
    win = res['winner'] is m.p
    method = res['method']
    stop = method.startswith(('KO', 'TKO'))
    g = s['goal']
    if g == 'win':
        ok = win
    elif g == 'stop':
        ok = win and stop
    elif g == 'before':
        ok = win and stop and res['round'] < s['n']
    elif g == 'no_kd':
        ok = win and m.p.kd_total == 0
    elif g == 'kd_win':
        ok = win and m.c.kd_total >= 1
    elif g == 'decision':
        ok = win and method.startswith('Decisión')
    elif g == 'clear':
        ok = win and not method.startswith('Empate')
    else:
        ok = win
    if ok:
        return True, f"¡OBJETIVO CUMPLIDO! {goal_text(s)}: {method}."
    if win:
        return False, f"Ganaste ({method}), pero el objetivo era: {goal_text(s).lower()}."
    if res['winner'] is None:
        return False, f"Empate ({method}). El objetivo era: {goal_text(s).lower()}."
    return False, f"Perdiste ({method}). La historia se repite... inténtalo otra vez."


def register(s, ok):
    st = records.load_stats()
    got = st.setdefault('historicas', {})
    if ok and s['id'] not in got:
        got[s['id']] = time.strftime('%Y-%m-%d')
    if len(got) >= 5:
        unlock(st, ['historia'])
    records.save_stats(st)


def apply_conditions(s, m):
    """Ajustes del escenario a la pelea ya creada."""
    if s.get('heat'):
        for f in (m.p, m.c):
            f.regen_mult *= 0.78


class HistoricScene:
    def __init__(self, app, sel=0, note=None):
        self.app = app
        self.sel = sel
        self.t = 0.0
        self.bg = None
        self.note = note           # (cumplido, texto) de la última pelea
        self.done = done_set()
        self.make_preview()

    def make_preview(self):
        s = SCENARIOS[self.sel]
        self.fp = Fighter(player_profile(s), 'red', 0, 1.5)
        self.fc = Fighter(opp_profile(s), 'blue', 0, 1.5, cpu=True)
        self.fp.lock_ang, self.fc.lock_ang = 0.55, math.pi - 0.55
        self.fp.guard_on = self.fc.guard_on = True
        self.dummy = Fighter(BOXERS[0], 'red', 99, 1.5)
        self.show_t = [random.uniform(1.0, 2.5), random.uniform(2.0, 3.5)]

    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        n = len(SCENARIOS)
        if inp.pressed('w', 'up', 'a', 'left'):
            self.sel = (self.sel - 1) % n
            self.note = None
            self.make_preview()
        if inp.pressed('s', 'down', 'd', 'right'):
            self.sel = (self.sel + 1) % n
            self.note = None
            self.make_preview()
        if inp.pressed('esc', 'q', 'backspace'):
            return 'menu'
        if inp.pressed('enter', ' ') and self.t > 0.25:
            return ('historica', self.sel)
        dm = DummyMatch()
        for i, f in enumerate((self.fp, self.fc)):
            f.stamina = 100.0
            f.update(dt, self.dummy, dm)
            self.show_t[i] -= dt
            if self.show_t[i] <= 0 and f.state == 'idle':
                self.show_t[i] = random.uniform(1.8, 3.5)
                f.guard_on = False
                f.request_punch(random.choice(['jab', 'cross', 'hook', 'upper']))
            elif f.state == 'idle':
                f.guard_on = True
        return None

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = menu_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        lw = max(34, int(cols * 0.36))
        rx0 = lw + 2
        rw = cols - rx0 - 2
        feet = H - 4
        ppm = max(6.0, (feet - 2 * 16) / 2.2)
        for x, f in ((rx0 + rw * 0.25, self.fp), (rx0 + rw * 0.75, self.fc)):
            cv.tint_ellipse(x, feet, 1.0 * ppm, 0.2 * ppm, toward=0xFFF2C0, t=0.18)
            draw_fighter(cv, f, x, feet, ppm)
        fr.blit(cv, 0, 0)
        # lista
        t = " PELEAS HISTÓRICAS "
        fr.text(2, 1, t, C_GOLD, 0x000000, True)
        done = len(self.done)
        prog = f"{done}/{len(SCENARIOS)} completadas"
        fr.text(2 + len(t) + 1, 1, prog, C_DIM, 0x000000)
        vis = rows - 5
        top = max(0, self.sel - vis + 1)
        for i, s in enumerate(SCENARIOS[top:top + vis]):
            k = top + i
            sel = k == self.sel
            mark = "★" if s['id'] in self.done else "·"
            line = f"{'»' if sel else ' '} {mark} {s['year']}  {s['name']}"
            col = C_GOLD if sel else (C_GOOD if s['id'] in self.done else C_WHITE)
            fr.text(2, 3 + i, line[:lw].ljust(lw), col, C_PANEL, sel)
        # detalle
        s = SCENARIOS[self.sel]
        me, op = player_profile(s), opp_profile(s)
        y = 1
        head = f"{s['name'].upper()} · {s['year']}"
        fr.text(rx0 + rw // 2 - len(head) // 2, y, head, C_GOLD, None, True)
        fr.text(rx0 + rw // 2 - len(s['place']) // 2, y + 1, s['place'], C_DIM, None)
        vs = f"Tú: {me.name}   vs   {op.name}"
        fr.text(rx0 + rw // 2 - len(vs) // 2, y + 3, vs, C_WHITE, None, True)
        lines = wrap_text(s['story'], rw - 4)
        for i, l in enumerate(lines):
            fr.text(rx0 + 2, y + 5 + i, l, 0xC8C8D8, None)
        yy = y + 6 + len(lines)
        goal = f"OBJETIVO: {goal_text(s)}"
        fr.text(rx0 + 2, yy, goal, C_GOOD, None, True)
        cond = f"{s['rounds']} rounds · CPU {DIFFICULTIES[s['diff']][0]}"
        if s.get('heat'):
            cond += " · calor: se recupera menos aire"
        if s.get('opp_boost'):
            cond += f" · {op.short} pega más duro que nunca"
        fr.text(rx0 + 2, yy + 1, cond[:rw - 4], C_WARN, None)
        for i, l in enumerate(wrap_text("Consejo: " + s['tip'], rw - 4)):
            fr.text(rx0 + 2, yy + 2 + i, l, C_INFO, None)
        if s['id'] in self.done:
            tx = f"★ Completada el {self.done[s['id']]}"
            fr.text(rx0 + 2, yy + 5, tx, C_GOLD, None, True)
        if self.note:
            ok, txt = self.note
            for i, l in enumerate(wrap_text(txt, rw - 4)[:2]):
                fr.text(rx0 + 2, yy + 6 + i, l, C_GOOD if ok else C_BAD, None, True)
        hint = "W/S elegir · ENTER ¡a pelear! · ESC menú"
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint, C_DIM, 0x000000)

