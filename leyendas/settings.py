"""Preferencias del jugador guardadas en ~/.config/leyendas_del_ring/config.json.

El archivo es JSON normal y se puede editar a mano. Si falta o está roto se usan
los valores por defecto (y no se escribe nada hasta que guardes desde OPCIONES).
"""

import json
import os

from .config import CONFIG_DIR

CONFIG_PATH = os.path.join(CONFIG_DIR, 'config.json')

DEFAULTS = {
    'narrador': True,        # comentarios del narrador durante la pelea
    'faltas': True,          # golpes bajos, pegar en el break y amarres excesivos
    'sangre': True,          # cortes, sangrado y choques de cabeza
    'sonido': True,
    'camara_lenta': True,
    'analista': True,        # el analista te explica qué te falla durante la pelea    # el golpe que tumba se ve en cámara lenta          # campana, golpes y público (si hay paplay, pw-play o aplay)
    'teclas': {},            # acción -> tecla (sólo las que cambiaste)
}

SETTINGS = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}


def load_settings():
    """Carga config.json sobre los valores por defecto. Devuelve el diccionario SETTINGS."""
    try:
        with open(CONFIG_PATH, encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    for k, v in DEFAULTS.items():
        val = data.get(k, v)
        if isinstance(v, bool):
            val = bool(val) if isinstance(val, (bool, int)) else v
        elif isinstance(v, dict):
            val = {str(a): str(b) for a, b in val.items()} if isinstance(val, dict) else {}
        SETTINGS[k] = val
    return SETTINGS


def save_settings():
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = CONFIG_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(SETTINGS, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, CONFIG_PATH)
        return True
    except OSError:
        return False


def opt(name):
    return SETTINGS.get(name, DEFAULTS.get(name))
