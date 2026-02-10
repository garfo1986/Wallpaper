"""
Setup script to create a standalone executable using PyInstaller.
Run: python setup.py build
"""

import subprocess
import sys
import os


def create_icon():
    """Generate an icon file if one doesn't exist."""
    icon_path = os.path.join(os.path.dirname(__file__), "icon.ico")
    if os.path.exists(icon_path):
        return icon_path

    try:
        from PIL import Image, ImageDraw

        sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        images = []

        for size in sizes:
            img = Image.new('RGBA', size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            margin = max(1, size[0] // 16)

            # Sun
            draw.ellipse(
                [margin, margin, size[0] - margin, size[1] - margin],
                fill=(255, 165, 0, 255)
            )
            inner = max(2, size[0] // 6)
            draw.ellipse(
                [inner, inner, size[0] - inner, size[1] - inner],
                fill=(255, 220, 50, 255)
            )
            # Moon accent
            moon_size = size[0] // 3
            draw.ellipse(
                [size[0] // 2, margin, size[0] - margin, size[1] // 2],
                fill=(80, 80, 160, 200)
            )
            images.append(img)

        images[0].save(icon_path, format='ICO', sizes=[(s[0], s[1]) for s in sizes],
                       append_images=images[1:])
        print(f"Icon created: {icon_path}")
        return icon_path
    except ImportError:
        print("Pillow not installed, skipping icon generation")
        return None


def build_exe():
    """Build standalone exe using PyInstaller."""
    icon = create_icon()

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        "--name", "DynamicWallpaper",
        "--add-data", "config_manager.py;.",
        "--add-data", "wallpaper_engine.py;.",
        "--add-data", "gui.py;.",
        "--add-data", "tray_icon.py;.",
    ]

    if icon:
        cmd.extend(["--icon", icon])
        cmd.extend(["--add-data", f"{icon};."])

    cmd.append("main.py")

    print("Building executable...")
    print(f"Command: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)
    print("\nBuild complete! Check the 'dist' folder.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "icon":
        create_icon()
    else:
        build_exe()