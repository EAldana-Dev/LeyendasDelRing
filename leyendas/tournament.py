"""Torneo de 8: eliminación directa (cuartos, semifinal y final).

Tú peleas tus combates; los demás del cuadro se simulan según el nivel de
cada boxeador. El torneo vive mientras el juego está abierto.
"""

import random

from .config import C_BAD, C_BLUE, C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_RED, C_WHITE
from .data import BOXERS, DIFFICULTIES
from .font import big_text, big_text_width
from .surface import Surface
from .arena import menu_bg
from .career import boxer_rating
from . import records

STAGES = ["Cuartos de final", "Semifinal", "Final"]
STAGE_ROUNDS = [3, 4, 6]
ROUND_LEN = 60


def new_tourney(ip, diff=1, rnd=random):
    rivals = rnd.sample([i for i in range(len(BOXERS)) if i != ip], 7)
    field = rivals + [ip]
    rnd.shuffle(field)
    return dict(me=ip, diff=diff, bracket=[field], results=[[]], stage=0, out=False, note="", champ=None,
                played=False)


def my_pair(t):
    """Índice de la pelea del jugador en la ronda actual, o None si ya quedó fuera."""
    if t['out'] or t['champ'] is not None:
        return None
    field = t['bracket'][t['stage']]
    k = field.index(t['me'])
    return k // 2


def next_fight(t):
    """(rival, rounds, dificultad, título) de la próxima pelea del jugador."""
    k = my_pair(t)
    field = t['bracket'][t['stage']]
    a, b = field[2 * k], field[2 * k + 1]
    opp = b if a == t['me'] else a
    return opp, STAGE_ROUNDS[t['stage']], t['diff'], f"Torneo de leyendas · {STAGES[t['stage']]}"


def sim_fight(a, b, rounds, rnd=random):
    """Simula una pelea entre CPUs. Devuelve (ganador, texto)."""
    ra, rb = boxer_rating(BOXERS[a]), boxer_rating(BOXERS[b])
    pa = 1 / (1 + 10 ** ((rb - ra) / 6))
    w, l = (a, b) if rnd.random() < pa else (b, a)
    x = rnd.random()
    if x < 0.30:
        how = f"KO en el round {rnd.randint(1, rounds)}"
    elif x < 0.42:
        how = f"TKO en el round {rnd.randint(2, rounds)}"
    else:
        how = rnd.choice(["decisión unánime", "decisión unánime", "decisión dividida", "decisión mayoritaria"])
    return w, f"{BOXERS[w].short} venció a {BOXERS[l].short} ({how})"


