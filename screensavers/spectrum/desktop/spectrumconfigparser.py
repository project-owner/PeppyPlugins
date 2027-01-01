# Copyright 2022-2026 PeppyMeter peppy.player@gmail.com
# 
# This file is part of PeppyMeter.
# 
# PeppyMeter is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
# 
# PeppyMeter is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
# 
# You should have received a copy of the GNU General Public License
# along with PeppyMeter. If not, see <http://gnu.org>.

import os
import re
import logging

from configparser import ConfigParser

SPECTRUM_FOLDER = "spectrum.folder"
PACKAGE_SCREENSAVER = "screensaver"
SCREEN_INFO = "screen.info"
WIDTH = "width"
HEIGHT = "height"
DEPTH = "depth"
FRAME_RATE = "frame.rate"
FILE_PLUGIN_CONFIG = "screensaver-config.txt"
FILE_CONFIG = "config.txt"
FILE_SPECTRUM_CONFIG = "spectrum.txt"
"spectrum" = "spectrum"
EXIT_ON_TOUCH = "exit.on.touch"
USE_LOGGING = "use.logging"
USE_TEST_DATA = "use.test.data"
WEB_BGR = "web.bgr"

DEFAULT_DEPTH = 32

CURRENT = "current"
PLUGIN_CONFIGURATION = "Plugin Configuration"
UPDATE_PERIOD = "update.period"
MAX_VALUE = "max.value"
PIPE_NAME = "pipe.name"
SIZE = "size"
UPDATE_UI_INTERVAL = "update.ui.interval"

SDL_ENV = "sdl.env"
FRAMEBUFFER_DEVICE = "framebuffer.device"
MOUSE_DEVICE = "mouse.device"
MOUSE_DRIVER = "mouse.driver"
MOUSE_ENABLED = "mouse.enabled"
VIDEO_DRIVER = "video.driver"
VIDEO_DISPLAY = "video.display"
DOUBLE_BUFFER = "double.buffer"
NO_FRAME = "no.frame"

ORIGIN_X = "origin.x"
ORIGIN_Y = "origin.y"
SPECTRUM_X = "spectrum.x"
SPECTRUM_Y = "spectrum.y"
BGR_TYPE = "bgr.type"
BGR_COLOR = "bgr.color"
BGR_GRADIENT = "bgr.gradient"
BGR_FILENAME = "bgr.filename"
FGR_FILENAME = "fgr.filename"
REFLECTION_TYPE = "reflection.type"
REFLECTION_COLOR = "reflection.color"
REFLECTION_GRADIENT = "reflection.gradient"
REFLECTION_FILENAME = "reflection.filename"
REFLECTION_GAP = "reflection.gap"
BAR_TYPE = "bar.type"
BAR_COLOR = "bar.color"
BAR_GRADIENT = "bar.gradient"
BAR_FILENAME = "bar.filename"
BAR_WIDTH = "bar.width"
BAR_HEIGHT = "bar.height"
BAR_GAP = "bar.gap"
STEPS = "steps"
TOPPING_HEIGHT = "topping.height"
TOPPING_STEP = "topping.step"

AVAILABLE_SPECTRUM_NAMES = "available.spectrum.names"
PIPE_BUFFER_SIZE = "pipe.buffer.size"
PIPE_POLLING_INTERVAL = "pipe_polling_inerval"
PIPE_SIZE = "pipe_size"
SCREEN_WIDTH = "screen.width"
SCREEN_HEIGHT = "screen.height"

TEST_DATA = {
    "test0": [0] * 30,
    "test1": list((98, 76, 84, 56, 64, 45, 78, 54, 37, 48, 53, 34, 66, 48, 24, 39, 58, 46, 34, 43, 25, 46, 62, 53, 36, 48, 87, 52, 36, 44)),
    "test2": list((42, 65, 34, 84, 56, 27, 48, 76, 53, 33, 24, 45, 64, 37, 28, 43, 65, 82, 74, 58, 26, 48, 62, 45, 18, 35, 53, 28, 36, 56)),
    "test3": list((63, 47, 78, 54, 32, 18, 42, 62, 68, 55, 34, 57, 74, 74, 61, 42, 24, 46, 68, 44, 48, 79, 69, 46, 27, 54, 33, 65, 86, 58)),
    "test4": [[0] * 30, [25] * 30, [50] * 30, [75] * 30, [100] * 30, [75] * 30, [50] * 30, [25] * 30]
}

