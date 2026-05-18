"""Modo carrera: escalera de leyendas, guardado en disco y su pantalla.
"""

import json
import math
import os

from .config import C_BLUE, C_DIM, C_GOLD, C_GOOD, C_PANEL, C_RED, C_WARN
from .font import big_text, big_text_width
from .surface import Surface
from .data import BOXERS, DIFFICULTIES
from .fighter_gfx import draw_fighter
from .arena import menu_bg
from .fighter import DummyMatch, Fighter


CAREER_PATH = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'),
                           'leyendas_del_ring', 'carrera.json')
CAREER_ROUNDS = [3, 3, 4, 4, 5, 6, 6, 8]
CAREER_DIFF = [0, 0, 1, 1, 2, 2, 3, 3]
CAREER_TITLES = ["Pelea de preparación", "Pelea de preparación", "Eliminatoria regional",
                 "Eliminatoria regional", "Eliminatoria mundial", "Semifinal mundial",
                 "Final eliminatoria", "PELEA POR EL TÍTULO MUNDIAL"]


def boxer_rating(b):
    return b.speed + b.power + b.chin + b.stamina + b.defense


def load_career():
    try:
        with open(CAREER_PATH, encoding='utf-8') as fh:
            c = json.load(fh)
        if not (0 <= c['boxer'] < len(BOXERS)) or any(not (0 <= i < len(BOXERS)) for i in c['ladder']):
            return None
        return c
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_career(c):
    try:
        os.makedirs(os.path.dirname(CAREER_PATH), exist_ok=True)
        tmp = CAREER_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(c, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, CAREER_PATH)
        return True
    except OSError:
        return False


def new_career(ip):
    ladder = sorted((i for i in range(len(BOXERS)) if i != ip), key=lambda i: (boxer_rating(BOXERS[i]), i))
    return dict(boxer=ip, ladder=ladder, pos=0, w=0, l=0, d=0, ko=0, log=[], champ=False)


def career_record(c):
    return f"{c['w']}-{c['l']}-{c['d']}  ({c['ko']} KO)"


def career_fight_params(c):
    i = min(c['pos'], len(c['ladder']) - 1)
    k = min(i, len(CAREER_ROUNDS) - 1)
    return c['ladder'][i], CAREER_ROUNDS[k], CAREER_DIFF[k], CAREER_TITLES[k]


def career_register(c, m):
    """Anota el resultado de la pelea m en la carrera c. Devuelve un texto para mostrar."""
    res = m.result
    if not res:
        return ""
    opp = m.c.prof.short
    win = res['winner']
    if win is m.p:
        c['w'] += 1
        if res['method'].startswith(('KO', 'TKO')):
            c['ko'] += 1
        c['pos'] += 1
        out = 'G'
        if c['pos'] >= len(c['ladder']):
            c['champ'] = True
        txt = f"¡Venciste a {opp} por {res['method']}!"
    elif win is None:
        c['d'] += 1
        out = 'E'
        txt = f"Empate con {opp}. Hay que ganarle para avanzar."
    else:
        c['l'] += 1
        out = 'P'
        txt = f"Perdiste con {opp} ({res['method']}). Revancha cuando quieras."
    c['log'].append(dict(opp=m.c.prof.short, res=out, method=res['method'], round=res['round']))
    c['log'] = c['log'][-40:]
    save_career(c)
    return txt


