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

Todas (menos las flechas y ESC) se cambian en **OPCIONES**, que también activa o desactiva el sonido, el narrador, las faltas y la sangre.

Al terminar una pelea: **T** tarjetas por round, **V** ver la repetición del KO, **G** guardarla.

## Qué hay

- **Pelea rápida**: 21 leyendas (Ali, Tyson, Chávez, Canelo, Mayweather, Pacquiao, Fury, Usyk, Márquez, Leonard, Durán, Hagler, Frazier, Foreman, Holyfield, Lewis, De La Hoya, Morales, Golovkin, Inoue y Salvador Sánchez) más los que crees; 3/6/12 rounds y 4 dificultades.
- **Crear boxeador**: nombre, apodo, país, estilo, estatura, alcance, complexión, 44 puntos para repartir en 5 atributos, piel, cabello, barba, bigote y los colores del short, los guantes, las botas y las calcetas, con vista previa en vivo. Tus boxeadores aparecen en todos los modos.
- **Torneo de 8**: eliminación directa (cuartos a 3 rounds, semifinal a 4 y final a 6); las demás peleas del cuadro se simulan según el nivel de cada boxeador.
- **Carrera**: escalera de 8 rivales hasta el título; después vienen las defensas contra retadores. Si pierdes el título, te toca la revancha. Cada victoria da puntos de campamento (KO = 2) para subir atributos, y el historial guarda todas las peleas.
- **Entrenamiento**: costal, sparring defensivo o sparring activo (teclas 1/2/3), con el alcance de cada golpe, la ventana de contragolpe, el último golpe y el daño de los últimos 10 s.
- **Reglas**:
  - golpes bajos, pegar en el break y amarrar demasiado son falta (advertencia → −1 → −1 → descalificación);
  - los cortes en la ceja sangran y tapan la vista;
  - el médico para la pelea por un corte o un ojo cerrado;
  - si un cabezazo accidental obliga a parar antes del 4.º round es empate técnico; desde el 4.º, decisión técnica.
- **Segundo aire**: una vez por pelea, con la salud por debajo de 25.
- **Narrador**, público que se levanta con los derribos y las rachas, **tarjetas round por round** al final (tecla T) y **estadísticas globales** en el menú.
- **Sonido**: campana, golpes, la lona y el público. Los efectos se generan con Python la primera vez y suenan con `paplay`, `pw-play` o `aplay`; si no hay ninguno, la campana usa el pitido de la terminal.
- **18 logros** (KO en el primer round, ganar sin ir a la lona, remontar con el segundo aire, campeón, torneo…) con aviso en pantalla.
- **Repeticiones**: los KO se pueden guardar y volver a ver desde el menú.

## Estructura

```
boxing.py              lanzador
build_pyz.py           empaqueta todo en dist/leyendas_del_ring.pyz
tools/prueba_humo.py   recorre todos los modos y pantallas sin terminal
leyendas/
  config.py            constantes, colores y rutas
  settings.py          config.json (opciones del jugador)
  controls.py          teclas configurables
  util.py font.py surface.py   color, fuente pixel 3x5 y lienzo de píxeles
  data.py              boxeadores, golpes, juego de pies, estilos y dificultades
  roster.py            boxeadores creados por el jugador (boxeadores.json)
  damage.py            hinchazón, sangre y silueta de daño
  fighter_gfx.py       esqueleto, poses y dibujo de los boxeadores
  people.py            réferi, entrenador y cutman
  arena.py             ring y público
  fighter.py           estado y física de un boxeador
  ai.py                la CPU
  match.py             reglas de la pelea (golpes, derribos, amarres, faltas, cortes, rounds, jueces)
  match_view.py        dibujo de la pelea (HUD, paneles, repetición)
  narrator.py          el narrador
  sound.py             efectos de sonido generados y su reproducción
  corner.py            la esquina entre rounds
  select_scene.py career.py menu.py options.py   pantallas
  editor.py            crear y editar boxeadores
  tournament.py        torneo de 8
  replays.py           repeticiones guardadas
  records.py           estadísticas globales
  achievements.py      logros
  terminal.py          terminal en modo crudo, teclado (kitty) y salida a color
  app.py               bucle principal y navegación
```

Archivos del jugador:

- `~/.config/leyendas_del_ring/config.json`: opciones y teclas. Es JSON normal y se puede editar a mano.
- `~/.local/share/leyendas_del_ring/carrera.json`: la carrera.
- `~/.local/share/leyendas_del_ring/estadisticas.json`: las estadísticas globales y los logros.
- `~/.local/share/leyendas_del_ring/boxeadores.json`: los boxeadores que creaste.
- `~/.local/share/leyendas_del_ring/repeticiones/`: las repeticiones guardadas.
- `~/.cache/leyendas_del_ring/sonidos/`: los efectos de sonido (se vuelven a generar si los borras).

Variables de entorno: `BOXEO_COLOR=256` fuerza 256 colores y `BOXEO_NO_KITTY=1` desactiva el protocolo de teclado kitty.
