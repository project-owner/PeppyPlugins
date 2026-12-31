# Copyright 2016-2024 PeppyMeter peppy.player@gmail.com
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
import math
import time
import statistics
import logging

from random import uniform
from threading import Thread
from screensaver.peppymeter.desktop.configfileparser import *
from util.config import VOLUME, PLAYER_SETTINGS
from collections import deque

if os.name == "nt":
    try:
        import pyaudiowpatch as pyaudio
        import numpy as np
        WASAPI_AVAILABLE = True
    except ImportError:
        pyaudio = None
        np = None
        WASAPI_AVAILABLE = False
else:
    pyaudio = None
    np = None
    WASAPI_AVAILABLE = False

SOURCE_CONSTANT = "constant"
SOURCE_NOISE = "noise"
SOURCE_SAW = "saw"
SOURCE_TRIANGLE = "triangle"
SOURCE_SINE = "sine"
SOURCE_PIPE = "pipe"
SOURCE_HTTP = "http"

MONO_ALGORITHM_MAXIMUM = "maximum"
MONO_ALGORITHM_AVERAGE = "average"

STEREO_ALGORITHM_NEW = "new"
STEREO_ALGORITHM_LOGARITHM = "logarithm"
STEREO_ALGORITHM_AVERAGE = "average"

INT16_MAX = 32768.0
WASAPI_DB_FLOOR = 45.0
SPECTRUM_NUM_BARS = 30
SPECTRUM_MIN_HZ = 30.0
SPECTRUM_MAX_HZ = 16000.0
SPECTRUM_DB_FLOOR = 72.0
SPECTRUM_TREBLE_BOOST_DB = 14.0

