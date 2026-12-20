"""Pantalla de OPCIONES: narrador, faltas, sangre y teclas de la pelea (se guardan en config.json)."""

import os

from .config import C_BAD, C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_WARN, C_WHITE
from .surface import Surface
from .font import big_text, big_text_width
from .arena import menu_bg
from . import controls
from .settings import CONFIG_PATH, SETTINGS, save_settings

TOGGLES = [('sonido', "Sonido", "campana, golpes y público"),
           ('narrador', "Narrador", "comenta la pelea en vivo"),
           ('faltas', "Faltas y golpes bajos", "advertencias, puntos menos y descalificación"),
           ('sangre', "Cortes y sangre", "cortes en la ceja, sangrado y choques de cabeza"),
           ('camara_lenta', "Cámara lenta", "el golpe que tumba se ve en cámara lenta"),
           ('analista', "Analista", "te explica qué te está fallando durante la pelea")]


class OptionsScene:
    def __init__(self, app):
        self.app = app
        self.t = 0.0
        self.bg = None
        self.sel = 0
        self.top = 0
        self.waiting = None          # acción esperando su tecla nueva
        self.note = ""
        self.items = ([('toggle', k) for k, _, _ in TOGGLES] + [('header', "CONTROLES DE LA PELEA")]
                      + [('key', a) for a, _, _ in controls.ACTIONS]
                      + [('reset', None), ('back', None)])
        self.sel = 0

    def selectable(self, i):
        return self.items[i][0] != 'header'

    def move(self, d):
        n = len(self.items)
        i = self.sel
        for _ in range(n):
            i = (i + d) % n
            if self.selectable(i):
                self.sel = i
                return

    def leave(self):
        ok = save_settings()
        self.note = "" if ok else "No se pudo guardar config.json"
        return 'menu'

    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        presses = getattr(inp, 'presses', [])
        if self.waiting:
            for k in presses:
                if k == 'esc':
                    self.waiting = None
                    self.note = "Cancelado"
                    break
                if controls.assignable(k):
                    controls.assign(self.waiting, k)
                    self.note = f"«{controls.ACTION_LABEL[self.waiting]}» ahora es {controls.label_key(k)}"
                    self.waiting = None
                    break
                self.note = "Esa tecla no se puede usar (ENTER, ESC, TAB y las flechas están reservadas)"
            return None
        if inp.pressed('w', 'up'):
            self.move(-1)
        if inp.pressed('s', 'down'):
            self.move(1)
        if inp.pressed('esc', 'backspace'):
            return self.leave()
        kind, val = self.items[self.sel]
        if kind == 'toggle' and inp.pressed('enter', ' ', 'a', 'd', 'left', 'right'):
            SETTINGS[val] = not SETTINGS.get(val, True)
            if val == 'sonido':
                self.app.sound.enabled = SETTINGS[val]
                if SETTINGS[val]:
                    self.app.sound.prepare_background()
                    self.app.sound.play('campana')
        elif kind == 'key' and inp.pressed('enter', ' ') and self.t > 0.2:
            self.waiting = val
            self.note = ""
        elif kind == 'reset' and inp.pressed('enter', ' '):
            controls.reset_keys()
            self.note = "Teclas restauradas"
        elif kind == 'back' and inp.pressed('enter', ' '):
            return self.leave()
        return None

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = menu_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        sc = 2 if W >= big_text_width("OPCIONES", 2) + 6 and rows >= 40 else 1
        big_text(cv, "OPCIONES", W / 2, 2, sc, C_GOLD)
        fr.blit(cv, 0, 0)
        w = min(cols - 4, 76)
        x0 = cols // 2 - w // 2
        y0 = (2 + 5 * sc + 3) // 2 + 1
        avail = rows - y0 - 4
        # desplazamiento para que la opción elegida siempre se vea
        if self.sel < self.top:
            self.top = self.sel
        if self.sel >= self.top + avail:
            self.top = self.sel - avail + 1
        if self.top > 0 and self.items[self.top - 1][0] == 'header' and self.sel - (self.top - 1) < avail:
            self.top -= 1
        for y in range(y0 - 1, y0 + min(avail, len(self.items)) + 1):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        for row, i in enumerate(range(self.top, min(len(self.items), self.top + avail))):
            kind, val = self.items[i]
            y = y0 + row
            sel = i == self.sel
            mark = "▶ " if sel else "  "
            fg = C_GOLD if sel else C_WHITE
            if kind == 'header':
                fr.text(x0 + 2, y, val, C_INFO, C_PANEL, True)
            elif kind == 'toggle':
                lab, desc = next((n, d) for k, n, d in TOGGLES if k == val)
                on = SETTINGS.get(val, True)
                fr.text(x0 + 2, y, f"{mark}{lab:<24}", fg, C_PANEL, sel)
                fr.text(x0 + 28, y, "SÍ" if on else "NO", C_GOOD if on else C_BAD, C_PANEL, True)
                room = w - 35
                fr.text(x0 + 33, y, desc if len(desc) <= room else desc[:max(0, room - 1)] + "…", C_DIM, C_PANEL)
            elif kind == 'key':
                lab = controls.ACTION_LABEL[val]
                k = controls.key(val)
                txt = "...presiona una tecla..." if self.waiting == val else controls.label_key(k)
                changed = k != controls.DEFAULT_KEYS[val]
                fr.text(x0 + 2, y, f"{mark}{lab:<24}", fg, C_PANEL, sel)
                fr.text(x0 + 28, y, txt, C_WARN if self.waiting == val else (C_GOLD if changed else C_WHITE),
                        C_PANEL, True)
            elif kind == 'reset':
                fr.text(x0 + 2, y, f"{mark}Restaurar teclas por defecto", fg, C_PANEL, sel)
            else:
                fr.text(x0 + 2, y, f"{mark}Guardar y volver", C_GOOD if sel else C_WHITE, C_PANEL, True)
        if self.top > 0:
            fr.text(x0 + w - 4, y0 - 1, "▲", C_DIM, C_PANEL)
        if self.top + avail < len(self.items):
            fr.text(x0 + w - 4, y0 + avail, "▼", C_DIM, C_PANEL)
        path = CONFIG_PATH.replace(os.path.expanduser('~'), '~', 1)
        note = self.note or f"Las flechas siempre mueven y ESC siempre pausa.  Se guarda en {path}"
        if len(note) > cols - 2:
            note = note[:cols - 3] + "…"
        fr.text(max(1, cols // 2 - len(note) // 2), rows - 2, note, C_WARN if self.note else C_DIM, None)
        hint = "W/S elegir · ENTER cambiar · ESC guardar y volver"
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint, C_GOOD, None, True)
