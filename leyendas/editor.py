"""Crea tu propio boxeador: lista de boxeadores creados y editor con vista previa en vivo."""

import math
import random

from .config import C_BAD, C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_RED, C_WHITE
from .util import clamp
from .surface import Surface
from .data import BOXERS, STYLES, weight_name
from .fighter_gfx import draw_fighter
from .arena import menu_bg
from .fighter import DummyMatch, Fighter
from .roster import (
    HAIR_STYLES, NUM_LIMITS, STAT_BUDGET, STAT_KEYS, _clean, boxer_to_dict, customs, default_custom, new_id,
    refresh_roster, save_customs,
)
from .career import load_career

SKINS = [("Muy clara", 0xF2D3B8), ("Clara", 0xE8C2A0), ("Trigueña clara", 0xD9A77E), ("Trigueña", 0xC9946A),
         ("Morena clara", 0xB27A50), ("Morena", 0x9A6440), ("Oscura", 0x6A4028), ("Muy oscura", 0x4A2E1E)]
HAIR_COLORS = [("Negro", 0x120C09), ("Castaño oscuro", 0x2E1C10), ("Castaño", 0x5A3A20), ("Rojizo", 0x8A3A1A),
               ("Rubio", 0xC8A050), ("Canoso", 0x9A9A9A), ("Blanco", 0xE0E0E0)]
CLOTH = [("Rojo", 0xC41E1E), ("Vino", 0x6E1420), ("Azul", 0x1D3F9C), ("Azul cielo", 0x4A90E2), ("Verde", 0x1B8A3C),
         ("Verde oscuro", 0x0F5A2A), ("Dorado", 0xD4A72C), ("Amarillo", 0xE8C547), ("Naranja", 0xE07020),
         ("Morado", 0x4B2A86), ("Rosa", 0xE05A9A), ("Blanco", 0xF0F0F0), ("Gris", 0x707070), ("Negro", 0x151515)]
STYLE_DESC = {'estilista': "Mantiene la distancia con el jab y se mueve mucho (la CPU lo usa así)",
              'fajador': "Se mete en corto a cambiar golpes de poder",
              'presionador': "Avanza todo el tiempo y suelta combinaciones largas",
              'contragolpeador': "Espera el error del rival para castigarlo",
              'defensivo': "Guardia alta, esquivas y amarres; pelea a la contra"}
HAIR_NAMES = {'short': "Corto", 'buzz': "Rapado", 'bald': "Calvo", 'topknot': "Chongo"}
NONE = ("Sin", None)

# (atributo, etiqueta, tipo, extra)
FIELDS = [
    ('_h', "DATOS", 'header', None),
    ('name', "Nombre", 'text', 24),
    ('short', "Nombre corto", 'text', 10),
    ('nick', "Apodo", 'text', 24),
    ('country', "País", 'text', 16),
    ('style', "Estilo", 'choice', list(STYLES)),
    ('desc', "Descripción", 'text', 60),
    ('_h', "CUERPO", 'header', None),
    ('height', "Estatura", 'num', 0.01),
    ('reach', "Alcance", 'num', 0.01),
    ('bulk', "Complexión", 'num', 0.01),
    ('_h', "ATRIBUTOS", 'header', None),
    ('speed', "Velocidad", 'stat', None),
    ('power', "Potencia", 'stat', None),
    ('chin', "Mentón", 'stat', None),
    ('stamina', "Resistencia", 'stat', None),
    ('defense', "Defensa", 'stat', None),
    ('_h', "APARIENCIA", 'header', None),
    ('skin', "Piel", 'color', SKINS),
    ('hair', "Cabello", 'choice', HAIR_STYLES),
    ('hair_c', "Color de cabello", 'color', HAIR_COLORS),
    ('beard', "Barba", 'color', [NONE] + HAIR_COLORS),
    ('mustache', "Bigote", 'bool', None),
    ('trunks', "Short", 'color', CLOTH),
    ('stripe', "Franja del short", 'color', CLOTH),
    ('gloves', "Guantes", 'color', CLOTH),
    ('shoes', "Botas", 'color', CLOTH),
    ('socks', "Calcetas", 'color', [NONE] + CLOTH),
    ('_h', "", 'header', None),
    ('_save', "GUARDAR", 'action', None),
    ('_cancel', "Cancelar", 'action', None),
]


def _color_name(palette, v):
    for n, c in palette:
        if c == v:
            return n
    return f"#{v:06X}" if v is not None else "Sin"


def _cycle_color(palette, v, d):
    vals = [c for _, c in palette]
    i = vals.index(v) if v in vals else -1
    return vals[(i + d) % len(vals)]


