import asyncio
import gc
import hashlib
import math
import random
import sys
from pathlib import Path

import pygame

# ---------------------------------------------------------------------------
# Round settings: the values you are most likely to want to change
# ---------------------------------------------------------------------------
GAME_DURATION_SECONDS = 60   # survive this long to win the round
MAX_LIVES = 3

# Difficulty ramps linearly from START to END over the round's elapsed time.
SPEED_START, SPEED_END = 6.0, 10.0   # scroll speed in pixels per tick
GAP_START, GAP_END = 60, 22          # quiet ticks after a group with only food
SAFE_GAP_MARGIN = 8                  # after a group with hazards: one jump + this many ticks
CHILI_START, CHILI_END = 0.25, 0.5   # share of loose items that are chilies
CRATES_FROM = 0.15                   # crates appear after this share of the round
SHELVES_FROM = 0.3                   # floating shelves appear after this share
BIGMAC_FROM = 0.2                    # Big Macs can appear after this share
BIGMAC_CHANCE = 0.06                 # chance per spawn group once allowed
BIGMAC_COOLDOWN_SECONDS = 12         # at least this long between two Big Macs
BIGMAC_POINTS = 5

# Winning in the browser opens the Confirm Finished Game page (docs/confirm/)
# after this many seconds, or straight away on a tap.
CLAIM_REDIRECT_SECONDS = 3
# Shared with docs/confirm/index.html and tools/redeem_checker.py: change all
# three together. It only keeps casual visitors from typing a result URL by
# hand; anyone who reads the page source can find it.
REDEEM_SECRET = 'foodie-games-xi2-2026'

# ---------------------------------------------------------------------------
# Fixed layout and physics (canvas pixels, 60 ticks = 1 second)
# ---------------------------------------------------------------------------
BASE_WIDTH, HEIGHT, FPS = 960, 540, 60
WIDTH = BASE_WIDTH   # canvas and world width; follows the window's shape (see fit_window)
DURATION_TICKS = GAME_DURATION_SECONDS * FPS
ASSETS = Path(__file__).resolve().parent / 'assets'
WEB = sys.platform == 'emscripten'  # running in the browser (pygbag)
WHITE, SHADOW, GOLD = (255, 255, 255), (30, 30, 40), (255, 214, 90)

PLAYER_SIZE = 128
ITEM_SIZE = 96
GROUND_SIZE = 96
CRATE_SIZE = 64
SHELF_HEIGHT = 24
HEART_SIZE = 56
GROUND_TOP = HEIGHT - GROUND_SIZE
SHELF_TOP = GROUND_TOP - 150

GRAVITY = 0.9
JUMP_VELOCITY = -22
PLAYER_X = 100
INVULNERABLE_TICKS = 60      # blink time after a hit, no further damage
END_LOCK_TICKS = 45          # ignore restart taps right after a round ends
MAX_ENTITIES = 40            # hard cap on items + blocks alive at once

LANE_RUN, LANE_JUMP, LANE_HIGH = GROUND_TOP - 52, 230, 150   # item centres
LANES = (LANE_RUN, LANE_JUMP, LANE_HIGH)

MENU_OPTIONS = ('Continue Game', 'Exit Game')
FOODS = ('kebab', 'waffle', 'dango', 'lasagna', 'ramen', 'water')   # Big Mac is special

pygame.init()
# Set the window/taskbar icon before the window opens (some systems ignore it afterwards).
pygame.display.set_icon(pygame.image.load(ASSETS / 'icon.png'))
# In the browser the page scales the canvas itself; SDL's own scaling would
# keep the first window size and letterbox a later, wider canvas inside it.
SCREEN_FLAGS = 0 if WEB else pygame.SCALED | pygame.RESIZABLE
screen = pygame.display.set_mode((WIDTH, HEIGHT), SCREEN_FLAGS)
pygame.display.set_caption('Foodie Games')
clock = pygame.time.Clock()

# 5x7 block font: each pair of hex digits is one row of a letter.
GLYPHS = {
    'A': '0E 11 11 1F 11 11 11', 'B': '1E 11 11 1E 11 11 1E', 'C': '0E 11 10 10 10 11 0E',
    'D': '1E 11 11 11 11 11 1E', 'E': '1F 10 10 1E 10 10 1F', 'F': '1F 10 10 1E 10 10 10',
    'G': '0E 11 10 17 11 11 0F', 'H': '11 11 11 1F 11 11 11', 'I': '0E 04 04 04 04 04 0E',
    'J': '07 02 02 02 02 12 0C', 'K': '11 12 14 18 14 12 11', 'L': '10 10 10 10 10 10 1F',
    'M': '11 1B 15 15 11 11 11', 'N': '11 19 19 15 13 13 11', 'O': '0E 11 11 11 11 11 0E',
    'P': '1E 11 11 1E 10 10 10', 'Q': '0E 11 11 11 15 12 0D', 'R': '1E 11 11 1E 14 12 11',
    'S': '0F 10 10 0E 01 01 1E', 'T': '1F 04 04 04 04 04 04', 'U': '11 11 11 11 11 11 0E',
    'V': '11 11 11 11 11 0A 04', 'W': '11 11 11 15 15 15 0A', 'X': '11 11 0A 04 0A 11 11',
    'Y': '11 11 0A 04 04 04 04', 'Z': '1F 01 02 04 08 10 1F',
    '0': '0E 11 13 15 19 11 0E', '1': '04 0C 04 04 04 04 0E', '2': '0E 11 01 02 04 08 1F',
    '3': '1E 01 01 0E 01 01 1E', '4': '02 06 0A 12 1F 02 02', '5': '1F 10 1E 01 01 11 0E',
    '6': '06 08 10 1E 11 11 0E', '7': '1F 01 02 04 08 08 08', '8': '0E 11 11 0E 11 11 0E',
    '9': '0E 11 11 0F 01 02 0C',
    ':': '00 04 04 00 04 04 00', ',': '00 00 00 00 04 04 08', '=': '00 00 1F 00 1F 00 00',
    '/': '01 01 02 04 08 10 10', '!': '04 04 04 04 04 00 04', '.': '00 00 00 00 00 0C 0C',
    '+': '00 04 04 1F 04 04 00', '-': '00 00 00 1F 00 00 00', ' ': '00 00 00 00 00 00 00',
}


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------------------
# Assets (all loaded once at start; nothing is fetched during play)
# ---------------------------------------------------------------------------
def load(path, size, alpha=True):
    """alpha=False for pictures with no transparency: they blit much faster."""
    image = pygame.image.load(ASSETS / path)
    image = image.convert_alpha() if alpha else image.convert()
    return pygame.transform.scale(image, size)


