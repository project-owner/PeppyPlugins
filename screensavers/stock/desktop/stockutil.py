# Copyright 2022-2024 Peppy Player peppy.player@gmail.com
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
# along with Peppy Player. If not, see <http://www.gnu.org/licenses/>.

import threading
import logging
import random
import requests

from ui.card.card import HEADER_FOOTER_BGR, LABEL, DETAIL_VALUE, SCREEN_BGR, ICON_LABEL, SHADOW, UNIT, DETAILS, \
    DETAIL_LABEL, TREND_UP_COLOR, TREND_DOWN_COLOR, VALUE, COLOR_THEME, TREND, TREND_UP, BLACK, TREND_DOWN, \
    CHANGE_VALUE, CHANGE_PERCENT
from util.config import LABELS
from itertools import cycle
from screensaver.stock.desktop.headers import HEADERS

class StockUtil(object):
    """ Stock utility class """

    lock = threading.RLock()

    def __init__(self, util, tickers):
        """ Initializer 
        
        :param util: utility object
        :param tickers: list of tickers
        """
        self.util = util
        self.config = util.config
        self.tickers = tickers
        self.thread_flags = {}
        for t in self.tickers:
            self.thread_flags[t] = False

        original_theme = {
            SCREEN_BGR: (0, 0, 0, 0),
            HEADER_FOOTER_BGR: (20, 90, 100, 100),
            LABEL: (160, 190, 210),
            VALUE: (255, 190, 120),
            SHADOW: BLACK,
            DETAIL_LABEL: (160, 190, 210),
            DETAIL_VALUE: (255, 190, 120),
            TREND_UP_COLOR: (80, 210, 140),
            TREND_DOWN_COLOR: (230, 100, 180)
        }
        pink_theme = {
            SCREEN_BGR: (0, 0, 0, 0),
            HEADER_FOOTER_BGR: (50, 20, 50, 100),
            LABEL: (210, 180, 210),
            VALUE:  (210, 180, 210),
            SHADOW: BLACK,
            DETAIL_LABEL: (170, 140, 170),
            DETAIL_VALUE:  (210, 180, 210),
            TREND_UP_COLOR: (80, 210, 140),
            TREND_DOWN_COLOR: (230, 100, 180)
        }
        blue_theme = {
            SCREEN_BGR: (0, 0, 0, 0),
            HEADER_FOOTER_BGR: (20, 20, 60, 100),
            LABEL: (110, 150, 190),
            VALUE: (140, 180, 220),
            SHADOW: BLACK,
            DETAIL_LABEL: (110, 150, 190),
            DETAIL_VALUE: (140, 180, 220),
            TREND_UP_COLOR: (80, 210, 140),
            TREND_DOWN_COLOR: (230, 100, 180)
        }
        orange_theme = {
            SCREEN_BGR: (0, 0, 0, 0),
            HEADER_FOOTER_BGR: (80, 20, 0, 100),
            LABEL: (220, 160, 120),
            VALUE: (255, 180, 160),
            SHADOW: BLACK,
            DETAIL_LABEL: (220, 160, 120),
            DETAIL_VALUE: (255, 180, 160),
            TREND_UP_COLOR: (80, 210, 140),
            TREND_DOWN_COLOR: (230, 100, 180)
        }

        self.color_theme = [original_theme, pink_theme, blue_theme, orange_theme]
        self.color_theme_indexes = cycle(range(len(self.color_theme)))

    def get_color_theme(self):
        """ Get next color theme
        
        :return: color theme dictionary
        """
        i = next(self.color_theme_indexes)
        return self.color_theme[i]

    def get_formatted_value(self, value):
        """ Get formatted value string
        
        :param value: value to format

        :return: formatted value
        """
        return f"{value:5.2f}"

    def get_crumb(self, session):
        """ Get crumb (kind of session key)

        :param session: session object

        :return: crumb string
        """
        try:
            DEFAULT_SESSION_URL = "https://finance.yahoo.com"
            session.get(DEFAULT_SESSION_URL, allow_redirects=True)
            response = session.get("https://query2.finance.yahoo.com/v1/test/getcrumb")
            if response:
                return response.text
        except Exception as e:
            logging.debug(e)

        return None

    def get_stock_info(self, ticker):
        """ Get stock information from Yahoo Finance chart endpoint

        :param ticker: stock ticker
        :return: stock info dictionary or None
        """
        if not hasattr(self, "cache"):
            self.cache = {}

        meta = None
        for sub in ("query1", "query2"):
            try:
                host = sub + ".finance." + "yahoo.com"
                url = f"https://{host}/v8/finance/chart/{ticker}?interval=1d&range=1d"
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "application/json",
                }
                response = requests.get(url, headers=headers, timeout=6).json()
                meta = response["chart"]["result"][0]["meta"]
                if meta:
                    break
            except Exception as e:
                logging.debug(e)

        if not meta:
            return self.cache.get(ticker)

        open_price = meta.get("regularMarketOpen") or meta.get("previousClose") or 0.0
        old_price = meta.get("chartPreviousClose") or meta.get("previousClose") or 0.0
        high_price = meta.get("regularMarketDayHigh") or 0.0
        low_price = meta.get("regularMarketDayLow") or 0.0
        current = meta.get("regularMarketPrice") or 0.0

        details = [
            (self.config[LABELS]["open"], self.get_formatted_value(open_price), ""),
            (self.config[LABELS]["close"], self.get_formatted_value(old_price), ""),
            (self.config[LABELS]["high"], self.get_formatted_value(high_price), ""),
            (self.config[LABELS]["low"], self.get_formatted_value(low_price), "")
        ]

        change = old_price - current
        change_value = self.get_formatted_value(abs(change))
        change_percent = self.get_formatted_value((abs(change) * 100) / old_price) if old_price else "0.00"

        if change < 0:
            trend = TREND_UP
        elif change > 0:
            trend = TREND_DOWN
        else:
            trend = None

        info = {
            LABEL: meta.get("shortName") or ticker,
            ICON_LABEL: meta.get("symbol") or ticker,
            COLOR_THEME: self.get_color_theme(),
            VALUE: current,
            UNIT: meta.get("currency") or "",
            DETAILS: details,
            TREND: trend,
            CHANGE_VALUE: change_value,
            CHANGE_PERCENT: change_percent
        }
        self.cache[ticker] = info
        return info
