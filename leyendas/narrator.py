"""El narrador: comenta la pelea con frases cortas según lo que pasa en el ring.

Usa su propio generador aleatorio para no alterar el resultado de la pelea.
Marcadores en las frases: {a} quien hace la acción, {d} quien la recibe,
{p} el golpe, {r} el round, {n} un número.
"""

import random

PHRASES = {
    'round_start': ["¡Arranca el round {r}!", "Round {r}, ¡a ver qué traen!", "Suena la campana: round {r}.",
                    "Round {r}. Los dos salen al centro del ring."],
    'round_first': ["¡Buenas noches, damas y caballeros! {a} contra {d}, ¡esto empieza!",
                    "¡Arranca la pelea estelar! {a} frente a {d}.",
                    "¡Primer round! Se estudian {a} y {d}..."],
    'last10': ["¡Últimos diez segundos del round!", "¡Se acaba el round, hay que cerrar fuerte!",
               "¡Diez segundos! Los jueces están mirando..."],
    'round_end': ["¡Campana! Termina el round {r}.", "Se acaba el round {r}. ¿Para quién fue?",
                  "Fin del round {r}, a sus esquinas."],
    'big': ["¡Qué {p} de {a}!", "¡{p} limpio de {a}! Eso dolió.", "¡Tremendo {p}! {d} lo sintió.",
            "¡Conecta {a} con un {p} durísimo!", "¡Uf! ¡Qué manera de pegar de {a}!"],
    'combo': ["¡Combinación de {n} golpes de {a}!", "¡{a} suelta las manos: {n} golpes seguidos!",
              "¡Ráfaga de {a}! {d} no encuentra la salida.", "¡{n} al hilo! ¡{a} está encendido!"],
    'counter': ["¡Contragolpe de {a}! Lo esperó y lo castigó.", "¡Qué lectura de {a}! Contra perfecta.",
                "¡{d} tiró y {a} le respondió primero!"],
    'liver': ["¡Al hígado! {d} se dobla de dolor.", "¡Gancho al hígado de {a}! Eso quita el aire.",
              "¡Ahí, en el hígado! {d} hace gestos de dolor."],
    'body': ["{a} trabaja abajo, paciente.", "Golpe al cuerpo de {a}: eso se cobra en los últimos rounds.",
             "{a} castiga la zona baja... inteligente."],
    'kd': ["¡{d} A LA LONA! ¡Qué golpe de {a}!", "¡DERRIBO! ¡{d} se va al piso!",
           "¡Lo mandó a la lona! ¡{a} lo tumbó!", "¡ABAJO {d}! ¡La gente está de pie!"],
    'kd2': ["¡Otra vez abajo {d}! Esto se puede acabar...", "¡Segundo derribo! {d} está en serios problemas."],
    'rise': ["¡Se levanta {d}! ¡Qué corazón!", "¡{d} se pone de pie! Esto sigue.",
             "{d} se levanta... pero las piernas no responden igual."],
    'ko': ["¡SE ACABÓ! ¡{a} GANA POR NOCAUT!", "¡NOCAUT! ¡{d} no se levanta! ¡Victoria de {a}!",
           "¡KO espectacular de {a}! ¡Qué noche!"],
    'tko': ["¡Se detiene la pelea! ¡{a} gana por nocaut técnico!", "¡El réferi lo para! TKO para {a}."],
    'hurt': ["¡{d} está lastimado!", "¡Cuidado, {d} está tocado!", "¡{d} se tambalea!",
             "¡{d} está en problemas, {a} lo huele!"],
    'tired': ["{a} está fundido, se le ve sin aire.", "Las manos de {a} ya pesan... está cansado.",
              "{a} respira por la boca: está agotado."],
    'eye': ["¡Se le está cerrando el ojo a {d}!", "El ojo de {d} se ve muy mal...",
            "¡Esa hinchazón de {d} preocupa a su esquina!"],
    'cut': ["¡Corte en la ceja de {d}! Hay sangre.", "¡Le abrió la ceja a {d}!",
            "¡Sangra {d}! Su cutman va a tener trabajo."],
    'blood': ["La sangre le baja a {d} por la cara...", "{d} sangra mucho, el réferi lo mira de cerca."],
    'headbutt': ["¡Choque de cabezas! Accidental, dice el réferi.", "¡Cabezazo accidental! El réferi detiene la acción."],
    'doctor': ["¡El médico revisa a {d}!... ¡No puede seguir!", "El médico detiene la pelea. {d} no ve nada."],
    'clinch': ["{a} amarra para respirar.", "{a} se abraza a {d}: está buscando aire.",
               "Amarre de {a}. El réferi se acerca."],
    'clinch_miss': ["{a} quiso amarrar y {d} se le escapó.", "¡{d} no se deja amarrar!"],
    'low': ["¡Golpe bajo de {a}! {d} se dobla.", "¡Abajo del cinturón! El réferi para la pelea."],
    'break_foul': ["¡{a} pegó en el break! Eso no se hace.", "¡Golpe después del break! El réferi está molesto."],
    'hold': ["{a} amarra demasiado. El réferi ya se cansó.", "Otra vez amarra {a}... eso se castiga."],
    'warning': ["Advertencia para {a}.", "El réferi le llama la atención a {a}."],
    'deduct': ["¡Le quitan un punto a {a}!", "¡Punto menos para {a}! Eso puede costar la pelea."],
    'dq': ["¡DESCALIFICADO {a}! Se acabó la pelea por faltas.", "¡El réferi descalifica a {a}!"],
    'wind': ["¡{a} saca fuerzas de donde no hay! ¡Segundo aire!", "¡Qué corazón de {a}! ¡Revive en el ring!",
             "¡{a} se viene arriba! ¡La gente lo empuja!"],
    'ropes': ["{d} está contra las cuerdas...", "{a} lo encierra en la esquina.",
              "{d} atrapado en las cuerdas, ¡tiene que salir!"],
    'slip': ["¡Qué cintura de {a}!", "¡{a} lo esquiva por milímetros!", "{a} mueve la cabeza: ni lo tocó."],
    'angle': ["¡{a} le sacó el ángulo y conectó!", "¡Qué juego de pies de {a}! Le pegó desde el costado."],
    'feint': ["¡{d} mordió la finta!", "¡Finta de {a} y {d} se la creyó!"],
    'decision': ["¡Vamos a las tarjetas!", "Llegamos a la decisión de los jueces..."],
    'win_dec': ["¡Gana {a} por {n}!", "¡{a} se lleva la pelea por {n}!"],
    'draw': ["¡Empate! Nadie se va contento.", "Los jueces no se ponen de acuerdo: ¡empate!"],
    'tech': ["El médico para la pelea por el corte del cabezazo: vamos a las tarjetas."],
    'tech_draw': ["Pelea detenida por un corte accidental antes del cuarto round: empate técnico."],
}

