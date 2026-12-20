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
from .promesa import (
    GymDrill, apply_drill, fight_title, load_promesa, new_promesa, opp_boxer, profile, promesa_register, rival_boxer,
    save_promesa,
)
from .promesa_scene import PromesaScene
from .costal import CostalScene
from . import historicas as HIS
from .enciclopedia import EncyclopediaScene
from .options import OptionsScene
from .editor import EditorScene, RosterScene
from .replays import ReplayPlayer, ReplaysScene
from .roster import refresh_roster
from .tournament import TournamentScene, new_tourney, next_fight, tourney_active, tourney_register
from .settings import load_settings, opt
from .sound import Sound
from . import records
from .achievements import PENDING
from .terminal import detect_truecolor, Display, Frame, Input, Terminal


class App:
    def __init__(self, term=None, demo=False):
        load_settings()
        refresh_roster()             # suma los boxeadores creados por el jugador
        self.term = term
        self.sound = Sound(enabled=bool(opt('sonido')) and term is not None)
        if self.sound.enabled:
            self.sound.prepare_background()
        self.inp = Input(term.kitty if term else False)
        self.display = Display(term.write, detect_truecolor()) if term else None
        self.arenas = {}
        self.demo = demo
        self.sel_state = None
        self.train_state = None
        self.career = None
        self.promesa = None
        self.tourney = None
        self.toasts = []             # [texto, segundos restantes] de logros conseguidos
        if demo:
            a, b = random.sample(range(len(BOXERS)), 2)
            self.start_match(a, b, [0, 0, 2], demo=True)
        else:
            self.scene = MainMenu(self)

    def bell(self):
        if self.sound.play('campana', 0.3):
            return
        if self.display:
            self.display.bell_pending = True

    def sfx(self, name, min_gap=0.06):
        self.sound.play(name, min_gap)

    def get_arena(self, W, H):
        key = (W, H)
        ar = self.arenas.get(key)
        if ar is None:
            self.arenas.clear()
            ar = Arena(W, H)
            self.arenas[key] = ar
        return ar

    def start_match(self, ip, ic, opts, demo=False, versus=False):
        self.sel_state = (ip, ic, opts)
        self.versus_last = versus
        self.scene = Match(self, BOXERS[ip], BOXERS[ic], ROUND_OPTS[opts[0]], LEN_OPTS[opts[1]], opts[2],
                           demo=demo, versus=versus)

    def start_career_fight(self):
        c = self.career
        oi, rounds, diff, title = career_fight_params(c)
        self.scene = Match(self, career_profile(c), BOXERS[oi], rounds, 60, diff, career=True, title=title)

    def start_promesa_fight(self):
        c = self.promesa
        f = c['fight']
        tracker = GymDrill(c, 'fight')
        self.scene = Match(self, profile(c, fight=True), opp_boxer(c, f['opp']), f['rounds'], 60, f['diff'],
                           title=fight_title(c), drill=tracker, back='promesa')

    def start_promesa_gym(self, kind, move):
        c = self.promesa
        if kind in ('bag', 'learn'):            # el costal de verdad, con tu entrenador
            self.scene = CostalScene(self, c, kind, move)
            return
        drill = GymDrill(c, kind, move)
        # compañero de gimnasio: el rival de nivel más parecido al tuyo
        pool = sorted(c['rivals'], key=lambda r: abs(r['pts'] - c['pts']))
        partner = rival_boxer(pool[0]) if pool else None
        me = profile(c)
        if move:
            me.locked.discard(move)        # en la lección ya lo puedes intentar
        self.scene = Match(self, me, partner, 1, 0, 1, training=True, drill=drill, back='promesa')

    def start_training(self, ip, ic):
        self.train_state = (ip, ic)
        self.scene = Match(self, BOXERS[ip], BOXERS[ic], 1, 0, 1, training=True)

    def start_tourney_fight(self):
        t = self.tourney
        oi, rounds, diff, title = next_fight(t)
        self.scene = Match(self, BOXERS[t['me']], BOXERS[oi], rounds, 60, diff, title=title, tourney=True)

    def on_match_end(self, m):
        """Lo llama Match al terminar una pelea rápida, de carrera o de torneo."""
        records.register_match(m)

    def handle(self, res):
        if res is None:
            return True
        if res == 'quit':
            return False
        if isinstance(self.scene, Match) and self.scene.back and res == 'menu':
            res = self.scene.back          # abandonar desde la pausa vuelve a la carrera de promesa
        if isinstance(self.scene, Match) and self.scene.training and res in ('menu', 'quit', 'promesa'):
            records.add_training_time(self.scene.clock)
        if isinstance(res, tuple) and res[0] == 'start':
            self.start_match(res[1], res[2], res[3])
        elif isinstance(res, tuple) and res[0] == 'versus':
            self.start_match(res[1], res[2], res[3], versus=True)
        elif res == 'versus':
            self.scene = SelectScene(self, self.sel_state, versus=True)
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
        elif res == 'promesa':
            sc = self.scene
            lines = None
            if isinstance(sc, CostalScene) and self.promesa:
                lines = [apply_drill(self.promesa, sc.drill)]
            elif isinstance(sc, Match) and sc.back == 'promesa' and self.promesa:
                if sc.training:
                    lines = [apply_drill(self.promesa, sc.drill)]
                else:
                    lines = promesa_register(self.promesa, sc) or [
                        "Abandonaste la pelea: el promotor la mantiene en pie."]
            else:
                self.promesa = load_promesa()
            if self.promesa is None:
                self.scene = MainMenu(self)
            else:
                self.scene = PromesaScene(self, self.promesa, lines)
        elif res == 'leyendas':
            self.scene = EncyclopediaScene(self)
        elif res == 'historicas':
            sc = self.scene
            note = None
            sel = getattr(self, 'hist_sel', 0)
            if isinstance(sc, Match) and sc.back == 'historicas':
                s = HIS.SCENARIOS[sel]
                note = HIS.check_goal(s, sc)
                if sc.result:
                    HIS.register(s, note[0])
            self.scene = HIS.HistoricScene(self, sel, note)
        elif isinstance(res, tuple) and res[0] == 'historica':
            self.hist_sel = res[1]
            s = HIS.SCENARIOS[res[1]]
            self.scene = Match(self, HIS.player_profile(s), HIS.opp_profile(s), s['rounds'], 60, s['diff'],
                               title=f"{s['name']} ({s['year']})", back='historicas')
            HIS.apply_conditions(s, self.scene)
        elif res == 'promesa_create':
            self.scene = EditorScene(self, None, promesa=True)
        elif isinstance(res, tuple) and res[0] == 'promesa_new':
            self.promesa = new_promesa(res[1], res[2])
            save_promesa(self.promesa)
            self.scene = PromesaScene(self, self.promesa, [
                f"¡Bienvenido al gimnasio, {self.promesa['me']['short'].title()}!",
                "Tienes 19 años, dos guantes y un sueño. Cada acción es una semana.",
                "Solo sabes tirar jab, recto y jab al cuerpo: lo demás te lo enseña tu entrenador en el costal",
                "(APRENDER): te dice qué teclas, cuáles van juntas y cuándo, y luego lo haces de memoria.",
                "Entrena en el costal y en el sparring (◆: lo haces tú, o lo simulas), cuida la fatiga y el ánimo,",
                "firma peleas con el promotor, sube en el ranking... y ve por el título mundial.",
            ])
        elif isinstance(res, tuple) and res[0] == 'promesa_gym':
            self.start_promesa_gym(res[1], res[2])
        elif res == 'promesa_fight':
            self.start_promesa_fight()
        elif isinstance(res, tuple) and res[0] == 'tourney_new':
            self.tourney = new_tourney(res[1])
            self.scene = TournamentScene(self, self.tourney)
        elif res == 'tourney':
            if isinstance(self.scene, Match) and self.scene.tourney and self.tourney:
                tourney_register(self.tourney, self.scene)
                self.scene = TournamentScene(self, self.tourney)
            elif tourney_active(self.tourney):
                self.scene = TournamentScene(self, self.tourney)
            else:
                self.scene = SelectScene(self, self.sel_state, tourney_pick=True)
        elif res == 'tourney_fight':
            self.start_tourney_fight()
        elif res == 'roster':
            self.scene = RosterScene(self)
        elif isinstance(res, tuple) and res[0] == 'roster':
            self.scene = RosterScene(self, res[1])
        elif isinstance(res, tuple) and res[0] == 'editor':
            self.scene = EditorScene(self, res[1])
        elif res == 'replays':
            self.scene = ReplaysScene(self)
        elif isinstance(res, tuple) and res[0] == 'replay':
            self.scene = ReplayPlayer(self, res[1], 'replays')
        elif res == 'rematch':
            ip, ic, opts = self.sel_state
            self.start_match(ip, ic, opts, demo=self.demo, versus=getattr(self, 'versus_last', False))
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
            self.draw_toasts(fr)
        return fr

    def update_toasts(self, dt):
        while PENDING:
            self.toasts.append([PENDING.pop(0), 4.5])
            self.sfx('publico', 0.5)
        if self.toasts:
            self.toasts[0][1] -= dt           # se muestran de uno en uno
            if self.toasts[0][1] <= 0:
                self.toasts.pop(0)

    def draw_toasts(self, fr):
        if not self.toasts:
            return
        name, left = self.toasts[0]
        t1, t2 = "◆ ¡LOGRO DESBLOQUEADO! ◆", name
        w = max(len(t1), len(t2)) + 6
        x0 = fr.cols - w - 2
        slide = min(1.0, (4.5 - left) * 4, left * 4)
        y0 = int(-4 + 5 * slide)
        for i, (t, c) in enumerate(((None, None), (t1, C_GOLD), (t2, C_WHITE), (None, None))):
            y = y0 + i
            if 0 <= y < fr.rows:
                fr.text(x0, y, ' ' * w, C_WHITE, 0x2A2238)
                if t:
                    fr.text(x0 + w // 2 - len(t) // 2, y, t, c, 0x2A2238, True)

    def run(self):
        last = time.monotonic()
        while True:
            t0 = time.monotonic()
            dt = min(0.05, t0 - last)
            last = t0
            self.inp.feed(self.term.poll(), t0, self.term.typed)
            if self.inp.pressed('ctrl-c'):
                return
            cols, rows = self.term.size()
            if cols >= MIN_COLS and rows >= MIN_ROWS:
                if not self.handle(self.scene.update(dt, self.inp)):
                    return
            elif self.inp.pressed('q', 'esc'):
                return
            self.update_toasts(dt)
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