class DataSource(object):
    """ Provides methods to generate different types of audio signal. """
    
    def __init__(self, util):
        """ Initializer
        
        :param util: utility object
        """
        c = util.meter_config
        self.volume = util.config[PLAYER_SETTINGS][VOLUME]
        self.config = c[DATA_SOURCE]
        self.mono_algorithm = self.config[MONO_ALGORITHM]
        self.stereo_algorithm = self.config[STEREO_ALGORITHM]
        self.ds_type = self.config[TYPE]
        self.const = self.config[VOLUME_CONSTANT]
        self.pipe_name = self.config[PIPE_NAME]
        self.min = self.config[VOLUME_MIN]
        self.max_in_ui = self.config[VOLUME_MAX]
        self.max_in_pipe = self.config[VOLUME_MAX_IN_PIPE]
        
        self.v = 0
        self.step = self.config[STEP]
        self.pipe_size = 4
        self.PIPE_BUFFER_SIZE = 1048576 # as defined for Raspberry OS in /proc/sys/fs/pipe-max-size
        self.rng = list(range(int(self.min), int(self.max_in_ui)))
        self.double_rng = self.rng
        self.double_rng.extend(range(int(self.max_in_ui) - 1, int(self.min), -1))
        self.pipe = None
        self.wasapi_stream = None
        self.wasapi_pa = None
        self.wasapi_channels = 2
        self.wasapi_rate = 44100
        self.wasapi_peak_env = 0.05
        self.spectrum_values = [0] * SPECTRUM_NUM_BARS
        self.spectrum_listener = None
        self.use_wasapi = (os.name == "nt" and WASAPI_AVAILABLE)
        self.previous_left = self.previous_right = self.previous_mono = 0.0
        self.instant_vu = (0.0, 0.0, 0.0)
        self.run_flag = True
        self.polling_interval = self.config[POLLING_INTERVAL]
        self.pipe_polling_inerval = self.polling_interval / 10
        self.prev_time = None
        self.data = ()
        self.http_data = ()
        self.smooth_buffer_size = self.config[SMOOTH_BUFFER_SIZE]
        self.smooth_buffer = deque(self.smooth_buffer_size*[0], self.smooth_buffer_size)
        for _ in range(self.smooth_buffer_size):
            self.smooth_buffer.append((0,0,0))

        if self.ds_type == SOURCE_PIPE and not self.use_wasapi:
            thread = Thread(target=self.open_pipe, daemon=True)
            thread.start()

        self.SOURCE_FUNCTIONS = {
            SOURCE_CONSTANT: self.get_constant_value,
            SOURCE_NOISE: self.get_noise_value,
            SOURCE_SAW: self.get_saw_value,
            SOURCE_TRIANGLE: self.get_triangle_value,
            SOURCE_SINE: self.get_sine_value,
            SOURCE_PIPE: self.get_pipe_value,
            SOURCE_HTTP: self.get_http_value
        }

    def open_wasapi_loopback(self):
        """ Open Windows WASAPI loopback stream for all audio engines (fast default lookup) """
        try:
            if self.wasapi_pa is None:
                self.wasapi_pa = pyaudio.PyAudio()

            default_speakers = None
            if hasattr(self.wasapi_pa, "get_default_wasapi_loopback"):
                try:
                    default_speakers = self.wasapi_pa.get_default_wasapi_loopback()
                except Exception:
                    default_speakers = None

            if default_speakers is None:
                wasapi_info = self.wasapi_pa.get_host_api_info_by_type(pyaudio.paWASAPI)
                default_idx = wasapi_info.get("defaultOutputDevice", -1)
                default_out = self.wasapi_pa.get_device_info_by_index(default_idx) if default_idx >= 0 else None

                for i in range(self.wasapi_pa.get_device_count()):
                    dev = self.wasapi_pa.get_device_info_by_index(i)
                    if dev.get("hostApi") == wasapi_info["index"] and (
                        dev.get("isLoopbackDevice", False) or "[Loopback]" in dev.get("name", "")
                    ):
                        if default_out and default_out["name"] in dev["name"]:
                            default_speakers = dev
                            break
                        if default_speakers is None:
                            default_speakers = dev

            if default_speakers is None:
                raise RuntimeError("No WASAPI loopback device found")

            rate = int(default_speakers["defaultSampleRate"])
            self.wasapi_rate = rate
            self.polling_interval = min(float(self.polling_interval or 0.03), 0.03)
            frames_per_buffer = 512

            max_ch = int(default_speakers.get("maxInputChannels", 2))
            candidate_channels = []
            for ch in (max_ch, 2, 1):
                if ch > 0 and ch not in candidate_channels:
                    candidate_channels.append(ch)

            last_err = None
            for ch in candidate_channels:
                try:
                    self.wasapi_stream = self.wasapi_pa.open(
                        format=pyaudio.paInt16,
                        channels=ch,
                        rate=rate,
                        input=True,
                        frames_per_buffer=frames_per_buffer,
                        input_device_index=default_speakers["index"],
                    )
                    self.wasapi_channels = ch
                    break
                except Exception as open_err:
                    last_err = open_err
                    self.wasapi_stream = None

            if self.wasapi_stream is None:
                raise last_err or RuntimeError("Could not open WASAPI loopback stream")

            logging.debug(f"Opened WASAPI loopback ({self.wasapi_channels}ch): {default_speakers['name']}")
        except Exception as e:
            logging.warning(f"WASAPI loopback error: {e}")
            self.wasapi_stream = None

    def open_pipe(self):
        """ Open named pipe """

        try:            
            logging.debug("opening pipe...")
            self.pipe = os.open(self.pipe_name, os.O_RDONLY | os.O_NONBLOCK)
            logging.debug("pipe opened")
        except:
            logging.debug("Cannot open named pipe: " + self.pipe_name)

    def flush_pipe_buffer(self):
        """ Flush data from the pipe """

        if not self.pipe:
            return

        try:
            os.read(self.pipe, self.PIPE_BUFFER_SIZE)
        except Exception as e:
            logging.debug(e)

    def start_data_source(self):
        """ Start data source thread. """ 
        if getattr(self, "started", False):
            return
        self.started = True

        if self.ds_type == SOURCE_PIPE:
            if self.use_wasapi:
                if self.wasapi_stream is None:
                    self.open_wasapi_loopback()
            else:
                self.flush_pipe_buffer()

        self.run_flag = True
        thread = Thread(target=self.get_data, daemon=True)
        thread.start()
        
    def stop_data_source(self):
        """ Stop data source thread. """ 
               
        self.run_flag = False
        self.started = False
        if self.wasapi_stream:
            try:
                self.wasapi_stream.stop_stream()
                self.wasapi_stream.close()
            except Exception:
                pass
            self.wasapi_stream = None
        if self.wasapi_pa:
            try:
                self.wasapi_pa.terminate()
            except Exception:
                pass
            self.wasapi_pa = None

    def get_current_data(self):
        """ Return current data """
        
        return self.data
        
    def get_current_left_channel_data(self):
        """ Return current left channel value """

        if self.data and self.data[0]:
            return self.data[0]
        else:
            return None
    
    def get_current_right_channel_data(self):
        """ Return current right channel value """

        if self.data and self.data[1]:
            return self.data[1]
        else:
            return None
        
    def get_current_mono_channel_data(self):
        """ Return current mono value """

        if self.data and self.data[2]:
            return self.data[2]
        else:
            return None
    
    def get_data(self):
        """ Thread method. """ 
               
        while self.run_flag:
            self.data = self.get_value()
            time.sleep(self.polling_interval)
    
    def get_value(self):
        """ Get data depending on the data source type. """ 

        return self.SOURCE_FUNCTIONS[self.ds_type]()
    
    def get_constant_value(self):
        """ Returns constant value for all channels. The value is defined in the configuration file. """ 
               
        return (self.const, self.const, self.const)
    
    def get_noise_value(self):
        """ Generate random value for all channels. """
        
        new_left = uniform(self.min, self.max_in_ui)
        new_right = uniform(self.min, self.max_in_ui)            
        new_mono = self.get_mono(new_left, new_right)
        
        left = self.get_channel(self.previous_left, new_left)
        right = self.get_channel(self.previous_right, new_right)
        mono = self.get_channel(self.previous_mono, new_mono)

        if self.smooth_buffer_size:
            self.smooth_buffer.append((left, right, mono))
            left = self.get_smooth_value(0)
            right = self.get_smooth_value(1)
            mono = self.get_smooth_value(2)
        
        self.previous_left = new_left
        self.previous_right = new_right
        self.previous_mono = new_mono

        return (left, right, mono)
    
    def get_smooth_value(self, index):
        """ Get smooth value

        :param index: channel index
        :return: smooth value calculated using buffer
        """
        s = 0
        for n in range(self.smooth_buffer_size):
            s += self.smooth_buffer[n][index]
        return s / self.smooth_buffer_size

    def get_saw_value(self):
        """ Generate saw shape signal. """ 
        
        value = self.rng[int(self.v)]      
        s = (value, value, value)
        self.v = (self.v + self.step) % self.max_in_ui
        return s
    
    def get_triangle_value(self):
        """ Generate triangle shape signal. """
        
        value = self.double_rng[self.v]       
        t = (value, value, value)
        self.v = (self.v + self.step) % (int(self.max_in_ui * 2 - 1))
        return t
    
    def get_sine_value(self):
        """ Generate sine shape signal. """ 
               
        a = int(self.max_in_ui * ((1 + math.sin(math.radians(-90 + self.v)))/2))
        s = (a, a, a)
        self.v = (self.v + self.step * 6) % 360
        return s
    
    def get_latest_pipe_data(self):
        """ Read from the named pipe until it's empty """

        latest_data = [0, 0, 0, 0]
        data = None

        while True:
            try:
                data = os.read(self.pipe, self.pipe_size)
                if len(data) != 0:
                    latest_data = [data[0], data[1], data[2], data[3]]
                time.sleep(self.pipe_polling_inerval)
            except:
                break

        return latest_data

    def get_http_value(self):
        """ Fetch HTTP value """
        
        return self.http_data
    def _update_wasapi_spectrum(self, samples):
        """ Compute 30-band logarithmic FFT spectrum (0..100) from shared WASAPI samples """
        if self.spectrum_listener is None or np is None:
            return
        try:
            float_samples = samples.astype(np.float32) / INT16_MAX
            if self.wasapi_channels >= 2:
                mono = float_samples.reshape(-1, self.wasapi_channels).mean(axis=1)
            else:
                mono = float_samples

            n = mono.size
            if n < 64:
                return

            frame_peak = float(np.max(np.abs(mono)))
            if frame_peak < 1e-4:
                self.spectrum_values = [0] * SPECTRUM_NUM_BARS
                self.spectrum_listener(self.spectrum_values)
                return

            self.wasapi_peak_env = max(frame_peak, self.wasapi_peak_env * 0.94, 1e-4)
            mono = mono / self.wasapi_peak_env

            windowed = mono * np.hanning(n)
            spectrum = np.abs(np.fft.rfft(windowed)) / (n / 2.0)
            freqs = np.fft.rfftfreq(n, d=1.0 / self.wasapi_rate)

            edges = np.geomspace(
                SPECTRUM_MIN_HZ,
                min(SPECTRUM_MAX_HZ, self.wasapi_rate / 2.0),
                SPECTRUM_NUM_BARS + 1
            )
            vals = []
            for i in range(SPECTRUM_NUM_BARS):
                band_mask = (freqs >= edges[i]) & (freqs < edges[i + 1])
                if np.any(band_mask):
                    mag = float(np.max(spectrum[band_mask]))
                else:
                    idx = int(np.argmin(np.abs(freqs - edges[i])))
                    mag = float(spectrum[idx])

                tilt_db = SPECTRUM_TREBLE_BOOST_DB * (i / max(1, SPECTRUM_NUM_BARS - 1))
                db = 20.0 * math.log10(mag + 1e-9) + tilt_db
                val = int(100 * max(0.0, min(1.0, (db + SPECTRUM_DB_FLOOR) / SPECTRUM_DB_FLOOR)))
                vals.append(val)

            self.spectrum_values = vals
            self.spectrum_listener(vals)
        except Exception as e:
            logging.debug(e)

    def get_wasapi_value(self):
        """ Compute stereo peak levels (0..max_in_ui) from Windows WASAPI loopback """
        if self.wasapi_stream is None:
            return (0.0, 0.0, 0.0)

        try:
            available = self.wasapi_stream.get_read_available()
            if available <= 0:
                if self.spectrum_listener is not None:
                    self.spectrum_listener([0] * SPECTRUM_NUM_BARS)
                self.instant_vu = (0.0, 0.0, 0.0)
                return (0.0, 0.0, 0.0)

            # Drop stale audio backlog (> 100ms) so spectrum & VU have zero startup delay
            max_keep = max(1024, int(self.wasapi_rate * 0.08))
            if available > max_keep:
                self.wasapi_stream.read(available - max_keep, exception_on_overflow=False)
                available = max_keep

            raw = self.wasapi_stream.read(available, exception_on_overflow=False)
            samples = np.frombuffer(raw, dtype=np.int16)
            if samples.size == 0:
                return (0.0, 0.0, 0.0)

            self._update_wasapi_spectrum(samples)

            if self.wasapi_channels >= 2:
                left_samples = samples[0::self.wasapi_channels]
                right_samples = samples[1::self.wasapi_channels]
                peak_l = float(np.max(np.abs(left_samples))) / INT16_MAX
                peak_r = float(np.max(np.abs(right_samples))) / INT16_MAX
            else:
                peak_l = peak_r = float(np.max(np.abs(samples))) / INT16_MAX

            db_l = 20.0 * math.log10(peak_l + 1e-9)
            db_r = 20.0 * math.log10(peak_r + 1e-9)
            new_left = int(self.max_in_ui * max(0.0, min(1.0, (db_l + WASAPI_DB_FLOOR) / WASAPI_DB_FLOOR)))
            new_right = int(self.max_in_ui * max(0.0, min(1.0, (db_r + WASAPI_DB_FLOOR) / WASAPI_DB_FLOOR)))

            new_mono = self.get_mono(new_left, new_right)
            self.instant_vu = (new_left, new_right, new_mono)

            left = self.get_channel(self.previous_left, new_left)
            right = self.get_channel(self.previous_right, new_right)
            mono = self.get_channel(self.previous_mono, new_mono)

            if self.smooth_buffer_size:
                self.smooth_buffer.append((left, right, mono))
                left = self.get_smooth_value(0)
                right = self.get_smooth_value(1)
                mono = self.get_smooth_value(2)

            self.previous_left = left
            self.previous_right = right
            self.previous_mono = mono
        except Exception as e:
            logging.debug(e)

        return (self.previous_left, self.previous_right, self.previous_mono)

    def get_pipe_value(self):
        """ Get signal from the named pipe or Windows WASAPI loopback. """
        if self.use_wasapi:
            return self.get_wasapi_value()
               
        data = None
        left = right = mono = 0.0
        volume_level = self.volume
        if volume_level == 0:
            volume_level = 1
        
        if self.pipe == None:
            return (left, right, mono)
        
        try:
            data = self.get_latest_pipe_data()
            length = len(data) 
            if length == 0:
                return (0, 0, 0)
            
            new_left = int(self.max_in_ui * ((data[length - 4] + (data[length - 3] << 8)) / self.max_in_pipe))
            new_right = int(self.max_in_ui * ((data[length - 2] + (data[length - 1] << 8)) / self.max_in_pipe))
            new_mono = self.get_mono(new_left, new_right)
            
            left = self.get_channel(self.previous_left, new_left)
            right = self.get_channel(self.previous_right, new_right)
            mono = self.get_channel(self.previous_mono, new_mono)

            if self.smooth_buffer_size:
                self.smooth_buffer.append((left, right, mono))
                left = self.get_smooth_value(0)
                right = self.get_smooth_value(1)
                mono = self.get_smooth_value(2)
            
            self.previous_left = left
            self.previous_right = right
            self.previous_mono = mono
        except Exception as e:
            logging.debug(e)
        
        return (self.previous_left, self.previous_right, self.previous_mono)
    
    def get_mono(self, left, right):
        """ Create mono signal from stereo using particular algorithm """ 
                      
        if self.mono_algorithm == MONO_ALGORITHM_MAXIMUM:
            mono = max(left, right)
        elif self.mono_algorithm == MONO_ALGORITHM_AVERAGE:
            mono = statistics.mean([left, right])
        return mono
    
    def get_channel(self, previous_value, new_value):
        """ Prepares signal value depending on the previous one and algorithm. """ 
               
        if self.stereo_algorithm == STEREO_ALGORITHM_NEW:
            channel_value = new_value
        elif self.stereo_algorithm == STEREO_ALGORITHM_LOGARITHM:
            if previous_value == 0.0:
                channel_value = 0.0
            else:
                channel_value = 20 * math.log10(new_value/previous_value)
            if channel_value < -20:
                channel_value = -20
            if channel_value > 3:
                channel_value = 3
            channel_value = (channel_value + 20) * (100/23)
        elif self.stereo_algorithm == STEREO_ALGORITHM_AVERAGE:
            channel_value = statistics.mean([previous_value, new_value])
                
        return channel_value
