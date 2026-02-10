# 🌅 Dynamic Wallpaper Changer for Windows

Automatically changes your desktop wallpaper based on the time of day.
Upload images of the same landscape at different times and the app will
seamlessly transition your wallpaper throughout the day.

## Features

- **Time-Based Wallpaper Changes**: 9 pre-defined time periods (dawn, morning, noon, evening, night, etc.)
- **Smart Filename Detection**: Name your files `morning.jpg`, `sunset.png`, `night_01.jpg` and the app auto-detects when to show them
- **Batch Import**: Import entire folders of images at once
- **Custom Time Ranges**: Override default periods with precise HH:MM ranges
- **Multiple Fit Modes**: Fill, Fit, Stretch, Tile, Center, Span
- **System Tray**: Runs in background with tray icon
- **Start with Windows**: Optional auto-start
- **Activity Log**: See when and why wallpapers change

## Installation

### Option 1: Run from Source

```bash
# 1. Install Python 3.8+ from python.org

# 2. Clone or download this project

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run
python main.py


Option 2: Build Standalone Executable

pip install pyinstaller
pip install -r requirements.txt
python setup.py build
# Find DynamicWallpaper.exe in the dist/ folder


Requirements
OS: Windows 10/11
Python: 3.8+
Dependencies:
Pillow - Image preview & tray icon
pystray - System tray support
Troubleshooting
Wallpaper doesn't change?

Make sure the image file path is valid (file exists)
Check that the rule is enabled (✅)
Verify the time range matches the current time
Try "Force Update" button
No tray icon?

Install pystray: pip install pystray
No image preview?

Install Pillow: pip install Pillow
License
MIT License - Free for personal and commercial use.

text


## How It Works

1. **User adds images** either individually or via batch import
2. **Filename auto-detection** scans the filename for keywords like "morning", "sunset", "night", or even hour numbers ("14" → afternoon)
3. **Time periods** map to specific hour ranges (e.g., Morning = 07:00–09:59)
4. **The engine** runs a background thread that checks every N seconds if the current time matches a different rule than what's currently displayed
5. **Windows API** (`SystemParametersInfoW`) is called to set the wallpaper with the appropriate fit mode set via registry

### To run:

```bash
pip install Pillow pystray
python main.py
The app will open a GUI where you can add your landscape images, assign them to time periods (or let it auto-detect from filenames), and start the engine. It will automatically change your wallpaper throughout the day.






