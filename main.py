"""
Dynamic Wallpaper Changer - Main Entry Point

A Windows application that automatically changes your desktop wallpaper
based on the time of day.

Usage:
    python main.py              # Normal start
    python main.py --minimized  # Start minimized to tray
    python main.py --help       # Show help
"""

import sys
import os
import argparse

# Ensure we can find our modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config_manager import ConfigManager
from wallpaper_engine import WallpaperEngine
from gui import MainWindow
from tray_icon import TrayIcon


class Application:
    """Main application orchestrator."""

    def __init__(self, start_minimized: bool = False):
        self.config_manager = ConfigManager()
        self.config_manager.load()

        self.engine = WallpaperEngine(self.config_manager)
        self.gui: MainWindow = None
        self.tray: TrayIcon = None
        self.start_minimized = start_minimized

    def run(self):
        """Run the application."""
        # Create GUI
        self.gui = MainWindow(self.config_manager, self.engine)

        # Start tray icon
        self.tray = TrayIcon(self)
        self.tray.start()

        # Auto-start engine if there are rules
        if self.config_manager.config.rules:
            self.gui._start_engine()

        # Handle minimized start
        if self.start_minimized or self.config_manager.config.start_minimized:
            self.gui.root.withdraw()

        # Run main loop
        self.gui.run()

        # Cleanup
        self.engine.stop()
        if self.tray:
            self.tray.stop()


def main():
    parser = argparse.ArgumentParser(description="Dynamic Wallpaper Changer for Windows")
    parser.add_argument("--minimized", action="store_true",
                        help="Start minimized to system tray")
    args = parser.parse_args()

    # Windows-specific: Ensure proper DPI awareness
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    app = Application(start_minimized=args.minimized)
    app.run()


if __name__ == "__main__":
    main()