# Peppy Player Game Plugins

This folder contains self-contained interactive touch game plugins for [Peppy Player](https://github.com). Each subfolder represents a standalone game plugin that can be discovered locally or browsed, installed, updated, and removed directly from the Peppy Player **Config Web UI** (`Plugins` → `Games` → `Plugin Manager`).

---

## 1. Game Plugin Directory Structure

Every game plugin lives in its own lowercase directory (`<game-id>/`) and follows this layout:

```text
<game-id>/
├── game-config.txt                 # Plugin metadata and user-configurable settings
├── plugin.png                      # 100×100 PNG preview card icon shown in Plugin Manager
├── requirements.txt                # (Optional) Additional pip dependencies
├── desktop/
│   ├── __init__.py
│   ├── <game-id>.py                # Pygame GameScreen subclass for Desktop & Web UI
│   └── <game-id>util.py            # (Optional) Game logic, board state, or API utility
├── web/
│   └── config.js                   # (Optional) Custom configuration editor for Config Web UI
├── images/
│   ├── <game-id>-line.svg          # Monochrome outline icon for the Games hub menu
│   ├── <game-id>-original.svg      # Full-color vector icon
│   └── ...                         # Any game sprites, pieces, or board assets
└── resources/
    ├── labels-en.properties        # English display name, description, and UI labels (required)
    ├── labels-cs.properties        # Czech localization
    ├── labels-de.properties        # German localization
    ├── labels-es.properties        # Spanish localization
    ├── labels-fr.properties        # French localization
    ├── labels-it.properties        # Italian localization
    ├── labels-nl.properties        # Dutch localization
    ├── labels-pl.properties        # Polish localization
    └── labels-ru.properties        # Russian localization
```

---

## 2. Purpose of Each File & Folder

| File / Folder | Required | Description |
| :--- | :---: | :--- |
| **`game-config.txt`** | Yes | INI-style configuration file containing `[Plugin Metadata]` (version, author, dependencies, built-in flag) and `[Plugin Configuration]` (user-editable settings shown in Config Web UI). |
| **`plugin.png`** | Yes | `100×100` pixel PNG thumbnail displayed on the left side of the game card in **Plugin Manager**. |
| **`desktop/<game-id>.py`** | Yes | Python module implementing a subclass of `GameScreen` (`ui.screen.gamescreen.GameScreen`). Automatically discovered and launched by `GamePluginManager`. |
| **`desktop/<game-id>util.py`** | No | Helper module encapsulating game rules, puzzle generation, or external API calls (imported via `from game.<game-id>.desktop.<game-id>util import ...`). |
| **`resources/labels-*.properties`** | Yes | Localized key-value label bundles. At minimum, `labels-en.properties` must define `name = ...` (hub & card title) and `description = ...` (card summary), plus any in-game button/status labels. |
| **`images/<game-id>-line.svg`** | Yes | Vector icon rendered on the game selection button in Desktop UI and Classic Web UI. |
| **`web/config.js`** | No | Custom JavaScript configuration editor mounted inside Config Web UI. Only games providing `web/config.js` appear in the **Games** sidebar menu. |
| **`requirements.txt`** | No | Standard pip requirements file listing external Python packages installed automatically when the game is downloaded. |

---

## 3. `game-config.txt` Format

`game-config.txt` separates system metadata from user-configurable game options:

```ini
[Plugin Metadata]
version = 1.0.0
author = Peppy Player
built.in = False
python.dependencies = requests

[Plugin Configuration]
```

* **`version`**: Semantic version (`MAJOR.MINOR.PATCH`). When a newer version is published in `PeppyPlugins/games/`, **Plugin Manager** displays an **Update** button on the installed game card.
* **`author`**: Plugin creator name.
* **`built.in`**: `True` for core pre-installed games (`sudoku`, `chesspuzzles`, `trivia`, `minesweeper`) that cannot be deleted; `False` for optional/downloadable games (`blackjack`, `puzzle`, or third-party games).
* **`python.dependencies`**: Comma-separated PyPI package names (such as `requests`) that Peppy verifies and installs via `pip` during installation.
* **`[Plugin Configuration]`** *(and any custom sections)*: Optional key-value settings edited by the user in Config Web UI and read at runtime by the game.

---

## 4. How Games Appear in Plugin Manager

In **Config Web UI** (`Plugins` → `Games` → `Plugin Manager`), each game is rendered as a horizontal card divided into **Installed Plugins** (top) and **Available on GitHub** (bottom). All installed game plugins automatically appear in the player's **Games** selection hub:

```text
┌──────────────┬──────────────────────────────────────────────────────┐
│              │  Game Name                                   v1.0.0  │
│  plugin.png  │  Localized description from labels-*.properties      │
│  (100×100)   │  [dependency-chip]                                   │
│              ├──────────────────────────────────────────────────────┤
│              │                                [Update]  [Delete / ⬇]│
└──────────────┴──────────────────────────────────────────────────────┘
```

* **Icon (`plugin.png`)**: `100×100` preview image loaded locally for installed games (`/game/plugin/<id>/plugin.png`) or directly from GitHub for available games.
* **Title & Version**: Localized `name` from `resources/labels-<lang>.properties` alongside `version` from `[Plugin Metadata]`.
* **Description**: Localized `description` summarizing the gameplay.
* **Dependency Badges**: Chips listing external Python packages declared in `python.dependencies`.
* **Update Button** *(Installed Games)*: Appears automatically when the version in `PeppyPlugins/games/` is higher than the locally installed version. Preserves existing user settings in `game-config.txt`.
* **Delete Button** *(Installed non-built-in Games)*: Removes the game folder, exits the game screen if currently open, and refreshes the **Games** hub immediately.
* **Install Button** *(Available on GitHub)*: Downloads the game into `game/<id>/`, installs any required Python dependencies, and refreshes all active UIs immediately.

---

## 5. Catalog Index (`games/plugins.json`)

The `games/plugins.json` file holds a JSON array indexing all available game plugins for fast catalog browsing in **Plugin Manager**:

```json
[
  {
    "id": "blackjack",
    "version": "1.0.0",
    "author": "Peppy Player",
    "name": {
      "en": "Blackjack",
      "de": "Blackjack"
    },
    "description": {
      "en": "Classic 6-deck Blackjack card game with Hit, Stand, and Double",
      "de": "Klassisches Blackjack-Kartenspiel mit 6 Kartendecks"
    },
    "dependencies": []
  }
]
```

When adding or updating a game in `PeppyPlugins/games/`:
1. Place the complete `<game-id>/` directory inside `games/`.
2. Include a `100×100` `plugin.png` icon (or add a generator entry in `games/create-icons.py` and run `python create-icons.py`).
3. Add or update the game's entry in `games/plugins.json` with its `id`, `version`, localized `name` and `description`, and `dependencies`.
