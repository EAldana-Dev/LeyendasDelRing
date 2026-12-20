"""Repeticiones guardadas de KO: ~/.local/share/leyendas_del_ring/repeticiones/*.json

Cada archivo guarda la apariencia de los dos boxeadores y las ~4 s de la
repetición en cámara lenta, para volver a verlas desde el menú.
"""

import json
import os
import time

from .config import C_BAD, C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_WHITE, DATA_DIR
from .data import Boxer
from .surface import Surface
from .arena import menu_bg
from .roster import boxer_to_dict

REPLAY_DIR = os.path.join(DATA_DIR, 'repeticiones')
MAX_REPLAYS = 60


def _jsonable(x):
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, float):
        return round(x, 4)
    return x


def save_replay(m):
    rc = m.replay_clip()
    if rc is None:
        return False
    clip, impact = rc
    res = m.result
    w = res['winner']
    t = int(res['time'])
    data = dict(v=1, fecha=time.strftime('%Y-%m-%d %H:%M'),
                titulo=f"{m.p.prof.short} vs {m.c.prof.short}",
                detalle=f"{w.prof.short if w else '—'} por {res['method']}, round {res['round']} "
                        f"({t // 60}:{t % 60:02d})",
                ganador=w.prof.name if w else '', metodo=res['method'],
                p=boxer_to_dict(m.p.prof), c=boxer_to_dict(m.c.prof),
                gana='p' if w is m.p else 'c',
                impact=impact, clip=_jsonable(clip))
    try:
        os.makedirs(REPLAY_DIR, exist_ok=True)
        name = time.strftime('%Y%m%d_%H%M%S')
        path = os.path.join(REPLAY_DIR, name + '.json')
        k = 1
        while os.path.exists(path):
            k += 1
            path = os.path.join(REPLAY_DIR, f"{name}_{k}.json")
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(',', ':'))
        for old in list_replays()[MAX_REPLAYS:]:       # se borran las más viejas
            os.remove(old['path'])
        return True
    except OSError:
        return False


def list_replays():
    """Las repeticiones guardadas, de la más nueva a la más vieja (sólo los datos para la lista)."""
    out = []
    try:
        names = sorted((n for n in os.listdir(REPLAY_DIR) if n.endswith('.json')), reverse=True)
    except OSError:
        return out
    for n in names:
        path = os.path.join(REPLAY_DIR, n)
        try:
            with open(path, encoding='utf-8') as fh:
                d = json.load(fh)
            out.append(dict(path=path, fecha=str(d.get('fecha', '')), titulo=str(d.get('titulo', '?')),
                            detalle=str(d.get('detalle', ''))))
        except (OSError, ValueError, AttributeError):
            continue
    return out


def load_replay(path):
    try:
        with open(path, encoding='utf-8') as fh:
            d = json.load(fh)
        clip = d['clip']
        if not clip or not all(len(fr) == 3 for fr in clip):
            return None
        return d
    except (OSError, ValueError, KeyError, TypeError):
        return None


class _ReplayApp:
    """La app que ve el Match de la repetición: con sonido, sin campana."""

    def __init__(self, app):
        self.app = app

    def bell(self):
        pass

    def sfx(self, name, min_gap=0.06):
        self.app.sfx(name, min_gap)

    def get_arena(self, W, H):
        return self.app.get_arena(W, H)


