# LEYENDAS DEL RING — boxeo en la terminal

Un juego de Salchicharito. Pelea de box 2.5D en *pixel art* hecho con medios bloques de color, en pura terminal y Python 3 sin dependencias.

```sh
python3 boxing.py            # jugar
python3 boxing.py --demo     # CPU vs CPU
python3 -m leyendas          # lo mismo, como paquete
python3 build_pyz.py         # crea dist/leyendas_del_ring.pyz (un solo archivo)
python3 tools/prueba_humo.py # prueba de humo sin pantalla
```

Se ve mejor en una terminal de 160x48 o más (el mínimo es 100x30).

## Controles (por defecto)

| Tecla | Acción | Tecla | Acción |
|---|---|---|---|
| A D W S / flechas | moverse | ESPACIO | guardia alta |
| J | jab | U | gancho al cuerpo |
| K | recto | M | jab al cuerpo |
| L | gancho | , | recto al cuerpo |
| I | uppercut | . | uppercut al cuerpo |
| O | esquiva (abre contra) | G | amarre |
| Q / E | pivote / pivote dinámico | H | segundo aire |
| F / R / C | finta / entrada / salida | P / ESC | pausa |

Todas (menos las flechas y ESC) se cambian en **OPCIONES**, que también activa o desactiva el narrador, las faltas y la sangre.

## Qué hay

- **Pelea rápida**: 9 leyendas, 3/6/12 rounds, 4 dificultades.
- **Carrera**: escalera de 8 rivales hasta el título; después vienen las defensas contra retadores. Si pierdes el título, te toca la revancha. Cada victoria da puntos de campamento (KO = 2) para subir atributos, y el historial guarda todas las peleas.
- **Entrenamiento**: costal, sparring defensivo o sparring activo (teclas 1/2/3), con el alcance de cada golpe, la ventana de contragolpe, el último golpe y el daño de los últimos 10 s.
- **Reglas**:
  - golpes bajos, pegar en el break y amarrar demasiado son falta (advertencia → −1 → −1 → descalificación);
  - los cortes en la ceja sangran y tapan la vista;
  - el médico para la pelea por un corte o un ojo cerrado;
  - si un cabezazo accidental obliga a parar antes del 4.º round es empate técnico; desde el 4.º, decisión técnica.
- **Segundo aire**: una vez por pelea, con la salud por debajo de 25.
- **Narrador**, público que se levanta con los derribos y las rachas, **tarjetas round por round** al final (tecla T) y **estadísticas globales** en el menú.

## Estructura

```
boxing.py              lanzador
build_pyz.py           empaqueta todo en dist/leyendas_del_ring.pyz
tools/prueba_humo.py   recorre menús, peleas, entrenamiento, carrera y opciones sin pantalla
leyendas/
  config.py            constantes, colores y rutas
  settings.py          config.json (opciones del jugador)
  controls.py          teclas configurables
  util.py font.py surface.py   color, fuente pixel 3x5 y lienzo de píxeles
  data.py              boxeadores, golpes, juego de pies, estilos y dificultades
  damage.py            hinchazón, sangre y silueta de daño
  fighter_gfx.py       esqueleto, poses y dibujo de los boxeadores
  people.py            réferi, entrenador y cutman
  arena.py             ring y público
  fighter.py           estado y física de un boxeador
  ai.py                la CPU
  match.py             reglas de la pelea (golpes, derribos, amarres, faltas, cortes, rounds, jueces)
  match_view.py        dibujo de la pelea (HUD, paneles, repetición)
  narrator.py          el narrador
  corner.py            la esquina entre rounds
  select_scene.py career.py menu.py options.py   pantallas
  records.py           estadísticas globales
  terminal.py          terminal en modo crudo, teclado (kitty) y salida a color
  app.py               bucle principal y navegación
```

Archivos del jugador:

- `~/.config/leyendas_del_ring/config.json`: opciones y teclas. Es JSON normal y se puede editar a mano.
- `~/.local/share/leyendas_del_ring/carrera.json`: la carrera.
- `~/.local/share/leyendas_del_ring/estadisticas.json`: las estadísticas globales.

Variables de entorno: `BOXEO_COLOR=256` fuerza 256 colores y `BOXEO_NO_KITTY=1` desactiva el protocolo de teclado kitty.
