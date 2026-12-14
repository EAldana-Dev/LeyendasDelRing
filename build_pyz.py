#!/usr/bin/env python3
"""Empaqueta el juego en un solo archivo ejecutable: dist/leyendas_del_ring.pyz

    python3 build_pyz.py
    python3 dist/leyendas_del_ring.pyz          (o ./dist/leyendas_del_ring.pyz)

El .pyz es un zip con el paquete leyendas/ adentro; sólo necesita Python 3.
"""

import os
import shutil
import tempfile
import zipapp

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'dist', 'leyendas_del_ring.pyz')


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(os.path.join(HERE, 'leyendas'), os.path.join(tmp, 'leyendas'),
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        zipapp.create_archive(tmp, OUT, interpreter='/usr/bin/env python3', main='leyendas.app:main',
                              compressed=True)
    print(f"Listo: {OUT} ({os.path.getsize(OUT) // 1024} KB)")


if __name__ == '__main__':
    main()