class SpectrumConfigParser(object):
    """ Configuration file parser """
    
    def __init__(self, spectrum_folder=None):
        """ Initializer

        :param spectrum_folder: spectrum folder
        """
        self.config = self.get_config(spectrum_folder)
        self.spectrum_configs = self.get_spectrum_configs()

    def get_config(self, spectrum_folder):
        """ Parse the screensaver-config.txt (or config.txt) file
        
        :return: dictionary with properties from the config file
        """
        plugin_cfg_path = self.get_path(FILE_PLUGIN_CONFIG)
        legacy_cfg_path = self.get_path(FILE_CONFIG)
        config_path = plugin_cfg_path if os.path.isfile(plugin_cfg_path) else legacy_cfg_path

        if not os.path.exists(config_path):
            print(f"Cannot read file: {config_path}")
            os._exit(0)

        c = ConfigParser()
        c.read(config_path, encoding="utf-8")
        main_sec = PLUGIN_CONFIGURATION if c.has_section(PLUGIN_CONFIGURATION) else CURRENT

        spectrum = c.get(main_sec, "spectrum", fallback="")
        config = {}
        
        if "," in spectrum:
            names = spectrum.split(",")
            config[AVAILABLE_SPECTRUM_NAMES] = list(map(str.strip, names))
        else:
            if spectrum == None or len(spectrum.strip()) == 0:
                config[AVAILABLE_SPECTRUM_NAMES] = None
            else:    
                config[AVAILABLE_SPECTRUM_NAMES] = [spectrum]

        width = c.getint(main_sec, SCREEN_WIDTH, fallback=800)
        height = c.getint(main_sec, SCREEN_HEIGHT, fallback=480)
        cfg_folder = (c.get(main_sec, SPECTRUM_FOLDER, fallback="") or "").strip()

        if cfg_folder:
            config[SPECTRUM_FOLDER] = cfg_folder
        elif spectrum_folder and str(spectrum_folder).strip():
            config[SPECTRUM_FOLDER] = str(spectrum_folder).strip()
        else:
            config[SPECTRUM_FOLDER] = f"{width}x{height}"

        config[UPDATE_PERIOD] = c.getint(main_sec, UPDATE_PERIOD, fallback=10)
        config[PIPE_NAME] = c.get(main_sec, PIPE_NAME, fallback="/home/peppy/myfifosa")
        config[PIPE_BUFFER_SIZE] = 1048576
        config[MAX_VALUE] = c.getint(main_sec, MAX_VALUE, fallback=100)
        config[SIZE] = c.getint(main_sec, SIZE, fallback=30)
        config[UPDATE_UI_INTERVAL] = c.getfloat(main_sec, UPDATE_UI_INTERVAL, fallback=0.04)
        config[PIPE_POLLING_INTERVAL] = config[UPDATE_UI_INTERVAL] / 10
        config[PIPE_SIZE] = 4 * config[SIZE]
        config[DEPTH] = c.getint(main_sec, DEPTH, fallback=DEFAULT_DEPTH)
        config[EXIT_ON_TOUCH] = c.getboolean(main_sec, EXIT_ON_TOUCH, fallback=False)
        config[USE_LOGGING] = c.getboolean(main_sec, USE_LOGGING, fallback=False)
        config[USE_TEST_DATA] = c.get(main_sec, USE_TEST_DATA, fallback="")
        config[WEB_BGR] = c.getboolean(main_sec, WEB_BGR, fallback=False)

        config[FRAMEBUFFER_DEVICE] = c.get(SDL_ENV, FRAMEBUFFER_DEVICE, fallback="/dev/fb1")
        config[MOUSE_DEVICE] = c.get(SDL_ENV, MOUSE_DEVICE, fallback="/dev/input/touchscreen")
        config[MOUSE_DRIVER] = c.get(SDL_ENV, MOUSE_DRIVER, fallback="TSLIB")
        config[MOUSE_ENABLED] = c.getboolean(SDL_ENV, MOUSE_ENABLED, fallback=True)
        config[VIDEO_DRIVER] = c.get(SDL_ENV, VIDEO_DRIVER, fallback="dummy")
        config[VIDEO_DISPLAY] = c.get(SDL_ENV, VIDEO_DISPLAY, fallback=":0")
        config[DOUBLE_BUFFER] = c.getboolean(SDL_ENV, DOUBLE_BUFFER, fallback=True)
        config[NO_FRAME] = c.getboolean(SDL_ENV, NO_FRAME, fallback=False)

        config[WIDTH] = width
        config[HEIGHT] = height

        img_folder = os.path.join(os.getcwd(), PACKAGE_SCREENSAVER, "spectrum", "images", config[SPECTRUM_FOLDER])
        legacy_folder = os.path.join(os.getcwd(), PACKAGE_SCREENSAVER, "spectrum", config[SPECTRUM_FOLDER])
        if not os.path.isdir(img_folder) and not os.path.isdir(legacy_folder):
            logging.debug(f"Not supported screen size: {config[SPECTRUM_FOLDER]}")
            os._exit(0)

        return config

    def get_spectrum_configs(self):
        """ Parse size specific configuration file (spectrum.txt)
        
        :return: dictionary with properties from the spectrum.txt
        """
        spectrum_config_path = self.get_path(FILE_SPECTRUM_CONFIG, self.config[SPECTRUM_FOLDER])
        if not os.path.exists(spectrum_config_path):
            print(f"Cannot read file: {spectrum_config_path}")
            os._exit(0)

        c = ConfigParser()
        c.read(spectrum_config_path, encoding="utf-8")
        config = []
        names = c.sections()
        if self.config[AVAILABLE_SPECTRUM_NAMES] == None:
            sections = names
        else:
            sections = [v for v in self.config[AVAILABLE_SPECTRUM_NAMES] if v in names]  
        
        for section in sections:
            spectrum = {}
            spectrum[ORIGIN_X] = c.getint(section, ORIGIN_X)
            spectrum[ORIGIN_Y] = c.getint(section, ORIGIN_Y)
            spectrum[SPECTRUM_X] = c.getint(section, SPECTRUM_X)
            spectrum[SPECTRUM_Y] = c.getint(section, SPECTRUM_Y)
            spectrum[BGR_TYPE] = c.get(section, BGR_TYPE)
            spectrum[BGR_COLOR] = self.get_color(c.get(section, BGR_COLOR, fallback=None))
            spectrum[BGR_GRADIENT] = self.get_gradient(c.get(section, BGR_GRADIENT, fallback=None))
            spectrum[BGR_FILENAME] = c.get(section, BGR_FILENAME, fallback=None)
            spectrum[REFLECTION_TYPE] = c.get(section, REFLECTION_TYPE, fallback=None)
            spectrum[REFLECTION_COLOR] = self.get_color(c.get(section, REFLECTION_COLOR, fallback=None))
            spectrum[REFLECTION_GRADIENT] = self.get_gradient(c.get(section, REFLECTION_GRADIENT, fallback=None))
            spectrum[REFLECTION_FILENAME] = c.get(section, REFLECTION_FILENAME, fallback=None)
            spectrum[REFLECTION_GAP] = c.getint(section, REFLECTION_GAP, fallback=None)
            spectrum[BAR_TYPE] = c.get(section, BAR_TYPE)
            spectrum[BAR_COLOR] = self.get_color(c.get(section, BAR_COLOR, fallback=None))
            spectrum[BAR_GRADIENT] = self.get_gradient(c.get(section, BAR_GRADIENT, fallback=None))
            spectrum[BAR_FILENAME] = c.get(section, BAR_FILENAME, fallback=None)
            spectrum[BAR_WIDTH] = c.getint(section, BAR_WIDTH)
            spectrum[BAR_HEIGHT] = c.getint(section, BAR_HEIGHT)
            spectrum[BAR_GAP] = c.getint(section, BAR_GAP)
            spectrum[TOPPING_HEIGHT] = self.get_int(c.get(section, TOPPING_HEIGHT))
            spectrum[TOPPING_STEP] = self.get_int(c.get(section, TOPPING_STEP))
            spectrum[FGR_FILENAME] = c.get(section, FGR_FILENAME, fallback=None)
            spectrum[STEPS] = c.getint(section, STEPS)

            config.append(spectrum)
        
        return config

    def get_int(self, val):
        """ Parse string as integer """
        if val is None or len(val.strip()) == 0:
            return None
        return int(val)

    def get_color(self, val):
        """ Parse single color section e.g. 255, 255, 255 """
        if val is None or len(val.strip()) == 0:
            return None
        a = val.split(",")
        return tuple(int(e) for e in a)

    def get_gradient(self, val):
        """ Parse gradient section e.g. (255,255,255),(0,0,0) """
        if val is None or len(val.strip()) == 0:
            return None
        gradient = []
        colors_str = re.findall(r'\(.*?\)', val.strip())
        for color in colors_str:
            c = self.get_color(color.strip()[1 : -1])
            gradient.append(c)
        return gradient

    def get_path(self, filename, size=""):
        """ Prepare path inside screensaver/spectrum/images/ (or fallback to screensaver/spectrum/) """
        base_dir = os.path.join(os.getcwd(), PACKAGE_SCREENSAVER, "spectrum")
        if size:
            img_path = os.path.join(base_dir, "images", size, filename)
            if os.path.exists(img_path):
                return img_path
            return os.path.join(base_dir, size, filename)
        return os.path.join(base_dir, filename)
