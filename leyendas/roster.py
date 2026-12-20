"""Boxeadores creados por el jugador: se guardan en ~/.local/share/leyendas_del_ring/boxeadores.json
y se agregan al final de la lista de boxeadores (después de los reales)."""

import json
import os
import time

from .config import DATA_DIR
from .data import BOXERS, BUILTIN_COUNT, STYLES, Boxer, slug

CUSTOM_PATH = os.path.join(DATA_DIR, 'boxeadores.json')

HAIR_STYLES = ['short', 'buzz', 'bald', 'topknot']
STAT_KEYS = ('speed', 'power', 'chin', 'stamina', 'defense')
STAT_BUDGET = 44                 # puntos para repartir entre los cinco atributos (las leyendas tienen 40-46)
SAVED_KEYS = ('id', 'name', 'short', 'nick', 'country', 'style', 'height', 'reach', 'bulk') + STAT_KEYS + (
    'skin', 'hair', 'hair_c', 'beard', 'mustache', 'trunks', 'stripe', 'gloves', 'shoes', 'socks', 'desc')

NUM_LIMITS = {'height': (1.60, 2.10), 'reach': (0.90, 1.12), 'bulk': (0.85, 1.22)}


def _color(v, default):
    return v if isinstance(v, int) and 0 <= v <= 0xFFFFFF else default


def _clean(d):
    """Convierte un diccionario guardado en un Boxer válido (o None si no sirve)."""
    if not isinstance(d, dict) or not str(d.get('name', '')).strip():
        return None
    name = str(d['name']).strip()[:24]
    short = (str(d.get('short') or '').strip() or name.split()[-1]).upper()[:10]
    kw = dict(name=name, short=short, nick=str(d.get('nick') or '')[:24], country=str(d.get('country') or '')[:16],
              style=d.get('style') if d.get('style') in STYLES else 'estilista', custom=True,
              id=str(d.get('id') or ('c_' + slug(short))))
    for k, (lo, hi) in NUM_LIMITS.items():
        try:
            kw[k] = min(hi, max(lo, float(d.get(k, (lo + hi) / 2))))
        except (TypeError, ValueError):
            kw[k] = (lo + hi) / 2
    stats = {}
    for k in STAT_KEYS:
        try:
            stats[k] = min(10, max(1, int(d.get(k, 8))))
        except (TypeError, ValueError):
            stats[k] = 8
    while sum(stats.values()) > STAT_BUDGET:                    # nadie se pasa del presupuesto
        top = max(stats, key=stats.get)
        stats[top] -= 1
    kw.update(stats)
    kw['skin'] = _color(d.get('skin'), 0xC9946A)
    kw['hair'] = d.get('hair') if d.get('hair') in HAIR_STYLES else 'short'
    kw['hair_c'] = _color(d.get('hair_c'), 0x120C09)
    kw['beard'] = _color(d.get('beard'), None) if d.get('beard') is not None else None
    kw['mustache'] = bool(d.get('mustache'))
    for k, dv in (('trunks', 0xC41E1E), ('stripe', 0xF0F0F0), ('gloves', 0xC41E1E), ('shoes', 0x151515)):
        kw[k] = _color(d.get(k), dv)
    kw['socks'] = _color(d.get('socks'), None) if d.get('socks') is not None else None
    kw['desc'] = str(d.get('desc') or f"Creado por ti. Estilo {STYLES[kw['style']]['label'].lower()}.")[:60]
    return Boxer(**kw)


def boxer_to_dict(b):
    return {k: getattr(b, k, None) for k in SAVED_KEYS}


def load_customs():
    try:
        with open(CUSTOM_PATH, encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []
    out, seen = [], {b.id for b in BOXERS[:BUILTIN_COUNT]}
    for d in data if isinstance(data, list) else []:
        b = _clean(d)
        if b is not None and b.id not in seen:
            seen.add(b.id)
            out.append(b)
    return out


def save_customs(customs):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = CUSTOM_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump([boxer_to_dict(b) for b in customs], fh, ensure_ascii=False, indent=1)
        os.replace(tmp, CUSTOM_PATH)
        return True
    except OSError:
        return False


def refresh_roster():
    """Vuelve a armar la lista: los reales y después los creados por el jugador."""
    BOXERS[:] = BOXERS[:BUILTIN_COUNT] + load_customs()


def customs():
    return BOXERS[BUILTIN_COUNT:]


def new_id():
    return f"c_{int(time.time() * 1000):x}"


def default_custom():
    return _clean(dict(name="Nuevo Boxeador", short="NUEVO", nick="El Novato", country="México", style='estilista',
                       height=1.78, reach=1.0, bulk=1.0, speed=9, power=9, chin=9, stamina=9, defense=8,
                       id=new_id()))
