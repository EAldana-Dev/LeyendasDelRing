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
from .career import career_record, career_tag, load_career
from .promesa import load_promesa, record as promesa_record, rank_text
from .controls import label as L
from . import records
from .achievements import achievement_rows
from .tournament import tourney_active, tourney_tag


def howto_lines():
    """Ayuda de 'Cómo jugar' con las teclas que el jugador tiene configuradas."""
    return [
        ("MOVIMIENTO", None),
        (f"{L('left')}/{L('right')}/{L('up')}/{L('down')} o flechas", "moverte por todo el ring (también en diagonal)"),
        ("", "giras solo hacia el rival, con velocidad limitada"),
        ("GOLPES", None),
        (f"{L('jab')}  {L('cross')}  {L('hook')}  {L('upper')}", "jab · recto · gancho · uppercut"),
        (f"{L('body')}  {L('bjab')}  {L('bcross')}  {L('bupper')}", "al cuerpo: gancho · jab · recto · uppercut"),
        (f"{L('slip')} · {L('guard')}", "esquiva (abre contragolpe) · guardia alta"),
        (f"{L('clinch')} · {L('wind')}", "amarre (respiras) · segundo aire (una vez, muy lastimado)"),
        ("PIES", None),
        (f"{L('pivot')} / {L('dpivot')}", "pivote / pivote dinámico alrededor del rival"),
        (f"{L('feint')} · {L('stepin')} · {L('stepback')}", "finta · entrada · salida"),
        ("REGLAS", None),
        ("", "golpe bajo o pegar en el break: advertencia, -1, -1, descalificado"),
        ("", "más de 2 amarres por round también es falta"),
        ("", "un corte o un ojo cerrado pueden hacer que el médico pare la pelea"),
        ("AL TERMINAR", None),
        ("T · V · G", "tarjetas por round · ver la repetición del KO · guardarla"),
        ("CONSEJOS", None),
        ("", "pega desde el costado: atraviesa la guardia"),
        ("", "no te quedes en las cuerdas: ahí no respiras"),
        ("", "varía tus combinaciones o la CPU te va a leer"),
        ("", "las teclas se cambian en OPCIONES"),
    ]


