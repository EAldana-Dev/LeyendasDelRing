"""Constantes generales: tiempos, medidas del ring, daño y paleta de colores.
"""

import os

FPS = 30
MIN_COLS, MIN_ROWS = 100, 30
HUD_TOP, HUD_BOT = 4, 2
RING_W, RING_D = 5.8, 4.4          # metros (ancho x profundidad del ring)
DEPTH_K = 0.32                     # cuánto se aplasta la profundidad en pantalla (vista elevada)
RING_MIN = 0.35                    # distancia mínima a las cuerdas
DMG_SCALE = 0.52
EYE_START, EYE_FULL, EYE_DOCTOR = 18.0, 60.0, 95.0   # daño acumulado en cada ojo
LIVER_FULL = 45.0                                     # daño acumulado en el hígado para el rojo

ROUND_OPTS = [3, 6, 12]
LEN_OPTS = [60, 90, 180]

C_RED = 0xFF5A4E
C_BLUE = 0x5AA0FF
C_GOOD = 0x7CFC8A
C_BAD = 0xFF6B6B
C_WARN = 0xFFD166
C_INFO = 0x9ECBFF
C_GOLD = 0xF5C542
C_WHITE = 0xF0F0F0
C_DIM = 0x8A8A9A
C_PANEL = 0x10101A
C_HUD = 0x0B0B12

AUTHOR = "Salchicharito"

CUT_DOCTOR = 100.0                 # gravedad del corte con la que el médico para la pelea

# Archivos del usuario (XDG)
DATA_DIR = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'leyendas_del_ring')
CONFIG_DIR = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'leyendas_del_ring')
