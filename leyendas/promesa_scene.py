"""Pantalla de la carrera de PROMESA: la semana, el gimnasio, ofertas, prensa, eventos y ranking."""

import random
import textwrap

from .config import C_BAD, C_BLUE, C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_RED, C_WARN, C_WHITE
from .surface import Surface
from .data import DIFFICULTIES, STYLES
from .fighter_gfx import draw_fighter
from .arena import menu_bg
from .fighter import DummyMatch, Fighter
from .roster import STAT_KEYS
from . import promesa as P
from .costal import TECNICAS

BORDER = 0x5A5A7A


def wrap(text, w):
    out = []
    for para in str(text).split("\n"):
        out += textwrap.wrap(para, max(10, w)) or [""]
    return out


def bar(v, maxv, n):
    k = int(round(n * max(0.0, min(v, maxv)) / maxv))
    return '█' * k, '░' * (n - k)


def stat_col(v):
    return 0x4CD964 if v >= 9 else (0xF5C542 if v >= 6 else 0xFF8C42)


class PromesaScene:
    def __init__(self, app, c, lines=None):
        self.app = app
        self.c = c
        self.rng = random.Random()
        self.t = 0.0
        self.bg = None
        self.sel = 0
        self.panel = None
        self.psel = 0
        self.lines = []
        self.title = ""
        self.pending_mode = None         # actividad interactiva elegida (costal, sparring, lección)
        self.pending_move = None
        self.taunt = ""
        self.summary = None
        self.note = ""
        if lines:
            self.show(lines, "RESULTADO")
        elif c['event']:
            self.open('event')
        self.make_preview()

    # ── utilidades ──
    def make_preview(self):
        c = self.c
        self.me = Fighter(P.profile(c), 'red', 0, 1.5)
        self.me.lock_ang = 0.55
        self.me.guard_on = True
        if c['champion'] and not c['retired']:
            self.me.state = 'win'
        self.dummy = Fighter(P.profile(c), 'blue', 99, 1.5)
        self.show_t = 1.5

    def show(self, lines, title="SEMANA"):
        if isinstance(lines, str):
            lines = [lines]
        self.lines = [x for x in lines if x]
        self.title = title
        self.open('result')

    def open(self, panel):
        self.panel = panel
        self.psel = 0

    def items(self):
        c = self.c
        out = []
        if c['retired']:
            return [('summary', "Ver el resumen de tu carrera"), ('history', "Historial y noticias"),
                    ('menu', "Salir al menú")]
        f = c['fight']
        if f and f['weeks'] <= 0:
            out.append(('fight', f"¡A LA PELEA! vs {P.opp_boxer(c, f['opp']).short}"))
        for a, name, _, _, inter in P.ACTIVITIES:
            if a == 'learn' and P.learnable(c):
                name += f" ({P.lessons_left(c)}/{P.LESSONS_PER_FIGHT})"
            out.append((a, name + ("  ◆" if inter else "")))
        if f:
            w = f['weeks']
            out.append(('fight_info', f"Pelea: vs {P.opp_boxer(c, f['opp']).short} "
                        f"({'¡ya!' if w <= 0 else f'{w} sem'})"))
        else:
            out.append(('offers', f"Ofertas de pelea ({len(c['offers'])})"))
        out += [('team', "Equipo de trabajo"), ('tech', "Técnica y golpes"), ('ranking', "Ranking de la división"),
                ('history', "Historial y noticias"), ('retire', "Retirarse"), ('menu', "Guardar y salir al menú")]
        return out

    # ── acciones ──
    def do(self, act):
        c = self.c
        if act in P.ACT:
            ok, why = P.can_do(c, act)
            if not ok:
                self.show([why], "NO SE PUEDE")
                return None
            if act == 'learn':
                self.open('learn_pick')
                return None
            if P.ACT[act][4]:
                self.pending_mode, self.pending_move = act, None
                self.open('mode')
                return None
            txt = P.do_week(c, act, self.rng)
            self.after_week(txt, P.ACT[act][1].upper())
            return None
        if act == 'fight':
            if c['injury'] > 0:
                self.show(["Estás lesionado: no puedes pelear."], "NO SE PUEDE")
                return None
            self.taunt = P.press_taunt(c, self.rng)
            self.open('press')
            return None
        if act in ('offers', 'fight_info', 'team', 'tech', 'ranking', 'history', 'summary'):
            if act == 'offers' and c['injury'] > 0:
                self.show([f"Estás lesionado ({c['injury']} sem). El promotor espera a que sanes."], "OFERTAS")
                return None
            if act == 'offers' and not c['offers']:
                P.refresh_offers(c, self.rng)
                P.save_promesa(c)
            self.open(act)
            return None
        if act == 'retire':
            self.open('retire')
            return None
        if act == 'menu':
            P.save_promesa(c)
            return 'menu'
        return None

    def after_week(self, txt, title):
        self.make_preview()
        lines = wrap(txt, 70)
        self.show(lines, title)

    def gym(self):
        """Entra al gimnasio (sesión interactiva)."""
        c = self.c
        if self.pending_mode == 'learn':
            c['learning'] = self.pending_move
        P.save_promesa(c)
        return ('promesa_gym', self.pending_mode, self.pending_move)

    def sim_gym(self):
        c = self.c
        if self.pending_mode == 'learn':
            c['learning'] = self.pending_move
        txt = P.do_week(c, self.pending_mode, self.rng)
        self.after_week(txt, "SEMANA SIMULADA")

    # ── bucle ──
    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        f = self.me
        f.stamina = 100.0
        f.update(dt, self.dummy, DummyMatch())
        self.show_t -= dt
        if self.show_t <= 0 and f.state == 'idle':
            self.show_t = random.uniform(2.0, 3.5)
            known = [k for k in self.c['known'] if k in P.PUNCH_KEYS]
            f.guard_on = False
            f.request_punch(random.choice(known))
        elif f.state == 'idle':
            f.guard_on = True
        if self.panel:
            return self.update_panel(inp)
        items = self.items()
        self.sel = min(self.sel, len(items) - 1)
        if inp.pressed('w', 'up'):
            self.sel = (self.sel - 1) % len(items)
        if inp.pressed('s', 'down'):
            self.sel = (self.sel + 1) % len(items)
        if inp.pressed('esc', 'q'):
            P.save_promesa(self.c)
            return 'menu'
        if inp.pressed('enter', ' ') and self.t > 0.25:
            return self.do(items[self.sel][0])
        return None

    def nav(self, inp, n):
        if n <= 0:
            return
        if inp.pressed('w', 'up'):
            self.psel = (self.psel - 1) % n
        if inp.pressed('s', 'down'):
            self.psel = (self.psel + 1) % n

    def close(self):
        self.panel = None
        if self.c['event'] and not self.c['retired']:
            self.open('event')

    def update_panel(self, inp):
        c = self.c
        p = self.panel
        back = inp.pressed('esc', 'backspace')
        ok = inp.pressed('enter', ' ')
        if p == 'result':
            if ok or back:
                self.close()
            return None
        if p == 'event':
            ev = c['event']
            if not ev:
                self.panel = None
                return None
            self.nav(inp, len(ev['opts']))
            if ok:
                title = ev['title'].upper()
                txt = P.resolve_event(c, self.psel, self.rng)
                P.save_promesa(c)
                self.make_preview()
                self.show(wrap(txt, 70), title)
            return None
        if p == 'mode':
            if inp.pressed('s'):
                self.panel = None
                self.sim_gym()
                return None
            if ok:
                self.panel = None
                return self.gym()
            if back:
                self.panel = None
            return None
        if p == 'learn_pick':
            opts = P.learnable(c)
            self.nav(inp, len(opts))
            if ok and opts:
                self.pending_mode, self.pending_move = 'learn', opts[self.psel]
                self.open('mode')
            elif back:
                self.panel = None
            return None
        if p == 'offers':
            self.nav(inp, len(c['offers']))
            if ok and c['offers']:
                txt = P.accept_offer(c, self.psel)
                P.save_promesa(c)
                self.show([txt], "PELEA FIRMADA")
            elif back:
                self.panel = None
            return None
        if p == 'press':
            self.nav(inp, len(P.PRESS_OPTIONS))
            if ok:
                P.apply_press(c, P.PRESS_OPTIONS[self.psel][0])
                P.save_promesa(c)
                self.panel = None
                return 'promesa_fight'
            if back:
                self.panel = None
            return None
        if p == 'team':
            keys = list(P.STAFF)
            self.nav(inp, len(keys))
            if ok:
                self.note = P.buy_staff(c, keys[self.psel])
            elif back:
                self.panel = None
                self.note = ""
            return None
        if p == 'retire':
            if inp.pressed('s', 'y'):
                sc, hof = P.retire(c)
                self.summary = (sc, hof)
                self.sel = 0
                self.make_preview()
                self.open('summary')
            elif inp.pressed('n') or back:
                self.panel = None
            return None
        if p == 'summary':
            if ok or back:
                self.panel = None
            return None
        if ok or back:
            self.panel = None
        return None

    # ── dibujo ──
    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = menu_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        c = self.c
        lw = max(24, int(cols * 0.25))
        feet = H - 10
        ppm = max(6.0, (feet - 14) / 2.4)
        lx = lw // 2 + 1
        cv.tint_ellipse(lx, feet, 1.0 * ppm, 0.2 * ppm, toward=0xFFF2C0, t=0.18)
        draw_fighter(cv, self.me, lx, feet, ppm)
        if c['champion']:
            bx, by = lx, feet - 1.0 * ppm
            cv.rect(bx - 0.3 * ppm, by - 0.06 * ppm, bx + 0.3 * ppm, by + 0.06 * ppm, 0x2A1A10)
            cv.ellipse(bx, by, 0.12 * ppm, 0.10 * ppm, C_GOLD)
        fr.blit(cv, 0, 0)
        me = c['me']
        # encabezado
        head = f" PROMESA · {me['name'].upper()} «{me.get('nick', '')}» "
        fr.text(cols // 2 - len(head) // 2, 0, head, C_GOLD, 0x000000, True)
        info = (f"Semana {c['week'] + 1}  ·  {P.age(c)} años  ·  {c['division']}  ·  Récord {P.record(c)}  ·  "
                f"{P.rank_text(c)}  ·  ${c['money']}  ·  Fama {c['fame']:.0f}")
        fr.text(max(0, cols // 2 - len(info) // 2), 1, info[:cols], C_WHITE, 0x000000)
        # bajo el boxeador
        tal = P.TALENTS[c['talent']][0]
        for i, (t, col) in enumerate(((me['name'].upper(), C_RED), (f"{tal} · {STYLES[me['style']]['label']}", C_DIM))):
            fr.text(max(0, lx - len(t) // 2), rows - 4 + i, t[:lw], col, None, i == 0)
        # columna central: la semana
        mx = lw + 1
        mw = min(40, max(34, int(cols * 0.32)))
        self.draw_week(fr, mx, 3, mw, rows - 5)
        # columna derecha: atributos, técnica, próxima pelea, noticias
        rx = mx + mw + 1
        rw = cols - rx - 1
        if rw >= 30:
            self.draw_side(fr, rx, 3, rw, rows - 5)
        hint = "W/S elegir · ENTER aceptar · ESC guardar y salir"
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint, C_DIM, 0x000000)
        if self.panel:
            getattr(self, 'draw_' + self.panel)(fr)

    def frame_box(self, fr, x0, y0, w, h, title=None):
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        fr.text(x0, y0, '╭' + '─' * (w - 2) + '╮', BORDER, C_PANEL)
        for y in range(y0 + 1, y0 + h - 1):
            fr.text(x0, y, '│', BORDER, C_PANEL)
            fr.text(x0 + w - 1, y, '│', BORDER, C_PANEL)
        fr.text(x0, y0 + h - 1, '╰' + '─' * (w - 2) + '╯', BORDER, C_PANEL)
        if title:
            t = f" {title} "
            fr.text(x0 + 2, y0, t, C_GOLD, C_PANEL, True)

    def draw_week(self, fr, x0, y0, w, h):
        c = self.c
        items = self.items()
        self.sel = min(self.sel, len(items) - 1)
        bh = len(items) + 3
        self.frame_box(fr, x0, y0, w, bh, "RETIRADO" if c['retired'] else "ESTA SEMANA")
        for i, (act, t) in enumerate(items):
            sel = i == self.sel
            ok = P.can_do(c, act)[0] if act in P.ACT else True
            col = C_GOLD if sel else (C_DIM if not ok else (C_RED if act == 'fight' else C_WHITE))
            if act == 'fight' and int(self.t * 2) % 2 == 0 and not sel:
                col = C_GOLD
            line = ("» " if sel else "  ") + t
            fr.text(x0 + 2, y0 + 1 + i, line[:w - 4], col, C_PANEL, sel or act == 'fight')
        y = y0 + bh
        act = items[self.sel][0] if items else None
        if act in P.ACT:
            desc = P.ACT[act][2] + (". ◆ Puedes entrenarlo tú o simularlo" if P.ACT[act][4] else "")
            for i, l in enumerate(wrap(desc, w - 2)[:max(1, y0 + h - y)]):
                fr.text(x0 + 1, y + i, l, C_INFO, None)

    def draw_state(self, fr, x0, y, w):
        c = self.c
        self.frame_box(fr, x0, y, w, 6, "ESTADO")
        bw = max(6, w - 22)
        for i, (name, v, good_high) in enumerate((("Fatiga", c['fatigue'], False), ("Ánimo", c['morale'], True))):
            a, b = bar(v, 100, bw)
            bad = v >= 60 if not good_high else v < 35
            fr.text(x0 + 2, y + 1 + i, f"{name:<11}", C_WHITE, C_PANEL)
            fr.text(x0 + 14, y + 1 + i, a, C_BAD if bad else C_GOOD, C_PANEL)
            fr.text(x0 + 14 + len(a), y + 1 + i, b, 0x3A3A4A, C_PANEL)
            fr.text(x0 + 15 + bw, y + 1 + i, f"{v:4.0f}", C_WHITE, C_PANEL)
        form, _ = P.form_mods(c)
        fr.text(x0 + 2, y + 3, f"Forma: {form}"[:w - 4], C_GOOD if P.form_color_good(c) else C_WARN, C_PANEL, True)
        inj = f"LESIONADO: {c['injury']} semana(s)" if c['injury'] else "Sano"
        fr.text(x0 + 2, y + 4, f"{inj}  ·  gastos ${P.weekly_cost(c)}/semana"[:w - 4],
                C_BAD if c['injury'] else C_DIM, C_PANEL, bool(c['injury']))
        return y + 6

    def draw_side(self, fr, x0, y0, w, h):
        c = self.c
        y = y0
        self.frame_box(fr, x0, y, w, 7, f"ATRIBUTOS  (nivel {P.rating(c):.1f})")
        bw = max(6, w - 22)
        for i, k in enumerate(STAT_KEYS):
            v = c['stats'][k]
            a, b = bar(v, P.STAT_MAX, bw)
            fr.text(x0 + 2, y + 1 + i, f"{P.STAT_NAMES[k]:<11}", C_WHITE, C_PANEL)
            fr.text(x0 + 14, y + 1 + i, a, stat_col(v), C_PANEL)
            fr.text(x0 + 14 + len(a), y + 1 + i, b, 0x3A3A4A, C_PANEL)
            fr.text(x0 + 15 + bw, y + 1 + i, f"{v:4.1f}", C_WHITE, C_PANEL)
        y += 7
        y = self.draw_state(fr, x0, y, w)
        # próxima pelea
        f = c['fight']
        if f:
            o = P.opp_boxer(c, f['opp'])
            r = P.rank_of(c, f['opp']['id']) if f['opp']['kind'] == 'rival' else None
            tag = "Leyenda" if f['opp']['kind'] == 'legend' else (f"Nº {r}" if r else "sin ranking")
            self.frame_box(fr, x0, y, w, 5, "PRÓXIMA PELEA")
            l1 = f"vs {o.name} «{o.nick}» ({tag})"
            if len(l1) > w - 4:
                l1 = f"vs {o.name} ({tag})"
            wk = "¡ESTA SEMANA!" if f['weeks'] <= 0 else f"en {f['weeks']} sem"
            l2 = f"{f.get('title') or f['label']} · {f['rounds']} rounds · {wk}"
            if len(l2) > w - 4:
                l2 = f"{f['rounds']} rounds · {wk}"
            l3 = f"Bolsa ${f['purse']} · CPU {DIFFICULTIES[f['diff']][0]}"
            fr.text(x0 + 2, y + 1, l1[:w - 4], C_BLUE, C_PANEL, True)
            fr.text(x0 + 2, y + 2, l2[:w - 4], C_GOLD if f['weeks'] <= 0 else C_WHITE, C_PANEL)
            fr.text(x0 + 2, y + 3, l3[:w - 4], C_DIM, C_PANEL)
            y += 6
        # noticias
        n = max(0, y0 + h - y - 2)
        if n >= 3:
            news = c['news'][-(n):]
            lines = []
            for t in reversed(news):
                lines += wrap(t, w - 4)
            lines = lines[:n]
            self.frame_box(fr, x0, y, w, len(lines) + 2, "NOTICIAS")
            for i, t in enumerate(lines):
                fr.text(x0 + 2, y + 1 + i, t[:w - 4], C_INFO if i == 0 else C_DIM, C_PANEL)

    # ── paneles ──
    def modal(self, fr, w, h, title):
        cols, rows = fr.cols, fr.rows
        w = min(w, cols - 2)
        h = min(h, rows - 1)
        x0, y0 = cols // 2 - w // 2, max(0, rows // 2 - h // 2)
        self.frame_box(fr, x0, y0, w, h)
        fr.text(cols // 2 - len(title) // 2, y0 + 1, title, C_GOLD, C_PANEL, True)
        return x0, y0, w, h

    def ctext(self, fr, y, t, col, bold=False):
        fr.text(fr.cols // 2 - len(t) // 2, y, t, col, C_PANEL, bold)

    def draw_result(self, fr):
        lines = []
        for l in self.lines:
            lines += wrap(l, 72)
        x0, y0, w, h = self.modal(fr, 80, len(lines) + 6, self.title)
        for i, l in enumerate(lines[:h - 5]):
            col = C_GOOD if l.startswith(('¡', 'Calificación')) else (C_BAD if l.startswith(('Perdiste', '¡Te', 'Pelea cancelada', '¡Estás')) else C_WHITE)
            fr.text(x0 + 4, y0 + 3 + i, l, col, C_PANEL, l.startswith('¡'))
        self.ctext(fr, y0 + h - 2, "[ENTER] Continuar", C_GOOD, True)

    def draw_event(self, fr):
        ev = self.c['event']
        if not ev:
            return
        text = wrap(ev['text'], 68)
        h = len(text) + len(ev['opts']) * 2 + 8
        x0, y0, w, h = self.modal(fr, 78, h, "◆ " + ev['title'].upper() + " ◆")
        for i, l in enumerate(text):
            fr.text(x0 + 4, y0 + 3 + i, l, C_WHITE, C_PANEL)
        y = y0 + 4 + len(text)
        for i, (name, desc) in enumerate(ev['opts']):
            sel = i == self.psel
            fr.text(x0 + 4, y + 2 * i, ("» " if sel else "  ") + name, C_GOLD if sel else C_WHITE, C_PANEL, sel)
            fr.text(x0 + 8, y + 2 * i + 1, desc[:w - 12], C_DIM, C_PANEL)
        self.ctext(fr, y0 + h - 2, "W/S elegir · ENTER decidir", C_GOOD, True)

    def draw_mode(self, fr):
        act = self.pending_mode
        name = P.ACT[act][1].upper()
        if act == 'learn':
            name = f"LECCIÓN: {P.move_name(self.pending_move).upper()}"
        x0, y0, w, h = self.modal(fr, 72, 12, name)
        if act == 'learn':
            L = P.LESSONS[self.pending_move]
            have = self.c['learn'].get(self.pending_move, 0)
            where = "con las manoplas" if TECNICAS[self.pending_move].get('manoplas') else "en el costal"
            self.ctext(fr, y0 + 3, f"Tu entrenador te lo enseña {where}. Progreso: {have:g}/{L['reps']}", C_WHITE)
            self.ctext(fr, y0 + 4, "Copia, luego de memoria y luego contra el reloj: solo cuentan las limpias", C_INFO)
        else:
            self.ctext(fr, y0 + 3, P.ACT[act][2][:w - 4], C_WHITE)
            dur = "60" if act == 'spar' else "50"
            self.ctext(fr, y0 + 4, f"Sesión de {dur} segundos: mientras mejor lo hagas, más subes", C_INFO)
        self.ctext(fr, y0 + 6, "[ENTER] Entrar al gimnasio (lo haces tú)", C_GOOD, True)
        sim = ("[S] Simular la semana (sin tu entrenador viéndote: 1 repetición)" if act == 'learn'
               else "[S] Simular la semana (rinde menos)")
        self.ctext(fr, y0 + 7, sim, C_WHITE)
        self.ctext(fr, y0 + 9, "[ESC] Volver", C_DIM)

    def draw_learn_pick(self, fr):
        c = self.c
        opts = P.learnable(c)
        locked = [k for k in P.LESSONS if k not in c['known'] and k not in opts]
        x0, y0, w, h = self.modal(fr, 78, len(opts) + len(locked) + 9, "¿QUÉ QUIERES APRENDER?")
        for i, k in enumerate(opts):
            sel = i == self.psel
            L = P.LESSONS[k]
            have = c['learn'].get(k, 0)
            where = "manoplas" if TECNICAS[k].get('manoplas') else "costal"
            t = f"{P.move_name(k):<19} {'[' + P.move_key(k) + ']':<8} {have:>4g}/{L['reps']} · {where}"
            fr.text(x0 + 4, y0 + 3 + i, ("» " if sel else "  ") + t, C_GOLD if sel else C_WHITE, C_PANEL, sel)
        y = y0 + 4 + len(opts)
        if locked:
            fr.text(x0 + 4, y, "Todavía no (primero aprende lo que piden):", C_DIM, C_PANEL)
            for i, k in enumerate(locked):
                req = ", ".join(P.move_name(r) for r in P.LESSONS[k]['req'])
                fr.text(x0 + 6, y + 1 + i, f"× {P.move_name(k):<20} requiere: {req}"[:w - 8], C_DIM, C_PANEL)
        self.ctext(fr, y0 + h - 2, "W/S elegir · ENTER aprender · ESC volver", C_GOOD, True)

    def draw_offers(self, fr):
        c = self.c
        offs = c['offers']
        x0, y0, w, h = self.modal(fr, 96, max(9, len(offs) * 4 + 7), "OFERTAS DEL PROMOTOR")
        if not offs:
            self.ctext(fr, y0 + 4, "No hay ofertas esta semana. Vuelve la próxima.", C_DIM)
        for i, o in enumerate(offs):
            sel = i == self.psel
            b = P.opp_boxer(c, o['opp'])
            if o['opp']['kind'] == 'legend':
                tag, rec, lvl = "LEYENDA", "", sum(getattr(b, k) for k in STAT_KEYS)
            else:
                r = P.rival(c, o['opp']['id'])
                rk = P.rank_of(c, r['id'])
                tag = f"Nº {rk}" if rk else "sin ranking"
                rec, lvl = f"{r['w']}-{r['l']} ({r['ko']} KO)", P.rival_rating(r)
            y = y0 + 3 + i * 4
            l1 = f"{o['label']}"
            l2 = f"vs {b.name} «{b.nick}» · {tag} · {rec} · {STYLES[b.style]['label']} · {b.country}"
            mine = P.rating(c)
            cmp_ = "más fuerte que tú" if lvl > mine + 3 else ("más débil que tú" if lvl < mine - 3 else "parejo contigo")
            l3 = (f"Nivel {lvl:.0f} ({cmp_}) · {o['rounds']} rounds · en {o['weeks']} semanas · "
                  f"bolsa ${o['purse']} · CPU {DIFFICULTIES[o['diff']][0]}")
            fr.text(x0 + 3, y, ("» " if sel else "  ") + l1, C_GOLD if sel else C_WHITE, C_PANEL, True)
            fr.text(x0 + 6, y + 1, l2[:w - 8], C_BLUE, C_PANEL)
            fr.text(x0 + 6, y + 2, l3[:w - 8], C_DIM if not sel else C_WHITE, C_PANEL)
        self.ctext(fr, y0 + h - 2, "W/S elegir · ENTER firmar · ESC volver", C_GOOD, True)

    def draw_fight_info(self, fr):
        c = self.c
        f = c['fight']
        if not f:
            return
        b = P.opp_boxer(c, f['opp'])
        x0, y0, w, h = self.modal(fr, 80, 13, "PELEA FIRMADA")
        self.ctext(fr, y0 + 3, f"vs {b.name} «{b.nick}» · {b.country}", C_BLUE, True)
        self.ctext(fr, y0 + 4, f"{STYLES[b.style]['label']} · {b.height:.2f} m · {b.desc}"[:w - 4], C_DIM)
        st = "  ".join(f"{P.STAT_NAMES[k][:3].upper()} {getattr(b, k):.0f}" for k in STAT_KEYS)
        self.ctext(fr, y0 + 5, f"Rival:  {st}", C_WHITE)
        mine = "  ".join(f"{P.STAT_NAMES[k][:3].upper()} {c['stats'][k]:.0f}" for k in STAT_KEYS)
        self.ctext(fr, y0 + 6, f"Tú:     {mine}", C_RED)
        wk = "¡ESTA SEMANA!" if f['weeks'] <= 0 else f"faltan {f['weeks']} semana(s)"
        self.ctext(fr, y0 + 8, f"{f.get('title') or f['label']} · {f['rounds']} rounds · {wk} · bolsa ${f['purse']}",
                   C_GOLD)
        self.ctext(fr, y0 + 9, "Entrena lo que te falta y llega descansado (fatiga baja, ánimo alto)", C_INFO)
        self.ctext(fr, y0 + h - 2, "[ENTER] Volver", C_GOOD, True)

    def draw_press(self, fr):
        c = self.c
        f = c['fight']
        b = P.opp_boxer(c, f['opp'])
        x0, y0, w, h = self.modal(fr, 84, 18, "CONFERENCIA DE PRENSA")
        self.ctext(fr, y0 + 3, f"{c['me']['name']}  vs  {b.name}", C_GOLD, True)
        self.ctext(fr, y0 + 4, P.fight_title(c), C_DIM)
        self.ctext(fr, y0 + 6, f"{b.short} toma el micrófono:", C_BLUE)
        self.ctext(fr, y0 + 7, self.taunt[:w - 4], C_WHITE, True)
        self.ctext(fr, y0 + 9, "Te toca. ¿Qué respondes?", C_INFO)
        for i, (_, name, quote, eff) in enumerate(P.PRESS_OPTIONS):
            sel = i == self.psel
            y = y0 + 10 + i * 2
            fr.text(x0 + 4, y, (("» " if sel else "  ") + f"{name}: {quote}")[:w - 6], C_GOLD if sel else C_WHITE,
                    C_PANEL, sel)
            fr.text(x0 + 8, y + 1, eff[:w - 10], C_DIM, C_PANEL)
        form, _ = P.form_mods(c)
        self.ctext(fr, y0 + h - 2, f"Tu forma: {form}  ·  W/S elegir · ENTER responder y ¡a pelear!", C_GOOD, True)

    def draw_team(self, fr):
        c = self.c
        keys = list(P.STAFF)
        x0, y0, w, h = self.modal(fr, 84, len(keys) * 3 + 9, "EQUIPO DE TRABAJO")
        self.ctext(fr, y0 + 2, f"Dinero: ${c['money']}  ·  gastos semanales ${P.weekly_cost(c)}", C_INFO)
        for i, k in enumerate(keys):
            name, costs, desc = P.STAFF[k]
            lvl = c['staff'][k]
            sel = i == self.psel
            nxt = f"mejorar: ${costs[lvl]}" if lvl < len(costs) else "nivel máximo"
            stars = '★' * lvl + '☆' * (len(costs) - lvl)
            y = y0 + 4 + i * 3
            fr.text(x0 + 4, y, (("» " if sel else "  ") + f"{name:<20} {stars}   {nxt}"), C_GOLD if sel else C_WHITE,
                    C_PANEL, sel)
            fr.text(x0 + 8, y + 1, desc[:w - 10], C_DIM, C_PANEL)
        note = getattr(self, 'note', "")
        if note:
            self.ctext(fr, y0 + h - 3, note, C_GOOD if note.startswith('¡') else C_WARN, True)
        self.ctext(fr, y0 + h - 2, "W/S elegir · ENTER contratar · ESC volver", C_GOOD, True)

    def draw_tech(self, fr):
        c = self.c
        moves = list(P.PUNCH_KEYS) + list(P.FOOT_KEYS) + ['slip']
        x0, y0, w, h = self.modal(fr, 80, len(moves) + 9, "TÉCNICA Y GOLPES")
        self.ctext(fr, y0 + 2, "Más técnica = más daño y menos aire. Sube en el costal y peleando.", C_INFO)
        for i, k in enumerate(moves):
            y = y0 + 4 + i
            name = f"{P.move_name(k):<19} {'[' + P.move_key(k) + ']':<8}"
            if k in c['known']:
                if k in P.PUNCH_KEYS:
                    lv = c['skill'].get(k, 0.0)
                    a, b = bar(lv, P.SKILL_MAX, 20)
                    fr.text(x0 + 4, y, name, C_WHITE, C_PANEL)
                    fr.text(x0 + 32, y, a, stat_col(lv * 2.2), C_PANEL)
                    fr.text(x0 + 32 + len(a), y, b, 0x3A3A4A, C_PANEL)
                    fr.text(x0 + 54, y, f"{lv:.1f}/5  daño x{P.skill_dmg(lv):.2f}", C_DIM, C_PANEL)
                else:
                    fr.text(x0 + 4, y, name, C_WHITE, C_PANEL)
                    fr.text(x0 + 32, y, "✓ dominado", C_GOOD, C_PANEL)
            else:
                L = P.LESSONS.get(k)
                have = c['learn'].get(k, 0)
                if L and all(r in c['known'] for r in L['req']):
                    t = f"por aprender ({have:g}/{L['reps']}): APRENDER en el gimnasio"
                    col = C_WARN
                else:
                    req = ", ".join(P.move_name(r) for r in (L['req'] if L else ()))
                    t = f"× requiere {req}"
                    col = C_DIM
                fr.text(x0 + 4, y, name, C_DIM, C_PANEL)
                fr.text(x0 + 32, y, t[:w - 36], col, C_PANEL)
        self.ctext(fr, y0 + h - 2, "[ENTER] Volver", C_GOOD, True)

    def draw_ranking(self, fr):
        c = self.c
        st = P.standings(c)[:15]
        x0, y0, w, h = self.modal(fr, 84, len(st) + 9, f"RANKING · {c['division'].upper()}")
        champ = c['me']['name'] if c['champion'] else P.champ_name(c)
        kind = "(tú)" if c['champion'] else ("leyenda" if c['champ']['kind'] == 'legend' else "")
        self.ctext(fr, y0 + 2, f"♛ CAMPEÓN: {champ} {kind}", C_GOLD, True)
        for i, (rid, pts) in enumerate(st):
            y = y0 + 4 + i
            if rid == 'me':
                line = f"{i + 1:>2}. {c['me']['name']:<26} {P.record(c):<18} {pts:>6.0f} pts   ← TÚ"
                fr.text(x0 + 4, y, line[:w - 6], C_RED, C_PANEL, True)
            else:
                r = P.rival(c, rid)
                line = f"{i + 1:>2}. {r['name']:<26} {r['w']}-{r['l']} ({r['ko']} KO){'':<5} {pts:>6.0f} pts"
                fr.text(x0 + 4, y, line[:w - 6], C_WHITE, C_PANEL)
        if not c['champion'] and P.rank_of(c) is None:
            self.ctext(fr, y0 + h - 3, f"Tú: {c['pts']:.0f} pts (fuera del top 15). Gana para entrar.", C_WARN)
        self.ctext(fr, y0 + h - 2, "[ENTER] Volver", C_GOOD, True)

    def draw_history(self, fr):
        c = self.c
        log = c['log'][-14:]
        news = c['news'][-8:]
        x0, y0, w, h = self.modal(fr, 100, len(log) + len(news) + 11, f"HISTORIAL · {P.record(c)}")
        tit = ", ".join(c['titles']) or "ninguno todavía"
        self.ctext(fr, y0 + 2, f"Títulos: {tit} · defensas {c['defenses']} · mejor ranking: "
                               f"{c['best_rank'] or '-'}", C_INFO)
        for i, e in enumerate(log):
            col = {'G': C_GOOD, 'P': C_BAD, 'E': C_GOLD}.get(e['res'], C_WHITE)
            how = e['method'] + (f" (R{e['round']})" if e['method'].startswith(('KO', 'TKO')) else "")
            line = f"{e['res']}  {e['name']:<24} {how[:34]:<34} {e['title'][:20]:<20} {e['age']} años"
            fr.text(x0 + 3, y0 + 4 + i, line[:w - 6], col, C_PANEL)
        if not log:
            fr.text(x0 + 3, y0 + 4, "Todavía no has peleado.", C_DIM, C_PANEL)
        y = y0 + 5 + max(1, len(log))
        fr.text(x0 + 3, y, "NOTICIAS", C_GOLD, C_PANEL, True)
        for i, n in enumerate(reversed(news)):
            fr.text(x0 + 3, y + 1 + i, n[:w - 6], C_DIM, C_PANEL)
        self.ctext(fr, y0 + h - 2, "[ENTER] Volver", C_GOOD, True)

    def draw_retire(self, fr):
        c = self.c
        x0, y0, w, h = self.modal(fr, 64, 9, "¿COLGAR LOS GUANTES?")
        self.ctext(fr, y0 + 3, f"{c['me']['name']} · {P.age(c)} años · {P.record(c)}", C_WHITE)
        self.ctext(fr, y0 + 4, "La carrera termina y se calcula tu legado.", C_WARN)
        self.ctext(fr, y0 + 6, "[S] Sí, retirarme     [N] Todavía no", C_GOOD, True)

    def draw_summary(self, fr):
        c = self.c
        sc = P.legacy(c)
        hof = c.get('hof', sc >= 110)
        x0, y0, w, h = self.modal(fr, 72, 16, "FIN DE UNA CARRERA")
        self.ctext(fr, y0 + 3, c['me']['name'].upper() + f" «{c['me'].get('nick', '')}»", C_RED, True)
        self.ctext(fr, y0 + 4, f"Se retira a los {P.age(c)} años · {P.record(c)}", C_WHITE)
        self.ctext(fr, y0 + 5, f"Títulos: {', '.join(c['titles']) or 'ninguno'} · defensas: {c['defenses']}", C_WHITE)
        if c['legends_beaten']:
            names = []
            for bid in c['legends_beaten']:
                i = P.legend_index(bid)
                if i is not None:
                    names.append(P.BOXERS[i].short)
            self.ctext(fr, y0 + 6, ("Leyendas vencidas: " + ", ".join(names))[:w - 4], C_GOLD)
        self.ctext(fr, y0 + 8, f"LEGADO: {sc} puntos", C_GOLD, True)
        if hof:
            self.ctext(fr, y0 + 10, "★ ★ ★  SALÓN DE LA FAMA  ★ ★ ★", C_GOLD, True)
            self.ctext(fr, y0 + 11, "Tu nombre queda entre los grandes de la historia.", C_WHITE)
        else:
            self.ctext(fr, y0 + 10, "Una carrera honesta. El Salón de la Fama pide 110 puntos.", C_DIM)
        self.ctext(fr, y0 + h - 2, "[ENTER] Volver", C_GOOD, True)
