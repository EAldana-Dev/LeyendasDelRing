#!/usr/bin/env python3
"""Prueba de humo sin pantalla: recorre menús, peleas, entrenamiento, carrera, opciones,
editor de boxeadores, torneo, logros y repeticiones.

    python3 tools/prueba_humo.py

Dibuja cada escena en un marco virtual (sin terminal) con teclas simuladas y
falla si algo truena. Usa carpetas temporales: no toca tu carrera, tus
estadísticas ni tu config.json.
"""

import json
import os
import random
import sys
import tempfile
import time

TMP = tempfile.mkdtemp(prefix='leyendas_prueba_')
os.environ['XDG_DATA_HOME'] = os.path.join(TMP, 'data')
os.environ['XDG_CONFIG_HOME'] = os.path.join(TMP, 'config')
os.environ['XDG_CACHE_HOME'] = os.path.join(TMP, 'cache')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from leyendas.app import App                     # noqa: E402
from leyendas.match import Match                 # noqa: E402
from leyendas import career, controls, records   # noqa: E402
from leyendas import achievements, data, replays, roster, tournament   # noqa: E402
from leyendas.editor import FIELDS, RosterScene  # noqa: E402

DT = 1 / 30
_now = [1000.0]
time.monotonic = lambda: _now[0]                 # reloj falso: parpadeos deterministas


class Inp:
    kitty = False

    def __init__(self):
        self.presses = []
        self.typed = []

    def pressed(self, *k):
        return any(x in self.presses for x in k)

    def held(self, k):
        return k in self.presses


