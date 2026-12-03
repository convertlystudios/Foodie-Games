"""Prove that the spawn patterns are always beatable.

Run from the repository root:   python3 tests/check_patterns.py

It replays the game's real world and player physics (main.Game, main.Player)
and searches every possible jump timing, so it checks:

1. every pattern, alone, can be passed without damage at every game speed;
2. every Big Mac pattern can be collected without damage, and how tight the
   timing is (the number of different ticks you can start the run-up on);
3. whole rounds (many random seeds) can be survived without a single hit and
   every Big Mac that spawned in them can be collected.

The world never depends on the player, so recording it once and then trying
every jump timing against it is exact.
"""
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main as g  # noqa: E402

SPEEDS = (g.SPEED_START, 7.0, 8.0, 9.0, g.SPEED_END)


class Snap:
    """A frozen copy of a block for one tick (what Player.step reads)."""
    __slots__ = ('uid', 'rect', 'solid', 'broken')

    def __init__(self, block):
        self.uid, self.rect, self.solid, self.broken = block.uid, block.rect.copy(), block.solid, False


class Hazard:
    __slots__ = ('alive', 'kind', 'hit')

    def __init__(self, item):
        self.alive, self.kind, self.hit = True, 'chili', item.hit.copy()


def snapshot(game):
    blocks = [Snap(b) for b in game.blocks]
    hazards = [Hazard(i) for i in game.items if i.kind == 'chili']
    bigmacs = [(i.uid, i.hit.copy()) for i in game.items if i.kind == 'bigmac']
    return blocks, hazards, bigmacs


def search(frames, first_jump_at=None, track=False):
    """Try every jump timing. Returns (survived, most Big Macs collected).

    frames: list of (blocks, hazards, bigmacs) per tick. A state that is on the
    ground may jump or not; everything else follows physics. With first_jump_at,
    the player must stay put until that tick and jump exactly then.
    """
    states = {(): (g.Player(), frozenset(), -1, -1)}   # player, Big Macs, take-off, winning take-off
    for tick, (blocks, hazards, bigmacs) in enumerate(frames):
        nxt = {}
        for player, got, takeoff, win in states.values():
            if first_jump_at is not None and tick <= first_jump_at:
                options = (tick == first_jump_at,)
            else:
                options = (False, True) if player.on_ground else (False,)
            for jump in options:
                q = player.copy()
                q.step(jump, blocks)
                lift = tick if jump else takeoff
                if g.hits_hazard(q.hitbox, hazards, blocks):
                    continue
                gained, won = got, win
                for uid, hit in bigmacs:
                    if uid not in got and q.hitbox.colliderect(hit):
                        gained, won = gained | {uid}, lift
                key = (round(q.y, 3), round(q.vy, 3), q.on_ground, q.support)
                if track:
                    key += (lift, won)
                old = nxt.get(key)
                if old is None or len(gained) > len(old[1]):
                    nxt[key] = (q, gained, lift, won)
        if not nxt:
            return False, 0
        states = nxt
    if track:
        return True, {s[3] for s in states.values() if s[1]}
    return True, max(len(s[1]) for s in states.values())


def bigmac_window(frames):
    """How many different take-off ticks start the jump that safely grabs the Big Mac."""
    return len(search(frames, track=True)[1])


def isolated_frames(pattern, speed, seed=1):
    """Record one pattern scrolling past at a fixed speed, nothing else around."""
    game = g.Game(seed, state='play')
    game.tick = int(0.9 * g.DURATION_TICKS)        # late-game options switched on
    specs, length = pattern(game.rng, speed, 0.9)
    shift = -min(0, min(s[1] for s in specs))
    for spec in specs:
        game.spawn(spec, g.WIDTH + 40 + shift)
    frames = []
    while game.items or game.blocks:
        for e in game.items + game.blocks:
            e.scroll(speed)
        game.recycle(game.items)
        game.recycle(game.blocks)
        frames.append(snapshot(game))
    return frames


def round_frames(seed):
    game = g.Game(seed, state='play')
    frames = []
    for _ in range(g.DURATION_TICKS):
        game.world_step()
        frames.append(snapshot(game))
        game.tick += 1
    return frames, game.bigmacs_spawned


def main(seeds=30):
    ok = True
    normal = [p for p, _ in g.pattern_weights(1.0)]
    print('Patterns alone, every speed:')
    for pattern in normal + list(g.BIGMAC_PATTERNS):
        row = []
        for v in SPEEDS:
            for seed in range(4):   # patterns with random options
                frames = isolated_frames(pattern, v, seed)
                survived, best = search(frames)
                if not survived:
                    ok = False
                    row.append(f'{v}:FAIL')
                    break
                if pattern in g.BIGMAC_PATTERNS and best < 1:
                    ok = False
                    row.append(f'{v}:BIGMAC UNREACHABLE')
                    break
            else:
                if pattern in g.BIGMAC_PATTERNS:
                    row.append(f'{v}:{bigmac_window(frames)}t')
                else:
                    row.append(f'{v}:ok')
        print(f'  {pattern.__name__:16} ' + '  '.join(row))

    print(f'\nWhole rounds ({seeds} seeds, {g.GAME_DURATION_SECONDS}s each):')
    for seed in range(seeds):
        frames, bigmacs = round_frames(seed)
        survived, best = search(frames)
        line = f'  seed {seed:3}: ' + ('no-damage run exists' if survived else 'IMPOSSIBLE')
        line += f', Big Macs {best}/{bigmacs}'
        if not survived or best < bigmacs:
            ok = False
            line += '  <-- FAIL'
        print(line)
    print('\nALL CHECKS PASSED' if ok else '\nSOME CHECKS FAILED')
    return ok


if __name__ == '__main__':
    sys.exit(0 if main(int(sys.argv[1]) if len(sys.argv) > 1 else 30) else 1)
