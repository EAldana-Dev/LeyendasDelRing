#!/usr/bin/env python3
"""Prueba de humo sin pantalla: recorre menús, peleas, entrenamiento, carrera y opciones.

    python3 tools/prueba_humo.py

Dibuja cada escena en un marco virtual (sin terminal) con teclas simuladas y
falla si algo truena. Usa carpetas temporales: no toca tu carrera, tus
estadísticas ni tu config.json.
"""

import os
import random
import sys
import tempfile
import time

TMP = tempfile.mkdtemp(prefix='leyendas_prueba_')
os.environ['XDG_DATA_HOME'] = os.path.join(TMP, 'data')
os.environ['XDG_CONFIG_HOME'] = os.path.join(TMP, 'config')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from leyendas.app import App                     # noqa: E402
from leyendas.match import Match                 # noqa: E402
from leyendas import career, controls, records   # noqa: E402

DT = 1 / 30
_now = [1000.0]
time.monotonic = lambda: _now[0]                 # reloj falso: parpadeos deterministas


class Inp:
    kitty = False

    def __init__(self):
        self.presses = []

    def pressed(self, *k):
        return any(x in self.presses for x in k)

    def held(self, k):
        return k in self.presses


def run(app, steps, script=None, sizes=((160, 48),), every=15, until=None):
    """Avanza la app 'steps' cuadros; script = {cuadro: [teclas]}. Devuelve False si la app pidió salir."""
    inp = Inp()
    app.inp = inp
    for i in range(steps):
        if until and until():
            return True
        _now[0] += DT
        inp.presses = list((script or {}).get(i, ()))
        if not app.handle(app.scene.update(DT, inp)):
            return False
        if i % every == 0:
            for cols, rows in sizes:
                app.frame(cols, rows)
    return True


def check(cond, what):
    if not cond:
        raise AssertionError(what)
    print(f"  ok  {what}")


def main():
    random.seed(2026)
    sizes = ((160, 48), (100, 30), (220, 60))

    print("Demo CPU vs CPU (pelea completa):")
    app = App(None, demo=True)
    run(app, 30 * 60 * 5, sizes=sizes, every=40)
    m = app.scene
    check(isinstance(m, Match) and m.phase in ('over', 'replay'), f"la pelea terminó ({m.result and m.result['method']})")
    m.show_cards = True
    m.phase = 'over'
    for cols, rows in sizes:
        app.frame(cols, rows)
    check(True, "tarjetas round por round se dibujan")

    print("Menú principal y paneles:")
    app = App(None)
    items = [a for a, _ in app.scene.items()]
    for act in ('stats', 'howto', 'credits'):
        app.scene.sel = items.index(act)
        run(app, 12, {8: ['enter']}, sizes=sizes, every=3)
        check(app.scene.panel == act, f"panel {act}")
        run(app, 3, {1: ['esc']})

    print("Opciones: cambiar una tecla y alternar el narrador:")
    app.scene.sel = items.index('options')
    run(app, 12, {8: ['enter']})
    sc = app.scene
    check(type(sc).__name__ == 'OptionsScene', "entra a OPCIONES")
    sc.sel = next(i for i, it in enumerate(sc.items) if it == ('key', 'jab'))
    run(app, 20, {10: ['enter'], 14: ['z']}, sizes=sizes, every=2)
    check(controls.key('jab') == 'z', "jab reasignado a Z")
    sc.sel = 0
    run(app, 5, {1: ['enter']})
    run(app, 5, {1: ['esc']})
    check(type(app.scene).__name__ == 'MainMenu', "guarda y vuelve al menú")
    check(os.path.exists(os.path.join(TMP, 'config', 'leyendas_del_ring', 'config.json')), "config.json guardado")
    controls.reset_keys()

    print("Entrenamiento (los tres modos):")
    items = [a for a, _ in app.scene.items()]
    app.scene.sel = items.index('training')
    run(app, 40, {8: ['enter'], 20: ['enter'], 30: ['enter']})
    m = app.scene
    check(isinstance(m, Match) and m.training, "empieza el entrenamiento")
    m.p.x, m.c.x = 2.4, 3.2
    keys = ['j', 'k', 'l', 'i', 'u', 'm', ',', '.', 'q', 'f', 'o', 'g']
    script = {i: [keys[(i // 6) % len(keys)]] for i in range(0, 1800, 6)}
    script.update({300: ['2'], 900: ['3'], 1500: ['1']})
    run(app, 1800, script, sizes=sizes, every=30)
    check(m.phase == 'fight' and m.p.health > 0 and m.c.health > 0, "nadie cae en el entrenamiento")
    check(m.p.ts['thrown'] > 20, f"golpes tirados: {m.p.ts['thrown']}")
    run(app, 10, {2: ['p'], 6: ['q']})
    check(type(app.scene).__name__ == 'MainMenu', "salir del entrenamiento al menú")

    print("Pelea rápida contra la CPU con teclas al azar:")
    items = [a for a, _ in app.scene.items()]
    app.scene.sel = items.index('quick')
    run(app, 60, {8: ['enter'], 20: ['enter'], 30: ['enter'], 40: ['up'], 45: ['enter']})
    m = app.scene
    check(isinstance(m, Match) and not m.training, "empieza la pelea rápida")
    pool = ['j', 'k', 'l', 'i', 'u', 'm', ',', '.', 'o', 'q', 'e', 'f', 'r', 'c', 'g', 'h', ' ', 'enter', '1', '2']
    rnd = random.Random(5)
    script = {i: [rnd.choice(pool)] for i in range(0, 30 * 60 * 8, 4)}
    alive = run(app, 30 * 60 * 12, script, sizes=((160, 48),), every=45,
                until=lambda: m.phase in ('over', 'replay'))
    check(alive and m.phase in ('over', 'replay'), f"la pelea terminó ({m.result and m.result['method']})")
    st = records.load_stats()
    check(st['peleas'] == 1, f"estadísticas: {st['peleas']} pelea(s), récord {st['w']}-{st['l']}-{st['d']}")

    print("Carrera: nueva, campamento, historial y defensa del título:")
    c = career.new_career(0)
    c['points'] = 3
    career.save_career(c)
    app = App(None)
    app.career = career.load_career()
    app.scene = career.CareerScene(app, app.career)
    run(app, 30, {5: ['c'], 10: ['enter'], 15: ['s'], 18: ['enter'], 22: ['esc'], 25: ['h']}, sizes=sizes, every=2)
    check(sum(app.career['boost'].values()) == 2, "campamento: 2 puntos gastados")
    run(app, 5, {1: ['esc']})
    app.career['pos'] = len(app.career['ladder'])
    app.career['champ'] = True
    app.scene = career.CareerScene(app, app.career)
    run(app, 16, {13: ['enter']}, sizes=sizes, every=2)
    m = app.scene
    check(isinstance(m, Match) and m.career and m.title.startswith("Defensa"), f"pelea: {m.title}")
    check(m.p.prof.speed >= career.BOXERS[0].speed, "el campamento se aplica al boxeador")
    m.finish('KO', m.c, m.p)
    m.phase = 'over'
    run(app, 5, {2: ['enter']})
    check(isinstance(app.scene, career.CareerScene) and not app.career['champ'], "perder la defensa quita el título")
    check(career.career_fight_params(app.career)[3].startswith("Revancha"), "siguiente: revancha por el título")

    print(f"\nTodo bien. (archivos temporales en {TMP})")


if __name__ == '__main__':
    main()
