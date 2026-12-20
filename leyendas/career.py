"""Modo carrera: escalera de leyendas, defensas del título, campamento e historial.

Se guarda en ~/.local/share/leyendas_del_ring/carrera.json.
Etapas: subir la escalera (8 rivales) → campeón (defensas del título contra
retadores) → si pierdes el título, revancha contra quien te lo quitó.
"""

import json
import math
import os

from .config import C_BAD, C_BLUE, C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_RED, C_WARN, C_WHITE, DATA_DIR
from .font import big_text, big_text_width
from .surface import Surface
from .data import BOXERS, BUILTIN_COUNT, DIFFICULTIES, Boxer, boxer_index
from .fighter_gfx import draw_fighter
from .arena import menu_bg
from .fighter import DummyMatch, Fighter
from . import records


CAREER_PATH = os.path.join(DATA_DIR, 'carrera.json')
CAREER_ROUNDS = [3, 3, 4, 4, 5, 6, 6, 8]
CAREER_DIFF = [0, 0, 1, 1, 2, 2, 3, 3]
CAREER_TITLES = ["Pelea de preparación", "Pelea de preparación", "Eliminatoria regional",
                 "Eliminatoria regional", "Eliminatoria mundial", "Semifinal mundial",
                 "Final eliminatoria", "PELEA POR EL TÍTULO MUNDIAL"]
TITLE_ROUNDS, TITLE_DIFF = 10, 3          # defensas y revanchas por el título

# campamento: atributos que se pueden entrenar (máximo +3 cada uno y 12 en total)
CAMP_ATTRS = [('speed', "Velocidad"), ('power', "Potencia"), ('chin', "Mentón"),
              ('stamina', "Resistencia"), ('defense', "Defensa")]
CAMP_MAX_BOOST, STAT_CAP = 3, 12

CAREER_DEFAULTS = dict(pos=0, w=0, l=0, d=0, ko=0, log=[], champ=False, defenses=0, points=0, boost={},
                       nemesis=None, rematch=None, titles=0)


def boxer_rating(b):
    return b.speed + b.power + b.chin + b.stamina + b.defense


def _resolve_ids(c):
    """Las posiciones de los boxeadores cambian si creas o borras boxeadores: se ubican por su id."""
    if 'boxer_id' in c:
        bi = boxer_index(c['boxer_id'])
        if bi is None:
            return False                       # borraron al boxeador de la carrera
        c['boxer'] = bi
    ids = c.get('ladder_ids')
    if ids:
        ladder = []
        for k, bid in enumerate(ids):
            i = boxer_index(bid)
            if i is None or i == c['boxer'] or i in ladder:
                # el rival ya no existe: lo reemplaza una leyenda que no esté en la escalera
                i = next(j for j in range(BUILTIN_COUNT) if j != c['boxer'] and j not in ladder and j not in
                         [boxer_index(x) for x in ids[k + 1:]])
            ladder.append(i)
        c['ladder'] = ladder
    for key in ('nemesis', 'rematch'):
        bid = c.get(key + '_id')
        if bid is not None:
            c[key] = boxer_index(bid)
    return True


def load_career():
    try:
        with open(CAREER_PATH, encoding='utf-8') as fh:
            c = json.load(fh)
        if not _resolve_ids(c):
            return None
        if not (0 <= c['boxer'] < len(BOXERS)) or any(not (0 <= i < len(BOXERS)) for i in c['ladder']):
            return None
        for k, v in CAREER_DEFAULTS.items():       # partidas guardadas con versiones anteriores
            c.setdefault(k, type(v)() if isinstance(v, (list, dict)) else v)
        if c['champ'] and c['titles'] == 0:
            c['titles'] = 1
        return c
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_career(c):
    c['boxer_id'] = BOXERS[c['boxer']].id
    c['ladder_ids'] = [BOXERS[i].id for i in c['ladder']]
    for key in ('nemesis', 'rematch'):
        c[key + '_id'] = BOXERS[c[key]].id if c.get(key) is not None else None
    try:
        os.makedirs(os.path.dirname(CAREER_PATH), exist_ok=True)
        tmp = CAREER_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(c, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, CAREER_PATH)
        return True
    except OSError:
        return False


