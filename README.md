<div align="center">

<img src="app/assets/lightapm_tile.png" alt="lightAPM logo" width="96">

# lightAPM

**Your live APM on top of your games, and your stats for every game, session after session.**

![Windows 10/11](https://img.shields.io/badge/Windows-10%20%7C%2011-a855f7?style=flat-square)
![Version](https://img.shields.io/badge/version-2.3.0-a855f7?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.9%2B-2a2140?style=flat-square)
![Free](https://img.shields.io/badge/price-free-2a2140?style=flat-square)
[![MIT License](https://img.shields.io/badge/license-MIT-2a2140?style=flat-square)](LICENSE)

### [Download lightAPM](https://github.com/Kaiokrr/LightAPM/releases/latest/download/lightAPM.zip)

<sub>Unzip it, double-click <code>lightAPM.exe</code>. That's it.</sub>

<sub><b>English</b> · <a href="README.fr.md">Français</a></sub>

</div>

<br>

<div align="center">

<img src="docs/animation.en.webp" alt="The seven animated themes, with their overlay on top of a game scene" width="720">

</div>

<br>

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/live.en.png" alt="Live: your APM, your curve, your session"><br><sub><b>Live</b> · your APM, your curve, your session</sub></td>
    <td align="center" width="33%"><img src="docs/game.en.png" alt="My games: every session, minute by minute"><br><sub><b>My games</b> · every session, minute by minute</sub></td>
    <td align="center" width="33%"><img src="docs/overlay.en.png" alt="Settings: live preview of the overlay"><br><sub><b>Settings</b> · live preview of the overlay</sub></td>
  </tr>
</table>

## What lightAPM does

| | |
| --- | --- |
| **Only your games** | Steam, Epic, Riot, Xbox, GOG, Ubisoft, EA, emulators: the game you're playing is recognized on its own. Browsers, Discord, screenshot tools and launchers are ignored, even in full screen. |
| **Overlay drawn for your theme** | Five formats: number, badge, ring, graph, board. Put it anywhere on your screen: once locked, clicks go right through it. It hides on the desktop and comes back in game. |
| **Alive, never in the way** | 60 frames per second, and every click shows right away. The artwork stops while you play, and it can all be turned off. |
| **Per-game stats** | Average, peak and low of every session, your progress over time, and each session minute by minute. |
| **7 themes** | Not just a color: font, shapes, charts, artwork and even the logo change. Dark or light, with no restart. |
| **AFK pause** | Step away from the keyboard and your APM freezes. Come back and it picks up exactly where it left off. |
| **End-of-session summary** | A small card with your average, peak and low. |
| **Your data stays home** | Everything is on your PC. CSV export in one click. |
| **One-click install** | `lightAPM.exe` installs everything it needs on first launch. |
| **Updates** | The app tells you when a new version is out, never in the middle of a game. Nothing installs without your OK. |
| **English or French** | Switch in the setup assistant or in **Settings › Appearance**. |

## Installation

1. **[Download the ZIP](https://github.com/Kaiokrr/LightAPM/releases/latest/download/lightAPM.zip)** and unzip it wherever you like (for example in `Documents`).
2. Double-click **`lightAPM.exe`**.
3. Follow the assistant: language, theme, what counts as an action, startup. Three screens.

On first launch, `lightAPM.exe` checks that Python is installed. If it isn't, it downloads the official
installer from python.org, verifies it and installs it for you (with your OK, no administrator rights
needed). It then installs the components lightAPM needs. This takes a minute or two and only happens once.

> [!NOTE]
> Windows may show **"Windows protected your PC"** because the exe isn't signed (a certificate costs a lot for
> a free project). Click **More info**, then **Run anyway**. The launcher's source code is readable in
> [`launcher/launcher.py`](launcher/launcher.py).

With Git: `git clone https://github.com/Kaiokrr/LightAPM.git`

## How a game is recognized

In order: your choice, known programs, your libraries (Steam, Epic, GOG, Ubisoft, EA, Riot, Xbox), the list kept by Windows'
Game Bar, then the files a game engine leaves next to the program (Unity, Unreal, Godot…).

**Being in full screen is not enough**, otherwise a screenshot tool or a video player would pass for a game. If an unknown
program stays in full screen, lightAPM asks you once. Something missing? Add your game in **Settings › Game detection**.

## How the stats are calculated

- **Live APM**: your actions over the last 60 seconds (adjustable), scaled to one minute.
- **One action**: a key press, a click or a mouse wheel notch (each can be turned off). Holding a key counts once. You can
  also ignore macros.
- **Average**: all your actions divided by your actual playing time, AFK breaks excluded.
- **Peak** and **low**: your best and your worst full minute.
- **A session** ends when you close the game, or stay away from it for more than 5 minutes (adjustable). Sessions shorter
  than one minute are forgotten (adjustable).

## 7 themes

<img src="docs/themes.en.png" alt="Six of the seven themes: Frost, Arcade, Terminal, Cockpit, Sakura and Ink">

Nebula, Frost, Arcade, Terminal, Cockpit, Sakura and Ink, each in dark and light, in **Settings › Appearance**.
In Cockpit, the needle really follows your APM.

<img src="docs/logos.png" alt="The logo in each of the seven themes" width="560">

The logo follows too, in the window, in the taskbar and next to the clock.

## The overlay

<img src="docs/formats.en.png" alt="The five overlay formats in each of the seven themes">

Pick the format, size and opacity in **Settings › Overlay**, with a preview in a game scene. On the badge and the ring, the gauge
is full when you reach your best minute on this game. When you beat it, the overlay lights up.
It matches your theme, in dark and in light; you can also pick its color and font.

## Hotkeys

| Key | Action |
| :---: | --- |
| <kbd>F8</kbd> | Lock / unlock the overlay. Unlocked, drag it wherever you want: its position is remembered. |
| <kbd>F9</kbd> | Show / hide the overlay |

You can change them in **Settings › Hotkeys**, and add one to pause counting or to say "this is a game".

## FAQ

<details>
<summary><b>Does lightAPM record what I type?</b></summary>
<br>
No. It counts actions; it doesn't keep the keys. Everything stays on your PC, in the <code>data/</code> folder.
The only Internet connection is used to check whether a new version exists (you can turn it off in <b>Settings › Updates</b>).
</details>

<details>
<summary><b>Can it cause problems with an anti-cheat?</b></summary>
<br>
lightAPM doesn't touch the game: it doesn't read or modify its memory and doesn't inject anything. It listens to
the keyboard and mouse at the Windows level and asks for the name of the program in front, like Task Manager does. No
behavior from an anti-cheat can be 100% guaranteed, though.
</details>

<details>
<summary><b>Where are my stats? How do I start over?</b></summary>
<br>
In <code>data/stats.json</code> (and your settings in <code>data/config.json</code>), next to the exe.
A backup is made every day.
To delete a single game: open it in <b>My games</b>, at the very bottom. To erase everything: <b>Settings › Data</b>.
</details>

<details>
<summary><b>A game isn't detected, or an app is by mistake</b></summary>
<br>
Missing game: open it, then <b>Settings › Game detection › Add a game that's open</b>. Unwanted app: open it in
<b>My games</b>, then <b>Not a game</b>. To fix it for everyone, the list is in
<a href="app/detection/listes.py"><code>app/detection/listes.py</code></a>.
</details>

<details>
<summary><b>How do I uninstall it?</b></summary>
<br>
If you turned on <b>Start with Windows</b>, turn it off first in <b>Settings › Application</b>. Then just delete the folder.
</details>

<details>
<summary><b>For developers</b></summary>
<br>

```
lightAPM.exe          launcher: installs what's needed and starts the app
app/lightapm.py       entry point, and update installer
app/noyau/            core: settings, counting, sessions, statistics
app/detection/        window in front, game libraries, game / not a game
app/interface/        window, overlay, themes and artwork (scene.py: the whole window as a single image)
app/assets/           logo, icons and fonts (OFL license)
tests/                automated tests: python -m unittest
outils/publier.py     prepares a new version
launcher/             launcher source code + build.bat to compile it
version.json          latest published version, read by the app
data/                 user settings and stats (created on launch, ignored by Git)
```

**Run from source**

```
pip install -r requirements.txt
pythonw app/lightapm.py
```

**Rebuild the launcher**: `pip install pyinstaller`, then `launcher\build.bat`.

**Translations**: every visible text is written as `T("English", "Français")` in the code.

**Publish an update**

1. Bump `VERSION` in `app/noyau/__init__.py` and `app/lightapm.py`, and add the changes to `app/noyau/nouveautes.py`.
2. Run `python outils/publier.py`: it runs the tests and writes `version.json` with the hash of every file.
3. Push to `main`.

On the next launch, or within 4 hours if it's already open, the app offers the update, downloads the files that changed, checks their hashes, then restarts and
shows "What's new". If anything is missing, nothing is replaced.
</details>

<br>

<div align="center">
<sub>Made by <a href="https://github.com/Kaiokrr">Kaiokrr</a> · Code under the <a href="LICENSE">MIT license</a>: free to use, modify and share</sub>
</div>
