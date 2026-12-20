"""Pantalla de selección de boxeadores y opciones de la pelea rápida.
"""

import math
import random

from .config import C_BLUE, C_DIM, C_GOLD, C_GOOD, C_PANEL, C_RED, C_WHITE, LEN_OPTS, ROUND_OPTS
from .util import clamp, shade
from .font import big_text, big_text_width
from .surface import Surface
from .data import BOXERS, DIFFICULTIES, STYLES, weight_class, weight_name
from .fighter_gfx import draw_fighter
from .arena import menu_bg
from .fighter import DummyMatch, Fighter


class SelectScene:
    def __init__(self, app, prev=None, career_pick=False, training=False, tourney_pick=False, versus=False):
        self.app = app
        self.versus = versus
        self.same_w = False              # rival: solo de la misma categoría de peso
        if prev:
            self.ip, self.ic, self.opts = prev
        else:
            self.ip, self.ic, self.opts = 0, 1, [1, 1, 1]
        n = len(BOXERS)                  # la lista cambia si creas o borras boxeadores
        self.ip, self.ic = self.ip % n, self.ic % n
        self.step = 0
        self.row = 0
        self.t = 0.0
        self.bg_cache = None
        self.career_pick = career_pick
        self.tourney_pick = tourney_pick
        self.training = training
        self.make_previews()

    def make_previews(self):
        self.fp = Fighter(BOXERS[self.ip], 'red', 0, 1.5)
        self.fc = Fighter(BOXERS[self.ic], 'blue', 0, 1.5, cpu=True)
        self.fp.lock_ang, self.fc.lock_ang = 0.55, math.pi - 0.55     # vista 3/4
        self.fp.guard_on = self.fc.guard_on = True
        self.dummy = Fighter(BOXERS[0], 'red', 99, 1.5)
        self.show_t = [random.uniform(1.0, 2.5), random.uniform(2.0, 3.5)]

    def update(self, dt, inp):
        self.t += dt
        n = len(BOXERS)
        if inp.pressed('ctrl-c'):
            return 'quit'
        left = inp.pressed('a', 'left')
        right = inp.pressed('d', 'right')
        if self.step == 0:
            if left or right:
                self.ip = (self.ip + (1 if right else -1)) % n
                self.make_previews()
            if inp.pressed('enter', ' '):
                if self.career_pick:
                    return ('career_new', self.ip)
                if self.tourney_pick:
                    return ('tourney_new', self.ip)
                self.step = 1
            if inp.pressed('esc', 'backspace', 'q'):
                return 'menu'
        elif self.step == 1:
            if left or right:
                self.ic = self.next_rival(1 if right else -1)
                self.make_previews()
            if inp.pressed('f'):
                self.same_w = not self.same_w
                if self.same_w and not self.ok_rival(self.ic):
                    self.ic = self.next_rival(1)
                self.make_previews()
            if inp.pressed('r'):
                pool = [i for i in range(n) if self.ok_rival(i)] or list(range(n))
                self.ic = random.choice(pool)
                self.make_previews()
            if inp.pressed('enter', ' '):
                if self.training:
                    return ('training', self.ip, self.ic)
                self.step = 2
                self.row = 0
            if inp.pressed('esc', 'backspace'):
                self.step = 0
            if inp.pressed('q'):
                return 'quit'
        else:
            rows_ = [0, 1, 3] if self.versus else [0, 1, 2, 3]     # en 2 jugadores no hay dificultad
            if self.row not in rows_:
                self.row = 0
            if inp.pressed('w', 'up'):
                self.row = rows_[(rows_.index(self.row) - 1) % len(rows_)]
            if inp.pressed('s', 'down'):
                self.row = rows_[(rows_.index(self.row) + 1) % len(rows_)]
            if self.row < 3 and (left or right):
                lens = [len(ROUND_OPTS), len(LEN_OPTS), len(DIFFICULTIES)]
                self.opts[self.row] = (self.opts[self.row] + (1 if right else -1)) % lens[self.row]
            if inp.pressed('enter'):
                return ('versus' if self.versus else 'start', self.ip, self.ic, self.opts[:])
            if inp.pressed('esc', 'backspace'):
                self.step = 1
            if inp.pressed('q'):
                return 'quit'
        dm = DummyMatch()
        for i, f in enumerate((self.fp, self.fc)):
            f.stamina = 100.0
            f.update(dt, self.dummy, dm)
            self.show_t[i] -= dt
            if self.show_t[i] <= 0 and f.state == 'idle':
                self.show_t[i] = random.uniform(1.8, 3.5)
                f.guard_on = False
                combo = random.choice([['jab', 'cross'], ['jab', 'jab', 'cross'], ['hook', 'upper'],
                                       ['body', 'hook'], ['cross', 'hook', 'cross'], ['bjab', 'cross'],
                                       ['bcross', 'hook'], ['bupper', 'upper']])
                f.request_punch(combo[0])
                f.queued = combo[1]
                f.queued_t = 1.0
            elif f.state == 'idle' and not f.queued:
                f.guard_on = True
        return None

    def ok_rival(self, i):
        return not self.same_w or weight_class(BOXERS[i]) == weight_class(BOXERS[self.ip])

    def next_rival(self, d):
        """Siguiente rival en la dirección d (respetando el filtro de peso, si hay alguno de ese peso)."""
        n = len(BOXERS)
        i = self.ic
        for _ in range(n):
            i = (i + d) % n
            if self.ok_rival(i) and i != self.ip:
                return i
        return (self.ic + d) % n

    def get_bg(self, W, H):
        if self.bg_cache and self.bg_cache.w == W and self.bg_cache.h == H:
            return self.bg_cache
        self.bg_cache = menu_bg(W, H)
        return self.bg_cache

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        cv = Surface(W, H, 0)
        cv.px = self.get_bg(W, H).px[:]
        text_rows = 12
        title_scale = 2 if W >= big_text_width("LEYENDAS DEL RING", 2) + 6 else 1
        title_h = 5 * title_scale + 4
        big_text(cv, "LEYENDAS DEL RING", W / 2, 2, title_scale, C_GOLD)
        feet = H - 2 * (text_rows + 1)
        ppm = max(6.0, (feet - title_h - 6) / 2.2)
        lx, rx = W * 0.27, W * 0.73
        solo = (self.career_pick or self.tourney_pick) and self.step == 0
        if solo:
            lx = W * 0.5
        for x, f in ((lx, self.fp), (rx, self.fc)):
            if solo and f is self.fc:
                continue
            cv.tint_ellipse(x, feet, 1.1 * ppm, 0.22 * ppm, toward=0xFFF2C0, t=0.18)
            for yy in range(int(title_h), int(feet)):
                t = (yy - title_h) / max(1, feet - title_h)
                hw = (0.15 + 0.95 * t) * ppm
                cv.tint_ellipse(x, yy, hw, 0.6, toward=0xFFF2C0, t=0.05)
            cv.tint_ellipse(x, feet, 0.5 * ppm, 0.12 * ppm, k=0.5)
            draw_fighter(cv, f, x, feet, ppm)
        if not solo:
            big_text(cv, "VS", W / 2, feet - 1.3 * ppm, 3 if W > 120 else 2, C_RED)
        fr.blit(cv, 0, 0)
        if solo:
            sub = "TORNEO DE 8: ELIGE TU BOXEADOR" if self.tourney_pick else "CARRERA: ELIGE TU BOXEADOR"
        elif self.training:
            sub = ["ENTRENAMIENTO: ELIGE TU BOXEADOR", "ELIGE A TU COMPAÑERO DE SPARRING"][min(self.step, 1)]
        elif self.versus:
            sub = ["JUGADOR 1 (ROJO): ELIGE TU PELEADOR", "JUGADOR 2 (AZUL): ELIGE TU PELEADOR",
                   "CONFIGURA LA PELEA"][self.step]
        else:
            sub = ["ELIGE A TU PELEADOR", "ELIGE A TU RIVAL (CPU)", "CONFIGURA LA PELEA"][self.step]
        fr.text(cols // 2 - len(sub) // 2, title_h // 2 + 1, sub, C_WHITE, None, True)
        ty = int(feet / 2) + 1
        for side, (x, f, idx) in enumerate(((lx, self.fp, self.ip), (rx, self.fc, self.ic))):
            if solo and side == 1:
                continue
            self.draw_card(fr, int(x), ty, f.prof, side, active=(self.step == side))
        if self.step == 2:
            self.draw_options(fr)
        if self.step == 0:
            hint = "A/D cambiar   ENTER elegir   ESC menú"
        elif self.step == 1:
            hint = (f"A/D cambiar   R aleatorio   F solo de su peso: {'SÍ' if self.same_w else 'no'}   "
                    f"ENTER {'¡a entrenar!' if self.training else 'elegir'}   ESC atrás")
        else:
            hint = "W/S opción   A/D cambiar   ENTER ¡a pelear!   ESC atrás"
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint, C_DIM, 0x000000)

    def draw_card(self, fr, cx, y, prof, side, active):
        col = C_RED if side == 0 else C_BLUE
        name = prof.name.upper()
        if active:
            name = f"◀  {name}  ▶"
        fr.text(cx - len(name) // 2, y, name, col if active else shade(col, 0.75), None, True)
        if active:
            i = BOXERS.index(prof) if prof in BOXERS else 0
            tag = f"{i + 1}/{len(BOXERS)}" + ("  · creado por ti" if prof.custom else "")
            fr.text(cx - len(tag) // 2, y - 1, tag, C_DIM, None)
        sub = f"«{prof.nick}» · {prof.country} · {prof.height:.2f} m"
        fr.text(cx - len(sub) // 2, y + 1, sub, C_WHITE, None)
        st = f"Estilo: {STYLES[prof.style]['label']} · {weight_name(prof)}"
        fr.text(cx - len(st) // 2, y + 2, st, C_DIM, None)
        reach10 = int(clamp(round((prof.reach - 0.88) / 0.025), 1, 10))
        stats = [("Velocidad", prof.speed), ("Potencia", prof.power), ("Mentón", prof.chin),
                 ("Resistencia", prof.stamina), ("Defensa", prof.defense), ("Alcance", reach10)]
        x0 = cx - 12
        for i, (lab, v) in enumerate(stats):
            fr.text(x0, y + 3 + i, f"{lab:<12}", C_DIM, None)
            c = 0x4CD964 if v >= 9 else (0xF5C542 if v >= 7 else 0xFF8C42)
            fr.text(x0 + 12, y + 3 + i, '█' * v, c, None)
            fr.text(x0 + 12 + v, y + 3 + i, '░' * (10 - v), 0x3A3A4A, None)
        d = prof.desc
        if len(d) > 46:
            cut = d.rfind(' ', 0, 46)
            l1, l2 = d[:cut], d[cut + 1:]
        else:
            l1, l2 = d, ''
        fr.text(cx - len(l1) // 2, y + 9, l1, 0xB8B8C8, None)
        if l2:
            fr.text(cx - len(l2) // 2, y + 10, l2, 0xB8B8C8, None)

    def draw_options(self, fr):
        cols, rows = fr.cols, fr.rows
        w = 44
        h = 9
        x0 = cols // 2 - w // 2
        y0 = max(3, rows // 2 - h // 2 - 2)
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        fr.text(x0, y0, '╭' + '─' * (w - 2) + '╮', 0x5A5A7A, C_PANEL)
        fr.text(x0, y0 + h - 1, '╰' + '─' * (w - 2) + '╯', 0x5A5A7A, C_PANEL)
        vals = [f"{ROUND_OPTS[self.opts[0]]} rounds",
                f"{LEN_OPTS[self.opts[1]] // 60}:{LEN_OPTS[self.opts[1]] % 60:02d} min por round",
                DIFFICULTIES[self.opts[2]][0]]
        labels = ["Rounds", "Duración", "Dificultad"]
        if self.versus:
            vals[2] = "no aplica (2 jugadores)"
        for i in range(3):
            sel = self.row == i
            line = f"{labels[i]:<11} {'◀ ' if sel else '  '}{vals[i]:<20}{' ▶' if sel else ''}"
            fr.text(x0 + 3, y0 + 2 + i, line, C_GOLD if sel else C_WHITE, C_PANEL, sel)
        go = "»  ¡A PELEAR!  «" if self.row == 3 else "   ¡A PELEAR!   "
        fr.text(cols // 2 - len(go) // 2, y0 + 6, go, C_GOOD if self.row == 3 else C_DIM, C_PANEL, True)
        if self.versus:
            from .controls import vs_help
            lines = ["J1 (rojo)"] + vs_help(0) + ["J2 (azul)"] + vs_help(1)
            if not getattr(self.app.inp, 'kitty', False):
                lines += ["", "Ojo: esta terminal no avisa cuando sueltas una tecla; si los dos mantienen",
                          "teclas a la vez, se estorban. Mejor en kitty, foot, WezTerm o Ghostty."]
            w2 = min(cols - 4, max(len(l) for l in lines) + 4)
            x2, y2 = cols // 2 - w2 // 2, y0 + h
            for i in range(len(lines) + 2):
                fr.text(x2, y2 + i, ' ' * w2, C_WHITE, C_PANEL)
            for i, l in enumerate(lines):
                col = (C_RED if l.startswith('J1') else C_BLUE) if l.startswith('J') else (
                    C_DIM if l.startswith(('Ojo', 'teclas')) else C_WHITE)
                fr.text(x2 + 2, y2 + 1 + i, l[:w2 - 4], col, C_PANEL, l.startswith('J'))
