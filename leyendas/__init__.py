"""
LEYENDAS DEL RING  -  boxeo en la terminal
==========================================
Un juego de Salchicharito.

Pelea de box 2.5D con gráficos de "pixel art" en la terminal (medios bloques
a color), rounds con reloj, jueces, derribos con cuenta de protección,
cansancio (aire), estadísticas de golpes conectados, 21 boxeadores reales
y los que tú crees.

Ejecuta:   python3 boxing.py          (terminal grande: 160x48 o más se ve mejor)
           python3 boxing.py --demo   (CPU vs CPU)
           python3 -m leyendas        (desde la carpeta leyendas_del_ring)

Controles en pelea (por defecto; se cambian en OPCIONES)
--------------------------------------------------------
  A / D  o  ← / →   moverse a la izquierda / derecha
  W / S  o  ↑ / ↓   moverse por el ring (hacia el fondo / hacia el frente)
  Q / E             pivote / pivote dinámico alrededor del rival
  F / R / C         finta / entrada / salida
  J  jab            K  recto            L  gancho          I  uppercut
  U  gancho al cuerpo   M  jab al cuerpo   ,  recto al cuerpo   .  uppercut al cuerpo
  O  esquiva (slip) -> abre contragolpe
  G  amarre (respiras hasta el break; más de 2 por round es falta)
  H  segundo aire (una vez por pelea, con la salud muy baja)
  ESPACIO           guardia alta (se mantiene presionada en terminales con
                    protocolo de teclado kitty; en las demás, se alterna)
  P / ESC           pausa

Además
------
  · Modo CARRERA: 8 leyendas en escalera, defensas del título, revanchas,
    campamento de entrenamiento e historial.
  · ENTRENAMIENTO con costal o sparring, alcance de cada golpe y ventana de contra.
  · Faltas (golpe bajo, pegar en el break, amarrar demasiado): advertencia,
    punto menos y descalificación. Cortes, sangrado y choques de cabeza.
  · TORNEO DE 8 por eliminación directa (cuartos, semifinal y final).
  · CREAR BOXEADOR: nombre, estilo, cuerpo, atributos y colores.
  · Narrador, público que reacciona, sonido, tarjetas de los jueces round
    por round, estadísticas globales y 18 logros.
  · REPETICIONES: al terminar por KO, V la vuelve a mostrar y G la guarda.

Archivos:  ~/.config/leyendas_del_ring/config.json        (opciones y teclas)
           ~/.local/share/leyendas_del_ring/carrera.json  (carrera)
           ~/.local/share/leyendas_del_ring/estadisticas.json  (con los logros)
           ~/.local/share/leyendas_del_ring/boxeadores.json    (tus boxeadores)
           ~/.local/share/leyendas_del_ring/repeticiones/      (repeticiones)
           ~/.cache/leyendas_del_ring/sonidos/                 (se generan solos)

Variables de entorno: BOXEO_COLOR=256 (forzar 256 colores),
                      BOXEO_NO_KITTY=1 (no usar protocolo de teclado kitty)
"""

__version__ = "2.1"
