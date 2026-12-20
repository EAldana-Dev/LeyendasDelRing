"""Teclas de la pelea: valores por defecto, las que cambió el jugador y sus nombres en pantalla.

Las flechas siempre mueven y ESC siempre pausa, aunque cambies las teclas.
"""

from .settings import SETTINGS

# (acción, descripción, tecla por defecto) en el orden en que salen en OPCIONES
ACTIONS = [
    ('left', "Moverse a la izquierda", 'a'),
    ('right', "Moverse a la derecha", 'd'),
    ('up', "Moverse hacia el fondo", 'w'),
    ('down', "Moverse hacia el frente", 's'),
    ('jab', "Jab", 'j'),
    ('cross', "Recto", 'k'),
    ('hook', "Gancho", 'l'),
    ('upper', "Uppercut", 'i'),
    ('body', "Gancho al cuerpo", 'u'),
    ('bjab', "Jab al cuerpo", 'm'),
    ('bcross', "Recto al cuerpo", ','),
    ('bupper', "Uppercut al cuerpo", '.'),
    ('slip', "Esquiva", 'o'),
    ('guard', "Guardia alta", ' '),
    ('clinch', "Amarre", 'g'),
    ('wind', "Segundo aire", 'h'),
    ('pivot', "Pivote", 'q'),
    ('dpivot', "Pivote dinámico", 'e'),
    ('feint', "Finta", 'f'),
    ('stepin', "Entrada", 'r'),
    ('stepback', "Salida", 'c'),
    ('pause', "Pausa", 'p'),
]
DEFAULT_KEYS = {a: k for a, _, k in ACTIONS}
ACTION_LABEL = {a: d for a, d, _ in ACTIONS}

PUNCH_ACTIONS = ('jab', 'cross', 'hook', 'upper', 'body', 'bjab', 'bcross', 'bupper')
FOOT_ACTIONS = ('pivot', 'dpivot', 'feint', 'stepin', 'stepback')
ARROWS = {'left': 'left', 'right': 'right', 'up': 'up', 'down': 'down'}

# teclas que no se pueden asignar (las usan los menús o la terminal)
RESERVED = {'esc', 'enter', 'ctrl-c', 'tab', 'backspace', 'up', 'down', 'left', 'right'}


# Dos jugadores en el mismo teclado: teclas fijas que no se cruzan.
# J1 a la izquierda (WASD); J2 con las flechas y el teclado numérico (o los números de arriba).
VS_KEYS = [
    {'left': 'a', 'right': 'd', 'up': 'w', 'down': 's', 'jab': 'f', 'cross': 'g', 'hook': 'r', 'upper': 't',
     'bjab': 'c', 'body': 'v', 'slip': 'e', 'guard': 'q', 'clinch': 'x', 'pivot': 'b', 'wind': 'z'},
    {'left': 'left', 'right': 'right', 'up': 'up', 'down': 'down', 'jab': '4', 'cross': '5', 'hook': '7',
     'upper': '8', 'bjab': '1', 'body': '2', 'slip': '6', 'guard': '0', 'clinch': '3', 'pivot': '9', 'wind': '.'},
]


def vs_label(player, action):
    k = VS_KEYS[player].get(action)
    if k in ARROWS:
        return {'left': '←', 'right': '→', 'up': '↑', 'down': '↓'}[k]
    return label_key(k) if k else '—'


def vs_help(player):
    """Líneas de ayuda con las teclas de un jugador en el modo 2 jugadores."""
    L = lambda a: vs_label(player, a)          # noqa: E731
    mv = "flechas" if player else "W A S D"
    return [f"Mover: {mv}   ·   Jab {L('jab')}  Recto {L('cross')}  Gancho {L('hook')}  Uppercut {L('upper')}",
            f"Al cuerpo: jab {L('bjab')}  gancho {L('body')}   ·   Esquiva {L('slip')}  Guardia {L('guard')}",
            f"Amarre {L('clinch')}  ·  Pivote {L('pivot')}  ·  Segundo aire {L('wind')}"]


def key(action):
    """Tecla asignada a una acción."""
    k = SETTINGS.get('teclas', {}).get(action)
    return k if k else DEFAULT_KEYS[action]


def keys(*actions):
    return tuple(key(a) for a in actions)


def label_key(k):
    return {' ': 'ESPACIO', ',': 'COMA', '.': 'PUNTO', '-': 'GUION'}.get(k, k.upper())


def label(action):
    """Nombre corto de la tecla de una acción, para los textos de ayuda."""
    return label_key(key(action))


def assignable(k):
    return isinstance(k, str) and k not in RESERVED and (len(k) == 1 and (k.isprintable()))


def assign(action, k):
    """Asigna k a action; si otra acción la usaba, intercambian teclas."""
    cur = {a: key(a) for a in DEFAULT_KEYS}
    old = cur[action]
    for a, kk in cur.items():
        if kk == k and a != action:
            cur[a] = old
    cur[action] = k
    SETTINGS['teclas'] = {a: kk for a, kk in cur.items() if kk != DEFAULT_KEYS[a]}


def reset_keys():
    SETTINGS['teclas'] = {}