def new_career(ip, size=8):
    """La escalera: 8 rivales repartidos de menor a mayor nivel, el mejor al final."""
    others = sorted((i for i in range(len(BOXERS)) if i != ip), key=lambda i: (boxer_rating(BOXERS[i]), i))
    if len(others) > size:
        picks = sorted({round(k * (len(others) - 1) / (size - 1)) for k in range(size)})
        others = [others[k] for k in picks]
    c = dict(boxer=ip, ladder=others)
    for k, v in CAREER_DEFAULTS.items():
        c[k] = type(v)() if isinstance(v, (list, dict)) else v
    return c


def career_record(c):
    return f"{c['w']}-{c['l']}-{c['d']}  ({c['ko']} KO)"


def career_tag(c):
    """Resumen corto para el menú principal."""
    if c['champ']:
        return f"campeón · {c['defenses']} defensas"
    if c['pos'] >= len(c['ladder']):
        return "va por la revancha"
    return career_record(c)


def career_profile(c):
    """El boxeador del jugador con lo que ganó en el campamento."""
    b = BOXERS[c['boxer']]
    nb = Boxer(**dict(vars(b)))
    for attr, v in c.get('boost', {}).items():
        if hasattr(nb, attr):
            setattr(nb, attr, min(STAT_CAP, getattr(b, attr) + int(v)))
    return nb


def challengers(c):
    """Retadores al título: los mejores primero."""
    return sorted(c['ladder'], key=lambda i: (-boxer_rating(BOXERS[i]), i))


def career_fight_params(c):
    """(rival, rounds, dificultad, título de la pelea) de la próxima pelea."""
    n = len(c['ladder'])
    if c['pos'] < n:
        i = c['pos']
        k = min(i, len(CAREER_ROUNDS) - 1)
        title = CAREER_TITLES[k]
        if c.get('rematch') == c['ladder'][i]:
            title = "Revancha · " + title
        return c['ladder'][i], CAREER_ROUNDS[k], CAREER_DIFF[k], title
    if c['champ']:
        ch = challengers(c)
        return ch[c['defenses'] % len(ch)], TITLE_ROUNDS, TITLE_DIFF, f"Defensa del título #{c['defenses'] + 1}"
    opp = c['nemesis'] if c.get('nemesis') is not None else c['ladder'][-1]
    return opp, TITLE_ROUNDS, TITLE_DIFF, "Revancha por el título mundial"


def career_register(c, m):
    """Anota el resultado de la pelea m en la carrera c. Devuelve un texto para mostrar."""
    res = m.result
    if not res:
        return ""
    oi, _, _, title = career_fight_params(c)
    opp = BOXERS[oi].short
    n = len(c['ladder'])
    win = res['winner']
    stop = res['method'].startswith(('KO', 'TKO'))
    if win is m.p:
        c['w'] += 1
        if stop:
            c['ko'] += 1
        pts = 2 if stop else 1
        c['points'] += pts
        out = 'G'
        if c['pos'] < n:
            c['pos'] += 1
            c['rematch'] = None
            if c['pos'] >= n:
                c['champ'] = True
                c['titles'] += 1
                records.add_title()
                txt = f"¡CAMPEÓN DEL MUNDO! Venciste a {opp} por {res['method']}."
            else:
                txt = f"¡Venciste a {opp} por {res['method']}!"
        elif c['champ']:
            c['defenses'] += 1
            records.add_title(defense=True)
            txt = f"¡Retuviste el título ante {opp} ({res['method']})!"
        else:
            c['champ'] = True
            c['nemesis'] = None
            c['titles'] += 1
            records.add_title()
            txt = f"¡Recuperaste el título! Te vengaste de {opp}."
        txt += f"  +{pts} punto{'s' if pts > 1 else ''} de campamento"
    elif win is None:
        c['d'] += 1
        out = 'E'
        txt = (f"Empate con {opp}: el campeón retiene el título." if c['champ']
               else f"Empate con {opp}. Hay que ganarle para avanzar.")
    else:
        c['l'] += 1
        out = 'P'
        if c['pos'] < n:
            c['rematch'] = oi
            txt = f"Perdiste con {opp} ({res['method']}). Entrena y ve por la revancha."
        elif c['champ']:
            c['champ'] = False
            c['nemesis'] = oi
            txt = f"Perdiste el título ante {opp} ({res['method']}). ¡Ve por la revancha!"
        else:
            txt = f"{opp} te volvió a ganar ({res['method']}). El título sigue esperando."
    c['log'].append(dict(opp=opp, res=out, method=res['method'], round=res['round'], title=title))
    c['log'] = c['log'][-40:]
    save_career(c)
    return txt


