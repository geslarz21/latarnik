import asyncio
import math
import random
from collections import deque

import pygame

TILE, COLS, ROWS, HUD = 40, 20, 14, 40
WIDTH, HEIGHT = COLS * TILE, ROWS * TILE + HUD
FPS = 60

START_FUEL, MAX_FUEL = 90, 100
STEP_COST, LIGHT_COST, CAN_VALUE = 1, 6, 25
NIGHT_TIME = 150     
FOG_PERIOD = 20    
ROCK_COUNT = 45
MOVE_DELAY = 140    

NAMES = ["Zatoka Mew", "Czarne Skały", "Przylądek Wdów",
         "Stara Przystań", "Piaszczysta Łacha"]
MIN_GAP = 5           
START = (9, 7)
LAND = {
    (x, y) for x in range(COLS) for y in range(ROWS)
    if ((x - 9.5) / 9.5) ** 2 + ((y - 6.5) / 6.5) ** 2 <= 1
}
MOVES = {
    pygame.K_UP: (0, -1), pygame.K_w: (0, -1),
    pygame.K_DOWN: (0, 1), pygame.K_s: (0, 1),
    pygame.K_LEFT: (-1, 0), pygame.K_a: (-1, 0),
    pygame.K_RIGHT: (1, 0), pygame.K_d: (1, 0),
}