def _advance(t, my_winner=None, my_text="", rnd=random):
    """Termina la ronda actual (simulando las demás peleas) y arma la siguiente."""
    field = t['bracket'][t['stage']]
    winners, texts = [], []
    for k in range(len(field) // 2):
        a, b = field[2 * k], field[2 * k + 1]
        if t['me'] in (a, b) and my_winner is not None:
            winners.append(my_winner)
            texts.append(my_text)
        else:
            w, txt = sim_fight(a, b, STAGE_ROUNDS[t['stage']], rnd)
            winners.append(w)
            texts.append(txt)
    t['results'][t['stage']] = texts
    if len(winners) == 1:
        t['champ'] = winners[0]
        t['bracket'].append(winners)
        return
    t['bracket'].append(winners)
    t['results'].append([])
    t['stage'] += 1


def tourney_register(t, m, rnd=random):
    """Registra la pelea del jugador y avanza el cuadro. Devuelve el texto para la pantalla."""
    res = m.result
    p, c = m.p, m.c
    opp = next_fight(t)[0]
    method = res['method']
    if res['winner'] is p:
        win = True
    elif res['winner'] is None:
        # empate: desempata quien conectó más golpes (con empate total, gana el público: tú)
        win = p.ts['landed'] >= c.ts['landed']
        method += f", desempate por golpes conectados ({p.ts['landed']}-{c.ts['landed']})"
    else:
        win = False
    w = t['me'] if win else opp
    lo = opp if win else t['me']
    how = method if method.startswith(('KO', 'TKO')) else method[0].lower() + method[1:]
    my_text = f"{BOXERS[w].short} venció a {BOXERS[lo].short} ({how})"
    stage_name = STAGES[t['stage']]
    t['played'] = True
    _advance(t, w, my_text, rnd)
    if not win:
        t['out'] = True
        while t['champ'] is None:
            _advance(t, rnd=rnd)
        t['note'] = (f"Quedaste fuera en {stage_name.lower()}. "
                     f"Campeón del torneo: {BOXERS[t['champ']].name}.")
    elif t['champ'] == t['me']:
        records.add_tourney_win()
        t['note'] = "¡CAMPEÓN DEL TORNEO DE LEYENDAS!"
    else:
        t['note'] = f"¡Pasas a la {STAGES[t['stage']].lower()}!"
    return t['note']


def tourney_tag(t):
    if t['champ'] is not None:
        return "terminado"
    return STAGES[t['stage']].lower()


def tourney_active(t):
    return t is not None and t['champ'] is None


class TournamentScene:
    def __init__(self, app, t):
        self.app = app
        self.t_ = t
        self.t = 0.0
        self.bg = None
        self.confirm = False

    def update(self, dt, inp):
        self.t += dt
        t = self.t_
        if inp.pressed('ctrl-c'):
            return 'quit'
        if self.confirm:
            if inp.pressed('s', 'y'):
                self.app.tourney = None
                return 'menu'
            if inp.pressed('n', 'esc', 'backspace'):
                self.confirm = False
            return None
        if inp.pressed('esc', 'backspace', 'm'):
            return 'menu'
        if t['champ'] is not None:
            if inp.pressed('enter', ' ') and self.t > 0.3:
                self.app.tourney = None
                return 'menu'
            return None
        if not t['played'] and inp.pressed('a', 'd', 'left', 'right'):
            t['diff'] = (t['diff'] + (1 if inp.pressed('d', 'right') else -1)) % len(DIFFICULTIES)
        if inp.pressed('x'):
            self.confirm = True
        if inp.pressed('enter', ' ') and self.t > 0.3:
            return 'tourney_fight'
        return None

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = menu_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        t = self.t_
        title = "TORNEO DE LEYENDAS"
        big = rows >= 38 and W >= big_text_width(title, 1) + 4
        if big:
            big_text(cv, title, W / 2, 2, 1, C_GOLD)
        fr.blit(cv, 0, 0)
        if not big:
            fr.text(cols // 2 - len(title) // 2, 1, title, C_GOLD, None, True)
        top = 6 if big else 3
        cw, gap = 14, 6
        total = 4 * cw + 3 * gap
        x0 = cols // 2 - total // 2
        rowgap = 2
        # cuadro: ronda s, lugar k
        line = 0x5A5A7A
        for s in range(4):
            field = t['bracket'][s] if s < len(t['bracket']) else [None] * (8 >> s)
            step = rowgap * (2 ** s)
            x = x0 + s * (cw + gap)
            for k, bi in enumerate(field):
                y = top + (2 ** s - 1) * rowgap // 2 + k * step
                if bi is None:
                    fr.text(x, y, f" {'···':<{cw - 2}} ", 0x4A4A5A, C_PANEL)
                else:
                    alive = s + 1 >= len(t['bracket']) or bi in t['bracket'][s + 1]
                    if s == 3:
                        col, bgc = C_GOLD, 0x3A2E10
                    elif bi == t['me']:
                        col, bgc = (C_RED if alive else 0x8A4040), 0x2A1418
                    else:
                        col, bgc = (C_WHITE if alive else 0x6A6A7A), C_PANEL
                    name = ("◆ " if s == 3 else "") + BOXERS[bi].short
                    fr.text(x, y, f" {name:<{cw - 2}} ", col, bgc, alive)
                if s < 3 and k % 2 == 0:
                    # conectores hacia la siguiente ronda
                    cx, y2 = x + cw, y + step
                    ym = (y + y2) // 2
                    fr.text(cx, y, '─' * (gap // 2) + '┐', line, None)
                    for yy in range(y + 1, y2):
                        fr.text(cx + gap // 2, yy, '├' if yy == ym else '│', line, None)
                    fr.text(cx, y2, '─' * (gap // 2) + '┘', line, None)
                    fr.text(cx + gap // 2 + 1, ym, '─' * (gap - gap // 2 - 1), line, None)
        # etiquetas de ronda
        for s, lab in enumerate(["CUARTOS", "SEMIFINAL", "FINAL", "CAMPEÓN"]):
            x = x0 + s * (cw + gap)
            fr.text(x + cw // 2 - len(lab) // 2, top - 1, lab, C_INFO, None, True)
        # información
        y = top + 8 * rowgap + 1
        lines = []
        last = [r for r in t['results'] if r]
        if last:
            for txt in last[-1][:4]:
                lines.append((txt, 0xB8B8C8))
        if t['note']:
            lines.append((t['note'], C_GOLD))
        for i, (txt, c) in enumerate(lines):
            if y + i < rows - 3:
                fr.text(cols // 2 - len(txt) // 2, y + i, txt[:cols - 2], c, None)
        if t['champ'] is None:
            opp, rnds, diff, _ = next_fight(t)
            nf = (f"Tu pelea: {STAGES[t['stage']]} vs {BOXERS[opp].name} «{BOXERS[opp].nick}» · "
                  f"{rnds} rounds · ")
            dname = DIFFICULTIES[diff][0]
            dtxt = f"◀ {dname} ▶" if not t['played'] else dname
            full = nf + dtxt
            fr.text(cols // 2 - len(full) // 2, rows - 3, nf, C_WHITE, None, True)
            fr.text(cols // 2 - len(full) // 2 + len(nf), rows - 3, dtxt, C_BLUE if not t['played'] else C_DIM,
                    None, True)
            if self.confirm:
                hint, col = "¿Abandonar el torneo?  [S] Sí   [N] No", C_BAD
            else:
                hint = ("A/D dificultad · " if not t['played'] else "") + "ENTER ¡a pelear! · X abandonar · ESC menú"
                col = C_GOOD
        else:
            won = t['champ'] == t['me']
            hint = "ENTER terminar el torneo"
            col = C_GOOD
            msg = "¡ERES EL CAMPEÓN!" if won else f"Campeón: {BOXERS[t['champ']].name}"
            fr.text(cols // 2 - len(msg) // 2, rows - 3, msg, C_GOLD if won else C_WHITE, None, True)
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint, col, None, True)
