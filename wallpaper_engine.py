"""
Wallpaper Engine - Handles setting Windows wallpaper and scheduling changes.
"""

import ctypes
import os
import shutil
import threading
import time as time_module
from datetime import datetime, time
from pathlib import Path
from typing import Optional, Callable
import winreg

from config_manager import ConfigManager, WallpaperRule


# Windows API constants
SPI_SETDESKWALLPAPER = 0x0014
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDWININICHANGE = 0x02

# Wallpaper fit modes - Registry values
FIT_MODES = {
    "fill": {"WallpaperStyle": "10", "TileWallpaper": "0"},
    "fit": {"WallpaperStyle": "6", "TileWallpaper": "0"},
    "stretch": {"WallpaperStyle": "2", "TileWallpaper": "0"},
    "tile": {"WallpaperStyle": "0", "TileWallpaper": "1"},
    "center": {"WallpaperStyle": "0", "TileWallpaper": "0"},
    "span": {"WallpaperStyle": "22", "TileWallpaper": "0"},
}


class WallpaperEngine:
    """Engine that monitors time and changes wallpaper accordingly."""

    def __init__(self, config_manager: ConfigManager):
        self.config_manager = config_manager
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._current_wallpaper: Optional[str] = None
        self._current_period: Optional[str] = None
        self._on_change_callback: Optional[Callable] = None
        self._on_log_callback: Optional[Callable] = None
        self._lock = threading.Lock()

    def set_on_change_callback(self, callback: Callable):
        """Set callback for when wallpaper changes. callback(image_path, period_id)"""
        self._on_change_callback = callback

    def set_on_log_callback(self, callback: Callable):
        """Set callback for log messages. callback(message)"""
        self._on_log_callback = callback

    def _log(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        full_msg = f"[{timestamp}] {message}"
        print(full_msg)
        if self._on_log_callback:
            try:
                self._on_log_callback(full_msg)
            except Exception:
                pass

    @staticmethod
    def set_wallpaper_fit_mode(mode: str):
        """Set the wallpaper fit mode via registry."""
        if mode not in FIT_MODES:
            mode = "fill"

        values = FIT_MODES[mode]
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Control Panel\Desktop",
                0,
                winreg.KEY_SET_VALUE
            )
            winreg.SetValueEx(key, "WallpaperStyle", 0, winreg.REG_SZ, values["WallpaperStyle"])
            winreg.SetValueEx(key, "TileWallpaper", 0, winreg.REG_SZ, values["TileWallpaper"])
            winreg.CloseKey(key)
        except Exception as e:
            print(f"Error setting fit mode: {e}")

    @staticmethod
    def set_wallpaper(image_path: str, fit_mode: str = "fill") -> bool:
        """Set the Windows desktop wallpaper."""
        if not os.path.isfile(image_path):
            print(f"Image not found: {image_path}")
            return False

        abs_path = os.path.abspath(image_path)

        # Convert to BMP if needed for maximum compatibility
        # Windows 10+ handles jpg/png fine, but just in case
        try:
            WallpaperEngine.set_wallpaper_fit_mode(fit_mode)

            result = ctypes.windll.user32.SystemParametersInfoW(
                SPI_SETDESKWALLPAPER,
                0,
                abs_path,
                SPIF_UPDATEINIFILE | SPIF_SENDWININICHANGE
            )
            return bool(result)
        except Exception as e:
            print(f"Error setting wallpaper: {e}")
            return False

    def _time_in_range(self, start: time, end: time, current: time) -> bool:
        """Check if current time is within start-end range."""
        if start <= end:
            return start <= current <= end
        else:
            # Wraps around midnight
            return current >= start or current <= end

    def get_active_rule(self) -> Optional[WallpaperRule]:
        """Find the rule that matches the current time."""
        now = datetime.now().time()
        config = self.config_manager.config

        for rule in config.rules:
            if not rule.enabled:
                continue
            if not os.path.isfile(rule.image_path):
                continue

            start = rule.get_start_time(config.time_periods)
            end = rule.get_end_time(config.time_periods)

            if self._time_in_range(start, end, now):
                return rule

        return None

    def check_and_update(self):
        """Check current time and update wallpaper if needed."""
        with self._lock:
            rule = self.get_active_rule()

            if rule is None:
                self._log("No matching rule for current time.")
                return

            # Only change if different
            if self._current_wallpaper != rule.image_path or self._current_period != rule.period_id:
                self._log(f"Changing wallpaper to: {os.path.basename(rule.image_path)} "
                          f"(Period: {rule.period_id}, Fit: {rule.fit_mode})")

                success = self.set_wallpaper(rule.image_path, rule.fit_mode)

                if success:
                    self._current_wallpaper = rule.image_path
                    self._current_period = rule.period_id
                    self._log("Wallpaper changed successfully!")
                    if self._on_change_callback:
                        self._on_change_callback(rule.image_path, rule.period_id)
                else:
                    self._log("Failed to change wallpaper!")

    def _run_loop(self):
        """Main loop that runs in background thread."""
        self._log("Wallpaper engine started.")
        self.check_and_update()

        while self._running:
            interval = self.config_manager.config.check_interval_seconds
            # Sleep in small increments so we can stop quickly
            for _ in range(interval):
                if not self._running:
                    break
                time_module.sleep(1)

            if self._running:
                self.check_and_update()

        self._log("Wallpaper engine stopped.")

    def start(self):
        """Start the wallpaper engine."""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop the wallpaper engine."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None

    def is_running(self) -> bool:
        return self._running

    def force_update(self):
        """Force an immediate wallpaper check/update."""
        self._current_wallpaper = None  # Reset to force change
        self._current_period = None
        self.check_and_update()

    @staticmethod
    def set_startup(enable: bool):
        """Add/remove app from Windows startup."""
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        app_name = "DynamicWallpaper"

        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                key_path,
                0,
                winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE
            )

            if enable:
                import sys
                exe_path = sys.executable
                if exe_path.endswith("python.exe") or exe_path.endswith("pythonw.exe"):
                    # Running as script
                    script_path = os.path.abspath(__file__).replace("wallpaper_engine.py", "main.py")
                    cmd = f'"{exe_path}" "{script_path}" --minimized'
                else:
                    cmd = f'"{exe_path}" --minimized'
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, app_name)
                except FileNotFoundError:
                    pass

            winreg.CloseKey(key)
        except Exception as e:
            print(f"Error modifying startup: {e}")