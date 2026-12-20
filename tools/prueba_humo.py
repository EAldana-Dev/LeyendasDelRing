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
from leyendas.terminal import Frame              # noqa: E402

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


def play_costal(app, sizes, frames, until=None):
    """Juega la sesión del costal como un alumno perfecto: aprieta lo que pide el entrenador a tiempo."""
    from leyendas.costal import BEAT_AT
    K = controls.key
    d = app.scene.drill
    for i in range(frames):
        if d.done or (until and until()):
            return
        keys = []
        s = d.cur()
        if s is not None and d.wait <= 0 and d.end_t is None:
            typ = s['t']
            if typ == 'tap':
                keys = [K(s['a'])]
            elif typ == 'chord':
                keys = [K(s['a'][0]), K(s['a'][1])]
            elif typ == 'mash':
                keys = [K(s['a'])]
            elif typ == 'beat' and d.beat_pos() >= BEAT_AT - d.beat_half() * 0.4:
                keys = [K(s['a'])]
            elif typ == 'react' and d.tok['fired']:
                keys = [K(s['a'])]
        run(app, 1, {0: keys}, sizes=sizes, every=1 if i % 60 == 0 else 99)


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
    run(app, 30 * 6, {15: ['enter']})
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

    prueba_pesos()
    prueba_anunciador(sizes)
    prueba_enciclopedia(sizes)
    prueba_camara_lenta(sizes)
    prueba_analista(sizes)
    prueba_historicas(sizes)
    prueba_versus(sizes)
    prueba_planes(sizes)
    prueba_promesa(sizes)

    print(f"\nTodo bien. (archivos temporales en {TMP})")


def prueba_planes(sizes):
    from leyendas import planes
    from leyendas.corner import Corner
    print("Planes de la esquina:")
    random.seed(5)
    app = App(None)
    app.start_match(0, 1, [1, 0, 1])
    m = app.scene
    m.last_rs = (m.p.rs, m.c.rs)
    vistos, tipos = set(), set()
    for _ in range(200):
        m.c.health = random.uniform(10, 100)
        m.p.rs['thrown'] = random.randint(0, 40)
        co = Corner(m)
        check_quiet(len(co.opts) == 3 and co.opts[0]['tipo'] == 'recup', "recuperación + dos planes")
        check_quiet(co.opts[1]['tipo'] != co.opts[2]['tipo'], "los dos planes son de tipos distintos")
        for o in co.opts:
            vistos.add(o['id'])
            tipos.add(o['tipo'])
        planes.apply_plan(m.p, co.opts[1]['id'])
        m.p.mods = {}
    check(len(vistos) >= 18 and tipos == set(planes.TIPOS), f"variedad: {len(vistos)} planes, {len(tipos)} tipos")
    for cols, rows in sizes:
        fr = Frame(cols, rows)
        Corner(m).render(fr)
    check(True, "la esquina se dibuja con el logo de cada tipo")
    m.p.mods = {'jab': True}
    check(planes.attack_mult(m, m.p, m.c, 'jab', True, None) > 1.3 and planes.cost_mult(m.p, 'jab') < 1,
          "el plan del jab pega más y gasta menos")
    m.c.mods = {'guard': True}
    check(planes.block_mult(m.c) < 1, "guardia de hierro")
    m.p.mods = m.c.mods = {}


def check_quiet(cond, what):
    if not cond:
        raise AssertionError(what)


