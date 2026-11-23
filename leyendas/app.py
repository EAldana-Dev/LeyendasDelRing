"""Aplicación: bucle principal y navegación entre escenas.
"""

import random
import sys
import time

from .config import AUTHOR, C_GOLD, C_WHITE, FPS, LEN_OPTS, MIN_COLS, MIN_ROWS, ROUND_OPTS
from .data import BOXERS
from .arena import Arena
from .match import Match
from .select_scene import SelectScene
from .career import (
    career_fight_params, career_profile, career_register, CareerScene, load_career, new_career, save_career,
)
from .menu import MainMenu
from .options import OptionsScene
from .settings import load_settings
from . import records
from .terminal import detect_truecolor, Display, Frame, Input, Terminal


class App:
    def __init__(self, term=None, demo=False):
        load_settings()
        self.term = term
        self.inp = Input(term.kitty if term else False)
        self.display = Display(term.write, detect_truecolor()) if term else None
        self.arenas = {}
        self.demo = demo
        self.sel_state = None
        self.train_state = None
        self.career = None
        if demo:
            a, b = random.sample(range(len(BOXERS)), 2)
            self.start_match(a, b, [0, 0, 2], demo=True)
        else:
            self.scene = MainMenu(self)

    def bell(self):
        if self.display:
            self.display.bell_pending = True

    def get_arena(self, W, H):
        key = (W, H)
        ar = self.arenas.get(key)
        if ar is None:
            self.arenas.clear()
            ar = Arena(W, H)
            self.arenas[key] = ar
        return ar

    def start_match(self, ip, ic, opts, demo=False):
        self.sel_state = (ip, ic, opts)
        self.scene = Match(self, BOXERS[ip], BOXERS[ic], ROUND_OPTS[opts[0]], LEN_OPTS[opts[1]], opts[2],
                           demo=demo)

    def start_career_fight(self):
        c = self.career
        oi, rounds, diff, title = career_fight_params(c)
        self.scene = Match(self, career_profile(c), BOXERS[oi], rounds, 60, diff, career=True, title=title)

    def start_training(self, ip, ic):
        self.train_state = (ip, ic)
        self.scene = Match(self, BOXERS[ip], BOXERS[ic], 1, 0, 1, training=True)

    def on_match_end(self, m):
        """Lo llama Match al terminar una pelea rápida o de carrera."""
        records.register_match(m)

    def handle(self, res):
        if res is None:
            return True
        if res == 'quit':
            return False
        if isinstance(self.scene, Match) and self.scene.training and res in ('menu', 'quit'):
            records.add_training_time(self.scene.clock)
        if isinstance(res, tuple) and res[0] == 'start':
            self.start_match(res[1], res[2], res[3])
        elif isinstance(res, tuple) and res[0] == 'training':
            self.start_training(res[1], res[2])
        elif isinstance(res, tuple) and res[0] == 'career_new':
            self.career = new_career(res[1])
            save_career(self.career)
            self.scene = CareerScene(self, self.career, "¡Empieza tu camino! Vence a las 8 leyendas.")
        elif res == 'career':
            note = ""
            if isinstance(self.scene, Match) and self.scene.career:
                note = career_register(self.career, self.scene)
            else:
                self.career = load_career()
            if self.career is None:
                self.scene = MainMenu(self)
            else:
                self.scene = CareerScene(self, self.career, note)
        elif res == 'career_fight':
            self.start_career_fight()
        elif res == 'rematch':
            ip, ic, opts = self.sel_state
            self.start_match(ip, ic, opts, demo=self.demo)
        elif res == 'menu':
            if self.demo:
                self.demo = False
            self.scene = MainMenu(self)
        elif res == 'quick':
            self.scene = SelectScene(self, self.sel_state)
        elif res == 'career_pick':
            self.scene = SelectScene(self, self.sel_state, career_pick=True)
        elif res == 'training':
            prev = (self.train_state + ([1, 1, 1],)) if self.train_state else self.sel_state
            self.scene = SelectScene(self, prev, training=True)
        elif res == 'options':
            self.scene = OptionsScene(self)
        elif res == 'demo':
            self.demo = True
            a, b = random.sample(range(len(BOXERS)), 2)
            self.start_match(a, b, [0, 0, 2], demo=True)
        return True

    def frame(self, cols, rows):
        fr = Frame(cols, rows)
        if cols < MIN_COLS or rows < MIN_ROWS:
            msgs = ["LEYENDAS DEL RING",
                    f"La ventana es muy chica: {cols}x{rows}",
                    f"Agranda la terminal a mínimo {MIN_COLS}x{MIN_ROWS}",
                    "(recomendado 160x48 o más; prueba pantalla completa o reducir la fuente con Ctrl -)"]
            for i, m in enumerate(msgs):
                fr.text(max(0, cols // 2 - len(m) // 2), rows // 2 - 2 + i, m, C_GOLD if i == 0 else C_WHITE)
        else:
            self.scene.render(fr)
        return fr

    def run(self):
        last = time.monotonic()
        while True:
            t0 = time.monotonic()
            dt = min(0.05, t0 - last)
            last = t0
            self.inp.feed(self.term.poll(), t0)
            if self.inp.pressed('ctrl-c'):
                return
            cols, rows = self.term.size()
            if cols >= MIN_COLS and rows >= MIN_ROWS:
                if not self.handle(self.scene.update(dt, self.inp)):
                    return
            elif self.inp.pressed('q', 'esc'):
                return
            self.display.present(self.frame(cols, rows))
            rem = 1.0 / FPS - (time.monotonic() - t0)
            if rem > 0:
                time.sleep(rem)


def main():
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Este juego necesita ejecutarse en una terminal interactiva.")
        return
    demo = '--demo' in sys.argv
    try:
        with Terminal() as term:
            App(term, demo=demo).run()
    except KeyboardInterrupt:
        pass
    print(f"¡Gracias por jugar LEYENDAS DEL RING! — un juego de {AUTHOR}")