def camp_spend(c, attr):
    """Gasta un punto de campamento en attr. Devuelve un mensaje."""
    b = BOXERS[c['boxer']]
    cur = c['boost'].get(attr, 0)
    if c['points'] <= 0:
        return "No tienes puntos: gana peleas para conseguirlos (KO vale doble)"
    if cur >= CAMP_MAX_BOOST:
        return "Ya entrenaste eso al máximo (+3)"
    if getattr(b, attr) + cur >= STAT_CAP:
        return f"Ya está en el tope ({STAT_CAP})"
    c['boost'][attr] = cur + 1
    c['points'] -= 1
    save_career(c)
    name = dict(CAMP_ATTRS)[attr]
    return f"¡{name} +1! Semanas de trabajo en el gimnasio."


class CareerScene:
    def __init__(self, app, career, note=""):
        self.app = app
        self.c = career
        self.note = note
        self.t = 0.0
        self.bg = None
        self.panel = None            # None, 'camp', 'history'
        self.camp_sel = 0
        self.camp_msg = ""
        self.me = Fighter(BOXERS[career['boxer']], 'red', 0, 1.5)
        self.me.lock_ang = 0.55
        self.me.guard_on = True
        if career['champ']:
            self.me.state = 'win'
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
            f.stamina = 100.0
            f.update(dt, self.dummy, dm)
        if self.panel == 'camp':
            if inp.pressed('w', 'up'):
                self.camp_sel = (self.camp_sel - 1) % len(CAMP_ATTRS)
            if inp.pressed('s', 'down'):
                self.camp_sel = (self.camp_sel + 1) % len(CAMP_ATTRS)
            if inp.pressed('enter', ' '):
                self.camp_msg = camp_spend(self.c, CAMP_ATTRS[self.camp_sel][0])
            if inp.pressed('esc', 'c', 'backspace'):
                self.panel = None
            return None
        if self.panel == 'history':
            if inp.pressed('esc', 'h', 'enter', ' ', 'backspace'):
                self.panel = None
            return None
        if inp.pressed('c'):
            self.panel = 'camp'
            self.camp_msg = ""
            return None
        if inp.pressed('h'):
            self.panel = 'history'
            return None
        if inp.pressed('esc', 'm', 'q'):
            return 'menu'
        if inp.pressed('enter', ' ') and self.t > 0.3:
            return 'career_fight'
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
        extra = f"  ·  {c['defenses']} defensas" if c['titles'] else ""
        t1 = f"{me.name.upper()}  ·  Récord {career_record(c)}{extra}"
        fr.text(cols // 2 - len(t1) // 2, y0, t1, C_RED, None, True)
        if self.note:
            good = self.note.startswith(('¡V', '¡C', '¡R'))
            fr.text(cols // 2 - len(self.note) // 2, y0 + 1, self.note[:cols - 2], C_GOOD if good else C_WARN, None, True)
        # escalera
        w = 52
        x0 = cols // 2 - w // 2
        yy = y0 + 3
        n = len(c['ladder'])
        for i, oi in enumerate(c['ladder']):
            b = BOXERS[oi]
            if i < c['pos']:
                mark, col = "✓", C_GOOD
            elif i == c['pos']:
                mark, col = "▶", C_GOLD
            else:
                mark, col = "·", C_DIM
            k = min(i, len(CAREER_ROUNDS) - 1)
            line = f"{mark} {i + 1}. {b.name:<24} {CAREER_ROUNDS[k]:>2} rounds  {DIFFICULTIES[CAREER_DIFF[k]][0]:<8}"
            fr.text(x0, yy + i, line[:w + 6], col, C_PANEL if i == c['pos'] else None, i == c['pos'])
        yy += n + 1
        oi, rnds, diff, ttl = career_fight_params(c)
        s1 = f"Próxima: {ttl}"
        s2 = f"vs {BOXERS[oi].name}  «{BOXERS[oi].nick}»  ·  {rnds} rounds  ·  {DIFFICULTIES[diff][0]}"
        fr.text(cols // 2 - len(s1) // 2, yy, s1, C_GOLD, None, True)
        fr.text(cols // 2 - len(s2) // 2, yy + 1, s2, C_BLUE, None)
        pts = c['points']
        s3 = f"Puntos de campamento: {pts}" + ("  ← ¡entrena con C!" if pts else "")
        fr.text(cols // 2 - len(s3) // 2, yy + 2, s3, C_GOOD if pts else C_DIM, None, bool(pts))
        if c['log']:
            last = "  ".join(f"{e['res']}:{e['opp']}" for e in c['log'][-6:])
            s4 = f"Últimas: {last}"
            fr.text(cols // 2 - len(s4) // 2, yy + 4, s4[:cols - 2], C_DIM, None)
        hint = "[ENTER] ¡A pelear!   [C] Campamento   [H] Historial   [ESC] Menú (se guarda)"
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint, C_GOOD, 0x000000, True)
        if self.panel == 'camp':
            self.draw_camp(fr)
        elif self.panel == 'history':
            self.draw_history(fr)

    def box(self, fr, w, h):
        cols, rows = fr.cols, fr.rows
        w = min(w, cols - 2)
        x0, y0 = cols // 2 - w // 2, max(1, rows // 2 - h // 2)
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        fr.text(x0, y0, '╭' + '─' * (w - 2) + '╮', 0x5A5A7A, C_PANEL)
        for y in range(y0 + 1, y0 + h - 1):
            fr.text(x0, y, '│', 0x5A5A7A, C_PANEL)
            fr.text(x0 + w - 1, y, '│', 0x5A5A7A, C_PANEL)
        fr.text(x0, y0 + h - 1, '╰' + '─' * (w - 2) + '╯', 0x5A5A7A, C_PANEL)
        return x0, y0, w

    def ctext(self, fr, y, t, col, bold=False):
        fr.text(fr.cols // 2 - len(t) // 2, y, t, col, C_PANEL, bold)

    def draw_camp(self, fr):
        c = self.c
        b = BOXERS[c['boxer']]
        x0, y0, w = self.box(fr, 64, len(CAMP_ATTRS) + 10)
        self.ctext(fr, y0 + 1, "CAMPAMENTO DE ENTRENAMIENTO", C_GOLD, True)
        self.ctext(fr, y0 + 2, f"Puntos disponibles: {c['points']}   (ganar = 1, ganar por KO = 2)", C_INFO)
        for i, (attr, name) in enumerate(CAMP_ATTRS):
            base = getattr(b, attr)
            boost = c['boost'].get(attr, 0)
            val = min(STAT_CAP, base + boost)
            sel = i == self.camp_sel
            y = y0 + 4 + i
            mark = "▶" if sel else " "
            fr.text(x0 + 4, y, f"{mark} {name:<12}", C_GOLD if sel else C_WHITE, C_PANEL, sel)
            fr.text(x0 + 20, y, '█' * base, 0x4CD964, C_PANEL)
            fr.text(x0 + 20 + base, y, '█' * (val - base), C_GOLD, C_PANEL)
            fr.text(x0 + 20 + val, y, '░' * (STAT_CAP - val), 0x3A3A4A, C_PANEL)
            fr.text(x0 + 21 + STAT_CAP, y, f"{val:>2}" + (f" (+{boost})" if boost else ""), C_WHITE, C_PANEL)
        y = y0 + 5 + len(CAMP_ATTRS)
        if self.camp_msg:
            self.ctext(fr, y, self.camp_msg, C_GOOD if self.camp_msg.startswith('¡') else C_WARN, True)
        self.ctext(fr, y + 2, "W/S elegir   ENTER entrenar (+1)   ESC volver", C_DIM)

    def draw_history(self, fr):
        c = self.c
        log = c['log'][-18:]
        x0, y0, w = self.box(fr, 92, max(8, len(log) + 7))
        self.ctext(fr, y0 + 1, f"HISTORIAL  ·  {career_record(c)}  ·  {c['titles']} título(s), {c['defenses']} defensa(s)",
                   C_GOLD, True)
        fr.text(x0 + 3, y0 + 3, f"{'#':>3}  {'':1}  {'Rival':<12} {'Resultado':<44} {'Pelea'}", C_DIM, C_PANEL, True)
        start = len(c['log']) - len(log)
        for i, e in enumerate(log):
            col = {'G': C_GOOD, 'P': C_BAD, 'E': C_GOLD}.get(e['res'], C_WHITE)
            how = e['method'] + (f" (R{e['round']})" if e['method'].startswith(('KO', 'TKO', 'Desc')) else "")
            ttl = e.get('title', '')
            line = f"{start + i + 1:>3}  {e['res']}  {e['opp']:<12} {how[:44]:<44} {ttl}"
            fr.text(x0 + 3, y0 + 4 + i, line[:w - 5], col, C_PANEL)
        if not log:
            self.ctext(fr, y0 + 4, "Todavía no has peleado.", C_DIM)
        self.ctext(fr, y0 + max(8, len(log) + 7) - 2, "[ENTER] Volver", C_GOOD, True)
