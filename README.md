# LEYENDAS DEL RING — boxeo en la terminal

Un juego de Salchicharito. Pelea de box 2.5D en *pixel art* (medios bloques de color) para la terminal, en Python 3 sin dependencias.

```sh
python3 boxing.py          # jugar
python3 boxing.py --demo   # CPU vs CPU
python3 -m leyendas        # lo mismo, como paquete
```

Se ve mejor en una terminal de 160x48 o más (mínimo 100x30).

## Controles

A/D/W/S o flechas para moverse · J jab · K recto · L gancho · I uppercut · U gancho al cuerpo ·
O esquiva · ESPACIO guardia · Q/E pivotes · F finta · R entrada · C salida · P pausa.

## Estructura

El código está en el paquete `leyendas/`: `match.py` (reglas de la pelea), `match_view.py` (dibujo),
`fighter.py`, `ai.py`, `corner.py`, `career.py`, `menu.py`, `terminal.py`, etc. `boxing.py` sólo lo lanza.