class CareerScene:
    def __init__(self, app, career, note=""):
        self.app = app
        self.c = career
        self.note = note
        self.t = 0.0
        self.bg = None
        self.me = Fighter(BOXERS[career['boxer']], 'red', 0, 1.5)
        self.me.lock_ang = 0.55
        self.me.guard_on = True
        if career['champ']:
            self.me.state = 'win'
        self.opp = None
        if not career['champ']:
            oi = career_fight_params(career)[0]
            self.opp = Fighter(BOXERS[oi], 'blue', 0, 1.5, cpu=True)
            self.opp.lock_ang = math.pi - 0.55
            self.opp.guard_on = True
        self.dummy = Fighter(BOXERS[0], 'red', 99, 1.5)

    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        dm = DummyMatch()
        for f in (self.me, self.opp):
            if f is not None:
                f.stamina = 100.0
                f.update(dt, self.dummy, dm)
        if inp.pressed('esc', 'm', 'q'):
            return 'menu'
        if inp.pressed('enter', ' ') and self.t > 0.3:
            return 'menu' if self.c['champ'] else 'career_fight'
        return None

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = menu_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        c = self.c
        title = "CAMPEÓN DEL MUNDO" if c['champ'] else "CARRERA"
        sc = 2 if W >= big_text_width(title, 2) + 6 else 1
        big_text(cv, title, W / 2, 2, sc, C_GOLD)
        feet = H - 8
        ppm = max(6.0, (feet - 5 * sc - 10) / 2.5)
        lx, rx = W * 0.15, W * 0.84
        for x, f in ((lx, self.me), (rx, self.opp)):
            if f is None:
                continue
            cv.tint_ellipse(x, feet, 1.0 * ppm, 0.2 * ppm, toward=0xFFF2C0, t=0.18)
            draw_fighter(cv, f, x, feet, ppm)
        if c['champ']:
            # cinturón de campeón
            bx, by = lx, feet - 1.0 * ppm
            cv.rect(bx - 0.3 * ppm, by - 0.06 * ppm, bx + 0.3 * ppm, by + 0.06 * ppm, 0x2A1A10)
            cv.ellipse(bx, by, 0.12 * ppm, 0.10 * ppm, C_GOLD)
        fr.blit(cv, 0, 0)
        me = BOXERS[c['boxer']]
        y0 = 5 * sc // 2 + 3
        t1 = f"{me.name.upper()}  ·  Récord {career_record(c)}"
        fr.text(cols // 2 - len(t1) // 2, y0, t1, C_RED, None, True)
        if self.note:
            fr.text(cols // 2 - len(self.note) // 2, y0 + 1, self.note, C_GOOD if self.note.startswith('¡V') else C_WARN, None, True)
        # escalera
        w = 52
        x0 = cols // 2 - w // 2
        yy = y0 + 3
        for i, oi in enumerate(c['ladder']):
            b = BOXERS[oi]
            if i < c['pos']:
                mark, col = "✓", C_GOOD
            elif i == c['pos'] and not c['champ']:
                mark, col = "▶", C_GOLD
            else:
                mark, col = "·", C_DIM
            k = min(i, len(CAREER_ROUNDS) - 1)
            line = f"{mark} {i + 1}. {b.name:<24} {CAREER_ROUNDS[k]:>2} rounds  {DIFFICULTIES[CAREER_DIFF[k]][0]:<8}"
            fr.text(x0, yy + i, line[:w + 6], col, C_PANEL if i == c['pos'] else None, i == c['pos'])
        yy += len(c['ladder']) + 1
        if c['champ']:
            msg = "¡Venciste a todas las leyendas! Eres el campeón indiscutible."
            fr.text(cols // 2 - len(msg) // 2, yy, msg, C_GOLD, None, True)
        else:
            oi, rnds, diff, ttl = career_fight_params(c)
            s1 = f"Próxima: {ttl}"
            s2 = f"vs {BOXERS[oi].name}  «{BOXERS[oi].nick}»  ·  {rnds} rounds  ·  {DIFFICULTIES[diff][0]}"
            fr.text(cols // 2 - len(s1) // 2, yy, s1, C_GOLD, None, True)
            fr.text(cols // 2 - len(s2) // 2, yy + 1, s2, C_BLUE, None)
        if c['log']:
            last = "  ".join(f"{e['res']}:{e['opp']}" for e in c['log'][-6:])
            s3 = f"Últimas: {last}"
            fr.text(cols // 2 - len(s3) // 2, yy + 3, s3[:cols - 2], C_DIM, None)
        hint = "[ENTER] Volver al menú" if c['champ'] else "[ENTER] ¡A pelear!   [ESC] Menú (se guarda tu carrera)"
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint, C_GOOD, 0x000000, True)
