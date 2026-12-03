import asyncio
import random
import sys
from pathlib import Path

import pygame

# Everything is designed on one 16:9 canvas; pygame scales it to any window.
WIDTH, HEIGHT, FPS = 960, 540, 60
ASSETS = Path(__file__).resolve().parent / 'assets'
WEB = sys.platform == 'emscripten'  # running in the browser (pygbag)
WHITE, SHADOW = (255, 255, 255), (30, 30, 40)

# Sizes (canvas pixels)
PLAYER_SIZE = 128
ITEM_SIZE = 96
GROUND_SIZE = 96
HEART_SIZE = 56
GROUND_TOP = HEIGHT - GROUND_SIZE

# Gameplay (per tick, 60 ticks = 1 second)
GRAVITY = 0.9
JUMP_VELOCITY = -22
SCROLL_SPEED = 6
SPAWN_EVERY = 80
SPAWN_PATTERN = ('food', 'food', 'food', 'chili')  # shuffled, then repeated
LANES = (GROUND_TOP - 52, 230, 150)                # item centres: run, jump, high jump
MAX_LIVES = 3
PLAYER_X = 100
MENU_OPTIONS = ('Continue Game', 'Exit Game')
BUTTONS = tuple(pygame.Rect(WIDTH // 2 - 200, 230 + n * 90, 400, 68) for n in range(2))
PAUSE_BUTTON = pygame.Rect(WIDTH // 2 - 28, 10, 56, 48)
FOODS = ('kebab', 'waffle', 'bigmac', 'dango', 'lasagna', 'ramen', 'water')

# Visible part of the character inside its 128 px sprite (same for every frame)
BODY = pygame.Rect(18, 6, 90, 118)
FEET = BODY.bottom

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED | pygame.RESIZABLE)
pygame.display.set_caption('Foodie Games')
clock = pygame.time.Clock()

# 5x7 block font: each pair of hex digits is one row of a letter.
GLYPHS = {
    'A': '0E 11 11 1F 11 11 11',
    'B': '1E 11 11 1E 11 11 1E',
    'C': '0E 11 10 10 10 11 0E',
    'D': '1E 11 11 11 11 11 1E',
    'E': '1F 10 10 1E 10 10 1F',
    'F': '1F 10 10 1E 10 10 10',
    'G': '0E 11 10 17 11 11 0F',
    'H': '11 11 11 1F 11 11 11',
    'I': '0E 04 04 04 04 04 0E',
    'J': '07 02 02 02 02 12 0C',
    'K': '11 12 14 18 14 12 11',
    'L': '10 10 10 10 10 10 1F',
    'M': '11 1B 15 15 11 11 11',
    'N': '11 19 19 15 13 13 11',
    'O': '0E 11 11 11 11 11 0E',
    'P': '1E 11 11 1E 10 10 10',
    'Q': '0E 11 11 11 15 12 0D',
    'R': '1E 11 11 1E 14 12 11',
    'S': '0F 10 10 0E 01 01 1E',
    'T': '1F 04 04 04 04 04 04',
    'U': '11 11 11 11 11 11 0E',
    'V': '11 11 11 11 11 0A 04',
    'W': '11 11 11 15 15 15 0A',
    'X': '11 11 0A 04 0A 11 11',
    'Y': '11 11 0A 04 04 04 04',
    'Z': '1F 01 02 04 08 10 1F',
    '0': '0E 11 13 15 19 11 0E',
    '1': '04 0C 04 04 04 04 0E',
    '2': '0E 11 01 02 04 08 1F',
    '3': '1E 01 01 0E 01 01 1E',
    '4': '02 06 0A 12 1F 02 02',
    '5': '1F 10 1E 01 01 11 0E',
    '6': '06 08 10 1E 11 11 0E',
    '7': '1F 01 02 04 08 08 08',
    '8': '0E 11 11 0E 11 11 0E',
    '9': '0E 11 11 0F 01 02 0C',
    ':': '00 04 04 00 04 04 00',
    ',': '00 00 00 00 04 04 08',
    '=': '00 00 1F 00 1F 00 00',
    '/': '01 01 02 04 08 10 10',
    ' ': '00 00 00 00 00 00 00',
}


def load(path, size):
    image = pygame.image.load(ASSETS / path).convert_alpha()
    return pygame.transform.scale(image, size)


def load_frames(folder, prefix):
    """Load every numbered frame in a folder, in numeric order."""
    paths = (ASSETS / folder).glob(f'{prefix} (*).png')
    ordered = sorted(paths, key=lambda p: int(p.stem.split('(')[1].rstrip(')')))
    return [load(p, (PLAYER_SIZE, PLAYER_SIZE)) for p in ordered]


background = load('background/background.png', (WIDTH, WIDTH))  # square, not stretched
idle_frames = load_frames('character/idle', 'character-frame9')
eat_frames = load_frames('character/eating', 'character-frame30')
food_images = [load(f'food/{name}.png', (ITEM_SIZE, ITEM_SIZE)) for name in FOODS]
hazard_image = load('food/chili.png', (ITEM_SIZE, ITEM_SIZE))
ground_image = load('objects/obstacle2.png', (GROUND_SIZE, GROUND_SIZE))
heart_source = pygame.image.load(ASSETS / 'heart(1).png').convert_alpha()
heart_image = pygame.transform.smoothscale(
    heart_source.subsurface(heart_source.get_bounding_rect()), (HEART_SIZE, HEART_SIZE - 4))


class Player:
    def __init__(self):
        self.y = float(GROUND_TOP - FEET)
        self.velocity = 0.0
        self.on_ground = True
        self.frames = idle_frames
        self.frame = 0.0

    @property
    def hitbox(self):
        return BODY.move(PLAYER_X, round(self.y))

    def eat(self):
        self.frames, self.frame = eat_frames, 0.0

    def update(self, jump_pressed):
        if jump_pressed and self.on_ground:
            self.velocity = JUMP_VELOCITY
            self.on_ground = False
        if not self.on_ground:
            self.y += self.velocity
            self.velocity += GRAVITY
            if self.y >= GROUND_TOP - FEET:
                self.y = float(GROUND_TOP - FEET)
                self.velocity = 0.0
                self.on_ground = True

        self.frame += 0.35
        if self.frame >= len(self.frames):
            self.frames, self.frame = idle_frames, 0.0

    def draw(self):
        screen.blit(self.frames[int(self.frame)], (PLAYER_X, round(self.y)))


class Item(pygame.sprite.Sprite):
    """A food or chili. Its hitbox is exactly the visible part of its picture."""

    def __init__(self, image, center_y, is_hazard=False):
        super().__init__()
        self.image = image
        self.rect = image.get_rect(midleft=(WIDTH, center_y))
        self.visible = image.get_bounding_rect()
        self.is_hazard = is_hazard

    @property
    def hitbox(self):
        return self.visible.move(self.rect.topleft)

    def update(self):
        self.rect.x -= SCROLL_SPEED
        if self.rect.right < 0:
            self.kill()


class Spawner:
    """The single place that creates items, driven by the central game clock."""

    def __init__(self):
        self.next_tick = 0
        self.bag = []

    def update(self, tick, items):
        if tick < self.next_tick:
            return
        self.next_tick += SPAWN_EVERY
        if not self.bag:
            self.bag = random.sample(SPAWN_PATTERN, len(SPAWN_PATTERN))
        is_hazard = self.bag.pop() == 'chili'
        image = hazard_image if is_hazard else random.choice(food_images)
        items.add(Item(image, random.choice(LANES), is_hazard))


class Game:
    """All the state of one round. tick is the central clock."""

    def __init__(self):
        self.tick = 0
        self.score = 0
        self.lives = MAX_LIVES
        self.player = Player()
        self.items = pygame.sprite.Group()
        self.spawner = Spawner()

    def update(self, jump_pressed):
        if self.lives <= 0:
            return
        self.player.update(jump_pressed)
        self.items.update()
        self.spawner.update(self.tick, self.items)
        body = self.player.hitbox
        for item in [i for i in self.items if body.colliderect(i.hitbox)]:
            item.kill()
            if item.is_hazard:
                self.lives -= 1
                self.score = max(0, self.score - 2)
                if self.lives <= 0:
                    break
            else:
                self.score += 1
                self.player.eat()
        self.tick += 1


def render_text(text, scale, color):
    """Draw text as square blocks, scale pixels per block."""
    text = text.upper()
    surface = pygame.Surface((max(1, len(text) * 6 - 1) * scale, 7 * scale), pygame.SRCALPHA)
    for i, char in enumerate(text):
        for y, row in enumerate(GLYPHS.get(char, GLYPHS[' ']).split()):
            for x in range(5):
                if int(row, 16) & (16 >> x):
                    surface.fill(color, ((i * 6 + x) * scale, y * scale, scale, scale))
    return surface


def draw_text(text, scale=4, **position):
    surface = render_text(text, scale, WHITE)
    rect = surface.get_rect(**position)
    screen.blit(render_text(text, scale, SHADOW), rect.move(scale, scale))
    screen.blit(surface, rect)


def draw_pause_menu(selected):
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 160))
    screen.blit(shade, (0, 0))
    draw_text('Paused', 10, center=(WIDTH // 2, 140))
    for n, (label, button) in enumerate(zip(MENU_OPTIONS, BUTTONS)):
        pygame.draw.rect(screen, (214, 140, 60) if n == selected else (110, 72, 48), button)
        pygame.draw.rect(screen, WHITE if n == selected else SHADOW, button, 5)
        draw_text(label, center=button.center)


def draw(game, show_hitboxes, paused=False, selected=0):
    screen.blit(background, (0, HEIGHT - WIDTH))  # keep the bottom of the picture
    offset = (game.tick * SCROLL_SPEED) % GROUND_SIZE
    for x in range(-offset, WIDTH, GROUND_SIZE):
        screen.blit(ground_image, (x, GROUND_TOP))
    game.items.draw(screen)
    game.player.draw()
    for n in range(game.lives):
        screen.blit(heart_image, (16 + n * (HEART_SIZE + 8), 68))
    draw_text(f'Level : {game.score // 10 + 1}', topleft=(16, 12))
    draw_text(f'Skor : {game.score}', topright=(WIDTH - 16, 12))
    if game.lives <= 0:
        draw_text('Game Over', 10, center=(WIDTH // 2, HEIGHT // 2 - 40))
        draw_text('R / Tap = Main Kembali, Esc = Keluar', 3, center=(WIDTH // 2, HEIGHT // 2 + 30))
    if show_hitboxes:
        pygame.draw.rect(screen, (0, 255, 0), game.player.hitbox, 2)
        for item in game.items:
            pygame.draw.rect(screen, (255, 0, 0), item.hitbox, 2)
    if paused:
        draw_pause_menu(selected)
    elif game.lives > 0:
        pygame.draw.rect(screen, SHADOW, PAUSE_BUTTON)
        for x in (15, 32):
            pygame.draw.rect(screen, WHITE, (PAUSE_BUTTON.x + x, PAUSE_BUTTON.y + 11, 9, 26))


def leave():
    """Exit Game: in the browser, go back to the website."""
    if WEB:
        import platform
        platform.window.location.href = '../'


async def main():
    game = Game()
    show_hitboxes = paused = False
    wait_release = False  # stops a menu click or key from also causing a jump
    selected = 0

    while True:
        jump_tapped = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                leave()
                return
            choice = None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_f and not WEB:
                    pygame.display.toggle_fullscreen()
                elif event.key == pygame.K_h:
                    show_hitboxes = not show_hitboxes
                elif event.key in (pygame.K_ESCAPE, pygame.K_p):
                    if game.lives > 0:
                        paused, selected, wait_release = not paused, 0, True
                    elif event.key == pygame.K_ESCAPE:
                        leave()
                        return
                elif paused:
                    if event.key in (pygame.K_UP, pygame.K_DOWN):
                        selected = 1 - selected
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        choice = selected
                elif game.lives <= 0 and event.key == pygame.K_r:
                    game, wait_release = Game(), True
                elif event.key in (pygame.K_SPACE, pygame.K_UP):
                    jump_tapped = True
            elif event.type == pygame.MOUSEMOTION and paused:
                for n, button in enumerate(BUTTONS):
                    if button.collidepoint(event.pos):
                        selected = n
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if paused:
                    choice = next((n for n, b in enumerate(BUTTONS) if b.collidepoint(event.pos)), None)
                elif game.lives <= 0:
                    game, wait_release = Game(), True
                elif PAUSE_BUTTON.collidepoint(event.pos):
                    paused, selected, wait_release = True, 0, True
                else:
                    jump_tapped = True

            if choice == 0:
                paused, wait_release = False, True
            elif choice == 1:
                leave()
                return

        keys = pygame.key.get_pressed()
        held = keys[pygame.K_SPACE] or keys[pygame.K_UP] or pygame.mouse.get_pressed()[0]
        wait_release = wait_release and held
        if not paused:
            game.update(jump_tapped or (held and not wait_release))
        draw(game, show_hitboxes, paused, selected)
        pygame.display.flip()
        clock.tick(FPS)
        await asyncio.sleep(0)  # lets the browser draw the frame


if __name__ == '__main__':
    asyncio.run(main())
    if not WEB:
        pygame.quit()
