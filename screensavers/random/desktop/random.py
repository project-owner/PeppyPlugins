# Copyright 2018-2026 Peppy Player peppy.player@gmail.com
#
# This file is part of Peppy Player.
#
# Peppy Player is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Peppy Player is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Peppy Player. If not, see <http://gnu.org>.

import logging
from random import shuffle
from screensaver.screensaver import Screensaver, PLUGIN_CONFIGURATION
from util.config import VUMETER, SPECTRUM, RANDOM, SCREEN_INFO, FRAME_RATE

BUILTIN_VISUAL_SAVERS = [VUMETER, SPECTRUM]


class Random(Screensaver):
    """Random screensaver plug-in.
    Loads installed savers defined in configuration file and runs them in random order.
    """

    def __init__(self, util):
        """Initializer

        :param util: utility object
        """
        self.name = RANDOM
        self.util = util
        plugin_folder = type(self).__name__.lower()
        Screensaver.__init__(self, self.name, util, plugin_folder)
        self.config = util.config
        self.frame_rate = self.config[SCREEN_INFO][FRAME_RATE]

        self.current_image = None
        self.current_image_folder = None
        self.current_volume = None
        self.current_song_info = None

        installed_ids = self._get_installed_saver_ids()
        s = self.plugin_config_file.get(PLUGIN_CONFIGURATION, "savers", fallback="")
        if s is None or len(s.strip()) == 0:
            candidates = list(installed_ids)
        else:
            raw_names = [item.strip() for item in s.split(",") if item.strip()]
            candidates = []
            for name in raw_names:
                if name == RANDOM:
                    continue
                if name in installed_ids:
                    candidates.append(name)
                else:
                    logging.debug(f"Random screensaver: skipping '{name}' (not installed)")

        shuffle(candidates)
        self.savers = {}
        self.saver_names = []
        for name in candidates:
            try:
                saver = self.util.load_screensaver(name)
                if saver is not None:
                    self.savers[name] = saver
                    self.saver_names.append(name)
            except Exception as exc:
                logging.debug(f"Random screensaver: failed to load '{name}': {exc}")

        self.saver_num = 0
        self.current_saver = None
        self.current_saver_name = None
        self.current_saver_update_period = self.update_period
        self.update_box = None
        self.cycle_num = 0
        self.visible = True

    def _get_installed_saver_ids(self):
        """Returns set of all installed plugin IDs plus built-in visual savers."""
        installed = set(BUILTIN_VISUAL_SAVERS)
        pm = getattr(self.util, "plugin_manager", None)
        if pm:
            for pid in pm.get_plugin_ids():
                if pid != RANDOM:
                    installed.add(pid)
        return installed

    def is_ready(self):
        """Check if at least one installed screensaver is available."""
        return len(self.saver_names) > 0

    def start(self):
        """Start screensaver"""
        pass

    def stop(self):
        """Stop screensaver"""
        if self.current_saver is not None:
            self.current_saver.stop()
            self.cycle_num = 0

    def set_image(self, image):
        """Set station image."""
        self.current_image = image
        if self.current_saver is not None:
            self.current_saver.set_image(self.current_image)

    def set_image_folder(self, state):
        """Set image folder."""
        self.current_image_folder = getattr(state, "cover_art_folder", None)
        if self.current_saver is not None:
            self.current_saver.set_image_folder(self.current_image_folder)

    def set_song_info(self, song_info):
        """Set song info which consists of artist name and song name."""
        self.current_song_info = song_info
        if self.current_saver is not None:
            self.current_saver.set_song_info(song_info)

    def set_volume(self, volume):
        """Set volume level."""
        self.current_volume = volume
        if self.current_saver is not None:
            self.current_saver.set_volume(volume)

    def update(self, area=None):
        """Update screensaver"""
        if self.current_saver is not None:
            if self.cycle_num >= self.current_saver_update_period * self.frame_rate:
                self.cycle_num = 0
                a = self.current_saver.refresh(init=True)
                if getattr(self, "start_callback", None) and self.current_saver is not None:
                    try:
                        from ui.state import State
                        s = State()
                        s.screen = self.current_saver
                        self.start_callback(s)
                    except Exception:
                        pass
                return a
            else:
                self.cycle_num += 1
                if self.current_saver_name == SPECTRUM:
                    return self.current_saver.refresh()
                else:
                    return self.current_saver.update()

    def refresh(self, init=False):
        """Draw screensaver"""
        if not self.saver_names:
            return None

        if self.current_saver is not None and len(self.saver_names) == 1:
            return None

        if self.current_saver is not None:
            self.current_saver.stop()

        chosen_saver = None
        chosen_name = None
        for _ in range(len(self.saver_names)):
            cand_name = self.saver_names[self.saver_num]
            cand_saver = self.savers[cand_name]
            self.saver_num = (self.saver_num + 1) % len(self.saver_names)
            try:
                if cand_saver.is_ready():
                    chosen_name = cand_name
                    chosen_saver = cand_saver
                    break
            except Exception:
                continue

        if chosen_saver is None:
            return None

        self.current_saver_name = chosen_name
        self.current_saver = chosen_saver

        if self.current_saver_name == VUMETER:
            self.current_saver_update_period = self.current_saver.random_meter_interval
        else:
            self.current_saver_update_period = self.current_saver.update_period

        self.current_saver.start_callback = self.start_callback

        try:
            self.current_saver.set_image(self.current_image)
            self.current_saver.set_volume(self.current_volume)
            self.current_saver.set_image_folder(self.current_image_folder)
            self.current_saver.set_song_info(self.current_song_info)
        except Exception:
            pass

        self.current_saver.start()
        a = self.current_saver.refresh()
        self.cycle_num = 0
        self.update_box = None

        if getattr(self, "start_callback", None) and self.current_saver is not None:
            try:
                from ui.state import State
                s = State()
                s.screen = self.current_saver
                self.start_callback(s)
            except Exception:
                pass

        return a

    def set_visible(self, flag):
        """Set savers visibility"""
        self.visible = flag
        for key in self.savers:
            saver = self.savers[key]
            if hasattr(saver, "set_visible"):
                saver.set_visible(flag)
            else:
                saver.visible = flag

    @property
    def components(self):
        """Delegates components to the currently active child screensaver."""
        if self.current_saver is not None:
            return getattr(self.current_saver, "components", [])
        return []

    def is_empty(self):
        """Returns True if the active child screensaver has no components."""
        return len(self.components) == 0