class _QuietApp:
    """Envoltura para la pelea de fondo: sin campana."""

    def __init__(self, app):
        self.app = app
        self.inp = app.inp

    def bell(self):
        pass

    def sfx(self, *a):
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
        self.panel = None            # None, 'howto', 'credits', 'stats', 'confirm_new'
        self.saved = load_career()
        self.prom = load_promesa()
        self.kind_sel = 1
        self.bg_match = None
        self.new_bg_match()

    def new_bg_match(self):
        a, b = random.sample(range(len(BOXERS)), 2)
        m = Match(_QuietApp(self.app), BOXERS[a], BOXERS[b], 99, 99999, 2, demo=True)
        m.phase = 'fight'
        self.bg_match = m
        self.bg_t = 0.0

    def items(self):
        out = [('quick', "PELEA RÁPIDA"), ('versus', "2 JUGADORES (MISMO TECLADO)")]
        if self.prom and not self.prom['retired']:
            pr = self.prom
            out.append(('promesa', f"CONTINUAR PROMESA  ({pr['me']['short']} · {promesa_record(pr)} · {rank_text(pr)})"))
        if self.saved:
            b = BOXERS[self.saved['boxer']]
            out.append(('continue', f"CONTINUAR LEYENDA  ({b.short} · {career_tag(self.saved)})"))
        out.append(('new', "NUEVA CARRERA"))
        t = getattr(self.app, 'tourney', None)
        if tourney_active(t):
            out.append(('tourney', f"CONTINUAR TORNEO  ({BOXERS[t['me']].short} · {tourney_tag(t)})"))
        else:
            out.append(('tourney', "TORNEO DE 8"))
        out += [('historicas', "PELEAS HISTÓRICAS"), ('leyendas', "ENCICLOPEDIA DE LEYENDAS"),
                ('training', "ENTRENAMIENTO"), ('roster', "CREAR BOXEADOR"),
                ('demo', "VER UNA PELEA (CPU vs CPU)"),
                ('replays', "REPETICIONES"), ('stats', "ESTADÍSTICAS"), ('logros', "LOGROS"),
                ('howto', "CÓMO JUGAR"), ('options', "OPCIONES"), ('credits', "CRÉDITOS"), ('quit', "SALIR")]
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
        if self.panel == 'confirm_promesa':
            if inp.pressed('s', 'y', 'enter'):
                self.panel = None
                return 'promesa_create'
            if inp.pressed('n', 'esc', 'backspace'):
                self.panel = None
            return None
        if self.panel == 'new_kind':
            if inp.pressed('w', 'up', 'a', 'left', 's', 'down', 'd', 'right'):
                self.kind_sel = 1 - self.kind_sel
            pick = None
            if inp.pressed('l'):
                pick = 0
            elif inp.pressed('p'):
                pick = 1
            elif inp.pressed('enter', ' '):
                pick = self.kind_sel
            if inp.pressed('esc', 'backspace'):
                self.panel = None
            elif pick == 0:
                self.panel = 'confirm_new' if self.saved else None
                if not self.saved:
                    return 'career_pick'
            elif pick == 1:
                active = self.prom and not self.prom['retired']
                self.panel = 'confirm_promesa' if active else None
                if not active:
                    return 'promesa_create'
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
            if act == 'promesa':
                return 'promesa'
            if act == 'new':
                self.panel = 'new_kind'
                return None
            if act in ('demo', 'training', 'options', 'tourney', 'roster', 'replays', 'versus', 'historicas',
                       'leyendas'):
                return act
            if act in ('stats', 'logros'):
                self.stats = records.load_stats()
                self.panel = act
                return None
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
        gap = 2 if rows - title_rows - 4 >= len(items) * 2 + 3 else 1
        h = len(items) * gap + 3 - (gap - 1)
        x0 = cols // 2 - w // 2
        y0 = max(title_rows + 2, (rows - h) // 2 + 2)
        if y0 + h > rows - 2:
            y0 = max(title_rows + 1, rows - 2 - h)
        self.box(fr, x0, y0, w, h)
        for i, (act, t) in enumerate(items):
            sel = i == self.sel
            line = f"»  {t}  «" if sel else t
            col = C_GOLD if sel else (C_BAD if act == 'quit' else C_WHITE)
            fr.text(cols // 2 - len(line) // 2, y0 + 1 + gap // 2 + gap * i, line, col, C_PANEL, sel)
        hint = "W/S elegir · ENTER aceptar · Q salir"
        fr.text(cols // 2 - len(hint) // 2, rows - 2, hint, C_DIM, None)
        cred = f"Un juego de {AUTHOR}"
        fr.text(cols // 2 - len(cred) // 2, rows - 1, cred, C_GOLD, None, True)
        if self.panel == 'howto':
            self.draw_howto(fr)
        elif self.panel == 'credits':
            self.draw_credits(fr)
        elif self.panel == 'stats':
            self.draw_stats(fr)
        elif self.panel == 'logros':
            self.draw_achievements(fr)
        elif self.panel == 'new_kind':
            self.draw_new_kind(fr)
        elif self.panel == 'confirm_promesa':
            pw, ph = 60, 7
            px0, py0 = cols // 2 - pw // 2, rows // 2 - ph // 2
            self.box(fr, px0, py0, pw, ph)
            pr = self.prom
            l1 = "¿Empezar una promesa nueva?"
            l2 = f"Se borra la actual ({pr['me']['short']} · {promesa_record(pr)})"
            l3 = "[S] Sí, empezar de cero     [N] No"
            fr.text(cols // 2 - len(l1) // 2, py0 + 2, l1, C_GOLD, C_PANEL, True)
            fr.text(cols // 2 - len(l2) // 2, py0 + 3, l2, C_WARN, C_PANEL)
            fr.text(cols // 2 - len(l3) // 2, py0 + 5, l3, C_GOOD, C_PANEL, True)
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

    def draw_new_kind(self, fr):
        cols, rows = fr.cols, fr.rows
        opts = [
            ("LEYENDA", "Elige a una leyenda ya hecha y sube una escalera de 8 rivales",
             "hasta el título. Directo a pelear."),
            ("PROMESA", "Empiezas de cero con 19 años: aprendes cada golpe, entrenas en el",
             "costal, tomas decisiones, das conferencias y subes en el ranking."),
        ]
        pw, ph = 76, 14
        px0, py0 = cols // 2 - pw // 2, rows // 2 - ph // 2
        self.box(fr, px0, py0, pw, ph)
        t = "NUEVA CARRERA: ¿CÓMO QUIERES EMPEZAR?"
        fr.text(cols // 2 - len(t) // 2, py0 + 1, t, C_GOLD, C_PANEL, True)
        for i, (name, d1, d2) in enumerate(opts):
            sel = i == self.kind_sel
            y = py0 + 3 + i * 4
            line = f"» [{name[0]}] {name} «" if sel else f"  [{name[0]}] {name}"
            fr.text(px0 + 4, y, line, C_GOLD if sel else C_WHITE, C_PANEL, True)
            fr.text(px0 + 8, y + 1, d1, C_WHITE if sel else C_DIM, C_PANEL)
            fr.text(px0 + 8, y + 2, d2, C_WHITE if sel else C_DIM, C_PANEL)
        h = "W/S elegir · ENTER aceptar · ESC volver"
        fr.text(cols // 2 - len(h) // 2, py0 + ph - 2, h, C_GOOD, C_PANEL)

    def box(self, fr, x0, y0, w, h):
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        fr.text(x0, y0, '╭' + '─' * (w - 2) + '╮', 0x5A5A7A, C_PANEL)
        for y in range(y0 + 1, y0 + h - 1):
            fr.text(x0, y, '│', 0x5A5A7A, C_PANEL)
            fr.text(x0 + w - 1, y, '│', 0x5A5A7A, C_PANEL)
        fr.text(x0, y0 + h - 1, '╰' + '─' * (w - 2) + '╯', 0x5A5A7A, C_PANEL)

    def draw_stats(self, fr):
        cols, rows = fr.cols, fr.rows
        lines = records.stats_lines(getattr(self, 'stats', None) or records.load_stats())
        w, h = min(cols - 2, 80), len(lines) + 7
        x0, y0 = cols // 2 - w // 2, max(1, rows // 2 - h // 2)
        self.box(fr, x0, y0, w, h)
        t = "ESTADÍSTICAS"
        fr.text(cols // 2 - len(t) // 2, y0 + 1, t, C_GOLD, C_PANEL, True)
        for i, (k, v) in enumerate(lines):
            fr.text(x0 + 4, y0 + 3 + i, k, C_INFO, C_PANEL, True)
            fr.text(x0 + 21, y0 + 3 + i, v[:w - 24], C_WHITE, C_PANEL)
        sub = "Peleas rápidas y de carrera (no cuentan el demo ni el entrenamiento)"
        fr.text(cols // 2 - len(sub) // 2, y0 + h - 3, sub[:w - 4], C_DIM, C_PANEL)
        b = "[ENTER] Volver"
        fr.text(cols // 2 - len(b) // 2, y0 + h - 2, b, C_GOOD, C_PANEL, True)

    def draw_achievements(self, fr):
        cols, rows = fr.cols, fr.rows
        lines = achievement_rows(getattr(self, 'stats', None) or records.load_stats())
        got = sum(1 for _, _, d in lines if d)
        w = min(cols - 2, 100)
        vis = min(len(lines), rows - 7)
        h = vis + 6
        x0, y0 = cols // 2 - w // 2, max(0, rows // 2 - h // 2)
        self.box(fr, x0, y0, w, h)
        t = f"LOGROS   {got}/{len(lines)}"
        fr.text(cols // 2 - len(t) // 2, y0 + 1, t, C_GOLD, C_PANEL, True)
        for i, (name, desc, date) in enumerate(lines[:vis]):
            y = y0 + 3 + i
            if date:
                fr.text(x0 + 3, y, "◆", C_GOLD, C_PANEL, True)
                fr.text(x0 + 5, y, name, C_WHITE, C_PANEL, True)
                fr.text(x0 + w - 13, y, date, C_DIM, C_PANEL)
            else:
                fr.text(x0 + 3, y, "·", C_DIM, C_PANEL)
                fr.text(x0 + 5, y, name, 0x7A7A8A, C_PANEL)
            fr.text(x0 + 30, y, desc[:w - 44], C_INFO if date else C_DIM, C_PANEL)
        b = "[ENTER] Volver"
        fr.text(cols // 2 - len(b) // 2, y0 + h - 2, b, C_GOOD, C_PANEL, True)

    def draw_howto(self, fr):
        cols, rows = fr.cols, fr.rows
        lines = howto_lines()
        w, h = min(fr.cols - 2, 98), len(lines) + 6
        x0, y0 = cols // 2 - w // 2, max(0, rows // 2 - h // 2)
        self.box(fr, x0, y0, w, h)
        t = "CÓMO JUGAR"
        fr.text(cols // 2 - len(t) // 2, y0 + 1, t, C_GOLD, C_PANEL, True)
        for i, (k, d) in enumerate(lines):
            y = y0 + 3 + i
            if d is None:
                fr.text(x0 + 3, y, k, C_RED, C_PANEL, True)
            else:
                fr.text(x0 + 5, y, k, C_INFO, C_PANEL, True)
                fr.text(x0 + 27, y, d[:w - 29], C_WHITE, C_PANEL)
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