def prueba_pesos():
    from leyendas.select_scene import SelectScene
    print("Categorías de peso:")
    B = data.BOXERS
    idx = {b.id: i for i, b in enumerate(B)}
    check(data.weight_name(B[idx['inoue']]) == "Peso gallo" and data.weight_name(B[idx['ali']]) == "Peso completo",
          "Inoue es gallo y Ali es completo")
    app = App(None)
    app.start_match(idx['ali'], idx['inoue'], [0, 0, 1])
    m = app.scene
    check(m.wgap == 3 and m.p.power_mult > m.c.power_mult, "Ali le saca 3 categorías a Inoue y pega más fuerte")
    check("Diferencia de peso" in m.weight_note(), m.weight_note())
    for cols, rows in ((160, 48), (100, 30)):
        app.frame(cols, rows)
    app.start_match(idx['ali'], idx['tyson'], [0, 0, 1])
    check(app.scene.wgap == 0, "Ali y Tyson: mismo peso, sin ventaja")
    sc = SelectScene(app, (idx['chavez'], idx['ali'], [0, 0, 1]))
    app.scene = sc
    run(app, 12, {2: ['enter'], 5: ['f'], 8: ['d']})
    check(sc.same_w and data.weight_class(B[sc.ic]) == data.weight_class(B[idx['chavez']]),
          f"filtro de peso: rival {B[sc.ic].name} ({data.weight_name(B[sc.ic])})")


def prueba_anunciador(sizes):
    print("Presentación del anunciador:")
    B = data.BOXERS
    idx = {b.id: i for i, b in enumerate(B)}
    app = App(None)
    app.start_match(idx['ali'], idx['chavez'], [0, 0, 1])
    m = app.scene
    seen = {}
    for i in range(int(30 * 13.5)):
        run(app, 1, sizes=sizes if i % 20 == 0 else ((160, 48),), every=1)
        if m.phase != 'intro':
            break
        seen.setdefault(m.ann_stage, (m.ann_text, m.p.state, m.c.state, m.p.x))
    check(set(seen) >= {0, 1, 2, 3, 4}, "las 5 partes de la presentación")
    check("56-5 (37 KO)" in seen[1][0] and "MUHAMMAD ALI" in seen[1][0], seen[1][0])
    check("México" in seen[2][0] and "107-6-2" in seen[2][0], seen[2][0])
    check(seen[1][1] == 'win', "Ali levanta los brazos cuando lo presentan")
    check(m.phase == 'fight' and m.p.x < 2.0 and m.c.x > 3.8, "cara a cara y de vuelta a su esquina, ¡a pelear!")
    app.start_match(idx['ali'], idx['chavez'], [0, 0, 1])
    m = app.scene
    run(app, 20, {15: ['enter']})
    check(m.phase == 'fight' and m.p.state != 'win', "ENTER se salta la presentación")


def prueba_enciclopedia(sizes):
    from leyendas.enciclopedia import LEGEND_INFO
    print("Enciclopedia de leyendas:")
    B = data.BOXERS
    check(all(b.id in LEGEND_INFO for b in B[:data.BUILTIN_COUNT]), "las 21 leyendas tienen ficha")
    idx = {b.id: i for i, b in enumerate(B)}
    app = App(None)
    app.start_match(0, idx['foreman'], [0, 0, 0])
    m = app.scene
    m.finish('KO', m.p, m.c)
    check(records.load_stats()['vencidos'].get('foreman') == 1, "vencer a Foreman lo anota")
    app.scene = None
    run_menu = App(None)
    items = [a for a, _ in run_menu.scene.items()]
    run_menu.scene.sel = items.index('leyendas')
    run(run_menu, 12, {8: ['enter']}, sizes=sizes, every=3)
    sc = run_menu.scene
    check(type(sc).__name__ == 'EncyclopediaScene', "abre la enciclopedia")
    for i in range(data.BUILTIN_COUNT):
        sc.sel = i
        sc.make_preview()
        for cols, rows in sizes:
            run_menu.frame(cols, rows)
    check(True, "todas las fichas se dibujan (bloqueadas y desbloqueadas)")
    st = records.load_stats()
    st['vencidos'] = {b.id: 1 for b in B[:data.BUILTIN_COUNT] if b.id != 'tyson'}
    records.save_stats(st)
    app = App(None)
    app.start_match(0, idx['tyson'], [0, 0, 0])
    m = app.scene
    m.finish('Decisión unánime', m.p, m.c)
    check('panteon' in records.load_stats()['logros'], "logro: Panteón (las 21 vencidas)")


