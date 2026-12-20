# LEYENDAS DEL RING — boxeo en la terminal

Un juego de Salchicharito. Pelea de box 2.5D en *pixel art* hecho con medios bloques de color, en pura terminal y Python 3 sin dependencias.

```sh
python3 boxing.py            # jugar
python3 boxing.py --demo     # CPU vs CPU
python3 -m leyendas          # lo mismo, como paquete
python3 build_pyz.py         # crea dist/leyendas_del_ring.pyz (un solo archivo)
python3 tools/prueba_humo.py # prueba de humo sin pantalla
python3 tools/equilibrio.py  # cientos de peleas CPU vs CPU: ¿alguna leyenda gana de más?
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

Todas (menos las flechas y ESC) se cambian en **OPCIONES**, que también activa o desactiva el sonido, el narrador, las faltas, la sangre, la cámara lenta y el analista.

Al terminar una pelea: **T** tarjetas por round, **V** ver la repetición del KO, **G** guardarla.

## Qué hay

- **El analista**: un segundo comentarista que cada ~12 s revisa tu pelea y te dice lo más importante: que repites el mismo golpe, que fallas mucho, que te contragolpean, que te conectan con la guardia abajo, que te trabajan al cuerpo, que te estás quedando sin aire o en las cuerdas… y también lo que sí te funciona. Se apaga en OPCIONES.
- **Cámara lenta en vivo**: cuando un golpe manda a alguien a la lona, el tiempo se frena un segundo y medio, con colores lavados y franjas de cine (ENTER la corta; se apaga en OPCIONES).
- **Enciclopedia de leyendas**: la ficha de cada leyenda (apodo, años de carrera, categoría, récord real, estilo y atributos). Sus datos históricos se desbloquean al vencerla en cualquier modo; vencer a las 21 da el logro «Panteón».
- **La esquina entre rounds**: tu entrenador te dice cómo va la pelea y te ofrece la mejor recuperación (cutman, aire o hielo) y dos **planes estratégicos** de tipos distintos, elegidos según lo que pasó en el round y sin repetir el anterior. Hay 22 planes de 5 tipos, cada uno con su logo: **ataque** (presiónalo, suelta la derecha, gana con el jab, combinaciones de tres, ve por el nocaut, arranca con todo, cierra fuerte), **al cuerpo** (trabájalo abajo, busca el hígado, uppercuts en corto), **defensa** (contragolpea, guardia de hierro, cintura, mentón abajo), **juego de pies** (muévete, pégale desde el ángulo, entra y sal, córtale el ring) y **táctica** (atácale el ojo, fíntalo, cambia el ritmo, pelea con cabeza). En la carrera de promesa solo salen los planes de los golpes que ya sabes.
- **Presentación del anunciador** antes del primer round: «¡Señoras y señores!», cada esquina con su país, categoría y récord (el real de cada leyenda o el tuyo en la carrera de promesa), el cara a cara con las instrucciones del réferi y la campana. ENTER la salta.
- **Peleas históricas**: 13 noches reales entre las leyendas del juego (Rumble in the Jungle, Thrilla in Manila, «No más», Morales-Pacquiao, Márquez-Pacquiao IV, Canelo-GGG…), con su historia, un consejo y un objetivo: repetir lo que pasó (ganar por KO, derribarlo, no caer…) o reescribir la historia. Algunas tienen condiciones especiales, como el calor de Manila. Completar 5 da un logro.
- **Categorías de peso** (gallo, pluma, ligero, welter, mediano, semicompleto y completo): cada leyenda está en la categoría donde hizo historia y la de tus boxeadores se calcula con su estatura y complexión (el editor muestra el peso aproximado). Si pelean de distinto peso, el más pesado pega más fuerte y aguanta más (hasta 3 categorías de diferencia). Al elegir rival, **F** muestra solo los de tu peso. En la carrera de promesa, tu división y el campeón salen de tu categoría.
- **2 jugadores en el mismo teclado**: J1 con W A S D (F jab, G recto, R gancho, T uppercut, C/V al cuerpo, E esquiva, Q guardia, X amarre, B pivote, Z segundo aire) y J2 con las flechas y el teclado numérico (4 jab, 5 recto, 7 gancho, 8 uppercut, 1/2 al cuerpo, 6 esquiva, 0 guardia, 3 amarre, 9 pivote, punto segundo aire; en una laptop, los números de arriba). Funciona mejor en terminales con protocolo kitty (kitty, foot, WezTerm, Ghostty), que avisan cuando sueltas una tecla.
- **Pelea rápida**: 21 leyendas (Ali, Tyson, Chávez, Canelo, Mayweather, Pacquiao, Fury, Usyk, Márquez, Leonard, Durán, Hagler, Frazier, Foreman, Holyfield, Lewis, De La Hoya, Morales, Golovkin, Inoue y Salvador Sánchez) más los que crees; 3/6/12 rounds y 4 dificultades.
- **Crear boxeador**: nombre, apodo, país, estilo, estatura, alcance, complexión, 44 puntos para repartir en 5 atributos, piel, cabello, barba, bigote y los colores del short, los guantes, las botas y las calcetas, con vista previa en vivo. Tus boxeadores aparecen en todos los modos.
- **Torneo de 8**: eliminación directa (cuartos a 3 rounds, semifinal a 4 y final a 6); las demás peleas del cuadro se simulan según el nivel de cada boxeador.
- **Carrera de PROMESA** (la más completa): creas a tu boxeador con un *talento* (pegador nato, manos rápidas, mentón de hierro, pulmón de acero o escurridizo) y empiezas a los 19 años, con todo por aprender. Cada acción es una semana:
  - **Gimnasio** ◆: el **costal de verdad**, con tu entrenador al lado cantándote combinaciones de lo que ya sabes (cada vez más largas y con menos tiempo mientras sostengas la racha), o sparring en el ring (esquivas, contras y lo haces fallar); jugando tú o simulando la semana (rinde menos);
  - **Aprender golpes** (minijuego): solo sabes jab, recto y jab al cuerpo. El gancho, el uppercut, los golpes al cuerpo, la esquiva y el juego de pies te los enseña tu entrenador en el costal (o con las manoplas) como una secuencia de pasos: teclas sueltas, **dos teclas juntas** (A+L), **ráfagas** (×3), golpes **al ritmo** del costal (♪) y **reflejos** cuando te tira la manopla (¡YA!). Tres fases: *mira y copia* (te dice cada tecla), *de memoria* (ya no te las dice) y *contra el reloj*. Solo cuentan las repeticiones limpias; un error reinicia la secuencia y varios seguidos te regresan de fase. Cada golpe pide 2 lecciones como mínimo (simulada, la semana apenas cuenta 1 repetición) y el entrenador da **máximo 3 lecciones entre pelea y pelea**: lo nuevo se aprende conforme avanza tu carrera. Un mejor entrenador da más margen. Cada golpe tiene su **técnica** (0-5), que da más daño y gasta menos aire;
  - correr, pesas, descansar, prensa y redes (fama y patrocinios) o trabajar medio tiempo;
  - **fatiga, ánimo y lesiones**: llegar agotado o desanimado a la pelea te quita atributos ese día;
  - **ofertas del promotor** (cómoda, pareja o de riesgo), **conferencia de prensa** antes de cada pelea (respetuoso, confiado o provocador), **eventos con decisiones** (fiestas, patrocinadores, lesiones, la familia, peleas de reemplazo, dar el peso…);
  - **ranking vivo** de tu división (los 24 rivales también pelean entre ellos), título regional, **título mundial contra una leyenda**, defensas y **superpeleas** contra otras leyendas;
  - **dinero y equipo de trabajo** (entrenador, preparador físico, médico), **edad** (después de los 32 los años pesan) y **retiro** con tu legado y el Salón de la Fama.
- **Carrera de LEYENDA**: escalera de 8 rivales hasta el título; después vienen las defensas contra retadores. Si pierdes el título, te toca la revancha. Cada victoria da puntos de campamento (KO = 2) para subir atributos, y el historial guarda todas las peleas.
- **Entrenamiento**: costal, sparring defensivo o sparring activo (teclas 1/2/3), con el alcance de cada golpe, la ventana de contragolpe, el último golpe y el daño de los últimos 10 s.
- **Reglas**:
  - golpes bajos, pegar en el break y amarrar demasiado son falta (advertencia → −1 → −1 → descalificación);
  - los cortes en la ceja sangran y tapan la vista;
  - el médico para la pelea por un corte o un ojo cerrado;
  - si un cabezazo accidental obliga a parar antes del 4.º round es empate técnico; desde el 4.º, decisión técnica.
- **Segundo aire**: una vez por pelea, con la salud por debajo de 25.
- **Narrador**, público que se levanta con los derribos y las rachas, **tarjetas round por round** al final (tecla T) y **estadísticas globales** en el menú.
- **Sonido**: campana, golpes, la lona y el público. Los efectos se generan con Python la primera vez y suenan con `paplay`, `pw-play` o `aplay`; si no hay ninguno, la campana usa el pitido de la terminal.
- **25 logros** (KO en el primer round, ganar sin ir a la lona, remontar con el segundo aire, campeón, torneo…) con aviso en pantalla.
- **Repeticiones**: los KO se pueden guardar y volver a ver desde el menú.

## Estructura

```
boxing.py              lanzador
build_pyz.py           empaqueta todo en dist/leyendas_del_ring.pyz
tools/prueba_humo.py   recorre todos los modos y pantallas sin terminal
tools/equilibrio.py    peleas CPU vs CPU en paralelo y reporte de equilibrio por leyenda y estilo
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
  planes.py            los planes de la esquina: tipos, logos, cuándo conviene cada uno y sus efectos
  select_scene.py career.py menu.py options.py   pantallas
  editor.py            crear y editar boxeadores (y crear tu promesa)
  promesa.py           carrera de promesa: semanas, gimnasio, golpes, ranking, ofertas, prensa, eventos, retiro
  promesa_scene.py     pantalla de la carrera de promesa
  costal.py            el costal con tu entrenador: lecciones (minijuego) y combinaciones
  historicas.py        peleas históricas: escenarios, objetivos y su pantalla
  enciclopedia.py      fichas de las leyendas con datos reales
  analista.py          el analista: consejos técnicos durante la pelea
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
