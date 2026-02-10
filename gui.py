"""
GUI for Dynamic Wallpaper Changer.
Built with tkinter for zero extra dependencies on Windows.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

from config_manager import ConfigManager, WallpaperRule, DEFAULT_TIME_PERIODS
from wallpaper_engine import WallpaperEngine


class RuleEditDialog(tk.Toplevel):
    """Dialog for adding/editing a wallpaper rule."""

    def __init__(self, parent, config_manager: ConfigManager,
                 rule: Optional[WallpaperRule] = None, title="Add Rule"):
        super().__init__(parent)
        self.title(title)
        self.config_manager = config_manager
        self.result: Optional[WallpaperRule] = None
        self.transient(parent)
        self.grab_set()

        self.geometry("550x480")
        self.resizable(False, False)

        # Center on parent
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 550) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 480) // 2
        self.geometry(f"+{x}+{y}")

        self._build_ui(rule)

    def _build_ui(self, rule: Optional[WallpaperRule]):
        main = ttk.Frame(self, padding=15)
        main.pack(fill=tk.BOTH, expand=True)

        # --- Image selection ---
        img_frame = ttk.LabelFrame(main, text="Image", padding=10)
        img_frame.pack(fill=tk.X, pady=(0, 10))

        path_frame = ttk.Frame(img_frame)
        path_frame.pack(fill=tk.X)

        self.image_path_var = tk.StringVar(value=rule.image_path if rule else "")
        ttk.Entry(path_frame, textvariable=self.image_path_var, width=50).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(path_frame, text="Browse...", command=self._browse_image).pack(side=tk.RIGHT, padx=(5, 0))

        # Preview
        self.preview_label = ttk.Label(img_frame, text="No preview available")
        self.preview_label.pack(pady=(10, 0))
        if rule and rule.image_path:
            self._update_preview(rule.image_path)

        # --- Time Period ---
        period_frame = ttk.LabelFrame(main, text="Time Period", padding=10)
        period_frame.pack(fill=tk.X, pady=(0, 10))

        periods = self.config_manager.config.time_periods
        period_options = [(pid, pinfo["label"]) for pid, pinfo in periods.items()]

        ttk.Label(period_frame, text="Period:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.period_var = tk.StringVar(value=rule.period_id if rule else list(periods.keys())[0])
        period_combo = ttk.Combobox(
            period_frame,
            textvariable=self.period_var,
            values=[f"{pid} - {label}" for pid, label in period_options],
            state="readonly",
            width=30
        )
        period_combo.pack(anchor=tk.W)
        period_combo.bind("<<ComboboxSelected>>", self._on_period_selected)

        # Set initial selection
        if rule:
            for i, (pid, label) in enumerate(period_options):
                if pid == rule.period_id:
                    period_combo.current(i)
                    break
        else:
            period_combo.current(0)

        # Custom time override
        custom_frame = ttk.Frame(period_frame)
        custom_frame.pack(fill=tk.X, pady=(10, 0))

        self.use_custom_var = tk.BooleanVar(value=bool(rule and rule.custom_start))
        ttk.Checkbutton(custom_frame, text="Custom time range:",
                        variable=self.use_custom_var,
                        command=self._toggle_custom).pack(anchor=tk.W)

        time_row = ttk.Frame(custom_frame)
        time_row.pack(fill=tk.X, padx=(20, 0))

        ttk.Label(time_row, text="Start:").pack(side=tk.LEFT)
        self.start_var = tk.StringVar(value=rule.custom_start if rule and rule.custom_start else "07:00")
        self.start_entry = ttk.Entry(time_row, textvariable=self.start_var, width=8)
        self.start_entry.pack(side=tk.LEFT, padx=(5, 15))

        ttk.Label(time_row, text="End:").pack(side=tk.LEFT)
        self.end_var = tk.StringVar(value=rule.custom_end if rule and rule.custom_end else "09:59")
        self.end_entry = ttk.Entry(time_row, textvariable=self.end_var, width=8)
        self.end_entry.pack(side=tk.LEFT, padx=(5, 0))

        self._toggle_custom()

        # Period info label
        self.period_info_var = tk.StringVar()
        ttk.Label(period_frame, textvariable=self.period_info_var, foreground="gray").pack(anchor=tk.W, pady=(5, 0))
        self._update_period_info()

        # --- Fit Mode ---
        fit_frame = ttk.LabelFrame(main, text="Display Mode", padding=10)
        fit_frame.pack(fill=tk.X, pady=(0, 10))

        self.fit_var = tk.StringVar(value=rule.fit_mode if rule else "fill")
        fit_options = ["fill", "fit", "stretch", "tile", "center", "span"]
        for i, opt in enumerate(fit_options):
            ttk.Radiobutton(fit_frame, text=opt.capitalize(),
                            variable=self.fit_var, value=opt).grid(row=0, column=i, padx=5)

        # --- Enabled ---
        self.enabled_var = tk.BooleanVar(value=rule.enabled if rule else True)
        ttk.Checkbutton(main, text="Enabled", variable=self.enabled_var).pack(anchor=tk.W)

        # --- Buttons ---
        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill=tk.X, pady=(15, 0))
        ttk.Button(btn_frame, text="Cancel", command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="OK", command=self._on_ok).pack(side=tk.RIGHT, padx=(0, 10))

    def _browse_image(self):
        path = filedialog.askopenfilename(
            title="Select Wallpaper Image",
            filetypes=[
                ("Image files", "*.jpg *.jpeg *.png *.bmp *.gif *.tiff"),
                ("All files", "*.*")
            ]
        )
        if path:
            self.image_path_var.set(path)
            self._update_preview(path)

            # Auto-detect period from filename
            if self.config_manager.config.auto_detect_from_filename:
                detected = self.config_manager.detect_period_from_filename(path)
                if detected:
                    periods = list(self.config_manager.config.time_periods.keys())
                    if detected in periods:
                        self.period_var.set(detected)
                        # Update combobox selection
                        self._update_period_info()

    def _update_preview(self, path: str):
        if HAS_PIL and os.path.isfile(path):
            try:
                img = Image.open(path)
                img.thumbnail((200, 120))
                self._preview_image = ImageTk.PhotoImage(img)
                self.preview_label.configure(image=self._preview_image, text="")
            except Exception:
                self.preview_label.configure(image="", text="Cannot preview this image")
        else:
            self.preview_label.configure(image="", text="Install Pillow for image preview")

    def _on_period_selected(self, event=None):
        self._update_period_info()

    def _update_period_info(self):
        period_id = self.period_var.get().split(" - ")[0] if " - " in self.period_var.get() else self.period_var.get()
        periods = self.config_manager.config.time_periods
        if period_id in periods:
            p = periods[period_id]
            self.period_info_var.set(f"Default time: {p['start']} - {p['end']}")

    def _toggle_custom(self):
        state = "normal" if self.use_custom_var.get() else "disabled"
        self.start_entry.configure(state=state)
        self.end_entry.configure(state=state)

    def _validate_time(self, time_str: str) -> bool:
        try:
            parts = time_str.split(":")
            h, m = int(parts[0]), int(parts[1])
            return 0 <= h <= 23 and 0 <= m <= 59
        except (ValueError, IndexError):
            return False

    def _on_ok(self):
        image_path = self.image_path_var.get().strip()
        if not image_path or not os.path.isfile(image_path):
            messagebox.showerror("Error", "Please select a valid image file.", parent=self)
            return

        period_id = self.period_var.get().split(" - ")[0] if " - " in self.period_var.get() else self.period_var.get()

        custom_start = None
        custom_end = None
        if self.use_custom_var.get():
            custom_start = self.start_var.get().strip()
            custom_end = self.end_var.get().strip()
            if not self._validate_time(custom_start):
                messagebox.showerror("Error", "Invalid start time. Use HH:MM format.", parent=self)
                return
            if not self._validate_time(custom_end):
                messagebox.showerror("Error", "Invalid end time. Use HH:MM format.", parent=self)
                return

        self.result = WallpaperRule(
            image_path=image_path,
            period_id=period_id,
            enabled=self.enabled_var.get(),
            custom_start=custom_start,
            custom_end=custom_end,
            fit_mode=self.fit_var.get(),
        )
        self.destroy()


class BatchImportDialog(tk.Toplevel):
    """Dialog for importing multiple images at once with auto-detection."""

    def __init__(self, parent, config_manager: ConfigManager):
        super().__init__(parent)
        self.title("Batch Import Images")
        self.config_manager = config_manager
        self.result = []
        self.transient(parent)
        self.grab_set()

        self.geometry("600x500")
        self.resizable(True, True)

        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self, padding=15)
        main.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main, text="Select a folder or multiple images. Period will be auto-detected from filenames.",
                  wraplength=550).pack(anchor=tk.W, pady=(0, 10))

        # Buttons for selection
        btn_row = ttk.Frame(main)
        btn_row.pack(fill=tk.X, pady=(0, 10))
        ttk.Button(btn_row, text="Select Folder...", command=self._select_folder).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(btn_row, text="Select Files...", command=self._select_files).pack(side=tk.LEFT)

        # Detected files list
        list_frame = ttk.LabelFrame(main, text="Detected Mappings", padding=5)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        columns = ("file", "period", "time")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=12)
        self.tree.heading("file", text="Filename")
        self.tree.heading("period", text="Detected Period")
        self.tree.heading("time", text="Time Range")
        self.tree.column("file", width=250)
        self.tree.column("period", width=150)
        self.tree.column("time", width=120)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Info
        self.info_var = tk.StringVar(value="No files selected.")
        ttk.Label(main, textvariable=self.info_var, foreground="gray").pack(anchor=tk.W)

        # Help text
        ttk.Label(main, text="Tip: Name files with time keywords like 'morning.jpg', 'sunset.png', 'night_01.jpg'",
                  foreground="blue", wraplength=550).pack(anchor=tk.W, pady=(5, 10))

        # Buttons
        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill=tk.X)
        ttk.Button(btn_frame, text="Cancel", command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="Import All", command=self._on_import).pack(side=tk.RIGHT, padx=(0, 10))

    def _process_files(self, file_paths: list):
        self.tree.delete(*self.tree.get_children())
        self._pending = []

        image_extensions = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tiff", ".tif"}
        count = 0

        for path in sorted(file_paths):
            ext = Path(path).suffix.lower()
            if ext not in image_extensions:
                continue

            filename = os.path.basename(path)
            period_id = self.config_manager.detect_period_from_filename(filename)

            if period_id:
                periods = self.config_manager.config.time_periods
                period_info = periods.get(period_id, {})
                label = period_info.get("label", period_id)
                time_range = f"{period_info.get('start', '?')} - {period_info.get('end', '?')}"

                self.tree.insert("", tk.END, values=(filename, label, time_range))
                self._pending.append((path, period_id))
                count += 1
            else:
                self.tree.insert("", tk.END, values=(filename, "⚠ Not detected", "—"))
                self._pending.append((path, None))
                count += 1

        detected = sum(1 for _, p in self._pending if p is not None)
        self.info_var.set(f"{count} images found, {detected} periods auto-detected.")

    def _select_folder(self):
        folder = filedialog.askdirectory(title="Select Image Folder")
        if folder:
            files = [os.path.join(folder, f) for f in os.listdir(folder)
                     if os.path.isfile(os.path.join(folder, f))]
            self._process_files(files)

    def _select_files(self):
        files = filedialog.askopenfilenames(
            title="Select Images",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.gif *.tiff"), ("All files", "*.*")]
        )
        if files:
            self._process_files(list(files))

    def _on_import(self):
        if not hasattr(self, '_pending') or not self._pending:
            messagebox.showwarning("No Files", "No files to import.", parent=self)
            return

        for path, period_id in self._pending:
            if period_id:
                rule = WallpaperRule(
                    image_path=path,
                    period_id=period_id,
                    enabled=True,
                )
                self.result.append(rule)

        skipped = sum(1 for _, p in self._pending if p is None)
        msg = f"Imported {len(self.result)} rules."
        if skipped:
            msg += f"\n{skipped} files skipped (no period detected)."

        messagebox.showinfo("Import Complete", msg, parent=self)
        self.destroy()


class SettingsDialog(tk.Toplevel):
    """Application settings dialog."""

    def __init__(self, parent, config_manager: ConfigManager):
        super().__init__(parent)
        self.title("Settings")
        self.config_manager = config_manager
        self.transient(parent)
        self.grab_set()
        self.geometry("450x350")
        self.resizable(False, False)

        # Center
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 450) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 350) // 2
        self.geometry(f"+{x}+{y}")

        self._build_ui()

    def _build_ui(self):
        config = self.config_manager.config
        main = ttk.Frame(self, padding=15)
        main.pack(fill=tk.BOTH, expand=True)

        # Check interval
        interval_frame = ttk.LabelFrame(main, text="Timing", padding=10)
        interval_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(interval_frame, text="Check interval (seconds):").pack(anchor=tk.W)
        self.interval_var = tk.IntVar(value=config.check_interval_seconds)
        interval_spin = ttk.Spinbox(interval_frame, from_=10, to=3600,
                                     textvariable=self.interval_var, width=10)
        interval_spin.pack(anchor=tk.W, pady=(2, 0))
        ttk.Label(interval_frame, text="How often to check if wallpaper needs changing.",
                  foreground="gray").pack(anchor=tk.W)

        # Behavior
        behavior_frame = ttk.LabelFrame(main, text="Behavior", padding=10)
        behavior_frame.pack(fill=tk.X, pady=(0, 10))

        self.auto_detect_var = tk.BooleanVar(value=config.auto_detect_from_filename)
        ttk.Checkbutton(behavior_frame, text="Auto-detect time period from filename",
                        variable=self.auto_detect_var).pack(anchor=tk.W)

        self.start_minimized_var = tk.BooleanVar(value=config.start_minimized)
        ttk.Checkbutton(behavior_frame, text="Start minimized to system tray",
                        variable=self.start_minimized_var).pack(anchor=tk.W)

        self.startup_var = tk.BooleanVar(value=config.start_with_windows)
        ttk.Checkbutton(behavior_frame, text="Start with Windows",
                        variable=self.startup_var).pack(anchor=tk.W)

        # Time periods info
        tp_frame = ttk.LabelFrame(main, text="Time Periods Reference", padding=10)
        tp_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        text = tk.Text(tp_frame, height=6, wrap=tk.WORD, font=("Consolas", 9))
        text.pack(fill=tk.BOTH, expand=True)

        for pid, pinfo in config.time_periods.items():
            text.insert(tk.END, f"{pinfo['label']:15s}  {pinfo['start']} - {pinfo['end']}  "
                        f"Keywords: {', '.join(pinfo['keywords'][:4])}...\n")
        text.configure(state="disabled")

        # Buttons
        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill=tk.X)
        ttk.Button(btn_frame, text="Cancel", command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="Save", command=self._on_save).pack(side=tk.RIGHT, padx=(0, 10))

    def _on_save(self):
        config = self.config_manager.config
        config.check_interval_seconds = max(10, self.interval_var.get())
        config.auto_detect_from_filename = self.auto_detect_var.get()
        config.start_minimized = self.start_minimized_var.get()

        # Handle startup
        new_startup = self.startup_var.get()
        if new_startup != config.start_with_windows:
            config.start_with_windows = new_startup
            WallpaperEngine.set_startup(new_startup)

        self.config_manager.save()
        messagebox.showinfo("Settings", "Settings saved successfully!", parent=self)
        self.destroy()


class MainWindow:
    """Main application window."""

    def __init__(self, config_manager: ConfigManager, engine: WallpaperEngine):
        self.config_manager = config_manager
        self.engine = engine

        self.root = tk.Tk()
        self.root.title("Dynamic Wallpaper Changer")
        self.root.geometry("800x600")
        self.root.minsize(700, 500)

        # Set icon if available
        try:
            icon_path = os.path.join(os.path.dirname(__file__), "icon.ico")
            if os.path.exists(icon_path):
                self.root.iconbitmap(icon_path)
        except Exception:
            pass

        self._build_ui()
        self._refresh_rules_list()

        # Set up engine callbacks
        self.engine.set_on_log_callback(self._on_log)
        self.engine.set_on_change_callback(self._on_wallpaper_changed)

        # Protocol handlers
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Update status periodically
        self._update_status()

    def _build_ui(self):
        # Style
        style = ttk.Style()
        style.configure("Header.TLabel", font=("Segoe UI", 14, "bold"))
        style.configure("Status.TLabel", font=("Segoe UI", 10))

        # Main container
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill=tk.BOTH, expand=True)

        # Header
        header = ttk.Frame(main)
        header.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(header, text="🌅 Dynamic Wallpaper Changer", style="Header.TLabel").pack(side=tk.LEFT)

        # Engine controls
        ctrl_frame = ttk.Frame(header)
        ctrl_frame.pack(side=tk.RIGHT)

        self.start_btn = ttk.Button(ctrl_frame, text="▶ Start", command=self._start_engine)
        self.start_btn.pack(side=tk.LEFT, padx=2)
        self.stop_btn = ttk.Button(ctrl_frame, text="⏹ Stop", command=self._stop_engine, state="disabled")
        self.stop_btn.pack(side=tk.LEFT, padx=2)
        ttk.Button(ctrl_frame, text="🔄 Force Update", command=self._force_update).pack(side=tk.LEFT, padx=2)

        # Status bar
        status_frame = ttk.Frame(main)
        status_frame.pack(fill=tk.X, pady=(0, 10))

        self.status_var = tk.StringVar(value="Engine stopped")
        ttk.Label(status_frame, textvariable=self.status_var, style="Status.TLabel").pack(side=tk.LEFT)

        self.time_var = tk.StringVar()
        ttk.Label(status_frame, textvariable=self.time_var, foreground="gray").pack(side=tk.RIGHT)

        # PanedWindow for rules and log
        paned = ttk.PanedWindow(main, orient=tk.VERTICAL)
        paned.pack(fill=tk.BOTH, expand=True)

        # --- Rules Panel ---
        rules_frame = ttk.LabelFrame(paned, text="Wallpaper Schedule Rules", padding=5)
        paned.add(rules_frame, weight=3)

        # Toolbar
        toolbar = ttk.Frame(rules_frame)
        toolbar.pack(fill=tk.X, pady=(0, 5))

        ttk.Button(toolbar, text="➕ Add Rule", command=self._add_rule).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="📁 Batch Import", command=self._batch_import).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="✏️ Edit", command=self._edit_rule).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="🗑️ Delete", command=self._delete_rule).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="⬆", command=self._move_up, width=3).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="⬇", command=self._move_down, width=3).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
        ttk.Button(toolbar, text="⚙ Settings", command=self._open_settings).pack(side=tk.LEFT, padx=2)

        # Rules treeview
        columns = ("enabled", "image", "period", "time_range", "fit")
        self.rules_tree = ttk.Treeview(rules_frame, columns=columns, show="headings", height=8)

        self.rules_tree.heading("enabled", text="On")
        self.rules_tree.heading("image", text="Image")
        self.rules_tree.heading("period", text="Period")
        self.rules_tree.heading("time_range", text="Time Range")
        self.rules_tree.heading("fit", text="Fit")

        self.rules_tree.column("enabled", width=40, anchor=tk.CENTER)
        self.rules_tree.column("image", width=250)
        self.rules_tree.column("period", width=120)
        self.rules_tree.column("time_range", width=120, anchor=tk.CENTER)
        self.rules_tree.column("fit", width=60, anchor=tk.CENTER)

        rules_scroll = ttk.Scrollbar(rules_frame, orient=tk.VERTICAL, command=self.rules_tree.yview)
        self.rules_tree.configure(yscrollcommand=rules_scroll.set)

        self.rules_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        rules_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.rules_tree.bind("<Double-1>", lambda e: self._edit_rule())

        # --- Log Panel ---
        log_frame = ttk.LabelFrame(paned, text="Activity Log", padding=5)
        paned.add(log_frame, weight=1)

        self.log_text = tk.Text(log_frame, height=6, wrap=tk.WORD, font=("Consolas", 9),
                                 bg="#1e1e1e", fg="#cccccc", insertbackground="white")
        log_scroll = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Current wallpaper indicator
        self.current_frame = ttk.Frame(main)
        self.current_frame.pack(fill=tk.X, pady=(10, 0))
        self.current_wp_var = tk.StringVar(value="Current: None")
        ttk.Label(self.current_frame, textvariable=self.current_wp_var, foreground="green").pack(side=tk.LEFT)

    def _refresh_rules_list(self):
        """Refresh the rules treeview from config."""
        self.rules_tree.delete(*self.rules_tree.get_children())
        config = self.config_manager.config

        for rule in config.rules:
            periods = config.time_periods
            period_info = periods.get(rule.period_id, {})
            label = period_info.get("label", rule.period_id)

            if rule.custom_start:
                time_range = f"{rule.custom_start} - {rule.custom_end}"
            else:
                time_range = f"{period_info.get('start', '?')} - {period_info.get('end', '?')}"

            enabled_str = "✅" if rule.enabled else "❌"
            filename = os.path.basename(rule.image_path)

            self.rules_tree.insert("", tk.END, values=(
                enabled_str, filename, label, time_range, rule.fit_mode
            ))

    def _add_rule(self):
        dialog = RuleEditDialog(self.root, self.config_manager, title="Add Wallpaper Rule")
        self.root.wait_window(dialog)
        if dialog.result:
            self.config_manager.add_rule(dialog.result)
            self._refresh_rules_list()
            self._log(f"Added rule: {os.path.basename(dialog.result.image_path)} -> {dialog.result.period_id}")

    def _edit_rule(self):
        selection = self.rules_tree.selection()
        if not selection:
            messagebox.showinfo("Info", "Please select a rule to edit.")
            return

        index = self.rules_tree.index(selection[0])
        rule = self.config_manager.config.rules[index]

        dialog = RuleEditDialog(self.root, self.config_manager, rule=rule, title="Edit Wallpaper Rule")
        self.root.wait_window(dialog)
        if dialog.result:
            self.config_manager.update_rule(index, dialog.result)
            self._refresh_rules_list()

    def _delete_rule(self):
        selection = self.rules_tree.selection()
        if not selection:
            messagebox.showinfo("Info", "Please select a rule to delete.")
            return

        if messagebox.askyesno("Confirm", "Delete selected rule?"):
            index = self.rules_tree.index(selection[0])
            self.config_manager.remove_rule(index)
            self._refresh_rules_list()

    def _move_up(self):
        selection = self.rules_tree.selection()
        if not selection:
            return
        index = self.rules_tree.index(selection[0])
        if index > 0:
            rules = self.config_manager.config.rules
            rules[index], rules[index - 1] = rules[index - 1], rules[index]
            self.config_manager.save()
            self._refresh_rules_list()
            # Reselect
            children = self.rules_tree.get_children()
            if children:
                self.rules_tree.selection_set(children[index - 1])

    def _move_down(self):
        selection = self.rules_tree.selection()
        if not selection:
            return
        index = self.rules_tree.index(selection[0])
        rules = self.config_manager.config.rules
        if index < len(rules) - 1:
            rules[index], rules[index + 1] = rules[index + 1], rules[index]
            self.config_manager.save()
            self._refresh_rules_list()
            children = self.rules_tree.get_children()
            if children:
                self.rules_tree.selection_set(children[index + 1])

    def _batch_import(self):
        dialog = BatchImportDialog(self.root, self.config_manager)
        self.root.wait_window(dialog)
        if dialog.result:
            for rule in dialog.result:
                self.config_manager.add_rule(rule)
            self._refresh_rules_list()
            self._log(f"Batch imported {len(dialog.result)} rules.")

    def _open_settings(self):
        SettingsDialog(self.root, self.config_manager)

    def _start_engine(self):
        if not self.config_manager.config.rules:
            messagebox.showwarning("No Rules", "Please add at least one wallpaper rule before starting.")
            return
        self.engine.start()
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_var.set("🟢 Engine running")

    def _stop_engine(self):
        self.engine.stop()
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.status_var.set("🔴 Engine stopped")

    def _force_update(self):
        if self.engine.is_running():
            self.engine.force_update()
        else:
            self.engine.check_and_update()

    def _log(self, message: str):
        """Add a message to the log panel (from main thread)."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)

    def _on_log(self, message: str):
        """Callback from engine thread - must schedule on main thread."""
        try:
            self.root.after(0, lambda: self._append_log(message))
        except Exception:
            pass

    def _append_log(self, message: str):
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        # Keep log size manageable
        lines = int(self.log_text.index('end-1c').split('.')[0])
        if lines > 500:
            self.log_text.delete('1.0', '100.0')

    def _on_wallpaper_changed(self, image_path: str, period_id: str):
        """Callback when wallpaper changes."""
        try:
            self.root.after(0, lambda: self.current_wp_var.set(
                f"Current: {os.path.basename(image_path)} ({period_id})"))
        except Exception:
            pass

    def _update_status(self):
        """Update time display periodically."""
        now = datetime.now()
        self.time_var.set(now.strftime("Current time: %H:%M:%S"))

        # Highlight active rule
        if self.engine.is_running():
            active = self.engine.get_active_rule()
            if active:
                period_label = self.config_manager.config.time_periods.get(
                    active.period_id, {}).get("label", active.period_id)
                self.status_var.set(f"🟢 Running — Active period: {period_label}")

        self.root.after(1000, self._update_status)

    def _on_close(self):
        """Handle window close."""
        if self.engine.is_running():
            result = messagebox.askyesnocancel(
                "Exit",
                "The wallpaper engine is running.\n\n"
                "Yes = Minimize to background (keep running)\n"
                "No = Stop engine and exit\n"
                "Cancel = Don't close"
            )
            if result is True:
                # Minimize - just hide window
                self.root.withdraw()
                self._log("Window hidden. Engine continues running.")
                return
            elif result is False:
                self.engine.stop()
                self.root.destroy()
            # Cancel - do nothing
        else:
            self.root.destroy()

    def show(self):
        """Show the window (if hidden)."""
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def run(self):
        """Start the main event loop."""
        self.root.mainloop()