def prueba_camara_lenta(sizes):
    from leyendas.settings import SETTINGS
    print("Cámara lenta en los derribos:")
    app = App(None)
    app.start_match(0, 1, [0, 0, 1])
    m = app.scene
    run(app, 40, {15: ['enter']})
    m.c.health = 1
    m.start_kd(m.c, m.p)
    check(m.slowmo > 0, "el derribo activa la cámara lenta")
    t0 = m.kd['t']
    run(app, 15, sizes=sizes, every=5)
    slow = m.kd['t'] - t0
    check(0 < slow < 15 / 30 * 0.5, f"el tiempo corre más lento ({slow:.2f} s de juego en 0.5 s reales)")
    run(app, 50)
    check(m.slowmo == 0, "y se termina sola")
    SETTINGS['camara_lenta'] = False
    app.start_match(0, 1, [0, 0, 1])
    m = app.scene
    run(app, 40, {15: ['enter']})
    m.start_kd(m.c, m.p)
    check(m.slowmo == 0, "se puede apagar en OPCIONES")
    SETTINGS['camara_lenta'] = True


def prueba_analista(sizes):
    print("El analista:")
    app = App(None)
    app.start_match(0, 1, [0, 0, 1])
    m = app.scene
    a = m.analyst
    check(a is not None, "hay analista en la pelea contra la CPU")
    p, c = m.p, m.c
    for _ in range(9):
        p.cur = 'jab'
        a.event('miss', p, c, kind='jab')
    a.analyze()
    check("Fallas mucho" in a.line, a.line)
    a.reset()
    for _ in range(8):
        a.event('land', p, c, kind='jab')
    a.analyze()
    check("puro jab" in a.line, a.line)
    a.reset()
    for _ in range(3):
        a.event('land', c, p, kind='cross', head=True, counter=True)
    a.analyze()
    check("contragolpeando" in a.line, a.line)
    a.reset()
    for _ in range(3):
        a.event('land', c, p, kind='cross', head=True, counter=True)
    said = a.analyze()
    check(not said or "contragolpeando" not in said, "no repite el mismo consejo enseguida")
    a.reset()
    for _ in range(4):
        a.event('land', p, c, kind='hook')
    a.event('miss', p, c, kind='hook')
    a.analyze()
    check("entrando limpio" in a.line and a.good, a.line)
    for cols, rows in sizes:
        app.frame(cols, rows)
    # en una pelea de verdad dice algo
    app.start_match(0, 1, [0, 0, 1])
    m = app.scene
    pool = ['j', 'k', 'l', 'i', 'u', 'm', 'o', ' ']
    rnd = random.Random(9)
    said = set()
    for _ in range(30 * 50 // 15):
        run(app, 15, {i: [rnd.choice(pool)] for i in range(0, 15, 3)}, sizes=((160, 48),), every=15)
        if m.phase in ('over', 'replay'):
            break
        if m.analyst.line:
            said.add(m.analyst.line)
    check(said, f"en la pelea dijo {len(said)} consejo(s): {sorted(said)[0][:60]}…")
    app.start_match(0, 1, [0, 0, 1], versus=True)
    check(app.scene.analyst is None, "en 2 jugadores no hay analista")


def prueba_historicas(sizes):
    from leyendas import historicas as HIS
    print("Peleas históricas:")
    app = App(None)
    items = [a for a, _ in app.scene.items()]
    app.scene.sel = items.index('historicas')
    run(app, 12, {8: ['enter']}, sizes=sizes, every=3)
    sc = app.scene
    check(type(sc).__name__ == 'HistoricScene', "lista de peleas históricas")
    for i in range(len(HIS.SCENARIOS)):
        sc.sel = i
        sc.make_preview()
        for cols, rows in sizes:
            app.frame(cols, rows)
    check(True, f"las {len(HIS.SCENARIOS)} se dibujan")
    sc.sel = [s['id'] for s in HIS.SCENARIOS].index('manila')
    sc.t = 1.0
    run(app, 4, {1: ['enter']})
    m = app.scene
    check(isinstance(m, Match) and m.back == 'historicas' and m.p.prof.id == 'ali' and m.p.regen_mult < 0.9,
          "Thrilla in Manila: Ali vs Frazier con calor")
    m.finish('Decisión unánime', m.p, m.c)
    run(app, 400, {3: ['enter']}, until=lambda: m.phase == 'over')
    for cols, rows in sizes:
        app.frame(cols, rows)
    run(app, 4, {1: ['enter']}, sizes=sizes, every=1)
    sc = app.scene
    check(type(sc).__name__ == "HistoricScene" and sc.note[0] and "manila" in sc.done, "objetivo cumplido y guardado")
    # objetivos que no se cumplen
    s = HIS.SCN['no_mas']
    app.handle(('historica', HIS.SCENARIOS.index(s)))
    m = app.scene
    m.round = 8
    m.finish('KO', m.p, m.c)
    check(not HIS.check_goal(s, m)[0], "No más: ganar en el 8 ya es tarde")
    s = HIS.SCN['siglo']
    app.handle(('historica', HIS.SCENARIOS.index(s)))
    m = app.scene
    m.finish('Decisión dividida', m.p, m.c)
    check(not HIS.check_goal(s, m)[0], "La pelea del siglo: sin derribo no cuenta")
    m.c.kd_total = 1
    check(HIS.check_goal(s, m)[0], "... con un derribo, sí")
    for s in HIS.SCENARIOS[:5]:
        HIS.register(s, True)
    check('historia' in records.load_stats()['logros'], "logro: reescribe la historia")


def prueba_versus(sizes):
    import types
    from leyendas.terminal import Terminal

    print("2 jugadores en el mismo teclado:")
    fake = types.SimpleNamespace(ARROWS=Terminal.ARROWS, KEYNAMES=Terminal.KEYNAMES, typed=[])
    check(Terminal._csi(fake, '57403;1:1', 'u') == [('4', 1)], "kitty: el 4 del teclado numérico se lee como '4'")
    check(Terminal._csi(fake, '57409', 'u') == [('.', 1)], "kitty: el punto del teclado numérico")
    st0 = records.load_stats()['peleas']
    app = App(None)
    items = [a for a, _ in app.scene.items()]
    app.scene.sel = items.index('versus')
    run(app, 40, {8: ['enter'], 16: ['enter'], 22: ['d'], 28: ['enter'], 36: ['enter']}, sizes=sizes, every=4)
    m = app.scene
    check(isinstance(m, Match) and m.versus and not m.c.cpu, "empieza la pelea de 2 jugadores")
    run(app, 500, {15: ['enter']}, sizes=sizes, every=50, until=lambda: m.phase == 'fight')
    x0 = m.c.x
    run(app, 20, {i: ['left'] for i in range(20)})
    check(m.c.x < x0 - 0.1, "el J2 camina con las flechas")
    m.p.x, m.p.z, m.c.x, m.c.z = 2.5, 2.2, 3.1, 2.2
    t0 = m.c.ts['thrown']
    run(app, 60, {i: ['4'] for i in range(0, 60, 10)})
    check(m.c.ts['thrown'] > t0, f"el J2 pega con el teclado numérico ({m.c.ts['thrown'] - t0} golpes)")
    p0 = m.p.ts['thrown']
    run(app, 60, {i: ['f'] for i in range(0, 60, 10)})
    check(m.p.ts['thrown'] > p0, "el J1 pega con F")
    pj = m.p.ts['thrown']
    run(app, 30, {i: ['j'] for i in range(0, 30, 6)})
    check(m.p.ts['thrown'] == pj, "las teclas normales no controlan al J1 en 2 jugadores")
    m.c.health = 1
    m.start_kd(m.c, m.p)
    run(app, 30 * 9, {i: ['5'] for i in range(40, 30 * 9, 3)}, sizes=sizes, every=40,
        until=lambda: m.phase != 'kd')
    check(m.c.state != 'ko' and m.phase != 'over', "el J2 se levanta machacando sus teclas")
    m.paused = True
    for cols, rows in sizes:
        app.frame(cols, rows)
    m.paused = False
    m.finish('KO', m.c, m.p)
    for cols, rows in sizes:
        app.frame(cols, rows)
    check(records.load_stats()['peleas'] == st0, "la pelea de 2 jugadores no cuenta en tus estadísticas")
    run(app, 400, {3: ['enter']}, until=lambda: m.phase == 'over')
    run(app, 4, {1: ['r']})
    check(isinstance(app.scene, Match) and app.scene.versus, "revancha de 2 jugadores")


def prueba_promesa(sizes):
    from leyendas import promesa as P
    from leyendas.promesa_scene import PromesaScene

    print("Promesa: crear, gimnasio, lección, ofertas, prensa, pelea, eventos y retiro:")
    random.seed(11)
    app = App(None)
    items = [a for a, _ in app.scene.items()]
    app.scene.sel = items.index('new')
    run(app, 12, {8: ['enter']}, sizes=sizes, every=3)
    check(app.scene.panel == 'new_kind', "elegir tipo de carrera")
    run(app, 6, {2: ['p']}, sizes=sizes, every=1)
    ed = app.scene
    check(type(ed).__name__ == 'EditorScene' and ed.promesa, "editor de promesa (sin atributos)")
    check(not any(f[2] == 'stat' for f in ed.fields) and any(f[0] == 'talent' for f in ed.fields), "con talento")
    ed.sel = next(i for i, f in enumerate(ed.fields) if f[0] == 'talent')
    run(app, 6, {2: ['d']}, sizes=sizes, every=1)
    ed.sel = next(i for i, f in enumerate(ed.fields) if f[0] == '_save')
    run(app, 6, {2: ['enter']}, sizes=sizes, every=1)
    sc = app.scene
    check(isinstance(sc, PromesaScene) and sc.panel == 'result', "empieza la promesa con la bienvenida")
    c = app.promesa
    check(c['talent'] == 'rapido' and c['stats']['speed'] > c['stats']['power'], "el talento sube su atributo")
    check(os.path.exists(P.PROMESA_PATH), "promesa.json guardado")
    run(app, 4, {1: ['enter']})
    for panel in ('tech', 'ranking', 'team', 'history', 'offers'):
        acts = [a for a, _ in sc.items()]
        sc.sel = acts.index(panel)
        run(app, 4, {1: ['enter']}, sizes=sizes, every=1)
        check(sc.panel == panel, f"panel {panel}")
        run(app, 3, {1: ['esc']})
        sc.panel = None
        c['event'] = None

    # semana simulada
    w0, s0 = c['week'], c['stats']['stamina']
    sc.sel = [a for a, _ in sc.items()].index('run')
    run(app, 4, {1: ['enter']}, sizes=sizes, every=1)
    check(c['week'] == w0 + 1 and c['stats']['stamina'] > s0, "correr: pasa una semana y sube la resistencia")
    sc.panel = None
    c['event'] = None

    # costal de verdad: el entrenador canta combinaciones
    from leyendas.costal import CostalScene
    K = controls.key
    sc.sel = [a for a, _ in sc.items()].index('bag')
    run(app, 6, {1: ['enter'], 3: ['enter']}, sizes=sizes, every=1)
    cs = app.scene
    check(isinstance(cs, CostalScene) and cs.drill.kind == 'bag', "entra al costal con el entrenador")
    acts = [a for s in cs.drill.seq for a in (s['a'] if s['t'] == 'chord' else (s['a'],))]
    check(all(a in c['known'] for a in acts), "solo pide golpes que ya sabes")
    play_costal(app, sizes, frames=2000)
    d = cs.drill
    check(d.done and d.combos >= 5 and sum(d.landed.values()) > 5, f"sesión de costal: {d.summary()}")
    check('hook' not in d.landed, "no pide el gancho antes de aprenderlo")
    sk0 = c['skill']['jab']
    run(app, 4, {1: ['enter']}, sizes=sizes, every=1)
    check(isinstance(app.scene, PromesaScene) and c["skill"]["jab"] > sk0, "la técnica del jab sube")
    sc = app.scene
    sc.panel = None
    sc.t = 1.0
    c['event'] = None

    # lección: gancho. Equivocarse castiga; de memoria las teclas se ocultan
    for vuelta in range(6):
        if 'hook' in c['known']:
            break
        sc.sel = [a for a, _ in sc.items()].index('learn')
        run(app, 4, {1: ['enter']}, sizes=sizes, every=1)
        check(sc.panel == 'learn_pick', "elegir qué aprender")
        sc.psel = P.learnable(c).index('hook')
        run(app, 6, {1: ['enter'], 3: ['enter']}, sizes=sizes, every=1)
        cs = app.scene
        d = cs.drill
        check(isinstance(cs, CostalScene) and d.move == 'hook', "lección de gancho en el costal")
        if vuelta == 0:
            run(app, 100, sizes=sizes, every=50)               # el entrenador explica
            run(app, 2, {0: [K('upper')]}, sizes=sizes)        # tecla equivocada
            check(d.mistakes == 1 and d.ti == 0, "una tecla equivocada reinicia la secuencia")
            play_costal(app, sizes, frames=3000, until=lambda: d.phase >= 1)
            check(d.phase >= 1 and d.hidden(), "pasa a DE MEMORIA y oculta las teclas")
        play_costal(app, sizes, frames=4000)
        check(d.done, f"lección terminada: {d.summary()}")
        run(app, 4, {1: ['enter']})
        sc = app.scene
        sc.panel = None
        sc.t = 1.0
        c['event'] = None
        c['injury'] = 0
    check('hook' in c['known'], "aprendió el gancho")
    c['lessons'] = P.LESSONS_PER_FIGHT
    ok, why = P.can_do(c, 'learn')
    check(not ok and 'pelea' in why, "máximo de lecciones entre peleas")
    c['lessons'] = 0

    # simular sparring y lección de esquiva
    for act in ('spar', 'weights', 'rest', 'press', 'work'):
        c['injury'] = 0
        sc.sel = [a for a, _ in sc.items()].index(act)
        run(app, 6, {1: ['enter'], 3: ['s']}, sizes=sizes, every=1)
        sc.panel = None
        c['event'] = None
    check(c['week'] >= 8, f"semana {c['week']}")

    # eventos: todos se pueden resolver
    rng = random.Random(4)
    c['fame'] = 40
    c['fight'] = None
    P.refresh_offers(c, rng)
    off0 = dict(c['offers'][0])
    for fn, cond, _ in P.EVENTS:
        for opt in range(3):
            if fn is P._ev_weight or fn is P._ev_trash:
                c['fight'] = dict(off0, weeks=2)
            else:
                c['fight'] = None
            ev = fn(c, rng)
            if not ev or opt >= len(ev['opts']):
                continue
            c['event'] = ev
            sc.open('event')
            sc.psel = opt
            for cols, rows in sizes:
                app.frame(cols, rows)
            run(app, 3, {1: ['enter']})
            check(c['event'] is None and sc.panel == 'result', f"evento {ev['id']}, opción {opt + 1}")
            sc.panel = None
    c['fight'] = None
    c['injury'] = 0
    c['money'] = 20000
    c['event'] = None

    # equipo de trabajo
    sc.sel = [a for a, _ in sc.items()].index('team')
    run(app, 4, {1: ['enter'], 2: ['enter']}, sizes=sizes, every=1)
    check(c['staff']['coach'] == 2, "contrata un mejor entrenador")
    sc.panel = None

    # firmar una pelea y llegar a la semana de pelea
    P.refresh_offers(c, rng)
    sc.sel = [a for a, _ in sc.items()].index('offers')
    run(app, 4, {1: ['enter'], 2: ['enter']}, sizes=sizes, every=1)
    check(c['fight'] is not None, "pelea firmada")
    sc.panel = None
    for _ in range(10):
        if c['fight'] and c['fight']['weeks'] <= 0:
            break
        c['injury'] = 0
        c['event'] = None
        sc.sel = [a for a, _ in sc.items()].index('rest')
        run(app, 3, {1: ['enter']})
        sc.panel = None
    c['event'] = None
    check(c['fight'] and sc.items()[0][0] == 'fight', "semana de pelea: ¡a la pelea!")
    sc.sel = 0
    run(app, 6, {1: ['enter']}, sizes=sizes, every=1)
    check(sc.panel == 'press', "conferencia de prensa")
    run(app, 6, {1: ['down'], 2: ['down'], 3: ['enter']}, sizes=sizes, every=1)
    m = app.scene
    check(isinstance(m, Match) and m.back == 'promesa' and c['fight']['press'] == 'provoca', "provocador y a pelear")
    check(m.p.prof.locked and 'upper' in m.p.prof.locked, "en la pelea, el uppercut sigue bloqueado")
    run(app, 30 * 8, {5: ['enter'], 150: [K('upper')], 160: [K('jab')]}, sizes=sizes, every=30)
    w0, pts0 = c['w'], c['pts']
    c['lessons'] = 2
    m.finish('KO', m.p, m.c)
    run(app, 400, {3: ['enter']}, until=lambda: m.phase == 'over')
    run(app, 4, {1: ['enter']}, sizes=sizes, every=1)
    sc = app.scene
    check(isinstance(sc, PromesaScene) and c['w'] == w0 + 1 and c['pts'] > pts0, f"victoria: {P.record(c)}")
    check(c['fight'] is None and c['log'], "queda en el historial")
    check(c['lessons'] == 0, "la pelea le devuelve las lecciones")
    check('debut' in records.load_stats()['logros'], "logro: debut soñado")

    # pelea por el título contra la leyenda y retiro
    c['event'] = None
    sc.panel = None
    c['w'], c['regional'] = 12, True
    c['pts'] = 400
    c['injury'] = 0
    P.refresh_offers(c, rng)
    check(any(o.get('title') == "TÍTULO MUNDIAL" for o in c['offers']), "oferta por el título mundial")
    P.accept_offer(c, next(i for i, o in enumerate(c['offers']) if o.get('title') == "TÍTULO MUNDIAL"))
    c['fight']['weeks'] = 0
    app.handle('promesa_fight')
    m = app.scene
    check(m.rounds == 12 and m.c.prof.id in c['div_legends'], f"título mundial vs {m.c.prof.name}")
    m.finish('Decisión unánime', m.p, m.c)
    run(app, 400, {3: ['enter']}, until=lambda: m.phase == 'over')
    run(app, 4, {1: ['enter']})
    check(c['champion'] and 'promesa_campeon' in records.load_stats()['logros'], "¡campeón del mundo!")
    P.refresh_offers(c, rng)
    check(any(o['label'].startswith("SUPERPELEA") for o in c['offers']), "superpelea contra otra leyenda")
    sc = app.scene
    sc.panel = None
    sc.t = 1.0
    c['event'] = None
    for cols, rows in sizes:
        app.frame(cols, rows)
    sc.sel = [a for a, _ in sc.items()].index('retire')
    run(app, 6, {1: ['enter'], 3: ['s']}, sizes=sizes, every=1)
    check(c['retired'] and sc.panel == 'summary', f"retiro: legado {P.legacy(c)}")
    run(app, 4, {1: ['enter'], 2: ['esc']})
    check(type(app.scene).__name__ == 'MainMenu', "vuelve al menú")
    check(not any(a == 'promesa' for a, _ in app.scene.items()), "ya no aparece 'continuar promesa'")

    # un año entero simulado (edad, división viva, ofertas) sin errores
    c2 = P.new_promesa(dict(c['me']), 'duro', random.Random(1))
    r = random.Random(2)
    for _ in range(80):
        c2['event'] = None
        if c2['fight'] and c2['fight']['weeks'] <= 0:
            c2['fight'] = None
        P.sim_activity(c2, r.choice([a for a, *_ in P.ACTIVITIES if a != 'learn']), r)
        P.advance_week(c2, r)
    check(P.age(c2) == 20 and len(c2['rivals']) == 24, f"80 semanas: {P.age(c2)} años, nivel {P.rating(c2):.1f}")



if __name__ == '__main__':
    main()