def run(app, steps, script=None, sizes=((160, 48),), every=15, until=None):
    """Avanza la app 'steps' cuadros; script = {cuadro: [teclas]}. Una entrada '"texto' se escribe
    como texto tecleado. Devuelve False si la app pidió salir."""
    inp = Inp()
    app.inp = inp
    for i in range(steps):
        if until and until():
            return True
        _now[0] += DT
        evs = list((script or {}).get(i, ()))
        inp.typed = [ch for e in evs if e.startswith('"') for ch in e[1:]]
        inp.presses = [e for e in evs if not e.startswith('"')]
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

    print("Crear boxeador: escribir el nombre, repartir puntos y guardar:")
    n0 = len(data.BOXERS)
    app = App(None)
    items = [a for a, _ in app.scene.items()]
    app.scene.sel = items.index('roster')
    run(app, 12, {8: ['enter']})
    check(type(app.scene).__name__ == 'RosterScene', "entra a MIS BOXEADORES")
    run(app, 12, {8: ['enter']}, sizes=sizes, every=3)
    ed = app.scene
    check(type(ed).__name__ == 'EditorScene', "abre el editor")
    script = {8: ['enter']}
    script.update({9 + i: ['backspace'] for i in range(16)})
    script.update({30: ['"Kid Ñandúx'], 32: ['backspace'], 36: ['enter']})
    run(app, 40, script, sizes=sizes, every=4)
    check(ed.d['name'] == "Kid Ñandú", f"nombre escrito: {ed.d['name']}")
    ed.sel = next(i for i, f in enumerate(FIELDS) if f[0] == 'power')
    run(app, 30, {i: ['d'] for i in range(0, 30, 3)}, sizes=sizes, every=5)
    check(sum(ed.d[k] for k in roster.STAT_KEYS) <= roster.STAT_BUDGET, "no se pasa del presupuesto de puntos")
    run(app, 6, {2: ['r']}, sizes=sizes, every=1)
    ed.sel = next(i for i, f in enumerate(FIELDS) if f[0] == '_save')
    run(app, 6, {2: ['enter']}, sizes=sizes, every=1)
    check(type(app.scene).__name__ == 'RosterScene' and len(data.BOXERS) == n0 + 1, "guardado en la lista")
    check(os.path.exists(roster.CUSTOM_PATH), "boxeadores.json guardado")
    kid = data.BOXERS[-1]
    check(kid.custom and kid.short == "ÑANDÚ", f"nombre corto: {kid.short}")
    run(app, 6, {2: ['c']}, sizes=sizes, every=1)
    check(len(data.BOXERS) == n0 + 2, "copiar un boxeador")
    run(app, 8, {2: ['x'], 5: ['s']}, sizes=sizes, every=1)
    check(len(data.BOXERS) == n0 + 1, "borrar la copia")
    app2 = App(None)                     # se vuelve a leer al abrir el juego
    check(data.BOXERS[-1].name == "Kid Ñandú" and app2, "se carga al abrir el juego")

    print("Logros y repetición guardada (gana por KO con tu boxeador):")
    random.seed(7)
    app = App(None)
    ki = len(data.BOXERS) - 1
    app.start_match(ki, 1, [0, 0, 0])
    m = app.scene
    run(app, 30 * 6, {5: ['enter']})
    m.ko_src = dict(pre=list(m.rec), post=list(m.rec)[:30])
    m.finish('KO', m.p, m.c)
    st = records.load_stats()
    check({'primera', 'creador', 'intocable'} <= set(st['logros']), f"logros: {sorted(st['logros'])}")
    check(achievements.PENDING, "aviso de logro pendiente")
    app.update_toasts(0.5)
    for cols, rows in sizes:
        app.frame(cols, rows)
    check(app.toasts, "se muestra el aviso del logro")
    run(app, 400, {3: ['enter']}, sizes=sizes, every=20, until=lambda: m.phase == 'over')
    run(app, 6, {2: ['g']}, sizes=sizes, every=1)
    check(m.replay_note == "Repetición guardada" and len(replays.list_replays()) == 1, "repetición guardada")
    run(app, 6, {2: ['v']}, sizes=sizes, every=1)
    check(m.phase == 'replay', "volver a ver la repetición")
    run(app, 4, {1: ['esc']})
    run(app, 4, {1: ['m']})
    items = [a for a, _ in app.scene.items()]
    app.scene.sel = items.index('logros')
    run(app, 12, {8: ['enter']}, sizes=sizes, every=3)
    check(app.scene.panel == 'logros', "panel de logros")
    run(app, 3, {1: ['esc']})
    app.scene.sel = items.index('replays')
    run(app, 12, {8: ['enter']}, sizes=sizes, every=3)
    check(type(app.scene).__name__ == 'ReplaysScene' and len(app.scene.items) == 1, "lista de repeticiones")
    run(app, 12, {8: ['enter']})
    check(type(app.scene).__name__ == 'ReplayPlayer', "reproduce la repetición guardada")
    run(app, 30 * 20, sizes=sizes, every=25)
    run(app, 4, {1: ['esc']})
    check(type(app.scene).__name__ == 'ReplaysScene', "vuelve a la lista")
    run(app, 4, {1: ['esc']})

    print("Torneo de 8:")
    items = [a for a, _ in app.scene.items()]
    app.scene.sel = items.index('tourney')
    run(app, 24, {8: ['enter'], 16: ['enter']}, sizes=sizes, every=3)
    check(type(app.scene).__name__ == 'TournamentScene', "cuadro del torneo")
    t = app.tourney
    check(len(set(t['bracket'][0])) == 8 and t['me'] in t['bracket'][0], "8 boxeadores distintos")
    run(app, 16, {3: ['d'], 13: ['enter']}, sizes=sizes, every=2)
    m = app.scene
    check(isinstance(m, Match) and m.tourney and m.rounds == 3, f"cuartos: {m.title}")
    m.finish('KO', m.p, m.c)
    run(app, 400, {3: ['enter']}, until=lambda: m.phase == 'over')
    run(app, 5, {2: ['enter']}, sizes=sizes, every=1)
    check(type(app.scene).__name__ == 'TournamentScene' and t['stage'] == 1, "pasa a la semifinal")
    check(len(t['bracket'][1]) == 4 and t['me'] in t['bracket'][1], "cuartos simulados")
    run(app, 16, {13: ['enter']})
    m = app.scene
    m.finish('Decisión unánime', m.p, m.c)
    run(app, 5, {2: ['enter']})
    run(app, 16, {13: ['enter']})
    m = app.scene
    check(m.rounds == 6, "la final es a 6 rounds")
    m.finish('Decisión dividida', m.p, m.c)
    run(app, 5, {2: ['enter']}, sizes=sizes, every=1)
    check(t['champ'] == t['me'] and 'torneo' in records.load_stats()['logros'], "campeón del torneo + logro")
    run(app, 16, {12: ['enter']})
    check(type(app.scene).__name__ == 'MainMenu' and app.tourney is None, "termina el torneo")
    t2 = tournament.new_tourney(0, rnd=random.Random(3))
    app.tourney = t2
    app.start_tourney_fight()
    app.scene.finish('KO', app.scene.c, app.scene.p)
    app.handle('tourney')
    check(t2['out'] and t2['champ'] is not None, f"eliminado: {t2['note']}")

    print("Carrera con tu boxeador y carreras viejas (sin ids):")
    c = career.new_career(ki)
    career.save_career(c)
    check(len(c['ladder']) == 8, "escalera de 8 rivales")
    old = career.load_career()
    check(data.BOXERS[old['boxer']].name == "Kid Ñandú", "la carrera encuentra a tu boxeador por id")
    app = App(None)
    app.scene = roster_scene = RosterScene(app)
    roster_scene.sel = 0
    run(app, 4, {1: ['x']})
    check("carrera" in roster_scene.note and not roster_scene.confirm, "no deja borrar al de la carrera")
    legacy = dict(c, boxer=0, ladder=list(range(1, 9)))
    career.save_career(legacy)
    with open(career.CAREER_PATH) as fh:
        raw = json.load(fh)
    for k in [k for k in raw if k.endswith('_id') or k == 'ladder_ids']:
        del raw[k]
    with open(career.CAREER_PATH, 'w') as fh:
        json.dump(raw, fh)
    old = career.load_career()
    check(old and old['boxer'] == 0 and old['ladder'] == list(range(1, 9)), "carrera vieja sin ids carga igual")

    print(f"\nTodo bien. (archivos temporales en {TMP})")


if __name__ == '__main__':
    main()
