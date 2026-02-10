"""
System tray icon for Dynamic Wallpaper Changer.
Allows the app to run in the background.
"""

import threading
import os
from typing import Optional

try:
    import pystray
    from PIL import Image as PILImage, ImageDraw
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False


def create_default_icon() -> 'PILImage.Image':
    """Create a simple default icon (gradient circle)."""
    size = 64
    img = PILImage.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Draw a sun-like icon
    # Outer circle (warm color)
    draw.ellipse([4, 4, size - 4, size - 4], fill=(255, 165, 0, 255))
    # Inner circle
    draw.ellipse([12, 12, size - 12, size - 12], fill=(255, 220, 50, 255))
    # Small moon overlay to represent day/night
    draw.ellipse([size // 2, 8, size - 8, size // 2], fill=(100, 100, 180, 200))

    return img


class TrayIcon:
    """System tray icon manager."""

    def __init__(self, app):
        """
        Args:
            app: Reference to main app (has .gui, .engine, .config_manager)
        """
        self.app = app
        self._icon: Optional[pystray.Icon] = None
        self._thread: Optional[threading.Thread] = None

    def start(self):
        """Start the tray icon in a separate thread."""
        if not HAS_TRAY:
            print("pystray not available, tray icon disabled.")
            return

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        """Run the tray icon."""
        # Try to load icon file, fall back to generated
        icon_path = os.path.join(os.path.dirname(__file__), "icon.ico")
        if os.path.exists(icon_path):
            try:
                image = PILImage.open(icon_path)
            except Exception:
                image = create_default_icon()
        else:
            image = create_default_icon()

        menu = pystray.Menu(
            pystray.MenuItem("Show Window", self._show_window, default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Start Engine", self._start_engine),
            pystray.MenuItem("Stop Engine", self._stop_engine),
            pystray.MenuItem("Force Update", self._force_update),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                lambda item: f"Status: {'Running' if self.app.engine.is_running() else 'Stopped'}",
                None,
                enabled=False
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit", self._quit),
        )

        self._icon = pystray.Icon(
            "DynamicWallpaper",
            image,
            "Dynamic Wallpaper Changer",
            menu
        )

        self._icon.run()

    def _show_window(self, icon=None, item=None):
        if self.app.gui:
            self.app.gui.root.after(0, self.app.gui.show)

    def _start_engine(self, icon=None, item=None):
        if self.app.gui:
            self.app.gui.root.after(0, self.app.gui._start_engine)
        else:
            self.app.engine.start()

    def _stop_engine(self, icon=None, item=None):
        if self.app.gui:
            self.app.gui.root.after(0, self.app.gui._stop_engine)
        else:
            self.app.engine.stop()

    def _force_update(self, icon=None, item=None):
        self.app.engine.force_update()

    def _quit(self, icon=None, item=None):
        self.app.engine.stop()
        if self._icon:
            self._icon.stop()
        if self.app.gui:
            self.app.gui.root.after(0, self.app.gui.root.destroy)

    def stop(self):
        if self._icon:
            self._icon.stop()