# prioridad de cada evento: una frase importante interrumpe a una menor
PRIORITY = {'kd': 3, 'kd2': 3, 'ko': 4, 'tko': 4, 'dq': 4, 'doctor': 4, 'rise': 3, 'wind': 3, 'low': 3,
            'break_foul': 3, 'headbutt': 3, 'cut': 3, 'deduct': 3, 'warning': 2, 'hold': 2, 'round_end': 2,
            'round_start': 2, 'round_first': 2, 'last10': 2, 'hurt': 2, 'decision': 3, 'win_dec': 4,
            'draw': 4, 'tech': 4, 'tech_draw': 4, 'combo': 2, 'counter': 2, 'eye': 2}


class Narrator:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.rnd = random.Random()
        self.line = ''
        self.t = 0.0           # cuánto le queda en pantalla a la frase actual
        self.prio = 0
        self.cool = 0.0        # silencio mínimo entre frases normales
        self.last = {}

    def say(self, event, **kw):
        if not self.enabled or event not in PHRASES:
            return
        pr = PRIORITY.get(event, 1)
        if self.t > 0 and pr < self.prio:
            return
        if self.cool > 0 and pr < 2:
            return
        opts = PHRASES[event]
        if len(opts) > 1:
            opts = [o for o in opts if o != self.last.get(event)] or opts
        tpl = self.rnd.choice(opts)
        self.last[event] = tpl
        try:
            self.line = tpl.format(**{k: kw.get(k, '') for k in ('a', 'd', 'p', 'r', 'n')})
        except (KeyError, IndexError):
            self.line = tpl
        self.t = 3.2 + 0.03 * len(self.line)
        self.prio = pr
        self.cool = 3.0 if pr < 2 else 1.6

    def chance(self, p):
        return self.rnd.random() < p

    def update(self, dt):
        self.t = max(0.0, self.t - dt)
        self.cool = max(0.0, self.cool - dt)
        if self.t <= 0:
            self.prio = 0