def center(tile):
    return (tile[0] * TILE + TILE // 2, tile[1] * TILE + TILE // 2 + HUD)


def reachable(start, rocks):
    """BFS: wszystkie pola, do których da się dojść z pola start."""
    seen, queue = {start}, deque([start])
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (x + dx, y + dy)
            if nxt in LAND and nxt not in rocks and nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def make_lanterns():
    """Losuje latarnie na brzegu wyspy, z dala od siebie i od startu."""
    coast = [
        (x, y) for x, y in sorted(LAND)
        if any(n not in LAND for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    ]
    while True:
        random.shuffle(coast)
        chosen = []
        for pos in coast:
            if all(abs(pos[0] - o[0]) + abs(pos[1] - o[1]) >= MIN_GAP for o in chosen + [START]):
                chosen.append(pos)
                if len(chosen) == len(NAMES):
                    return dict(zip(chosen, random.sample(NAMES, len(NAMES))))


def make_rocks(player, important):
    """Losuje głazy tak, by każdy ważny punkt pozostał osiągalny."""
    near = {(player[0] + dx, player[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    free = sorted(LAND - near - set(important))
    while True:
        rocks = set(random.sample(free, ROCK_COUNT))
        if set(important) <= reachable(player, rocks):
            return rocks


class Game:
    def __init__(self):
        self.player = START
        self.fuel = START_FUEL
        self.time_left = NIGHT_TIME
        self.fog_timer = FOG_PERIOD
        self.lit = set()
        self.lanterns = make_lanterns()
        free = sorted(LAND - set(self.lanterns) - {START})
        self.cans = set(random.sample(free, 3))
        self.rocks = make_rocks(START, self.important())
        self.state = "start"
        self.message = ""
        self.message_time = 0
        self.move_wait = 0

    def important(self):
        return set(self.lanterns) | self.cans

    def say(self, text):
        self.message, self.message_time = text, 3.5

    def move(self, dx, dy):
        nxt = (self.player[0] + dx, self.player[1] + dy)
        if nxt not in LAND or nxt in self.rocks:
            return
        self.player = nxt
        self.fuel -= STEP_COST
        if nxt in self.cans:
            self.cans.remove(nxt)
            self.fuel = min(MAX_FUEL, self.fuel + CAN_VALUE)
            self.say(f"Znalazłeś kanister: +{CAN_VALUE} paliwa")

    def light(self):
        name = self.lanterns.get(self.player)
        if not name or self.player in self.lit:
            return
        if self.fuel < LIGHT_COST:
            self.say("Za mało paliwa, by zapalić latarnię")
            return
        self.fuel -= LIGHT_COST
        self.lit.add(self.player)
        self.say(f"{name}: wybrzeże jest bezpieczne")
        if len(self.lit) == len(self.lanterns):
            self.state = "win"

    def update(self, dt):
        if self.state != "play":
            return
        self.time_left -= dt
        self.fog_timer -= dt
        self.message_time -= dt
        self.move_wait -= dt * 1000

        keys = pygame.key.get_pressed()
        for key, (dx, dy) in MOVES.items():
            if keys[key] and self.move_wait <= 0:
                self.move(dx, dy)
                self.move_wait = MOVE_DELAY

        if self.fog_timer <= 0:
            self.fog_timer = FOG_PERIOD
            self.rocks = make_rocks(self.player, self.important())
            self.say("Mgła przesunęła ścieżki...")

        if self.time_left <= 0:
            self.state = "dawn"
        elif self.fuel <= 0:
            self.state = "dark"


def draw_world(screen, game, t):
    screen.fill((12, 28, 48))
    for x, y in LAND:
        shade = (48, 66, 52) if (x + y) % 2 else (52, 71, 55)
        pygame.draw.rect(screen, shade, (x * TILE, y * TILE + HUD, TILE, TILE))
    for rock in game.rocks:
        cx, cy = center(rock)
        pygame.draw.circle(screen, (92, 96, 104), (cx, cy + 2), 16)
        pygame.draw.circle(screen, (120, 124, 132), (cx - 4, cy - 3), 8)
    for can in game.cans:
        cx, cy = center(can)
        pygame.draw.rect(screen, (190, 70, 55), (cx - 9, cy - 10, 18, 22), border_radius=3)
        pygame.draw.rect(screen, (230, 200, 160), (cx - 5, cy - 15, 8, 5))


def draw_fog(screen, game, fog, t):
    fog.fill((150, 162, 176, 238))
    flicker = math.sin(t * 7) * 3
    radius = 70 + game.fuel * 0.6 + flicker
    for i in range(8):
        pygame.draw.circle(fog, (150, 162, 176, 210 - i * 30),
                           center(game.player), int(radius - i * 9))
    for pos in game.lit:
        for i in range(6):
            pygame.draw.circle(fog, (255, 214, 130, 180 - i * 36),
                               center(pos), int(95 - i * 10 + flicker))
    screen.blit(fog, (0, 0))


def draw_lanterns(screen, game, font):
    """Rysowane nad mgłą, żeby latarnik wiedział, dokąd iść."""
    for pos, name in game.lanterns.items():
        cx, cy = center(pos)
        lit = pos in game.lit
        pygame.draw.polygon(screen, (60, 52, 58),
                            [(cx - 11, cy + 16), (cx - 6, cy - 8), (cx + 6, cy - 8), (cx + 11, cy + 16)])
        pygame.draw.circle(screen, (255, 220, 110) if lit else (80, 90, 105), (cx, cy - 12), 7)
        if pos == game.player:
            label = font.render(name if lit else f"{name} [SPACJA]", True, (255, 255, 255), (20, 24, 36))
            area = pygame.Rect(0, HUD, WIDTH, HEIGHT - HUD)
            screen.blit(label, label.get_rect(center=(cx, cy - 32)).clamp(area))


def draw_player(screen, game):
    cx, cy = center(game.player)
    pygame.draw.rect(screen, (35, 55, 90), (cx - 7, cy - 4, 14, 18), border_radius=4)
    pygame.draw.circle(screen, (235, 195, 160), (cx, cy - 9), 6)
    pygame.draw.circle(screen, (255, 200, 80), (cx + 11, cy + 4), 4)


def draw_hud(screen, game, font):
    pygame.draw.rect(screen, (16, 20, 30), (0, 0, WIDTH, HUD))
    screen.blit(font.render("Paliwo", True, (230, 230, 230)), (12, 12))
    pygame.draw.rect(screen, (60, 60, 70), (80, 12, 200, 16))
    color = (230, 170, 60) if game.fuel > 20 else (210, 70, 60)
    pygame.draw.rect(screen, color, (80, 12, max(0, game.fuel) * 2, 16))
    secs = max(0, math.ceil(game.time_left))
    info = f"{max(0, game.fuel)}    Latarnie: {len(game.lit)}/{len(game.lanterns)}    Do świtu: {secs // 60}:{secs % 60:02d}"
    screen.blit(font.render(info, True, (230, 230, 230)), (292, 12))
    if game.message_time > 0:
        text = font.render(game.message, True, (255, 235, 190), (20, 24, 36))
        screen.blit(text, text.get_rect(center=(WIDTH // 2, HEIGHT - 20)))


def draw_overlay(screen, game, font, big):
    screens = {
        "start": ("Latarnik na końcu świata",
                  ["Zapal wszystkie latarnie przed świtem.",
                   "Każdy krok i każde zapalenie kosztują paliwo.",
                   "WASD / strzałki: ruch    SPACJA: zapal",
                   "ENTER: rozpocznij dyżur"]),
        "win": ("Wybrzeże śpi spokojnie", ["Wszystkie latarnie płoną.", "R: kolejna noc"]),
        "dawn": ("Nadszedł świt", ["Nie zdążyłeś przed końcem nocy.", "R: spróbuj ponownie"]),
        "dark": ("Lampa zgasła", ["Zabrakło paliwa.", "R: spróbuj ponownie"]),
    }
    if game.state not in screens:
        return
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((8, 12, 24, 215))
    screen.blit(shade, (0, 0))
    title, lines = screens[game.state]
    text = big.render(title, True, (255, 220, 130))
    screen.blit(text, text.get_rect(center=(WIDTH // 2, 220)))
    for i, line in enumerate(lines):
        text = font.render(line, True, (225, 230, 240))
        screen.blit(text, text.get_rect(center=(WIDTH // 2, 290 + i * 34)))


async def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Latarnik na końcu świata")
    clock = pygame.time.Clock()
    font, big = pygame.font.Font(None, 26), pygame.font.Font(None, 56)
    fog = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    game = Game()

    while True:
        dt = clock.tick(FPS) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type != pygame.KEYDOWN:
                continue
            if game.state == "start" and event.key == pygame.K_RETURN:
                game.state = "play"
            elif game.state == "play":
                if event.key == pygame.K_SPACE:
                    game.light()
                elif event.key in MOVES and game.move_wait <= 0:
                    game.move(*MOVES[event.key])
                    game.move_wait = MOVE_DELAY
            elif event.key == pygame.K_r:
                game = Game()
                game.state = "play"

        game.update(dt)
        t = pygame.time.get_ticks() / 1000
        draw_world(screen, game, t)
        draw_fog(screen, game, fog, t)
        draw_lanterns(screen, game, font)
        draw_player(screen, game)
        draw_hud(screen, game, font)
        draw_overlay(screen, game, font, big)
        pygame.display.flip()
        await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(main())
