"""
Configuration manager for Dynamic Wallpaper Changer.
Handles saving/loading wallpaper schedules and settings.
"""

import json
import os
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field, asdict
from datetime import time
import copy


# --- Time Period Definitions ---

DEFAULT_TIME_PERIODS = {
    "night_late": {"label": "Late Night", "start": "00:00", "end": "04:59", "keywords": ["midnight", "late_night", "latenight", "00", "01", "02", "03", "04"]},
    "dawn": {"label": "Dawn", "start": "05:00", "end": "06:59", "keywords": ["dawn", "predawn", "early_morning", "earlymorning", "05", "06"]},
    "morning": {"label": "Morning", "start": "07:00", "end": "09:59", "keywords": ["morning", "sunrise", "07", "08", "09"]},
    "late_morning": {"label": "Late Morning", "start": "10:00", "end": "11:59", "keywords": ["late_morning", "latemorning", "10", "11"]},
    "noon": {"label": "Noon", "start": "12:00", "end": "13:59", "keywords": ["noon", "midday", "mid_day", "lunch", "12", "13"]},
    "afternoon": {"label": "Afternoon", "start": "14:00", "end": "16:59", "keywords": ["afternoon", "14", "15", "16"]},
    "evening": {"label": "Evening", "start": "17:00", "end": "18:59", "keywords": ["evening", "sunset", "dusk", "17", "18"]},
    "night": {"label": "Night", "start": "19:00", "end": "20:59", "keywords": ["night", "nighttime", "19", "20"]},
    "late_evening": {"label": "Late Evening", "start": "21:00", "end": "23:59", "keywords": ["late_evening", "lateevening", "21", "22", "23"]},
}


@dataclass
class WallpaperRule:
    """A single wallpaper scheduling rule."""
    image_path: str
    period_id: str  # key into time_periods
    enabled: bool = True
    custom_start: Optional[str] = None  # HH:MM override
    custom_end: Optional[str] = None    # HH:MM override
    fit_mode: str = "fill"  # fill, fit, stretch, tile, center, span

    def get_start_time(self, time_periods: dict) -> time:
        if self.custom_start:
            h, m = map(int, self.custom_start.split(":"))
            return time(h, m)
        period = time_periods.get(self.period_id, {})
        h, m = map(int, period.get("start", "00:00").split(":"))
        return time(h, m)

    def get_end_time(self, time_periods: dict) -> time:
        if self.custom_end:
            h, m = map(int, self.custom_end.split(":"))
            return time(h, m)
        period = time_periods.get(self.period_id, {})
        h, m = map(int, period.get("end", "23:59").split(":"))
        return time(h, m)


@dataclass
class AppConfig:
    """Full application configuration."""
    rules: list = field(default_factory=list)
    time_periods: dict = field(default_factory=lambda: copy.deepcopy(DEFAULT_TIME_PERIODS))
    check_interval_seconds: int = 60
    auto_detect_from_filename: bool = True
    start_with_windows: bool = False
    start_minimized: bool = False
    transition_enabled: bool = False

    def to_dict(self) -> dict:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, data: dict) -> 'AppConfig':
        rules_data = data.get("rules", [])
        rules = []
        for r in rules_data:
            rules.append(WallpaperRule(**r))

        return cls(
            rules=rules,
            time_periods=data.get("time_periods", copy.deepcopy(DEFAULT_TIME_PERIODS)),
            check_interval_seconds=data.get("check_interval_seconds", 60),
            auto_detect_from_filename=data.get("auto_detect_from_filename", True),
            start_with_windows=data.get("start_with_windows", False),
            start_minimized=data.get("start_minimized", False),
            transition_enabled=data.get("transition_enabled", False),
        )


class ConfigManager:
    """Manages loading/saving configuration to disk."""

    def __init__(self, config_dir: Optional[str] = None):
        if config_dir is None:
            config_dir = os.path.join(
                os.environ.get("APPDATA", os.path.expanduser("~")),
                "DynamicWallpaper"
            )
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.config_file = self.config_dir / "config.json"
        self.config = AppConfig()

    def load(self) -> AppConfig:
        """Load configuration from disk."""
        if self.config_file.exists():
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.config = AppConfig.from_dict(data)
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                print(f"Error loading config, using defaults: {e}")
                self.config = AppConfig()
        else:
            self.config = AppConfig()
        return self.config

    def save(self) -> None:
        """Save current configuration to disk."""
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(self.config.to_dict(), f, indent=2, ensure_ascii=False)

    def add_rule(self, rule: WallpaperRule) -> None:
        self.config.rules.append(rule)
        self.save()

    def remove_rule(self, index: int) -> None:
        if 0 <= index < len(self.config.rules):
            self.config.rules.pop(index)
            self.save()

    def update_rule(self, index: int, rule: WallpaperRule) -> None:
        if 0 <= index < len(self.config.rules):
            self.config.rules[index] = rule
            self.save()

    def detect_period_from_filename(self, filename: str) -> Optional[str]:
        """
        Try to detect which time period an image belongs to based on filename.
        Returns the period_id or None.
        """
        name = Path(filename).stem.lower().replace("-", "_").replace(" ", "_")

        for period_id, period_info in self.config.time_periods.items():
            for keyword in period_info.get("keywords", []):
                if keyword in name:
                    return period_id
        return None

    def get_images_dir(self) -> Path:
        images_dir = self.config_dir / "images"
        images_dir.mkdir(exist_ok=True)
        return images_dir