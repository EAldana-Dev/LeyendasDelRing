"""Menú principal (con una pelea CPU vs CPU de fondo), cómo jugar y créditos.
"""

import math
import random

from .config import AUTHOR, C_BAD, C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_RED, C_WARN, C_WHITE
from .util import shade
from .font import big_text, big_text_width
from .surface import Surface
from .data import BOXERS
from .fighter_gfx import draw_fighter
from .people import REF_LOOK, draw_person
from .match import Match
from .career import career_record, load_career


HOWTO_LINES = [
    ("MOVIMIENTO", None),
    ("A/D/W/S o flechas", "moverte por todo el ring (también en diagonal)"),
    ("", "giras solo hacia el rival, con velocidad limitada"),
    ("GOLPES", None),
    ("J  K  L", "jab · recto · gancho"),
    ("I  U", "uppercut · gancho al cuerpo (al hígado)"),
    ("O · ESPACIO", "esquiva (abre contragolpe) · guardia alta"),
    ("PIES", None),
    ("Q / E", "pivote / pivote dinámico alrededor del rival"),
    ("F · R · C", "finta · entrada · salida"),
    ("CONSEJOS", None),
    ("", "pega desde el costado: atraviesa la guardia"),
    ("", "no te quedes en las cuerdas: ahí no respiras"),
    ("", "varía tus combinaciones o la CPU te va a leer"),
]


class _QuietApp:
    """Envoltura para la pelea de fondo: sin campana."""

    def __init__(self, app):
        self.app = app
        self.inp = app.inp

    def bell(self):
        pass

    def get_arena(self, W, H):
        return self.app.get_arena(W, H)


class _NoInput:
    kitty = False

    def pressed(self, *k):
        return False

    def held(self, k):
        return False


