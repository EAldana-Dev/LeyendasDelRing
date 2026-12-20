"""Logros: se desbloquean al terminar peleas, en la carrera y en el torneo.

Se guardan dentro de estadisticas.json, en 'logros': {id: fecha}.
"""

import time

# (id, nombre, cómo se consigue)
ACHIEVEMENTS = [
    ('primera', "Primera sangre", "Gana tu primera pelea"),
    ('fulminante', "Fulminante", "Gana por KO o TKO en el primer round"),
    ('intocable', "Intocable", "Gana sin ir a la lona y sin cortes"),
    ('lona_gloria', "De la lona a la gloria", "Gana después de caer dos veces o más"),
    ('segundo_aire', "Segundo aire", "Gana una pelea en la que usaste el segundo aire"),
    ('tres_kd', "Tres a la lona", "Gana por TKO de tres derribos"),
    ('francotirador', "Francotirador", "Conecta el 50% o más con al menos 80 golpes lanzados"),
    ('al_cuerpo', "Mata el cuerpo", "KO o TKO con más daño al cuerpo que a la cabeza"),
    ('caballero', "Caballero del ring", "Gana a 10 rounds o más sin cometer faltas"),
    ('sangre_fria', "Sangre fría", "Gana mientras te sangra un corte"),
    ('leyenda', "Leyenda contra leyenda", "Gana en dificultad Leyenda"),
    ('creador', "A mi imagen", "Gana con un boxeador creado por ti"),
    ('campeon', "Campeón del mundo", "Conquista el título en la carrera"),
    ('reinado', "Reinado", "Defiende el título 3 veces"),
    ('torneo', "Rey del torneo", "Gana un torneo de 8"),
    ('veterano', "Veterano", "Pelea 25 veces"),
    ('coleccion', "Coleccionista", "Pelea con 10 boxeadores distintos"),
    ('gimnasio', "Rata de gimnasio", "Entrena 30 minutos en total"),
    ('debut', "Debut soñado", "Gana tu primera pelea como promesa"),
    ('invicto', "Invicto", "Llega a 10-0 como promesa"),
    ('maestro', "Maestro del oficio", "Aprende todos los golpes y movimientos como promesa"),
    ('promesa_campeon', "De la nada a la cima", "Conquista el título mundial empezando como promesa"),
    ('salon_fama', "Salón de la Fama", "Retírate con un legado de Salón de la Fama"),
    ('historia', "Reescribe la historia", "Completa 5 peleas históricas"),
    ('panteon', "Panteón", "Vence a las 21 leyendas (enciclopedia completa)"),
]
NAMES = {a: n for a, n, _ in ACHIEVEMENTS}
PENDING = []        # logros recién conseguidos que la app todavía no anunció


def unlock(st, ids):
    """Marca los logros en el diccionario de estadísticas. Devuelve los nombres de los nuevos."""
    got = st.setdefault('logros', {})
    new = []
    for i in ids:
        if i in NAMES and i not in got:
            got[i] = time.strftime('%Y-%m-%d')
            new.append(NAMES[i])
    PENDING.extend(new)
    return new


def match_achievements(m, st):
    """Logros que se ganan con la pelea m (rápida, carrera o torneo). st ya incluye esta pelea."""
    res = m.result
    p, c = m.p, m.c
    ids = []
    if st['peleas'] >= 25:
        ids.append('veterano')
    if len(st['boxeadores']) >= 10:
        ids.append('coleccion')
    if p.ts['thrown'] >= 80 and p.ts['landed'] >= 0.5 * p.ts['thrown']:
        ids.append('francotirador')
    from .data import LEGEND_RECORDS
    if len(st.get('vencidos', {})) >= len(LEGEND_RECORDS):
        ids.append('panteon')
    if res['winner'] is not p:
        return ids
    method = res['method']
    stop = method.startswith(('KO', 'TKO'))
    ids.append('primera')
    if stop and res['round'] == 1:
        ids.append('fulminante')
    if p.kd_total == 0 and max(p.cut) <= 0:
        ids.append('intocable')
    if p.kd_total >= 2:
        ids.append('lona_gloria')
    if p.sw_used:
        ids.append('segundo_aire')
    if method.startswith('TKO (3'):
        ids.append('tres_kd')
    if stop and c.body_dmg > c.face_dmg:
        ids.append('al_cuerpo')
    if m.rounds >= 10 and p.fouls == 0:
        ids.append('caballero')
    if any(p.bleeding):
        ids.append('sangre_fria')
    if m.diff_name == 'Leyenda':
        ids.append('leyenda')
    if getattr(p.prof, 'custom', False):
        ids.append('creador')
    return ids


def achievement_rows(st):
    """(nombre, descripción, fecha o None) de todos los logros, en orden."""
    got = st.get('logros', {})
    return [(n, d, got.get(i)) for i, n, d in ACHIEVEMENTS]
