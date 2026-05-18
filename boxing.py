#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LEYENDAS DEL RING - boxeo en la terminal.  Un juego de Salchicharito.

Lanzador: el código está en el paquete leyendas/ (ver README.md).

    python3 boxing.py          pelea normal
    python3 boxing.py --demo   CPU vs CPU
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from leyendas.app import main  # noqa: E402

if __name__ == '__main__':
    main()