class ReplayPlayer:
    """Escena que reproduce una repetición guardada con la cámara del juego."""

    def __init__(self, app, data, back):
        from .match import Match
        self.app = app
        self.back = back
        p, c = Boxer(**data['p']), Boxer(**data['c'])
        self.m = Match(_ReplayApp(app), p, c, 1, 60, 1, demo=True)
        w = self.m.p if data.get('gana') == 'p' else self.m.c
        self.m.result = dict(method=data.get('metodo', 'KO'), winner=w, loser=None, round=1, time=0)
        self.data = data
        self.start()

    def start(self):
        clip = self.data['clip']
        imp = min(len(clip) - 1, int(self.data.get('impact', len(clip) // 2)))
        a, b = clip[imp][0], clip[imp][1]
        self.m.replay = dict(clip=clip, impact=imp, t=0.0, mid=((a['x'] + b['x']) / 2, (a['z'] + b['z']) / 2),
                             flash=False)
        self.m.phase = 'replay'

    def update(self, dt, inp):
        if inp.pressed('ctrl-c'):
            return 'quit'
        if inp.pressed('esc', 'backspace', 'q'):
            return self.back
        self.m.update_replay(dt, inp)
        self.m.tick_fx(dt)
        if self.m.phase != 'replay':
            if inp.pressed('enter', ' ') or self.m.replay is None:
                self.start()                 # se repite hasta que salgas con ESC
        return None

    def render(self, fr):
        self.m.render_replay(fr)
        t = f"{self.data.get('fecha', '')}  ·  ESC volver"
        fr.text(fr.cols - len(t) - 3, fr.rows - 1, t, C_DIM, 0x000000)


class ReplaysScene:
    """Lista de repeticiones guardadas."""

    def __init__(self, app):
        self.app = app
        self.items = list_replays()
        self.sel = 0
        self.top = 0
        self.t = 0.0
        self.bg = None
        self.confirm = False
        self.note = ""

    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        n = len(self.items)
        if self.confirm:
            if inp.pressed('s', 'y'):
                try:
                    os.remove(self.items[self.sel]['path'])
                    self.note = "Repetición borrada"
                except OSError:
                    self.note = "No se pudo borrar"
                self.items = list_replays()
                self.sel = min(self.sel, max(0, len(self.items) - 1))
                self.confirm = False
            elif inp.pressed('n', 'esc', 'backspace'):
                self.confirm = False
            return None
        if inp.pressed('esc', 'backspace', 'q'):
            return 'menu'
        if n:
            if inp.pressed('w', 'up'):
                self.sel = (self.sel - 1) % n
            if inp.pressed('s', 'down'):
                self.sel = (self.sel + 1) % n
            if inp.pressed('x'):
                self.confirm = True
            if inp.pressed('enter', ' ') and self.t > 0.2:
                d = load_replay(self.items[self.sel]['path'])
                if d is None:
                    self.note = "Ese archivo está dañado"
                else:
                    return ('replay', d)
        return None

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = menu_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        fr.blit(cv, 0, 0)
        w = min(cols - 4, 76)
        vis = max(3, rows - 12)
        h = min(len(self.items), vis) + 7 if self.items else 9
        x0, y0 = cols // 2 - w // 2, max(1, rows // 2 - h // 2)
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        t = "REPETICIONES GUARDADAS"
        fr.text(cols // 2 - len(t) // 2, y0 + 1, t, C_GOLD, C_PANEL, True)
        if not self.items:
            msg = ["Todavía no guardas ninguna.",
                   "Al terminar una pelea por KO, presiona [G] para guardar la repetición."]
            for i, m in enumerate(msg):
                fr.text(cols // 2 - len(m) // 2, y0 + 3 + i, m, C_WHITE if i == 0 else C_DIM, C_PANEL)
        else:
            if self.sel < self.top:
                self.top = self.sel
            if self.sel >= self.top + vis:
                self.top = self.sel - vis + 1
            for i, it in enumerate(self.items[self.top:self.top + vis]):
                k = self.top + i
                sel = k == self.sel
                line = f"{'»' if sel else ' '} {it['fecha'][5:]:<12} {it['titulo']:<22} {it['detalle']}"
                fr.text(x0 + 2, y0 + 3 + i, line[:w - 4], C_GOLD if sel else C_WHITE, C_PANEL, sel)
            more = len(self.items) - self.top - vis
            if more > 0:
                fr.text(x0 + w - 12, y0 + 3 + vis, f"↓ {more} más", C_DIM, C_PANEL)
        if self.confirm:
            hint, col = "¿Borrar esta repetición?  [S] Sí   [N] No", C_BAD
        elif self.note:
            hint, col = self.note, C_INFO
        else:
            hint, col = "W/S elegir · ENTER ver · X borrar · ESC menú", C_GOOD
        fr.text(cols // 2 - len(hint) // 2, y0 + h - 2, hint, col, C_PANEL, True)
