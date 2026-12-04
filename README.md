# 🍔 Foodie-Games

A short game built with **Python** and **Pygame**, where your character is challenged to get past obstacles and jump to grab food.

> 🎮 **Play in your browser:** https://convertlystudios.github.io/Foodie-Games/play/

## 🎮 Gameplay

- Survive the round (60 seconds by default) to **win**. Lose all 3 hearts and it's **game over**.
- Jump to catch food (+1). Chilies and running into the side of a crate cost a heart (and 2 points).
- Crates can be stood on, and floating shelves can be jumped onto from below.
- The **Big Mac** is a rare golden jewel worth +5. It only appears in tricky spots: between
  hanging chilies, on a chili-fenced crate tower, or on a shelf guarded by chilies.
- The game speeds up and gets busier as the clock runs down (Level 1 to 10).

## 🍜 Food Items

| Food | Preview |
|---|:---:|
| Big Mac | <img src="assets/food/bigmac.png" width="48" alt="Big Mac"> |
| Chili | <img src="assets/food/chili.png" width="48" alt="Chili"> |
| Dango | <img src="assets/food/dango.png" width="48" alt="Dango"> |
| Kebab | <img src="assets/food/kebab.png" width="48" alt="Kebab"> |
| Lasagna | <img src="assets/food/lasagna.png" width="48" alt="Lasagna"> |
| Ramen | <img src="assets/food/ramen.png" width="48" alt="Ramen"> |
| Waffle | <img src="assets/food/waffle.png" width="48" alt="Waffle"> |
| Water | <img src="assets/food/water.png" width="48" alt="Water"> |

## 📁 Project Structure

```
Foodie-Games/
├── assets/
│   ├── background/       # Game background
│   ├── character/
│   │   ├── idle/         # Idle animation (frames 1–9)
│   │   └── eating/       # Eating animation (frames 10–30)
│   ├── food/             # Food sprites
│   └── objects/          # Obstacle and wood sprites
├── .github/workflows/    # Builds the web game on every push
├── docs/                 # GitHub Pages website
│   └── play/             # Browser version of the game (pygbag)
├── tests/
│   └── check_patterns.py # Proves every round can be survived
├── main.py               # The game
├── run.sh / run.bat      # Launchers
├── LICENSE
└── README.md
```

## 🛠️ Getting Started

### Play on the web

Open the website and click **SKIP TO PLAY**, or go straight to
https://convertlystudios.github.io/Foodie-Games/play/

### Run on your computer

Requires Python 3.10 to 3.15. The first run needs internet to install pygame-ce.

```bash
git clone https://github.com/convertlystudios/Foodie-Games.git
cd Foodie-Games
sh run.sh
```

On Windows, double-click `run.bat`.

### Controls

- Space / Up / click / tap: start, then jump (hold to keep jumping)
- Esc / P / the pause button: pause menu
- R or tap: play again after winning or losing
- F: fullscreen (desktop only), H: show hitboxes

### Tuning the game

The settings at the top of `main.py` control a round:

| Setting | What it does |
|---|---|
| `GAME_DURATION_SECONDS` | How long a round lasts; survive it to win |
| `SPEED_START`, `SPEED_END` | Scroll speed at the start and end of the round |
| `GAP_START`, `GAP_END` | Spacing between spawns (shrinks over the round) |
| `CHILI_START`, `CHILI_END` | Share of loose items that are chilies |
| `CRATES_FROM`, `SHELVES_FROM` | When crates and shelves start appearing (share of the round) |
| `BIGMAC_CHANCE`, `BIGMAC_COOLDOWN_SECONDS` | How rare Big Macs are |

After changing patterns or physics, check that every round is still beatable:

```bash
python3 tests/check_patterns.py
```

It replays the real game physics against every possible jump timing and
fails if any round can't be survived or any Big Mac can't be reached. The
web build runs it too, and won't publish a version that fails.

### Updating the web version

The browser game in `docs/play/` updates itself. When you push a change to
`main.py` or anything in `assets/` to `main`, the **Build web game** GitHub
Action checks the patterns, repackages the game into
`docs/play/foodie-games.tar.gz` (about 190 KB, leaving out unused images) and
commits it.
GitHub Pages then publishes the new version within a few minutes.

Changes to the website itself (anything in `docs/`) go live on push, with no
build step. You can also run the build by hand from the repository's
**Actions** tab.

### Prize claims and redeem codes

When a player wins in the browser, the game opens `docs/confirm/` (the
**Konfirmasi Hasil** page) after 3 seconds, or straight away if they tap. The
link carries the score and a signature, so a typed or edited link shows "hasil
tidak ditemukan". The player enters their name, class and phone number, ticks
the confirmation box, and gets a PNG proof with a redeem code like
`FG-1F2M-34PA-MSYM`. Nothing is sent anywhere: the details are only written
into the image on their own phone.

To check codes at the booth, run the checker (Python 3, works offline):

```bash
python3 tools/redeem_checker.py                    # window: Cek / Tandai sudah ditukar
python3 tools/redeem_checker.py FG-XXXX-XXXX-XXXX  # check from the terminal
python3 tools/redeem_checker.py --redeem FG-...    # check and mark as redeemed
python3 tools/redeem_checker.py --generate 42      # make a test code with score 42
```

It shows the score and the date the code was earned. Redeemed codes are saved
in `tools/redeemed_codes.csv`, which is not committed. Use the same computer
for the whole event, or copy that file between computers, so a proof can't be
used twice.

The secret behind the codes (`REDEEM_SECRET` in `main.py`, `SECRET` in
`docs/confirm/index.html` and `tools/redeem_checker.py`) must be the same in all
three files. It can be read in the page source, so it only stops casual
guessing or editing, not a determined cheater. Change it before each event if
you want old codes to stop working.

## 🗺️ Roadmap

- [x] Add game assets
- [x] Add game source code
- [x] Document controls and rules
- [x] Playable on the web
- [ ] Add screenshots or a gameplay GIF

## 🤝 Contributing

Contributions are welcome:

1. Fork the repository.
2. Create a branch: `git checkout -b feature/your-feature`
3. Commit your changes: `git commit -m "Add your feature"`
4. Push the branch: `git push origin feature/your-feature`
5. Open a Pull Request.

## 📄 License

This project is licensed under the [Mozilla Public License 2.0](LICENSE).

## 🧾 Booth cashier

`tools/cashier.html` checks and redeems codes, records player names, and makes replacement codes for crashed games.
Records are never stored in this repository.