def load_frames(folder, prefix):
    """Load every numbered frame in a folder, in numeric order."""
    paths = (ASSETS / folder).glob(f'{prefix} (*).png')
    ordered = sorted(paths, key=lambda p: int(p.stem.split('(')[1].rstrip(')')))
    return [load(p, (PLAYER_SIZE, PLAYER_SIZE)) for p in ordered]


background_source = pygame.image.load(ASSETS / 'background/background.jpg').convert()
idle_frames = load_frames('character/idle', 'character-frame9')
eat_frames = load_frames('character/eating', 'character-frame30')
food_images = [load(f'food/{name}.png', (ITEM_SIZE, ITEM_SIZE)) for name in FOODS]
bigmac_image = load('food/bigmac.png', (ITEM_SIZE, ITEM_SIZE))
chili_image = load('food/chili.png', (ITEM_SIZE, ITEM_SIZE))
ground_image = load('objects/wood.png', (GROUND_SIZE, GROUND_SIZE), alpha=False)
crate_image = load('objects/obstacle2.png', (CRATE_SIZE, CRATE_SIZE), alpha=False)
shelf_image = load('objects/wood.png', (CRATE_SIZE, CRATE_SIZE), alpha=False).subsurface((0, 0, CRATE_SIZE, SHELF_HEIGHT))
heart_source = pygame.image.load(ASSETS / 'heart(1).png').convert_alpha()
heart_image = pygame.transform.smoothscale(
    heart_source.subsurface(heart_source.get_bounding_rect()), (HEART_SIZE, HEART_SIZE - 4))
_tiled_cache = {}


def tiled(image, tiles, down):
    """tiles copies of image in a column (down) or a row, built once and cached."""
    key = (id(image), tiles, down)
    surface = _tiled_cache.get(key)
    if surface is None:
        w, h = image.get_size()
        surface = pygame.Surface((w, h * tiles) if down else (w * tiles, h)).convert()
        for n in range(tiles):
            surface.blit(image, (0, n * h) if down else (n * w, 0))
        _tiled_cache[key] = surface
    return surface


