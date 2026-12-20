#!/usr/bin/env python3
"""Prueba de equilibrio: muchas peleas CPU vs CPU sin pantalla y un reporte de quién gana.

    python3 tools/equilibrio.py                 # 120 peleas a 3 rounds
    python3 tools/equilibrio.py -n 400 -r 6     # más peleas, más rounds
    python3 tools/equilibrio.py --procesos 1    # sin procesos en paralelo

Las dos esquinas usan la misma IA (dificultad Normal) y la esquina se sortea. Para
cada leyenda compara cuánto gana contra cuánto debería ganar según su nivel
(la suma de sus atributos, el peso y el alcance), y marca a las que se salen mucho.
Usa carpetas temporales: no toca tus estadísticas ni tu config.json.
"""

import argparse
import collections
import math
import multiprocessing
import os
import random
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix='leyendas_equilibrio_')
os.environ['XDG_DATA_HOME'] = os.path.join(TMP, 'data')
os.environ['XDG_CONFIG_HOME'] = os.path.join(TMP, 'config')
os.environ['XDG_CACHE_HOME'] = os.path.join(TMP, 'cache')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from leyendas.data import BOXERS, BUILTIN_COUNT, STYLES, weight_class   # noqa: E402
from leyendas.match import Match                                        # noqa: E402
from leyendas.settings import SETTINGS                                  # noqa: E402

DT = 1 / 30


class QuietApp:
    sfx = bell = on_match_end = lambda *a, **k: None   # noqa: E731

    def get_arena(self, W, H):
        return None


class NoInput:
    kitty = False

    def pressed(self, *k):
        return False

    def held(self, k):
        return False


def level(b):
    return b.speed + b.power + b.chin + b.stamina + b.defense


def fight(args):
    a, b, rounds, seed = args
    random.seed(seed)
    SETTINGS['narrador'] = False
    SETTINGS['camara_lenta'] = False
    m = Match(QuietApp(), BOXERS[a], BOXERS[b], rounds, 60, 1, demo=True)
    m.phase = 'fight'
    inp = NoInput()
    for _ in range(int((rounds * (60 + 12) + 60) / DT)):
        m.update(DT, inp)
        if m.phase in ('over', 'replay'):
            break
    res = m.result
    if not res:
        return a, b, None, 'sin terminar', rounds
    w = res['winner']
    win = None if w is None else (a if w is m.p else b)
    return a, b, win, res['method'], res['round']


def expected(a, b):
    """Probabilidad de que a le gane a b según nivel, peso y alcance (modelo tipo Elo)."""
    A, B = BOXERS[a], BOXERS[b]
    gap = max(-3, min(3, weight_class(A) - weight_class(B)))
    d = (level(A) - level(B)) + 2.5 * gap + 12 * (A.reach - B.reach)
    return 1 / (1 + math.exp(-d / 3.0))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('-n', '--peleas', type=int, default=120)
    ap.add_argument('-r', '--rounds', type=int, default=3)
    ap.add_argument('--procesos', type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument('--semilla', type=int, default=2026)
    ap.add_argument('--mismo-peso', action='store_true', help="solo peleas entre la misma categoría")
    o = ap.parse_args()
    rng = random.Random(o.semilla)
    ids = list(range(BUILTIN_COUNT))
    jobs = []
    while len(jobs) < o.peleas:
        a, b = rng.sample(ids, 2)
        if o.mismo_peso and weight_class(BOXERS[a]) != weight_class(BOXERS[b]):
            continue
        jobs.append((a, b, o.rounds, rng.randrange(10 ** 9)))
    print(f"Simulando {len(jobs)} peleas a {o.rounds} rounds con {o.procesos} proceso(s)...", flush=True)
    if o.procesos > 1:
        with multiprocessing.Pool(o.procesos) as pool:
            results = []
            for i, r in enumerate(pool.imap_unordered(fight, jobs), 1):
                results.append(r)
                if i % 20 == 0:
                    print(f"  {i}/{len(jobs)}", flush=True)
    else:
        results = [fight(j) for j in jobs]
    report(results)


def report(results):
    st = collections.defaultdict(lambda: dict(n=0, w=0, d=0, exp=0.0, ko=0))
    sty = collections.defaultdict(lambda: dict(n=0, w=0, exp=0.0))
    methods = collections.Counter()
    rounds_end = []
    for a, b, win, method, rnd in results:
        methods[method.split(' (')[0]] += 1
        rounds_end.append(rnd)
        for x, y in ((a, b), (b, a)):
            s = st[x]
            s['n'] += 1
            s['exp'] += expected(x, y)
            if win is None:
                s['d'] += 1
            elif win == x:
                s['w'] += 1
                if method.startswith(('KO', 'TKO')):
                    s['ko'] += 1
            ss = sty[BOXERS[x].style]
            ss['n'] += 1
            ss['exp'] += expected(x, y)
            ss['w'] += 1 if win == x else (0.5 if win is None else 0)
    n = len(results)
    print(f"\nResultados de {n} peleas")
    print("  " + ", ".join(f"{k}: {v} ({100 * v // n}%)" for k, v in methods.most_common()))
    print(f"  round promedio en que terminan: {sum(rounds_end) / max(1, n):.1f}")
    print(f"\n{'Leyenda':<24}{'Nivel':>6}{'Peleas':>8}{'Gana':>7}{'Espera':>8}{'KO':>5}   ")
    flagged = []
    rows = []
    for i, s in st.items():
        b = BOXERS[i]
        real = (s['w'] + 0.5 * s['d']) / s['n']
        exp = s['exp'] / s['n']
        rows.append((real - exp, b, s, real, exp))
    for diff, b, s, real, exp in sorted(rows, key=lambda r: -r[0]):
        mark = ""
        # se marca si se sale más de 2 desviaciones estándar de lo esperado
        sd = math.sqrt(max(1e-6, exp * (1 - exp) / s['n']))
        if abs(diff) > 2 * sd and s['n'] >= 6:
            mark = "  ▲ gana de más" if diff > 0 else "  ▼ gana de menos"
            flagged.append((b.name, diff))
        print(f"{b.name:<24}{level(b):>6}{s['n']:>8}{100 * real:>6.0f}%{100 * exp:>7.0f}%{s['ko']:>5}{mark}")
    print(f"\n{'Estilo':<24}{'Peleas':>8}{'Gana':>7}{'Espera':>8}")
    for k, s in sorted(sty.items(), key=lambda kv: -(kv[1]['w'] / kv[1]['n'] - kv[1]['exp'] / kv[1]['n'])):
        print(f"{STYLES[k]['label']:<24}{s['n']:>8}{100 * s['w'] / s['n']:>6.0f}%{100 * s['exp'] / s['n']:>7.0f}%")
    if flagged:
        print("\nPara revisar: " + ", ".join(f"{n} ({'+' if d > 0 else ''}{100 * d:.0f} pts)" for n, d in flagged))
    else:
        print("\nNinguna leyenda se sale de lo esperado (con esta cantidad de peleas).")


if __name__ == '__main__':
    main()
