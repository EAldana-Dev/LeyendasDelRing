"""Estadísticas globales del jugador (todas las peleas), en ~/.local/share/leyendas_del_ring/estadisticas.json."""

import json
import os

from .config import DATA_DIR
from .data import LEGEND_RECORDS
from .achievements import match_achievements, unlock

STATS_PATH = os.path.join(DATA_DIR, 'estadisticas.json')


def empty_stats():
    return {'peleas': 0, 'w': 0, 'l': 0, 'd': 0, 'ko_w': 0, 'ko_l': 0,
            'thrown': 0, 'landed': 0, 'kd_dados': 0, 'kd_recibidos': 0,
            'rapido': None,           # KO/TKO más rápido: {'s': segundos totales, 'txt': descripción}
            'boxeadores': {},         # boxeador usado -> peleas
            'titulos': 0, 'defensas': 0, 'entreno_s': 0.0,
            'torneos': 0,             # torneos de 8 ganados
            'historicas': {},         # pelea histórica completada -> fecha
            'vencidos': {},           # leyenda vencida -> veces (enciclopedia)
            'logros': {}}             # logro -> fecha en que se consiguió


def load_stats():
    st = empty_stats()
    try:
        with open(STATS_PATH, encoding='utf-8') as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            for k, default in st.items():
                v = data.get(k)
                if k == 'rapido':
                    ok = isinstance(v, dict) and 's' in v and 'txt' in v
                elif isinstance(default, float):
                    ok = isinstance(v, (int, float))
                else:
                    ok = isinstance(v, type(default))
                if ok:
                    st[k] = v
    except (OSError, ValueError):
        pass
    return st


def save_stats(st):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = STATS_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(st, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, STATS_PATH)
        return True
    except OSError:
        return False


def fmt_time(s):
    s = int(s)
    return f"{s // 60}:{s % 60:02d}"


def register_match(m):
    """Suma una pelea terminada (rápida, de carrera o de torneo) a las estadísticas.
    Devuelve los nombres de los logros nuevos."""
    res = m.result
    if not res:
        return []
    st = load_stats()
    p, c = m.p, m.c
    st['peleas'] += 1
    st['thrown'] += p.ts['thrown']
    st['landed'] += p.ts['landed']
    st['kd_dados'] += c.kd_total
    st['kd_recibidos'] += p.kd_total
    stop = res['method'].startswith(('KO', 'TKO'))
    if res['winner'] is p:
        st['w'] += 1
        if stop:
            st['ko_w'] += 1
            total = (res['round'] - 1) * m.round_len + res['time']
            best = st['rapido']
            if best is None or total < best.get('s', 1e9):
                st['rapido'] = {'s': total, 'txt': f"{p.short} a {c.short}: round {res['round']} "
                                                   f"({fmt_time(res['time'])})"}
    elif res['winner'] is None:
        st['d'] += 1
    else:
        st['l'] += 1
        if stop:
            st['ko_l'] += 1
    b = st['boxeadores']
    b[p.prof.short] = b.get(p.prof.short, 0) + 1
    if res['winner'] is p and not getattr(c.prof, 'custom', False) and c.prof.id in LEGEND_RECORDS:
        v = st['vencidos']
        v[c.prof.id] = v.get(c.prof.id, 0) + 1
    new = unlock(st, match_achievements(m, st))
    save_stats(st)
    return new


def add_training_time(sec):
    st = load_stats()
    st['entreno_s'] += sec
    new = unlock(st, ['gimnasio'] if st['entreno_s'] >= 30 * 60 else [])
    save_stats(st)
    return new


def add_title(defense=False):
    st = load_stats()
    st['defensas' if defense else 'titulos'] += 1
    new = unlock(st, ['campeon'] + (['reinado'] if st['defensas'] >= 3 else []))
    save_stats(st)
    return new


def add_tourney_win():
    st = load_stats()
    st['torneos'] += 1
    new = unlock(st, ['torneo'])
    save_stats(st)
    return new


def stats_lines(st):
    """Líneas (texto, tipo) para el panel de estadísticas del menú."""
    n = st['peleas']
    pct = int(100 * st['landed'] / st['thrown']) if st['thrown'] else 0
    fav = max(st['boxeadores'].items(), key=lambda kv: kv[1]) if st['boxeadores'] else None
    out = [
        ("Peleas", f"{n}"),
        ("Récord", f"{st['w']}-{st['l']}-{st['d']}   ({st['ko_w']} por KO, {st['ko_l']} perdidas por KO)"),
        ("Precisión", f"{pct}%   ({st['landed']} de {st['thrown']} golpes)"),
        ("Derribos", f"diste {st['kd_dados']}  ·  recibiste {st['kd_recibidos']}"),
        ("KO más rápido", st['rapido']['txt'] if st['rapido'] else "todavía ninguno"),
        ("Favorito", f"{fav[0]} ({fav[1]} peleas)" if fav else "—"),
        ("Títulos", f"{st['titulos']} conquistados  ·  {st['defensas']} defensas  ·  {st['torneos']} torneos"),
        ("Entrenamiento", f"{int(st['entreno_s'] // 60)} min"),
    ]
    return out