def _preview_fighter(prof, corner='red'):
    f = Fighter(prof, corner, 0, 1.5)
    f.lock_ang = 0.55 if corner == 'red' else math.pi - 0.55
    f.guard_on = True
    return f


def promesa_fields():
    """Campos del editor para crear una promesa: sin atributos (se ganan entrenando), con talento."""
    from .promesa import TALENTS
    out = []
    for f in FIELDS:
        if f[2] == 'stat':
            continue
        if f[0] == '_h' and f[1] == "ATRIBUTOS":
            out.append(('_h', "TALENTO", 'header', None))
            out.append(('talent', "Talento", 'choice', list(TALENTS)))
            continue
        out.append(f)
    return out


class EditorScene:
    def __init__(self, app, prof=None, promesa=False):
        self.app = app
        self.promesa = promesa
        self.fields = promesa_fields() if promesa else FIELDS
        self.is_new = prof is None
        self.d = boxer_to_dict(prof or default_custom())
        if self.is_new:
            self.d['desc'] = ''          # si la dejas vacía, se escribe sola al guardar
        if promesa:
            self.d.update(name="Nuevo Boxeador", short="NUEVO", nick="La Promesa", talent='pegador')
        self.sel = 1
        self.top = 0
        self.t = 0.0
        self.bg = None
        self.editing = False         # escribiendo en un campo de texto
        self.auto_short = self.is_new  # el nombre corto sigue al nombre hasta que lo cambies a mano
        self.note = ""
        self.show_t = 1.5
        self.rebuild()

    # ── estado ───────────────────────────────────────────────────────────
    def prof(self):
        d = dict(self.d)
        if not d.get('name', '').strip():
            d['name'] = "Sin nombre"
        return _clean(d)

    def rebuild(self):
        self.f = _preview_fighter(self.prof())
        self.dummy = Fighter(self.prof(), 'blue', 99, 1.5)

    def used(self):
        return sum(int(self.d[k]) for k in STAT_KEYS)

    def move(self, step):
        n = len(self.fields)
        i = self.sel
        for _ in range(n):
            i = (i + step) % n
            if self.fields[i][2] != 'header':
                self.sel = i
                return

    def change(self, key, kind, extra, d):
        v = self.d.get(key)
        if kind == 'choice':
            self.d[key] = extra[(extra.index(v) + d) % len(extra)] if v in extra else extra[0]
        elif kind == 'num':
            lo, hi = NUM_LIMITS[key]
            self.d[key] = round(clamp(float(v) + d * extra, lo, hi), 2)
        elif kind == 'stat':
            nv = int(v) + d
            if 1 <= nv <= 10 and (d < 0 or self.used() < STAT_BUDGET):
                self.d[key] = nv
            elif d > 0 and self.used() >= STAT_BUDGET:
                self.note = f"Ya repartiste los {STAT_BUDGET} puntos: baja otro atributo primero"
        elif kind == 'color':
            self.d[key] = _cycle_color(extra, v, d)
        elif kind == 'bool':
            self.d[key] = not v
        else:
            return
        self.rebuild()

    def save(self):
        if not self.d['name'].strip():
            self.note = "Ponle un nombre a tu boxeador"
            return None
        if not self.d.get('short', '').strip():
            self.d['short'] = self.d['name'].split()[-1]
        self.d['short'] = self.d['short'].upper()
        if self.promesa:
            d = boxer_to_dict(self.prof())
            d['id'] = 'promesa'
            return ('promesa_new', d, self.d.get('talent'))
        if not self.d.get('id'):
            self.d['id'] = new_id()
        lst = list(customs())
        b = _clean(self.d)
        for i, old in enumerate(lst):
            if old.id == b.id:
                lst[i] = b
                break
        else:
            lst.append(b)
        if not save_customs(lst):
            self.note = "No se pudo guardar boxeadores.json"
            return None
        refresh_roster()
        return ('roster', f"Guardado: {b.name}")

    # ── bucle ────────────────────────────────────────────────────────────
    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        key, label, kind, extra = self.fields[self.sel]
        if self.editing:
            if inp.pressed('enter', 'esc', 'tab', 'up', 'down'):
                self.editing = False
                self.d[key] = self.d[key].strip()
                self.rebuild()
                return None
            txt = self.d.get(key) or ''
            if inp.pressed('backspace'):
                txt = txt[:-1]
            for ch in getattr(inp, 'typed', []):
                if ch.isprintable() and len(txt) < extra:
                    txt += ch
            if txt != self.d.get(key):
                self.d[key] = txt
                if key == 'short':
                    self.auto_short = False
                elif key == 'name' and self.auto_short and txt.split():
                    self.d['short'] = txt.split()[-1].upper()[:10]
                if key in ('name', 'nick', 'short'):
                    self.rebuild()
            return None
        if inp.pressed('esc'):
            return 'menu' if self.promesa else ('roster', "")
        if inp.pressed('w', 'up'):
            self.move(-1)
            self.note = ""
        if inp.pressed('s', 'down'):
            self.move(1)
            self.note = ""
        if inp.pressed('a', 'left'):
            self.change(key, kind, extra, -1)
        if inp.pressed('d', 'right'):
            self.change(key, kind, extra, 1)
        if inp.pressed('enter', ' ') and self.t > 0.2:
            if kind == 'text':
                self.editing = True
                self.note = ""
            elif kind == 'bool':
                self.change(key, kind, extra, 1)
            elif key == '_save':
                return self.save()
            elif key == '_cancel':
                return 'menu' if self.promesa else ('roster', "")
        if inp.pressed('r') and kind != 'text':
            self.randomize_look()
        # vista previa: lanza golpes de vez en cuando
        f = self.f
        f.stamina = 100.0
        f.update(dt, self.dummy, DummyMatch())
        self.show_t -= dt
        if self.show_t <= 0 and f.state == 'idle':
            self.show_t = random.uniform(1.6, 3.0)
            f.guard_on = False
            combo = random.choice([['jab', 'cross'], ['hook', 'upper'], ['bjab', 'cross'], ['body', 'hook']])
            f.request_punch(combo[0])
            f.queued = combo[1]
            f.queued_t = 1.0
        elif f.state == 'idle' and not f.queued:
            f.guard_on = True
        return None

    def randomize_look(self):
        r = random
        self.d['skin'] = r.choice(SKINS)[1]
        self.d['hair'] = r.choice(HAIR_STYLES)
        self.d['hair_c'] = r.choice(HAIR_COLORS)[1]
        self.d['beard'] = r.choice([None, None, r.choice(HAIR_COLORS)[1]])
        self.d['mustache'] = r.random() < 0.3
        a, b = r.sample(CLOTH, 2)
        self.d['trunks'], self.d['stripe'] = a[1], b[1]
        self.d['gloves'] = r.choice([a[1], CLOTH[0][1], CLOTH[13][1], CLOTH[11][1]])
        self.d['shoes'] = r.choice([CLOTH[13][1], CLOTH[11][1], a[1]])
        self.d['socks'] = r.choice([None, None, CLOTH[11][1], CLOTH[13][1]])
        self.note = "Apariencia al azar (R otra vez para cambiarla)"
        self.rebuild()

    # ── dibujo ───────────────────────────────────────────────────────────
    def value_text(self, key, kind, extra):
        v = self.d.get(key)
        if kind == 'text':
            return v or ''
        if kind == 'choice':
            if key == 'talent':
                from .promesa import TALENTS
                return TALENTS[v][0]
            return STYLES[v]['label'] if key == 'style' else HAIR_NAMES.get(v, v)
        if kind == 'num':
            if key == 'height':
                return f"{v:.2f} m"
            if key == 'reach':
                return f"{v:.2f}  ({'brazos largos' if v > 1.03 else ('brazos cortos' if v < 0.97 else 'normal')})"
            return f"{v:.2f}  ({'pesado' if v > 1.08 else ('ligero' if v < 0.94 else 'medio')})"
        if kind == 'color':
            return _color_name(extra, v)
        if kind == 'bool':
            return "Sí" if v else "No"
        return ''

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = menu_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        # vista previa a la izquierda
        px = int(W * 0.24)
        feet = H - 8
        ppm = max(6.0, (feet - 6) / 2.4)
        cv.tint_ellipse(px, feet, 1.1 * ppm, 0.22 * ppm, toward=0xFFF2C0, t=0.18)
        cv.tint_ellipse(px, feet, 0.5 * ppm, 0.12 * ppm, k=0.5)
        draw_fighter(cv, self.f, px, feet, ppm)
        fr.blit(cv, 0, 0)
        title = "CREA TU PROMESA" if self.promesa else ("CREAR BOXEADOR" if self.is_new else "EDITAR BOXEADOR")
        fr.text(px - len(title) // 2, 1, title, C_GOLD, None, True)
        name = (self.d.get('name') or "Sin nombre").upper()
        fr.text(px - len(name) // 2, rows - 3, name, C_RED, None, True)
        nick = f"«{self.d.get('nick') or ''}» · {self.d.get('country') or ''}"
        fr.text(px - len(nick) // 2, rows - 2, nick, C_WHITE, None)
        from .data import est_weight
        pr = self.prof()
        wt = f"{weight_name(pr)} (~{est_weight(pr.height, pr.bulk):.0f} kg)"
        fr.text(px - len(wt) // 2, rows - 1, wt, C_INFO, None)
        # formulario a la derecha
        w = min(60, cols - int(cols * 0.48) - 2)
        x0 = cols - w - 2
        vis = rows - 6
        h = vis + 4
        y0 = 1
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        if self.sel < self.top + 1:
            self.top = max(0, self.sel - 1)
        if self.sel >= self.top + vis:
            self.top = self.sel - vis + 1
        left = STAT_BUDGET - self.used()
        for i, (key, label, kind, extra) in enumerate(self.fields[self.top:self.top + vis]):
            k = self.top + i
            y = y0 + 1 + i
            sel = k == self.sel
            if kind == 'header':
                if label:
                    extra_t = f"   (puntos libres: {left})" if label == "ATRIBUTOS" else ""
                    fr.text(x0 + 2, y, label + extra_t, C_INFO, C_PANEL, True)
                continue
            if kind == 'action':
                txt = f"»  {label}  «" if sel else label
                col = (C_GOOD if key == '_save' else C_DIM) if not sel else C_GOLD
                fr.text(x0 + w // 2 - len(txt) // 2, y, txt, col, C_PANEL, True)
                continue
            fr.text(x0 + 2, y, ('» ' if sel else '  ') + label, C_GOLD if sel else C_WHITE, C_PANEL, sel)
            vx = x0 + 22
            vw = w - 24
            if kind == 'stat':
                v = int(self.d[key])
                c = 0x4CD964 if v >= 9 else (0xF5C542 if v >= 7 else 0xFF8C42)
                fr.text(vx, y, '█' * v, c, C_PANEL)
                fr.text(vx + v, y, '░' * (10 - v), 0x3A3A4A, C_PANEL)
                fr.text(vx + 11, y, f"{v:>2}", C_WHITE, C_PANEL)
                if sel:
                    fr.text(vx + 14, y, "◀ ▶", C_DIM, C_PANEL)
                continue
            val = self.value_text(key, kind, extra)
            if kind == 'text' and sel and self.editing:
                cursor = '█' if int(self.t * 3) % 2 == 0 else ' '
                shown = (val + cursor)[-vw:]
                fr.text(vx, y, shown, C_WHITE, 0x2A2A40, True)
                continue
            if kind == 'color':
                v = self.d.get(key)
                if v is not None:
                    fr.text(vx, y, '██', v, C_PANEL)
                vx += 3
                vw -= 3
            if sel and kind != 'text':
                val = f"◀ {val} ▶"
            fr.text(vx, y, val[:vw], C_GOLD if sel else 0xC8C8D8, C_PANEL, sel)
        if self.editing:
            hint, col = "Escribe · BORRAR corrige · ENTER listo", C_GOOD
        elif self.note:
            hint, col = self.note, (C_BAD if "No " in self.note or "Ponle" in self.note or "Ya " in self.note
                                    else C_INFO)
        else:
            k = self.fields[self.sel][2]
            hint = ("ENTER escribir" if k == 'text' else "A/D cambiar") + " · W/S campo · R azar · ESC salir"
            col = C_DIM
        fr.text(x0 + w // 2 - len(hint) // 2, y0 + h - 1, hint[:w], col, C_PANEL)
        if self.fields[self.sel][0] == 'style':
            desc = STYLE_DESC.get(self.d['style'], '')
            fr.text(x0 + 2, y0 + h, desc[:w - 2], C_INFO, None)
        elif self.fields[self.sel][0] == 'talent':
            from .promesa import TALENTS
            name, stat, desc = TALENTS[self.d['talent']]
            fr.text(x0 + 2, y0 + h, f"{desc}. Empieza más alto y lo entrenas más rápido."[:w - 2], C_INFO, None)
        if self.promesa:
            txt = "Empiezas con 19 años y todo por aprender"
            fr.text(px - len(txt) // 2, 2, txt, C_DIM, None)


class RosterScene:
    """MIS BOXEADORES: crear, editar y borrar boxeadores propios."""

    def __init__(self, app, note=""):
        self.app = app
        self.t = 0.0
        self.sel = 0
        self.bg = None
        self.note = note
        self.confirm = False
        self.make_preview()

    def entries(self):
        return list(customs()) + [None]          # None = crear uno nuevo

    def make_preview(self):
        e = self.entries()
        self.sel = min(self.sel, len(e) - 1)
        b = e[self.sel]
        self.f = _preview_fighter(b) if b else None

    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        e = self.entries()
        b = e[self.sel]
        if self.confirm:
            if inp.pressed('s', 'y'):
                lst = [x for x in customs() if x.id != b.id]
                if save_customs(lst):
                    refresh_roster()
                    self.note = f"Borrado: {b.name}"
                else:
                    self.note = "No se pudo guardar boxeadores.json"
                self.confirm = False
                self.make_preview()
            elif inp.pressed('n', 'esc', 'backspace'):
                self.confirm = False
            return None
        if inp.pressed('esc', 'backspace', 'q'):
            return 'menu'
        if inp.pressed('w', 'up', 'a', 'left'):
            self.sel = (self.sel - 1) % len(e)
            self.make_preview()
            self.note = ""
        if inp.pressed('s', 'down', 'd', 'right'):
            self.sel = (self.sel + 1) % len(e)
            self.make_preview()
            self.note = ""
        if inp.pressed('enter', ' ') and self.t > 0.2:
            return ('editor', b)
        if b is not None and inp.pressed('x'):
            c = load_career()
            if c and BOXERS[c['boxer']].id == b.id:
                self.note = "Es el boxeador de tu carrera: no se puede borrar"
            else:
                self.confirm = True
        if b is not None and inp.pressed('c'):
            d = boxer_to_dict(b)
            d['id'] = new_id()
            d['name'] = (d['name'] + " II")[:24]
            d['short'] = (d['short'][:7] + " II")
            lst = list(customs()) + [_clean(d)]
            if save_customs(lst):
                refresh_roster()
                self.sel = len(lst) - 1
                self.make_preview()
                self.note = f"Copia creada: {d['name']}"
        if self.f:
            self.f.stamina = 100.0
            self.f.update(dt, Fighter(self.f.prof, 'blue', 99, 1.5), DummyMatch())
        return None

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = menu_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        px = int(W * 0.72)
        feet = H - 8
        ppm = max(6.0, (feet - 8) / 2.4)
        if self.f:
            cv.tint_ellipse(px, feet, 1.1 * ppm, 0.22 * ppm, toward=0xFFF2C0, t=0.18)
            draw_fighter(cv, self.f, px, feet, ppm)
        fr.blit(cv, 0, 0)
        e = self.entries()
        w = min(46, int(cols * 0.45))
        x0 = 3
        h = min(len(e), rows - 10) + 6
        y0 = max(1, rows // 2 - h // 2)
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        t = "MIS BOXEADORES"
        fr.text(x0 + w // 2 - len(t) // 2, y0 + 1, t, C_GOLD, C_PANEL, True)
        vis = rows - 10
        top = max(0, self.sel - vis + 1)
        for i, b in enumerate(e[top:top + vis]):
            k = top + i
            sel = k == self.sel
            if b is None:
                line = "+ Crear un boxeador nuevo"
                col = C_GOOD
            else:
                line = f"{b.name}  «{b.nick}»"
                col = C_WHITE
            line = (f"» {line}" if sel else f"  {line}")[:w - 4]
            fr.text(x0 + 2, y0 + 3 + i, line, C_GOLD if sel else col, C_PANEL, sel)
        if self.confirm:
            hint, col = "¿Borrarlo?  [S] Sí   [N] No", C_BAD
        elif self.note:
            hint, col = self.note, C_INFO
        else:
            hint, col = "ENTER editar · C copiar · X borrar · ESC menú", C_DIM
        fr.text(x0 + w // 2 - len(hint) // 2, y0 + h - 2, hint[:w - 2], col, C_PANEL)
        b = e[self.sel]
        if b:
            info = [(b.name.upper(), C_RED, True), (f"«{b.nick}» · {b.country} · {b.height:.2f} m", C_WHITE, False),
                    (f"Estilo: {STYLES[b.style]['label']}", C_DIM, False),
                    ("  ".join(f"{lab} {getattr(b, k)}" for k, lab in zip(STAT_KEYS, ("VEL", "POT", "MEN", "RES", "DEF"))),
                     C_INFO, False)]
            for i, (txt, c, bold) in enumerate(info):
                fr.text(int(cols * 0.72) - len(txt) // 2, 1 + i, txt, c, None, bold)
        else:
            txt = "Crea un boxeador con tu nombre, tus colores y tu estilo"
            fr.text(int(cols * 0.72) - len(txt) // 2, rows // 2, txt, C_WHITE, None)
            txt2 = "Aparece en pelea rápida, carrera, torneo y entrenamiento"
            fr.text(int(cols * 0.72) - len(txt2) // 2, rows // 2 + 1, txt2, C_DIM, None)
