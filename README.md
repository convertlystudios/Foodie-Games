# 🍔 Foodie-Games

A short game built with **Python** and **Pygame**, where your character is challenged to get past obstacles and jump to grab food.

> 🎮 **Play in your browser:** https://convertlystudios.github.io/Foodie-Games/play/

## 🎮 Gameplay

- Get rid of the obstacles in your way.
- Jump to catch the food.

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

- Space / Up / click / tap: jump
- Esc / P / the pause button: pause menu
- R or tap: restart after game over
- F: fullscreen (desktop only), H: show hitboxes

Catch the food for points. Avoid the chili: it costs a heart.

### Updating the web version

The browser game in `docs/play/` updates itself. When you push a change to
`main.py` or anything in `assets/` to `main`, the **Build web game** GitHub
Action repackages them into `docs/play/foodie-games.tar.gz` and commits it.
GitHub Pages then publishes the new version within a few minutes.

Changes to the website itself (anything in `docs/`) go live on push, with no
build step. You can also run the build by hand from the repository's
**Actions** tab.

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
