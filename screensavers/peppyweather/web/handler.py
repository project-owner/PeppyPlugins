import configparser
from datetime import datetime
import os
from tornado.web import StaticFileHandler

from screensaver.screensaver import PLUGIN_CONFIGURATION
from screensaver.peppyweather.desktop.weatherutil import (
    WeatherUtil, SPEED, TEMPERATURE, HUMIDITY, STATUS, SUNRISE, SUNSET, IMAGE_CODE
)
from util.config import CURRENT, LANGUAGE
from web.server.restapihandlers.base import BaseRestApiHandler

WEATHER_FOLDER = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
WEATHER_ICONS_FOLDER = os.path.join(WEATHER_FOLDER, "images", "icons")
WEATHER_CACHE_SECONDS = 20 * 60


class WeatherHandler(BaseRestApiHandler):
    """REST API handler exposing PeppyWeather current conditions & forecast."""

    def initialize(self, peppy):
        super().initialize(peppy)

    def _find_config_path(self):
        for fname in ("screensaver-config.txt", "peppyweather-config.txt", "config.txt"):
            candidate = os.path.join(WEATHER_FOLDER, fname)
            if os.path.isfile(candidate):
                return candidate
        return ""

    def _get_weather_util(self):
        cfg_path = self._find_config_path()
        parser = configparser.ConfigParser()
        if cfg_path:
            parser.read(cfg_path, encoding="utf-8")

        section = PLUGIN_CONFIGURATION if parser.has_section(PLUGIN_CONFIGURATION) else (
            parser.sections()[0] if parser.sections() else PLUGIN_CONFIGURATION
        )

        city = parser.get(section, "city", fallback="").strip()
        lat = parser.get(section, "latitude", fallback="").strip()
        lon = parser.get(section, "longitude", fallback="").strip()
        unit = parser.get(section, "unit", fallback="f").strip() or "f"
        api_key = parser.get(section, "api.key", fallback="").strip() or getattr(self.util, "k3", "")

        weather_cfg = {
            LANGUAGE: self.util.get_weather_language_code(self.config[CURRENT][LANGUAGE])
        }

        cached = getattr(self.util, "_web_weather_state", None)
        if (
            cached
            and cached.get("lat") == lat
            and cached.get("lon") == lon
            and cached.get("unit") == unit
            and cached.get("lang") == weather_cfg[LANGUAGE]
        ):
            wu = cached["wu"]
        else:
            wu = WeatherUtil(self.util, api_key, weather_cfg, self.config["labels"], unit, WEATHER_FOLDER)
            self.util._web_weather_state = {
                "lat": lat,
                "lon": lon,
                "unit": unit,
                "lang": weather_cfg[LANGUAGE],
                "wu": wu
            }

        return wu, city, lat, lon

    def get(self):
        try:
            force = self.get_argument("force", "false").lower() in ("true", "1", "yes")
            wu, city, lat, lon = self._get_weather_util()

            if not lat or not lon:
                return self.write_json({"configured": False})

            now = datetime.now()
            last_ts = getattr(wu, "last_load_timestamp", None)
            if last_ts is not None:
                age = (now - last_ts).total_seconds()
                if age < WEATHER_CACHE_SECONDS and not force:
                    wu.last_load_timestamp = now
                    data = wu.load_json(lat, lon, force=False)
                    wu.last_load_timestamp = last_ts
                else:
                    data = wu.load_json(lat, lon, force=True)
            else:
                data = wu.load_json(lat, lon, force=force)

            if not data:
                return self.write_json({"configured": True, "available": False, "city": city})

            cond = wu.get_condition()
            wind = wu.get_wind()
            atm = wu.get_atmosphere()
            astro = wu.get_astronomy()
            unit_label = wu.get_units()
            mph_label = self.config["labels"].get("mph", "mph")

            forecast_items = []
            raw_daily = (wu.get_forecast() or {}).get("data") or []
            for day in raw_daily[1:7]:
                forecast_items.append({
                    "day": wu.get_weekday(day["time"]),
                    "high": wu.get_temperature(day.get("temperatureHigh", "")),
                    "low": wu.get_temperature(day.get("temperatureLow", "")),
                    "icon": day.get("icon", "unknown"),
                    "status": day.get("summary", "")
                })

            return self.write_json({
                "configured": True,
                "available": True,
                "city": city,
                "temp": cond.get(TEMPERATURE, ""),
                "unit": unit_label,
                "status": cond.get(STATUS, ""),
                "icon": cond.get(IMAGE_CODE, "unknown"),
                "humidity": atm.get(HUMIDITY, ""),
                "wind": f"{wind.get(SPEED, '')} {mph_label}".strip(),
                "sunrise": wu.get_time(astro[SUNRISE]),
                "sunset": wu.get_time(astro[SUNSET]),
                "forecast": forecast_items
            })
        except Exception as e:
            self.handle_error(e, "WeatherHandler.get error")


def get_routes(peppy):
    """Returns Tornado route tuples contributed by the peppyweather plugin."""
    return [
        ("/api/weather", WeatherHandler, {"peppy": peppy}),
        (r"/weathericon/(.*)", StaticFileHandler, {"path": WEATHER_ICONS_FOLDER}),
    ]
