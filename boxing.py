import curses
import random
import time

TICK_RATE = 1 / 30
MIN_WIDTH = 62
MIN_HEIGHT = 21

MOVES = {
    "LEFT_HOOK": {
        "banner": "<< LEFT HOOK <<",
        "windup": 0.68,
        "damage": 16,
        "evade": {"SLIP_RIGHT", "DUCK"},
        "punish": {"SLIP_LEFT"},
    },
    "RIGHT_HOOK": {
        "banner": ">> RIGHT HOOK >>",
        "windup": 0.68,
        "damage": 16,
        "evade": {"SLIP_LEFT", "DUCK"},
        "punish": {"SLIP_RIGHT"},
    },
    "UPPERCUT": {
        "banner": "^^ UPPERCUT ^^",
        "windup": 0.62,
        "damage": 18,
        "evade": {"SLIP_LEFT", "SLIP_RIGHT"},
        "punish": {"DUCK"},
    },
}


def make_bar(current, maximum, length=18):
    ratio = max(0.0, min(1.0, current / maximum)) if maximum > 0 else 0.0
    filled = int(round(ratio * length))
    return "#" * filled + "-" * (length - filled)


class BoxingGame:
    def __init__(self):
        self.round = 1
        self.wins = 0
        self.player_hp = 100
        self.player_max_hp = 100
        self.player_stamina = 100.0
        self.player_max_stamina = 100.0
        self.combo = 0
        self.max_combo = 0
        self.reset_round(reset_all=True)

    def reset_round(self, reset_all=False):
        if reset_all:
            self.round = 1
            self.wins = 0
            self.player_hp = self.player_max_hp
            self.max_combo = 0
        else:
            self.player_hp = min(self.player_max_hp, self.player_hp + 35)

        self.player_stamina = self.player_max_stamina
        self.player_state = "IDLE"
        self.player_timer = 0.0
        self.combo = 0

        self.rival_max_hp = 90 + (self.round - 1) * 25
        self.rival_hp = self.rival_max_hp
        self.rival_state = "IDLE"
        self.rival_move = None
        self.rival_timer = 1.0
        self.pending_after_strike = "IDLE"
        self.stun_hits = 0

        self.flash_timer = 0.0
        self.rival_flash_timer = 0.0
        self.last_event = "ROUND START"
        self.phase = "FIGHTING"

    def speed_factor(self):
        return max(0.55, 1.0 - (self.round - 1) * 0.08)

    def is_rival_open(self):
        return self.rival_state == "STUNNED" or (
            self.rival_state == "STRIKE" and self.pending_after_strike == "STUNNED"
        )

    def handle_key(self, key):
        if key == ord("q"):
            return False

        if self.phase == "GAME_OVER":
            if key == ord("r"):
                self.reset_round(reset_all=True)
            return True

        if self.phase == "ROUND_WIN":
            if key == ord("r"):
                self.round += 1
                self.reset_round(reset_all=False)
            return True

        can_defend = self.player_state in ("IDLE", "GUARD")
        can_punch = can_defend or (
            self.is_rival_open()
            and self.player_state in ("SLIP_LEFT", "SLIP_RIGHT", "DUCK")
        )

        if can_defend:
            if key in (ord("a"), curses.KEY_LEFT):
                self.try_defense("SLIP_LEFT", 0.42, 7.0)
            elif key in (ord("d"), curses.KEY_RIGHT):
                self.try_defense("SLIP_RIGHT", 0.42, 7.0)
            elif key in (ord("s"), curses.KEY_DOWN):
                self.try_defense("DUCK", 0.42, 7.0)
            elif key in (ord("w"), curses.KEY_UP):
                self.try_defense("GUARD", 0.40, 0.0)

        if can_punch:
            if key == ord("j"):
                self.try_attack("JAB", 0.18, 12.0, 6)
            elif key == ord("k"):
                self.try_attack("HOOK", 0.28, 22.0, 12)

        return True

    def try_defense(self, state, duration, stamina_cost):
        if self.player_stamina < stamina_cost:
            self.last_event = "LOW STAMINA"
            return
        self.player_stamina -= stamina_cost
        self.player_state = state
        self.player_timer = duration

    def try_attack(self, name, duration, stamina_cost, base_damage):
        if self.player_stamina < stamina_cost:
            self.last_event = "LOW STAMINA"
            return
        self.player_stamina -= stamina_cost
        self.player_state = name
        self.player_timer = duration

        if self.is_rival_open():
            if self.rival_state == "STRIKE":
                self.rival_state = "STUNNED"
                self.rival_timer = 1.15
                self.pending_after_strike = "IDLE"
                self.stun_hits = 0

            damage = base_damage * 2
            self.rival_hp = max(0, self.rival_hp - damage)
            self.stun_hits += 1
            self.combo += 1
            self.max_combo = max(self.max_combo, self.combo)
            self.rival_flash_timer = 0.12
            self.last_event = f"COUNTER {name}! -{damage}"

            if self.stun_hits >= 3 and self.rival_hp > 0:
                self.rival_state = "IDLE"
                self.rival_timer = 0.70 * self.speed_factor()
                self.rival_move = None
        elif self.rival_state == "RECOVERY":
            self.rival_hp = max(0, self.rival_hp - base_damage)
            self.combo += 1
            self.max_combo = max(self.max_combo, self.combo)
            self.rival_flash_timer = 0.10
            self.last_event = f"{name} HIT! -{base_damage}"
        elif self.rival_state == "WINDUP":
            damage = max(2, base_damage // 2)
            self.rival_hp = max(0, self.rival_hp - damage)
            self.rival_flash_timer = 0.08
            self.last_event = f"GRAZED -{damage} (CAREFUL!)"
        else:
            damage = 1 if name == "JAB" else 2
            self.rival_hp = max(0, self.rival_hp - damage)
            self.combo = 0
            self.last_event = "BLOCKED"

        if self.rival_hp <= 0:
            self.phase = "ROUND_WIN"
            self.wins += 1
            self.last_event = "KNOCKOUT!"

    def update(self, dt):
        self.flash_timer = max(0.0, self.flash_timer - dt)
        self.rival_flash_timer = max(0.0, self.rival_flash_timer - dt)

        if self.phase != "FIGHTING":
            return

        if self.player_state != "IDLE":
            self.player_timer -= dt
            if self.player_timer <= 0:
                self.player_state = "IDLE"
                self.player_timer = 0.0

        if self.player_state == "IDLE":
            self.player_stamina = min(
                self.player_max_stamina, self.player_stamina + 24.0 * dt
            )
        elif self.player_state == "GUARD":
            self.player_stamina = min(
                self.player_max_stamina, self.player_stamina + 10.0 * dt
            )

        self.rival_timer -= dt
        if self.rival_timer <= 0:
            self.advance_rival()

    def advance_rival(self):
        factor = self.speed_factor()

        if self.rival_state == "IDLE":
            self.rival_move = random.choice(list(MOVES.keys()))
            self.rival_state = "WINDUP"
            self.rival_timer = MOVES[self.rival_move]["windup"] * factor
            self.last_event = ""
        elif self.rival_state == "WINDUP":
            self.resolve_rival_strike()
            self.rival_state = "STRIKE"
            self.rival_timer = 0.22
        elif self.rival_state == "STRIKE":
            if self.pending_after_strike == "STUNNED":
                self.rival_state = "STUNNED"
                self.rival_timer = 1.20
                self.stun_hits = 0
            elif self.pending_after_strike == "RECOVERY":
                self.rival_state = "RECOVERY"
                self.rival_timer = 0.45
            else:
                self.rival_state = "IDLE"
                self.rival_timer = random.uniform(0.60, 1.25) * factor
                self.rival_move = None
            self.pending_after_strike = "IDLE"
        else:
            self.rival_state = "IDLE"
            self.rival_timer = random.uniform(0.60, 1.25) * factor
            self.rival_move = None

    def resolve_rival_strike(self):
        move = MOVES[self.rival_move]

        if self.player_state in move["evade"]:
            self.player_stamina = min(
                self.player_max_stamina, self.player_stamina + 12.0
            )
            self.pending_after_strike = "STUNNED"
            self.last_event = "CLEAN EVADE! COUNTER!"
        elif self.player_state == "GUARD":
            chip = max(2, int(move["damage"] * 0.25))
            self.player_hp = max(0, self.player_hp - chip)
            self.player_stamina = max(0.0, self.player_stamina - 10.0)
            self.combo = 0
            self.pending_after_strike = "RECOVERY"
            self.last_event = f"GUARDED (-{chip})"
        else:
            damage = move["damage"]
            if self.player_state in move["punish"]:
                damage = int(damage * 1.35)
                self.last_event = f"CAUGHT! -{damage}"
            else:
                self.last_event = f"HIT! -{damage}"
            self.player_hp = max(0, self.player_hp - damage)
            self.player_state = "HIT"
            self.player_timer = 0.26
            self.flash_timer = 0.18
            self.combo = 0
            self.pending_after_strike = "IDLE"

        if self.player_hp <= 0:
            self.phase = "GAME_OVER"
            self.last_event = "YOU WERE KO'D"

    def rival_art(self):
        if self.rival_state == "WINDUP":
            if self.rival_move == "LEFT_HOOK":
                return [
                    r"  [!]  (>_o)      ",
                    r" (@)----===@      ",
                    r"        / \       ",
                ]
            if self.rival_move == "RIGHT_HOOK":
                return [
                    r"       (o_<)  [!] ",
                    r"       @===----(@)",
                    r"        / \       ",
                ]
            return [
                r"       (o_o)      ",
                r"      @-(@)-@     ",
                r"        vvv       ",
            ]
        if self.rival_state == "STRIKE":
            if self.rival_move == "LEFT_HOOK":
                return [
                    r"       (>_<)      ",
                    r"        =====(@)  ",
                    r"        / \       ",
                ]
            if self.rival_move == "RIGHT_HOOK":
                return [
                    r"       (>_<)      ",
                    r"   (@)=====       ",
                    r"        / \       ",
                ]
            return [
                r"        (@)       ",
                r"       (>_<)      ",
                r"        / \       ",
            ]
        if self.rival_state == "STUNNED":
            return [
                r"       (x_x)      ",
                r"      @ /|\ @     ",
                r"        / \       ",
            ]
        if self.rival_state == "RECOVERY":
            return [
                r"       (-_-)      ",
                r"      @ /|\ @     ",
                r"        / \       ",
            ]
        return [
            r"       (o_o)      ",
            r"      @(===)@     ",
            r"        / \       ",
        ]

    def player_art(self):
        if self.player_state == "JAB":
            return (0, 0, [r"  (*)     ", r"   |   (O)", r"          "])
        if self.player_state == "HOOK":
            return (0, 0, [r"       (*)", r" (O)    / ", r"          "])
        if self.player_state == "GUARD":
            return (0, 0, [r"          ", r"   [###]  ", r"          "])
        if self.player_state == "SLIP_LEFT":
            return (0, -9, [r"          ", r" (O)  (O) ", r"          "])
        if self.player_state == "SLIP_RIGHT":
            return (0, 9, [r"          ", r" (O)  (O) ", r"          "])
        if self.player_state == "DUCK":
            return (1, 0, [r"          ", r" (o)  (o) ", r"   ___    "])
        if self.player_state == "HIT":
            return (1, 0, [r"          ", r"  \  X  / ", r"          "])
        return (0, 0, [r"          ", r" (O)  (O) ", r"          "])


def init_colors():
    if not curses.has_colors():
        return False
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_RED, -1)
    curses.init_pair(2, curses.COLOR_GREEN, -1)
    curses.init_pair(3, curses.COLOR_YELLOW, -1)
    curses.init_pair(4, curses.COLOR_CYAN, -1)
    return True


