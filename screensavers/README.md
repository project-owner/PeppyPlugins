# Peppy Player Screensaver Plugins

This folder contains self-contained screensaver plugins for [Peppy Player](https://github.com). Each subfolder represents a standalone screensaver plugin that can be discovered locally or browsed, installed, updated, and removed directly from the Peppy Player **Config Web UI** (`Plugins` → `Screensavers` → `Plugin Manager`).

---

## 1. Plugin Directory Structure

Every screensaver plugin lives in its own lowercase directory (`<plugin-id>/`) and follows this layout:

```text
<plugin-id>/
├── screensaver-config.txt          # Plugin metadata and user-configurable settings
├── plugin.png                      # 100×100 PNG preview card icon shown in Plugin Manager
├── requirements.txt                # (Optional) Additional pip dependencies
├── desktop/
│   ├── __init__.py
│   └── <plugin-id>.py              # Pygame screensaver implementation for Desktop UI
├── web/
│   ├── <plugin-id>.js              # (Optional) Live renderer for Classic Web UI
│   └── config.js                   # (Optional) Custom configuration editor for Config Web UI
├── images/
│   ├── <plugin-id>-line.svg        # Monochrome outline icon for the Screensaver menu
│   ├── <plugin-id>-original.svg    # Full-color vector icon
│   └── ...                         # Any theme folders or image assets used by the plugin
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
| **`screensaver-config.txt`** | Yes | INI-style configuration file containing `[Plugin Metadata]` (version, runtime flags, dependencies, WebSocket usage, built-in flag) and `[Plugin Configuration]` (user-editable settings shown in Config Web UI). |
| **`plugin.png`** | Yes | `100×100` pixel PNG thumbnail displayed on the left side of the plugin card in **Plugin Manager**. |
| **`desktop/<plugin-id>.py`** | Yes | Python module implementing the Pygame screensaver class (`<PluginId>`, e.g. `Clock`, `PeppyMeter`). Inherits from `Screensaver` and implements `start()`, `update()`, `refresh()`, and `stop()`. |
| **`resources/labels-*.properties`** | Yes | Localized key-value label bundles. At minimum, `labels-en.properties` must define `name = ...` (menu & card title) and `description = ...` (card summary). |
| **`images/<plugin-id>-line.svg`** | Yes | Vector icon rendered on the screensaver selection button in Desktop UI and Classic Web UI. |
| **`web/config.js`** | No | Custom JavaScript configuration UI mounted inside Config Web UI when the user selects the plugin in the sidebar. If omitted, Peppy automatically renders a generic form from `screensaver-config.txt`. |
| **`web/<plugin-id>.js`** | No | Client-side JavaScript renderer for screensavers that stream real-time data over WebSocket (`use.websocket = True`) to Classic Web UI. |
| **`requirements.txt`** | No | Standard pip requirements file listing external Python packages installed automatically when the plugin is downloaded. |

---

## 3. `screensaver-config.txt` Format

`screensaver-config.txt` separates system metadata from user settings:

```ini
[Plugin Metadata]
version = 1.0.0
author = Peppy Player
built.in = False
use.websocket = False
internally.refreshed = False
requires.internet = True
show.in.info.popup = False
info.popup.order = 100
pass.song.info = False
excluded.modes =
startup.usage.flag =
python.dependencies = requests

[Plugin Configuration]
update.period = 60
```

* **`version`**: Semantic version (`MAJOR.MINOR.PATCH`). When a newer version is published in `PeppyPlugins`, **Plugin Manager** displays an **Update** button on the installed plugin card.
* **`author`**: Plugin creator name.
* **`built.in`**: `True` for core bundled screensavers (`clock`, `slideshow`, `peppymeter`, `spectrum`) that cannot be deleted; `False` for downloadable plugins.
* **`use.websocket`**: `True` if the screensaver pushes live JSON frames to Classic Web UI over `/ws`.
* **`internally.refreshed`**: `True` for visualizers (`peppymeter`, `spectrum`) that drive their own high-FPS refresh loop directly instead of relying on the dispatcher's periodic timer.
* **`requires.internet`**: `True` if the screensaver requires an active internet connection (automatically disabled in offline mode).
* **`show.in.info.popup`**: `True` to include this screensaver in the Player screen's Info Popup menu when installed.
* **`info.popup.order`**: Integer controlling the sort order of items inside the Player Info Popup (lower numbers appear first, e.g., `1` for `clock`, `2` for `peppyweather`, `3` for `lyrics`).
* **`pass.song.info`**: `True` to pass the current track/title (`state.album`) to the screensaver when launched from the Player Info Popup (used by `lyrics`).
* **`excluded.modes`**: Comma-separated player modes where this screensaver should be hidden from the Info Popup (e.g., `archive, podcasts, audiobooks, ya-streams`).
* **`startup.usage.flag`**: Optional key in `[usage]` of `config.txt` (e.g., `vu.meter`, `spectrum`) that pre-initializes the screensaver at startup when enabled.
* **`python.dependencies`**: Comma-separated PyPI package names (for example `requests`, `beautifulsoup4`, `psutil`) that Peppy verifies and installs via `pip` during plugin installation.
* **`[Plugin Configuration]`** *(and any additional custom sections)*: Key-value settings edited by the user in Config Web UI and read at runtime by the plugin.

---

## 4. How Plugins Appear in Plugin Manager

In **Config Web UI** (`Plugins` → `Screensavers` → `Plugin Manager`), each plugin is rendered as a horizontal card divided into **Installed Plugins** (top) and **Available on GitHub** (bottom). All installed screensaver plugins are automatically active in the player's **Screensavers** menu:

```text
┌──────────────┬──────────────────────────────────────────────────────┐
│              │  Plugin Name                                 v1.0.0  │
│  plugin.png  │  Localized description from labels-*.properties      │
│  (100×100)   │  [dependency-chip]                                   │
│              ├──────────────────────────────────────────────────────┤
│              │                                [Update]  [Delete / ⬇]│
└──────────────┴──────────────────────────────────────────────────────┘
```

* **Icon (`plugin.png`)**: `100×100` preview image loaded locally for installed plugins (`/screensaver/plugin/<id>/plugin.png`) or directly from GitHub for available plugins. Clicking an installed plugin's icon or title opens its settings page.
* **Title & Version**: Localized `name` from `resources/labels-<lang>.properties` alongside `version` from `[Plugin Metadata]`.
* **Description**: Localized `description` explaining what the screensaver displays.
* **Dependency Badges**: Chips listing external Python packages declared in `python.dependencies` (such as `requests` or `psutil`) so users know what packages will be installed.
* **Update Button** *(Installed Plugins)*: Appears automatically when the version in `PeppyPlugins` is higher than the locally installed version. Preserves existing user settings in `screensaver-config.txt`.
* **Delete Button** *(Installed non-built-in Plugins)*: Removes the plugin folder, refreshes the menu, and stops the screensaver gracefully if it is currently running.
* **Install Button** *(Available on GitHub)*: Downloads the plugin into `screensaver/<id>/`, installs any required Python dependencies, and refreshes all active UIs immediately.

---

## 5. Catalog Index (`plugins.json`)

The `screensavers/plugins.json` file indexes all available screensaver plugins for fast catalog browsing in **Plugin Manager**:

```json
{
  "screensavers": [
    {
      "id": "horoscope",
      "version": "1.0.0",
      "author": "Peppy Player",
      "name": {
        "en": "Horoscope",
        "de": "Horoskop"
      },
      "description": {
        "en": "Daily horoscope screensaver for all zodiac signs"
      },
      "dependencies": ["requests", "beautifulsoup4"],
      "previewUrl": "https://githubusercontent.com"
    }
  ]
}
```

When adding or updating a plugin in `PeppyPlugins/screensavers/`:
1. Place the complete `<plugin-id>/` directory inside `screensavers/`.
2. Include a `100×100` `plugin.png` icon (or add a generator entry in `screensavers/create-icons.py` and run `python create-icons.py`).
3. Update `screensavers/plugins.json` with the plugin's `id`, `version`, localized `name` and `description`, and `dependencies`.