glow_image = pygame.Surface((ITEM_SIZE, ITEM_SIZE), pygame.SRCALPHA)
pygame.draw.circle(glow_image, (255, 220, 90, 90), (ITEM_SIZE // 2, ITEM_SIZE // 2), ITEM_SIZE // 2 - 6)


# ---------------------------------------------------------------------------
# Screen layout: the canvas always has the same shape as the space it fills
# ---------------------------------------------------------------------------
# The world (ground, food, player) is a band HEIGHT (540) px tall. A wide
# screen makes the band wider, so the player sees further ahead. A narrow or
# upright screen keeps the band MIN_WORLD_WIDTH wide and makes the canvas
# taller instead: cafe scenery above the band, floor below it. The browser
# then scales the canvas to the window, so nothing is cut off or stretched.
MIN_WORLD_WIDTH = 720   # narrowest band; the title and HUD still fit
BAND_POSITION = 0.7     # on a tall canvas: 0 = band at the top, 1 = at the bottom
VIEW_H = HEIGHT         # canvas height (more than HEIGHT on upright screens)
WORLD_Y = 0             # where the band starts on the canvas
MIDDLE = HEIGHT // 2


def window_size():
    """Size of the space the game may use, in CSS pixels (desktop window: 16:9).

    In the browser that is the page's #stage box: the screen minus the notch,
    status bar and home bar (see docs/play/index.html).
    """
    if WEB:
        import platform
        stage = platform.window.document.getElementById('stage')
        if stage and stage.clientWidth > 0 and stage.clientHeight > 0:
            return stage.clientWidth, stage.clientHeight
        width, height = platform.window.innerWidth, platform.window.innerHeight
        if width > 0 and height > 0:
            return width, height
    return BASE_WIDTH, HEIGHT


def layout_for(window_w, window_h):
    """Canvas size in game pixels with the window's shape: at least 720 x 540."""
    aspect = window_w / window_h
    width = max(MIN_WORLD_WIDTH, round(HEIGHT * aspect / 2) * 2)
    return width, max(HEIGHT, round(width / aspect))


def fit_window(size):
    """Resize the canvas, and everything placed from its size."""
    global WIDTH, VIEW_H, WORLD_Y, MIDDLE, screen, world, backdrop, pause_shade, ground_strip, floor_strip
    global BUTTONS, PAUSE_BUTTON, PAUSE_TOUCH_AREA, scenery_ok
    scenery_ok = False   # new canvas: paint everything on the next frame
    WIDTH, VIEW_H = size
    WORLD_Y = round((VIEW_H - HEIGHT) * BAND_POSITION)
    MIDDLE = WORLD_Y + HEIGHT // 2   # menus and messages centre on the band, clear of the HUD
    if screen.get_size() != size:
        screen = pygame.display.set_mode(size, SCREEN_FLAGS)
    world = screen.subsurface((0, WORLD_Y, WIDTH, HEIGHT))   # draws straight onto the canvas
    # The cafe picture covers everything down to the band's bottom edge.
    cover_h = WORLD_Y + HEIGHT
    image_w, image_h = background_source.get_size()
    scale = max(WIDTH / image_w, cover_h / image_h)
    big = pygame.transform.scale(background_source, (math.ceil(image_w * scale), math.ceil(image_h * scale)))
    # Only down to the ground's top: the planks always cover the rest.
    backdrop = big.subsurface(((big.get_width() - WIDTH) // 2, big.get_height() - cover_h,
                               WIDTH, WORLD_Y + GROUND_TOP)).copy()
    # Ground and floor as one strip each, a tile wider than the canvas so it can
    # scroll by up to a tile: one blit per frame instead of one per tile.
    tiles_across = WIDTH // GROUND_SIZE + 2
    ground_strip = tiled(ground_image, tiles_across, down=False)
    floor_h = VIEW_H - WORLD_Y - HEIGHT
    floor_strip = None
    if floor_h > 0:
        floor_strip = pygame.Surface((tiles_across * GROUND_SIZE, floor_h)).convert()
        for y in range(0, floor_h, GROUND_SIZE):
            floor_strip.blit(tiled(floor_image, tiles_across, down=False), (0, y))
    pause_shade = pygame.Surface((WIDTH, VIEW_H), pygame.SRCALPHA)
    pause_shade.fill((0, 0, 0, 160))
    BUTTONS = tuple(pygame.Rect(WIDTH // 2 - 200, MIDDLE - 40 + n * 90, 400, 68) for n in range(2))
    PAUSE_BUTTON = pygame.Rect(WIDTH // 2 - 32, WORLD_Y + 10, 64, 56)
    PAUSE_TOUCH_AREA = PAUSE_BUTTON.inflate(90, 50)   # bigger target for fingers


# Floor below the band on tall screens: the ground planks, a little darker.
floor_image = ground_image.copy()
floor_image.fill((150, 130, 120), special_flags=pygame.BLEND_RGB_MULT)
fit_window(layout_for(*window_size()))

# The player's hitbox is the visible part of the sprite, across every frame.
BODY = idle_frames[0].get_bounding_rect()
for _frame in idle_frames + eat_frames:
    BODY.union_ip(_frame.get_bounding_rect())
FEET = BODY.bottom
FEET_LEFT = PLAYER_X + BODY.x + 20      # the part of the body that stands on things
FEET_RIGHT = PLAYER_X + BODY.right - 20
ITEM_HITS = {id(image): image.get_bounding_rect()
             for image in food_images + [bigmac_image, chili_image]}


def accelerate(surface):
    """Run-length encode a sprite: SDL then skips its transparent runs and
    copies its opaque runs whole, about 4x faster than blending every pixel.
    Only for surfaces that are never drawn on or measured again."""
    surface.set_alpha(255, pygame.RLEACCEL)
    return surface


for _sprite in idle_frames + eat_frames + food_images + [bigmac_image, chili_image, heart_image, glow_image]:
    accelerate(_sprite)


# ---------------------------------------------------------------------------
# World objects
# ---------------------------------------------------------------------------
class Entity:
    """A food, chili, Big Mac, crate stack or shelf. Instances are pooled and reused."""

    __slots__ = ('kind', 'image', 'x', 'rect', 'hit', 'hit_dx', 'solid', 'broken',
                 'alive', 'uid', 'tiles')

    def __init__(self):
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.hit = pygame.Rect(0, 0, 0, 0)

    def setup(self, kind, image, x, top, width, height, uid, tiles=1):
        self.kind, self.image, self.x, self.uid, self.tiles = kind, image, float(x), uid, tiles
        self.rect.update(round(x), top, width, height)
        self.solid = kind == 'crate'
        self.broken = False
        self.alive = True
        if kind in ('crate', 'shelf'):
            self.hit.update(self.rect)
            self.hit_dx = 0
        else:
            visible = ITEM_HITS[id(image)]
            self.hit.update(visible.move(self.rect.topleft))
            self.hit_dx = visible.x

    def scroll(self, speed):
        self.x -= speed
        self.rect.x = round(self.x)
        self.hit.x = self.rect.x + self.hit_dx
        if self.rect.right < 0:
            self.alive = False


class Player:
    __slots__ = ('y', 'vy', 'on_ground', 'support', 'frames', 'frame', 'hitbox')

    def __init__(self):
        self.y = float(GROUND_TOP - FEET)
        self.vy = 0.0
        self.on_ground = True
        self.support = 0          # uid of the block stood on; 0 = the floor
        self.frames = idle_frames
        self.frame = 0.0
        self.hitbox = BODY.move(PLAYER_X, round(self.y))

    def copy(self):
        twin = Player.__new__(Player)
        twin.y, twin.vy, twin.on_ground, twin.support = self.y, self.vy, self.on_ground, self.support
        twin.frames, twin.frame, twin.hitbox = self.frames, self.frame, self.hitbox.copy()
        return twin

    def step(self, jump, blocks):
        """Physics for one tick. blocks: crates and shelves (anything with rect/uid/broken)."""
        if self.on_ground and self.support:
            for block in blocks:
                if block.uid == self.support:
                    if block.broken or block.rect.right <= FEET_LEFT or block.rect.left >= FEET_RIGHT:
                        block = None
                    break
            else:
                block = None
            if block is None:   # walked off the edge
                self.on_ground, self.support, self.vy = False, 0, 0.0

        if jump and self.on_ground:
            self.vy = JUMP_VELOCITY
            self.on_ground, self.support = False, 0

        if not self.on_ground:
            before = self.y + FEET
            self.y += self.vy
            self.vy += GRAVITY
            after = self.y + FEET
            if after > before:   # falling: land on the first surface crossed
                land_top, land_uid = None, 0
                for block in blocks:
                    top = block.rect.top
                    if (not block.broken and before <= top <= after
                            and block.rect.right > FEET_LEFT and block.rect.left < FEET_RIGHT
                            and (land_top is None or top < land_top)):
                        land_top, land_uid = top, block.uid
                if land_top is None and after >= GROUND_TOP:
                    land_top = GROUND_TOP
                if land_top is not None:
                    self.y = float(land_top - FEET)
                    self.vy = 0.0
                    self.on_ground, self.support = True, land_uid
        self.hitbox.y = round(self.y)

    def eat(self):
        self.frames, self.frame = eat_frames, 0.0

    def animate(self):
        self.frame += 0.35
        if self.frame >= len(self.frames):
            self.frames, self.frame = idle_frames, 0.0


def hits_hazard(hitbox, items, blocks):
    """True if the hitbox touches a chili or the side of a solid crate."""
    for item in items:
        if item.alive and item.kind == 'chili' and hitbox.colliderect(item.hit):
            return True
    for block in blocks:
        if block.solid and not block.broken and hitbox.colliderect(block.rect):
            return True
    return False


# ---------------------------------------------------------------------------
# Spawn patterns. Each returns (specs, length in pixels). Positions are pixels
# from the group's left edge; gaps measured in ticks are multiplied by speed so
# the timing stays the same as the game speeds up.
#   ('food'|'chili'|'bigmac', x, centre_y)   ('crate', x, stack_height)
#   ('shelf', x, top, tiles)
# ---------------------------------------------------------------------------
def above_crate(x, height):
    return x + (CRATE_SIZE - ITEM_SIZE) / 2, GROUND_TOP - height * CRATE_SIZE - 52


def pattern_single(rng, v, p):
    kind = 'chili' if rng.random() < lerp(CHILI_START, CHILI_END, p) else 'food'
    return [(kind, 0, rng.choice(LANES))], ITEM_SIZE


def pattern_trio(rng, v, p):
    lane, step = rng.choice((LANE_RUN, LANE_JUMP)), 14 * v
    return [('food', n * step, lane) for n in range(3)], 2 * step + ITEM_SIZE


def pattern_gate(rng, v, p):
    """A chili on the ground with a reward right above it."""
    return [('chili', 0, LANE_RUN), ('food', 0, LANE_JUMP)], ITEM_SIZE


def pattern_crate(rng, v, p):
    specs = [('crate', 0, 1), ('food', *above_crate(0, 1))]
    if p > 0.5 and rng.random() < 0.5:
        specs.append(('chili', CRATE_SIZE + 20 * v, LANE_RUN))
    return specs, CRATE_SIZE + 20 * v + ITEM_SIZE


def pattern_stack(rng, v, p):
    return [('crate', 0, 2), ('food', *above_crate(0, 2))], CRATE_SIZE


def pattern_steps(rng, v, p):
    """A low crate right before a tall one: hop up, or clear both in one jump."""
    return [('crate', 0, 1), ('crate', CRATE_SIZE, 2),
            ('food', *above_crate(CRATE_SIZE, 2))], 2 * CRATE_SIZE


def pattern_shelf(rng, v, p):
    tiles = 4
    specs = [('shelf', 0, SHELF_TOP, tiles)]
    specs += [('food', CRATE_SIZE * n + (CRATE_SIZE - ITEM_SIZE) / 2, SHELF_TOP - 52)
              for n in (1, 2)]
    if p > 0.45 and rng.random() < 0.6:
        specs.append(('chili', CRATE_SIZE * 1.5, LANE_RUN))
    return specs, tiles * CRATE_SIZE


# Big Mac patterns: the jewel always sits where only a well-timed route reaches
# it, and skipping it is always safe. Positions are worked out from the real
# jump arc, so the timing window is the same at every speed.
# tests/check_patterns.py proves each one can be taken without damage.
BIGMAC_WINDOW = 6   # ticks (1/10 s) of leeway for the jump that grabs a Big Mac


def _jump_arc():
    """Hitbox (top, bottom) on each tick of a jump from the floor."""
    player, arc = Player(), []
    player.step(True, ())
    while not player.on_ground:
        arc.append((player.hitbox.top, player.hitbox.bottom))
        player.step(False, ())
    return arc


JUMP_ARC = _jump_arc()
JUMP_APEX = min(range(len(JUMP_ARC)), key=lambda t: JUMP_ARC[t][0])
BODY_LEFT, BODY_RIGHT = PLAYER_X + BODY.x, PLAYER_X + BODY.right


def danger_ticks(center_y, image):
    """Ticks of a floor jump during which an item in this lane is at body height."""
    hit = ITEM_HITS[id(image)]
    top = round(center_y - ITEM_SIZE / 2) + hit.y
    return [t for t, (a, b) in enumerate(JUMP_ARC) if a < top + hit.h and b > top]


def item_x(visible_left, image):
    """Spec x for an item whose visible part should start at visible_left."""
    return visible_left - ITEM_HITS[id(image)].x


def bigmac_gauntlet(rng, v, p):
    """High in the air between two hanging chilies: jump right after the first
    one passes, or the climb or the landing runs into a chili."""
    chili, bigmac = ITEM_HITS[id(chili_image)], ITEM_HITS[id(bigmac_image)]
    band = danger_ticks(LANE_JUMP, chili_image)
    x1 = band[0] * v - chili.w + BODY_LEFT - 2                  # gone before the climb
    x2 = (BIGMAC_WINDOW + band[-1] + 1) * v + BODY_RIGHT + 2    # arrives after landing
    apex = JUMP_APEX + BIGMAC_WINDOW / 2
    xb = (2 * apex * v - bigmac.w + BODY_LEFT + BODY_RIGHT) / 2
    specs = [('chili', item_x(x1, chili_image), LANE_JUMP),
             ('bigmac', item_x(xb, bigmac_image), LANE_HIGH),
             ('chili', item_x(x2, chili_image), LANE_JUMP)]
    return specs, x2 - x1 + ITEM_SIZE


def bigmac_tower(rng, v, p):
    """On top of a tall crate stack fenced by chilies on the floor: hop over the
    first chili onto the stack, then leave it over the second one."""
    x = 4 * v + ITEM_SIZE
    bx, by = above_crate(x, 2)
    return [('chili', 0, LANE_RUN), ('crate', x, 2), ('bigmac', bx, by),
            ('chili', x + CRATE_SIZE + 4, LANE_RUN)], x + CRATE_SIZE + ITEM_SIZE


SHELF_GAP_TICKS = 30   # time between the two shelf chilies passing you


def bigmac_shelf(rng, v, p):
    """In the middle of a shelf with a chili standing on it either side: hop up
    onto the shelf, jump the first chili into the gap, then jump the second."""
    chili = ITEM_HITS[id(chili_image)]
    y = SHELF_TOP - 52
    gap = (BODY_RIGHT - BODY_LEFT) + SHELF_GAP_TICKS * v    # chili 1 right edge to chili 2 left edge
    x2 = chili.w + gap                                       # chili 2 visible left, chili 1 at 0
    runway = 2 * CRATE_SIZE                                  # shelf before chili 1 to jump from
    tiles = -(-int(runway + x2 + chili.w + 16) // CRATE_SIZE)
    middle = (chili.w + x2) / 2
    return [('shelf', -runway, SHELF_TOP, tiles),
            ('chili', item_x(0, chili_image), y),
            ('bigmac', item_x(middle - ITEM_HITS[id(bigmac_image)].w / 2, bigmac_image), y),
            ('chili', item_x(x2, chili_image), y)], tiles * CRATE_SIZE


BIGMAC_PATTERNS = (bigmac_gauntlet, bigmac_tower, bigmac_shelf)


def pattern_weights(p):
    weights = [(pattern_single, 3.0), (pattern_trio, 2.0 + 2 * p), (pattern_gate, 1.0 + 2 * p)]
    if p >= CRATES_FROM:
        weights += [(pattern_crate, 2.0), (pattern_stack, 1.0 + 2 * p), (pattern_steps, 2 * p)]
    if p >= SHELVES_FROM:
        weights += [(pattern_shelf, 2.0)]
    return weights


class Spawner:
    """Places groups of items and terrain off the right edge as the world scrolls."""

    def __init__(self, rng):
        self.rng = rng
        self.wait = 0.0   # pixels of scrolling before the next group
        self.next_bigmac = int(BIGMAC_FROM * DURATION_TICKS)

    def update(self, game, speed):
        self.wait -= speed
        if self.wait > 0:
            return
        if len(game.items) + len(game.blocks) > MAX_ENTITIES - 6:
            self.wait = speed   # try again next tick
            return
        p = game.progress
        time_left = DURATION_TICKS - game.tick
        if (game.tick >= self.next_bigmac and time_left > 4 * FPS   # must reach you in time
                and self.rng.random() < BIGMAC_CHANCE):
            pattern = self.rng.choice(BIGMAC_PATTERNS)
            self.next_bigmac = game.tick + BIGMAC_COOLDOWN_SECONDS * FPS
        else:
            patterns, weights = zip(*pattern_weights(p))
            pattern = self.rng.choices(patterns, weights)[0]
        specs, length = pattern(self.rng, speed, p)
        shift = -min(0, min(spec[1] for spec in specs))   # nothing may start on screen
        origin = WIDTH + 40 + self.wait + shift   # self.wait <= 0: keep exact spacing
        length += shift
        for spec in specs:
            game.spawn(spec, origin)
        gap = lerp(GAP_START, GAP_END, p) * speed
        if any(spec[0] in ('chili', 'crate') for spec in specs):
            # Room to land from the last hazard and take off for the next one.
            gap = max(gap, (len(JUMP_ARC) + SAFE_GAP_MARGIN) * speed + BODY.w)
            # Food in that space gets more likely as the round goes on.
            if self.rng.random() < lerp(0.2, 0.9, p):
                lane = self.rng.choice((LANE_RUN, LANE_JUMP))
                game.spawn(('food', length + gap / 2 - ITEM_SIZE / 2, lane), origin)
        self.wait += length + gap


# ---------------------------------------------------------------------------
# One round
# ---------------------------------------------------------------------------
class Game:
    """All the state of one round. tick is the global game clock (paused = stopped)."""

    def __init__(self, seed=None, state='ready'):
        self.rng = random.Random(seed)
        self.state = state          # ready, play, won, lost
        self.tick = 0
        self.end_lock = END_LOCK_TICKS
        self.score = 0
        self.lives = MAX_LIVES
        self.invulnerable = 0
        self.player = Player()
        self.items = []
        self.blocks = []
        self.pool = []
        self.next_uid = 1
        self.distance = 0.0
        self.spawner = Spawner(self.rng)
        self.flash_text, self.flash_ticks = '', 0
        self.bigmacs_spawned = 0
        self.bigmacs_eaten = 0

    @property
    def progress(self):
        return min(1.0, self.tick / DURATION_TICKS)

    @property
    def speed(self):
        return lerp(SPEED_START, SPEED_END, self.progress)

    @property
    def level(self):
        return min(10, 1 + int(self.progress * 10))

    @property
    def seconds_left(self):
        return max(0, -(-(DURATION_TICKS - self.tick) // FPS))

    def spawn(self, spec, origin):
        entity = self.pool.pop() if self.pool else Entity()
        kind, x = spec[0], origin + spec[1]
        uid, self.next_uid = self.next_uid, self.next_uid + 1
        if kind == 'crate':
            height = spec[2] * CRATE_SIZE
            entity.setup(kind, tiled(crate_image, spec[2], down=True), x, GROUND_TOP - height,
                         CRATE_SIZE, height, uid, spec[2])
            self.blocks.append(entity)
        elif kind == 'shelf':
            entity.setup(kind, tiled(shelf_image, spec[3], down=False), x, spec[2],
                         spec[3] * CRATE_SIZE, SHELF_HEIGHT, uid, spec[3])
            self.blocks.append(entity)
        else:
            image = {'chili': chili_image, 'bigmac': bigmac_image}.get(kind)
            if image is None:
                image = self.rng.choice(food_images)
            entity.setup(kind, image, x, round(spec[2] - ITEM_SIZE / 2), ITEM_SIZE, ITEM_SIZE, uid)
            self.items.append(entity)
            self.bigmacs_spawned += kind == 'bigmac'

    def recycle(self, entities):
        """Drop dead entities in place (swap with last) and keep them for reuse."""
        n = len(entities) - 1
        while n >= 0:
            if not entities[n].alive:
                self.pool.append(entities[n])
                entities[n] = entities[-1]
                entities.pop()
            n -= 1

    def world_step(self):
        """Move and spawn the world. Does not depend on the player."""
        speed = self.speed
        self.distance += speed
        for entity in self.items:
            entity.scroll(speed)
        for entity in self.blocks:
            entity.scroll(speed)
        self.recycle(self.items)
        self.recycle(self.blocks)
        self.spawner.update(self, speed)

    def hurt(self):
        if self.invulnerable:
            return
        self.lives -= 1
        self.score = max(0, self.score - 2)
        self.invulnerable = INVULNERABLE_TICKS

    def player_step(self, jump):
        player = self.player
        player.step(jump, self.blocks)
        player.animate()
        if self.invulnerable:
            self.invulnerable -= 1
        body = player.hitbox
        for block in self.blocks:
            if block.solid and not block.broken and body.colliderect(block.rect):
                block.broken = True      # it no longer blocks; you lose a heart
                self.hurt()
        for item in self.items:
            if not item.alive or not body.colliderect(item.hit):
                continue
            if item.kind == 'chili':
                if not self.invulnerable:
                    item.alive = False
                    self.hurt()
            else:
                item.alive = False
                player.eat()
                if item.kind == 'bigmac':
                    self.bigmacs_eaten += 1
                    self.score += BIGMAC_POINTS
                    self.flash_text, self.flash_ticks = f'Big Mac +{BIGMAC_POINTS}!', 90
                else:
                    self.score += 1

    def update(self, jump):
        if self.flash_ticks:
            self.flash_ticks -= 1
        if self.state != 'play':
            return
        self.world_step()
        self.player_step(jump)
        self.tick += 1
        if self.lives <= 0:
            self.state = 'lost'
        elif self.tick >= DURATION_TICKS:
            self.state = 'won'

    def start(self):
        self.state = 'play'


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------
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


_text_cache = {}


def text_surface(text, scale, color):
    """Text with its drop shadow, cached: the HUD only changes a few times a second."""
    key = (text, scale, color)
    surface = _text_cache.get(key)
    if surface is None:
        if len(_text_cache) > 256:
            _text_cache.clear()
        front = render_text(text, scale, color)
        surface = pygame.Surface((front.get_width() + scale, front.get_height() + scale), pygame.SRCALPHA)
        surface.blit(render_text(text, scale, SHADOW), (scale, scale))
        surface.blit(front, (0, 0))
        _text_cache[key] = surface = accelerate(surface)
    return surface


def draw_text(text, scale=4, color=WHITE, **position):
    surface = text_surface(text, scale, color)
    # Place the letters (not letters + shadow) where asked.
    rect = pygame.Rect(0, 0, surface.get_width() - scale, surface.get_height() - scale)
    for anchor, value in position.items():
        setattr(rect, anchor, value)
    screen.blit(surface, rect)


def draw_pause_menu(selected):
    shade()
    draw_text('Paused', 10, center=(WIDTH // 2, MIDDLE - 130))
    for n, (label, button) in enumerate(zip(MENU_OPTIONS, BUTTONS)):
        pygame.draw.rect(screen, (214, 140, 60) if n == selected else (110, 72, 48), button)
        pygame.draw.rect(screen, WHITE if n == selected else SHADOW, button, 5)
        draw_text(label, center=button.center)


scenery_ok = False   # the canvas above the band already shows the backdrop


def draw_world(game, show_hitboxes):
    global scenery_ok
    if scenery_ok:   # only the band's own strip of picture changes
        screen.blit(backdrop, (0, WORLD_Y), (0, WORLD_Y, WIDTH, GROUND_TOP))
    else:
        screen.blit(backdrop, (0, 0))
        scenery_ok = True
    offset = int(game.distance) % GROUND_SIZE
    if floor_strip:   # floor below the band on tall screens
        screen.blit(floor_strip, (-offset, WORLD_Y + HEIGHT))
    # The band, in world coordinates.
    world.blit(ground_strip, (-offset, GROUND_TOP))
    blink = (game.tick // 4) % 2
    for block in game.blocks:
        if not (block.broken and blink):
            world.blit(block.image, block.rect)
    for item in game.items:
        if item.alive:
            if item.kind == 'bigmac':
                world.blit(glow_image, item.rect)
            world.blit(item.image, item.rect)
    player = game.player
    if not (game.invulnerable and blink):
        world.blit(player.frames[int(player.frame)], (PLAYER_X, player.hitbox.y - BODY.y))
    if show_hitboxes:
        pygame.draw.rect(world, (0, 255, 0), player.hitbox, 2)
        for item in game.items:
            pygame.draw.rect(world, (255, 0, 0) if item.kind == 'chili' else (255, 255, 0), item.hit, 2)
        for block in game.blocks:
            pygame.draw.rect(world, (0, 160, 255), block.rect, 2)


def shade():
    """Darken the whole canvas for a menu (the scenery must be redrawn after)."""
    global scenery_ok
    screen.blit(pause_shade, (0, 0))
    scenery_ok = False


def draw(game, show_hitboxes, paused=False, selected=0):
    draw_world(game, show_hitboxes)
    for n in range(min(game.lives, MAX_LIVES)):
        screen.blit(heart_image, (16 + n * (HEART_SIZE + 8), WORLD_Y + 68))
    draw_text(f'Level : {game.level}', topleft=(16, WORLD_Y + 12))
    draw_text(f'Skor : {game.score}', topright=(WIDTH - 16, WORLD_Y + 12))
    seconds = game.seconds_left
    draw_text(f'Waktu : {seconds}', color=GOLD if seconds <= 10 else WHITE, topright=(WIDTH - 16, WORLD_Y + 52))
    if game.flash_ticks:
        draw_text(game.flash_text, 5, GOLD, center=(WIDTH // 2, WORLD_Y + 120))

    if game.state == 'ready':
        shade()
        draw_text('Foodie Games', 9, center=(WIDTH // 2, MIDDLE - 70))
        draw_text(f'Bertahan {GAME_DURATION_SECONDS} detik!', 4, center=(WIDTH // 2, MIDDLE))
        draw_text('Tap / Space = Mulai', 4, GOLD, center=(WIDTH // 2, MIDDLE + 60))
    elif game.state in ('won', 'lost'):
        shade()
        title = 'You Win!' if game.state == 'won' else 'Game Over'
        draw_text(title, 10, GOLD if game.state == 'won' else WHITE, center=(WIDTH // 2, MIDDLE - 60))
        draw_text(f'Skor : {game.score}', 5, center=(WIDTH // 2, MIDDLE + 10))
        if WEB and game.state == 'won':
            draw_text('Tap = Klaim Hadiah', 4, GOLD, center=(WIDTH // 2, MIDDLE + 70))
            draw_text('Membuka halaman konfirmasi...', 3, center=(WIDTH // 2, MIDDLE + 115))
        else:
            draw_text('R / Tap = Main Kembali, Esc = Keluar', 3, center=(WIDTH // 2, MIDDLE + 70))
    elif paused:
        draw_pause_menu(selected)
    else:
        pygame.draw.rect(screen, SHADOW, PAUSE_BUTTON)
        for x in (18, 37):
            pygame.draw.rect(screen, WHITE, (PAUSE_BUTTON.x + x, PAUSE_BUTTON.y + 13, 10, 30))


# ---------------------------------------------------------------------------
# Input and main loop
# ---------------------------------------------------------------------------
def claim_url(game):
    """Link to the Confirm Finished Game page carrying this round's result.

    k is a short signature so the page can tell a real result from a typed-in
    URL. n makes each win unique; the redeem code is built from it.
    """
    nonce = random.randrange(1 << 18)
    message = f'{REDEEM_SECRET}|result|{game.score}|{game.bigmacs_eaten}|{nonce}'
    signature = hashlib.sha256(message.encode()).hexdigest()[:12]
    return f'../confirm/?s={game.score}&b={game.bigmacs_eaten}&n={nonce}&k={signature}'


def open_claim_page(game):
    import platform
    platform.window.location.href = claim_url(game)


def leave():
    """Exit Game: in the browser, go back to the website."""
    if WEB:
        import platform
        platform.window.location.href = '../'


FRAME_MS = 1000 / FPS   # one game tick


MAX_CATCHUP_TICKS = 4   # most ticks in one frame (15 fps still plays at full speed)
SNAP_MS = 1.5           # frame times this close to whole ticks count as whole ticks


def steps_for_frame(lag_ms, elapsed_ms):
    """How many game ticks to run this frame, and the time left over.

    The game is built on 60 ticks a second. A phone that only draws 30 frames
    a second must run 2 ticks per frame, or the whole game plays in slow motion.
    lag_ms is the unplayed time carried over from the last frame, elapsed_ms
    the real time since the last frame. Returns (ticks, new lag_ms).
    """
    # Browsers report jittery frame times (15.9, 17.4, ...). Snapping them to
    # whole ticks stops a 60 Hz screen alternating 0 and 2 ticks per frame.
    ticks_in = round(elapsed_ms / FRAME_MS)
    if ticks_in and abs(elapsed_ms - ticks_in * FRAME_MS) < SNAP_MS:
        elapsed_ms = ticks_in * FRAME_MS
    lag_ms += elapsed_ms
    ticks = int(lag_ms // FRAME_MS)
    if ticks > MAX_CATCHUP_TICKS:
        # A long stall (loading, the tab hidden): don't fast-forward through it.
        return MAX_CATCHUP_TICKS, 0.0
    return ticks, lag_ms - ticks * FRAME_MS


def click_position(event):
    """Where a mouse click happened, in canvas pixels.

    In the browser, SDL reports the position of the last mouse *move*, so a
    click that arrives without a move first would land in the wrong place.
    The page records the real position of every press (see docs/play/index.html).
    """
    if WEB:
        import platform
        x, y = platform.window.lastPressX, platform.window.lastPressY
        if x is not None and y is not None and x >= 0:
            return round(x * WIDTH), round(y * VIEW_H)
    return event.pos


def finger_position(event):
    """Turn a touch (0..1 of the window) into canvas pixels, allowing for letterboxing."""
    window_w, window_h = pygame.display.get_window_size()
    scale = min(window_w / WIDTH, window_h / VIEW_H) or 1
    x = (event.x * window_w - (window_w - WIDTH * scale) / 2) / scale
    y = (event.y * window_h - (window_h - VIEW_H * scale) / 2) / scale
    return round(x), round(y)


async def main():
    # Move every start-up object (images, tables) out of the garbage collector's
    # reach, and collect rarely: a full collection on an old phone is a
    # visible hitch, and the game makes almost no garbage while playing.
    gc.collect()
    gc.freeze()
    gc.set_threshold(50_000, 50, 100)
    game = Game()
    show_hitboxes = paused = False
    selected = 0
    fingers = set()        # touches currently down (finger ids)
    mouse_down = False     # left mouse button, real mouse only
    last_touch = -10_000   # ms; phones send a copy "mouse" click after a tap
    wait_release = False   # stops a menu click or key from also causing a jump
    won_ticks = 0          # time on the win screen before going to the claim page
    frame = 0              # counts every loop, paused or not
    lag = 0.0              # ms of real time not yet played (see steps_for_frame)
    jump_tapped = False    # a tap waiting for the next game tick
    shown = None           # what a still screen (menu, title, result) last drew

    while True:
        for event in pygame.event.get():
            kind = event.type
            if kind == pygame.QUIT:
                leave()
                return
            press = choice = None
            if kind in (pygame.WINDOWFOCUSLOST, pygame.WINDOWMINIMIZED):
                fingers.clear()
                mouse_down = False
                if game.state == 'play':
                    paused, selected = True, 0
            elif kind == pygame.FINGERDOWN:
                fingers.add(event.finger_id)
                last_touch = pygame.time.get_ticks()
                press = finger_position(event)
            elif kind == pygame.FINGERUP:
                fingers.discard(event.finger_id)
                last_touch = pygame.time.get_ticks()
            elif getattr(event, 'touch', False) or pygame.time.get_ticks() - last_touch < 800:
                pass   # mouse events copied from a touch: already handled above
            elif kind == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_down = True
                press = click_position(event)
            elif kind == pygame.MOUSEBUTTONUP and event.button == 1:
                mouse_down = False
            elif kind == pygame.MOUSEMOTION and paused:
                for n, button in enumerate(BUTTONS):
                    if button.collidepoint(event.pos):
                        selected = n
            elif kind == pygame.KEYDOWN:
                key = event.key
                if key == pygame.K_f and not WEB:
                    pygame.display.toggle_fullscreen()
                elif key == pygame.K_h:
                    show_hitboxes = not show_hitboxes
                elif game.state == 'ready' and key in (pygame.K_SPACE, pygame.K_UP, pygame.K_RETURN):
                    game.start()
                    wait_release = True
                elif game.state in ('won', 'lost'):
                    if key == pygame.K_ESCAPE:
                        leave()
                        return
                    if key == pygame.K_r and game.end_lock <= 0:
                        game, wait_release = Game(state='play'), True
                elif key in (pygame.K_ESCAPE, pygame.K_p) and game.state == 'play':
                    paused, selected, wait_release = not paused, 0, True
                elif paused:
                    if key in (pygame.K_UP, pygame.K_DOWN):
                        selected = 1 - selected
                    elif key in (pygame.K_RETURN, pygame.K_SPACE):
                        choice = selected
                elif key in (pygame.K_SPACE, pygame.K_UP):
                    jump_tapped = True

            if press is not None:
                if game.state == 'ready':
                    game.start()
                    wait_release = True
                elif game.state in ('won', 'lost'):
                    if game.end_lock <= 0:
                        if WEB and game.state == 'won':
                            open_claim_page(game)
                            return
                        game, wait_release = Game(state='play'), True
                elif paused:
                    choice = next((n for n, b in enumerate(BUTTONS) if b.collidepoint(press)), None)
                elif PAUSE_TOUCH_AREA.collidepoint(press):
                    paused, selected, wait_release = True, 0, True
                else:
                    jump_tapped = True

            if choice == 0:
                paused, wait_release = False, True
            elif choice == 1:
                leave()
                return

        # The window was resized or the phone rotated: give the canvas the new shape.
        frame += 1
        if WEB and frame % 30 == 0:
            size = layout_for(*window_size())
            if size != screen.get_size():
                fit_window(size)

        keys = pygame.key.get_pressed()
        held = keys[pygame.K_SPACE] or keys[pygame.K_UP] or mouse_down or bool(fingers)
        wait_release = wait_release and held
        # Run as many ticks as the real time asks for, then draw once.
        # In the browser the page already paces frames; clock.tick(FPS) would
        # wait inside SDL_Delay, which there blocks the page instead of sleeping.
        steps, lag = steps_for_frame(lag, clock.tick() if WEB else clock.tick(FPS))
        for _ in range(steps):
            if game.state in ('won', 'lost') and game.end_lock > 0:
                game.end_lock -= 1
            if WEB and game.state == 'won':
                won_ticks += 1
                if won_ticks >= CLAIM_REDIRECT_SECONDS * FPS:
                    open_claim_page(game)
                    return
            if not paused:
                game.update(jump_tapped or (held and not wait_release))
            jump_tapped = False   # a tap is one jump, however many ticks run
        # Draw only when the picture changed: a menu or result screen is drawn
        # once, and a frame with no tick (120 Hz screens) shows the last one.
        if game.state == 'play' and not paused:
            changed, shown = steps > 0 or not scenery_ok, None
        else:
            still = (id(game), game.state, paused, selected, show_hitboxes,
                     bool(game.flash_ticks), screen.get_size())
            changed, shown = still != shown, still
        if changed:
            draw(game, show_hitboxes, paused, selected)
            pygame.display.flip()
        await asyncio.sleep(0)   # lets the browser draw the frame


if __name__ == '__main__':
    asyncio.run(main())
    if not WEB:
        pygame.quit()
