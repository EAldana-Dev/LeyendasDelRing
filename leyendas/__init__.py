"""
LEYENDAS DEL RING  -  boxeo en la terminal
==========================================
Un juego de Salchicharito.

Pelea de box 2.5D con gráficos de "pixel art" en la terminal (medios bloques
a color), rounds con reloj, jueces, derribos con cuenta de protección,
cansancio (aire), estadísticas de golpes conectados y boxeadores reales.

Ejecuta:   python3 boxing.py          (terminal grande: 160x48 o más se ve mejor)
           python3 boxing.py --demo   (CPU vs CPU)

Controles en pelea
------------------
  A / D  o  ← / →   moverse a la izquierda / derecha
  W / S  o  ↑ / ↓   moverse por el ring (hacia el fondo / hacia el frente)
                    Los boxeadores giran en 3D: se ven de perfil, de frente y
                    de espaldas. Siempre te volteas hacia el rival, pero con
                    velocidad limitada: si te pivotea, quedas de costado.
  Q / E             pivote / pivote dinámico: giras ALREDEDOR del rival
                    (W/A/S/D eligen el lado) para zafarte y abrir ángulo
  F / R / C         finta / entrada / salida
  J  jab            K  recto            L  gancho
  I  uppercut       U  gancho al cuerpo O  esquiva (slip) -> abre contragolpe
  ESPACIO           guardia alta (se mantiene presionada en terminales con
                    protocolo de teclado kitty: Ghostty, Kitty, WezTerm, Foot,
                    Alacritty...; en las demás, la guardia se alterna)
  P / ESC           pausa

Además
------
  · Modo CARRERA: vence a 8 leyendas en escalera (se guarda en
    ~/.local/share/leyendas_del_ring/carrera.json).
  · Entre rounds tu entrenador te habla y eliges qué hacer (20 s para decidir).
  · Siluetas de daño tipo semáforo (cabeza, ojos, cuerpo). Un ojo cerrado no
    ve venir los golpes de ese lado; si llega al rojo, el médico para la pelea.
  · Réferi en el ring (separa los amarres y cuenta), cuerdas que castigan y una
    CPU que aprende tus patrones. Repetición en cámara lenta de los KO.

Variables de entorno: BOXEO_COLOR=256 (forzar 256 colores),
                      BOXEO_NO_KITTY=1 (no usar protocolo de teclado kitty)
"""

__version__ = "2.0"