def color_attr(enabled, pair_id):
    return curses.color_pair(pair_id) if enabled else 0


def draw_text(screen, y, x, text, attr=0):
    height, width = screen.getmaxyx()
    if y < 0 or y >= height or x >= width:
        return
    if x < 0:
        text = text[-x:]
        x = 0
    max_len = width - x
    if y == height - 1:
        max_len -= 1
    if max_len <= 0:
        return
    screen.addstr(y, x, text[:max_len], attr)


def render(screen, game, has_colors):
    height, width = screen.getmaxyx()
    screen.erase()

    if width < MIN_WIDTH or height < MIN_HEIGHT:
        msg = f"Resize terminal to at least {MIN_WIDTH}x{MIN_HEIGHT}"
        draw_text(screen, height // 2, max(0, (width - len(msg)) // 2), msg)
        screen.refresh()
        return

    screen.border()
    center_x = width // 2

    red = color_attr(has_colors, 1)
    green = color_attr(has_colors, 2)
    yellow = color_attr(has_colors, 3)
    cyan = color_attr(has_colors, 4)

    header = f" ROUND {game.round} | KO: {game.wins} | COMBO: {game.combo} (MAX {game.max_combo}) "
    draw_text(
        screen, 0, max(2, center_x - len(header) // 2), header, cyan | curses.A_BOLD
    )

    rival_bar = f"RIVAL [{make_bar(game.rival_hp, game.rival_max_hp, 24)}] {game.rival_hp:3d}/{game.rival_max_hp:3d}"
    draw_text(
        screen,
        2,
        max(2, center_x - len(rival_bar) // 2),
        rival_bar,
        red if game.rival_hp < game.rival_max_hp * 0.3 else 0,
    )

    banner = ""
    banner_attr = 0
    if game.rival_state == "WINDUP" and game.rival_move:
        banner = MOVES[game.rival_move]["banner"]
        banner_attr = yellow | curses.A_BOLD
    elif game.rival_state == "STRIKE" and game.rival_move:
        banner = ">>> IMPACT <<<"
        banner_attr = red | curses.A_BOLD
    elif game.rival_state == "STUNNED":
        banner = "*** OPEN! COUNTER! ***"
        banner_attr = green | curses.A_BOLD
    elif game.rival_state == "RECOVERY":
        banner = "... recovering ..."
        banner_attr = cyan

    if banner:
        draw_text(screen, 4, center_x - len(banner) // 2, banner, banner_attr)

    rival_attr = 0
    if game.rival_flash_timer > 0:
        rival_attr = red | curses.A_BOLD
    elif game.rival_state == "STUNNED":
        rival_attr = green | curses.A_BOLD
    elif game.rival_state == "WINDUP":
        rival_attr = yellow

    art = game.rival_art()
    for idx, line in enumerate(art):
        draw_text(screen, 6 + idx, center_x - len(line) // 2, line, rival_attr)

    event_attr = cyan | curses.A_BOLD
    if (
        "COUNTER" in game.last_event
        or "CLEAN" in game.last_event
        or "KNOCKOUT" in game.last_event
    ):
        event_attr = green | curses.A_BOLD
    elif (
        "HIT!" in game.last_event
        or "CAUGHT" in game.last_event
        or "KO'D" in game.last_event
    ):
        event_attr = red | curses.A_BOLD
    elif "LOW" in game.last_event or "GRAZED" in game.last_event:
        event_attr = yellow
    if game.last_event:
        draw_text(
            screen,
            10,
            center_x - len(game.last_event) // 2,
            game.last_event,
            event_attr,
        )

    dy, dx, p_art = game.player_art()
    player_attr = red | curses.A_BOLD if game.flash_timer > 0 else cyan
    for idx, line in enumerate(p_art):
        draw_text(
            screen, 11 + dy + idx, center_x - len(line) // 2 + dx, line, player_attr
        )

    hp_bar = f"YOU   [{make_bar(game.player_hp, game.player_max_hp, 24)}] {game.player_hp:3d}/{game.player_max_hp:3d}"
    stm_bar = f"STM   [{make_bar(game.player_stamina, game.player_max_stamina, 24)}] {int(game.player_stamina):3d}/100"
    hp_attr = red if game.player_hp <= 30 else green
    draw_text(screen, 15, max(2, center_x - len(hp_bar) // 2), hp_bar, hp_attr)
    draw_text(screen, 16, max(2, center_x - len(stm_bar) // 2), stm_bar, yellow)

    if game.phase == "ROUND_WIN":
        prompt = "PRESS [R] FOR NEXT ROUND | [Q] QUIT"
        draw_text(
            screen, 18, center_x - len(prompt) // 2, prompt, green | curses.A_BOLD
        )
    elif game.phase == "GAME_OVER":
        prompt = "PRESS [R] TO REMATCH | [Q] QUIT"
        draw_text(screen, 18, center_x - len(prompt) // 2, prompt, red | curses.A_BOLD)
    else:
        controls = "A:SlipL S:Duck D:SlipR W:Guard | J:Jab K:Hook | Q:Quit"
        draw_text(screen, 18, center_x - len(controls) // 2, controls)

    screen.refresh()


def run(screen):
    curses.curs_set(0)
    screen.nodelay(True)
    screen.keypad(True)
    has_colors = init_colors()

    game = BoxingGame()
    last_time = time.monotonic()

    while True:
        frame_start = time.monotonic()
        dt = min(0.1, frame_start - last_time)
        last_time = frame_start

        while True:
            key = screen.getch()
            if key == -1:
                break
            if not game.handle_key(key):
                return

        game.update(dt)
        render(screen, game, has_colors)

        elapsed = time.monotonic() - frame_start
        remaining = TICK_RATE - elapsed
        if remaining > 0:
            time.sleep(remaining)


if __name__ == "__main__":
    curses.wrapper(run)