class MainMenu:
    def __init__(self, app):
        self.app = app
        self.t = 0.0
        self.sel = 0
        self.panel = None            # None, 'howto', 'credits', 'confirm_new'
        self.saved = load_career()
        self.bg_match = None
        self.new_bg_match()

    def new_bg_match(self):
        a, b = random.sample(range(len(BOXERS)), 2)
        m = Match(_QuietApp(self.app), BOXERS[a], BOXERS[b], 99, 99999, 2, demo=True)
        m.phase = 'fight'
        self.bg_match = m
        self.bg_t = 0.0

    def items(self):
        out = [('quick', "PELEA RÁPIDA")]
        if self.saved:
            b = BOXERS[self.saved['boxer']]
            tag = "campeón" if self.saved['champ'] else career_record(self.saved)
            out.append(('continue', f"CONTINUAR CARRERA  ({b.short} · {tag})"))
        out.append(('new', "NUEVA CARRERA"))
        out += [('demo', "VER UNA PELEA (CPU vs CPU)"), ('howto', "CÓMO JUGAR"),
                ('credits', "CRÉDITOS"), ('quit', "SALIR")]
        return out

    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        # pelea de fondo
        m = self.bg_match
        self.bg_t += dt
        m.update(dt, _NoInput())
        if m.phase not in ('fight', 'kd') or self.bg_t > 40:
            self.new_bg_match()
        if self.panel == 'confirm_new':
            if inp.pressed('s', 'y', 'enter'):
                self.panel = None
                return 'career_pick'
            if inp.pressed('n', 'esc', 'backspace'):
                self.panel = None
            return None
        if self.panel:
            if inp.pressed('enter', 'esc', ' ', 'backspace'):
                self.panel = None
            return None
        items = self.items()
        if inp.pressed('w', 'up'):
            self.sel = (self.sel - 1) % len(items)
        if inp.pressed('s', 'down'):
            self.sel = (self.sel + 1) % len(items)
        if inp.pressed('esc', 'q'):
            self.sel = len(items) - 1
            if inp.pressed('q'):
                return 'quit'
        if inp.pressed('enter', ' ') and self.t > 0.2:
            act = items[self.sel][0]
            if act == 'quick':
                return 'quick'
            if act == 'continue':
                return 'career'
            if act == 'new':
                if self.saved:
                    self.panel = 'confirm_new'
                    return None
                return 'career_pick'
            if act == 'demo':
                return 'demo'
            if act in ('howto', 'credits'):
                self.panel = act
                return None
            if act == 'quit':
                return 'quit'
        return None

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        m = self.bg_match
        arena = self.app.get_arena(W, H)
        m.arena = arena
        cv = Surface(W, H, 0)
        cv.px = arena.bg.px[:]
        r = m.ref
        ents = [(m.p.z, m.p), (m.c.z, m.c), (r['z'], None)]
        for _, f in sorted(ents, key=lambda e: e[0]):
            if f is None:
                sx, sy, ppm = arena.proj(r['x'], r['z'])
                draw_person(cv, sx, sy, ppm, r['ang'], REF_LOOK, m.ref_pose())
            else:
                sx, sy, ppm = arena.proj(f.x, f.z)
                cv.tint_ellipse(sx, sy, 0.45 * ppm, 0.12 * ppm, k=0.68)
                draw_fighter(cv, f, sx, sy, ppm)
        arena.draw_front(cv)
        # oscurecer el fondo para que el menú se lea
        px = cv.px
        for i in range(len(px)):
            px[i] = shade(px[i], 0.38)
        # título
        sc = 3 if W >= big_text_width("LEYENDAS DEL RING", 3) + 8 and H >= 70 else (
            2 if W >= big_text_width("LEYENDAS DEL RING", 2) + 6 else 1)
        pulse = 0.92 + 0.08 * math.sin(self.t * 2.5)
        big_text(cv, "LEYENDAS DEL RING", W / 2, 3, sc, shade(C_GOLD, pulse))
        fr.blit(cv, 0, 0)
        title_rows = (3 + 5 * sc + 3) // 2 + 1
        sub = "B O X E O   E N   L A   T E R M I N A L"
        fr.text(cols // 2 - len(sub) // 2, title_rows, sub, 0xC9B98A, None, True)
        # opciones
        items = self.items()
        w = max(len(t) for _, t in items) + 12
        h = len(items) * 2 + 3
        x0 = cols // 2 - w // 2
        y0 = max(title_rows + 2, (rows - h) // 2 + 2)
        if y0 + h > rows - 2:
            y0 = max(title_rows + 1, rows - 2 - h)
        self.box(fr, x0, y0, w, h)
        for i, (act, t) in enumerate(items):
            sel = i == self.sel
            line = f"»  {t}  «" if sel else t
            col = C_GOLD if sel else (C_BAD if act == 'quit' else C_WHITE)
            fr.text(cols // 2 - len(line) // 2, y0 + 2 + 2 * i, line, col, C_PANEL, sel)
        hint = "W/S elegir · ENTER aceptar · Q salir"
        fr.text(cols // 2 - len(hint) // 2, rows - 2, hint, C_DIM, None)
        cred = f"Un juego de {AUTHOR}"
        fr.text(cols // 2 - len(cred) // 2, rows - 1, cred, C_GOLD, None, True)
        if self.panel == 'howto':
            self.draw_howto(fr)
        elif self.panel == 'credits':
            self.draw_credits(fr)
        elif self.panel == 'confirm_new':
            pw, ph = 56, 7
            px0, py0 = cols // 2 - pw // 2, rows // 2 - ph // 2
            self.box(fr, px0, py0, pw, ph)
            b = BOXERS[self.saved['boxer']]
            l1 = "¿Empezar una carrera nueva?"
            l2 = f"Se borra la actual ({b.short} · {career_record(self.saved)})"
            l3 = "[S] Sí, empezar de cero     [N] No"
            fr.text(cols // 2 - len(l1) // 2, py0 + 2, l1, C_GOLD, C_PANEL, True)
            fr.text(cols // 2 - len(l2) // 2, py0 + 3, l2, C_WARN, C_PANEL)
            fr.text(cols // 2 - len(l3) // 2, py0 + 5, l3, C_GOOD, C_PANEL, True)

    def box(self, fr, x0, y0, w, h):
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        fr.text(x0, y0, '╭' + '─' * (w - 2) + '╮', 0x5A5A7A, C_PANEL)
        for y in range(y0 + 1, y0 + h - 1):
            fr.text(x0, y, '│', 0x5A5A7A, C_PANEL)
            fr.text(x0 + w - 1, y, '│', 0x5A5A7A, C_PANEL)
        fr.text(x0, y0 + h - 1, '╰' + '─' * (w - 2) + '╯', 0x5A5A7A, C_PANEL)

    def draw_howto(self, fr):
        cols, rows = fr.cols, fr.rows
        w, h = min(fr.cols - 2, 78), len(HOWTO_LINES) + 6
        x0, y0 = cols // 2 - w // 2, max(1, rows // 2 - h // 2)
        self.box(fr, x0, y0, w, h)
        t = "CÓMO JUGAR"
        fr.text(cols // 2 - len(t) // 2, y0 + 1, t, C_GOLD, C_PANEL, True)
        for i, (k, d) in enumerate(HOWTO_LINES):
            y = y0 + 3 + i
            if d is None:
                fr.text(x0 + 3, y, k, C_RED, C_PANEL, True)
            else:
                fr.text(x0 + 5, y, k, C_INFO, C_PANEL, True)
                fr.text(x0 + 25, y, d, C_WHITE, C_PANEL)
        b = "[ENTER] Volver"
        fr.text(cols // 2 - len(b) // 2, y0 + h - 2, b, C_GOOD, C_PANEL, True)

    def draw_credits(self, fr):
        cols, rows = fr.cols, fr.rows
        lines = [
            ("CRÉDITOS", C_GOLD, True),
            ("", None, False),
            ("LEYENDAS DEL RING", C_WHITE, True),
            ("boxeo en la terminal", C_DIM, False),
            ("", None, False),
            ("Creado por", C_DIM, False),
            (AUTHOR.upper(), C_RED, True),
            ("", None, False),
            ("Idea, diseño y dirección", C_DIM, False),
            (AUTHOR, C_WHITE, True),
            ("", None, False),
            ("Hecho con Python, pura terminal y mucho corazón", C_INFO, False),
            ("", None, False),
            ("¡Gracias por jugar!", C_GOOD, True),
        ]
        w, h = 58, len(lines) + 5
        x0, y0 = cols // 2 - w // 2, max(1, rows // 2 - h // 2)
        self.box(fr, x0, y0, w, h)
        for i, (t, c, b) in enumerate(lines):
            if t:
                fr.text(cols // 2 - len(t) // 2, y0 + 2 + i, t, c, C_PANEL, b)
        bt = "[ENTER] Volver"
        fr.text(cols // 2 - len(bt) // 2, y0 + h - 2, bt, C_GOOD, C_PANEL, True)
