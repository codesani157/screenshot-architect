import customtkinter as ctk
from tkinter import filedialog, messagebox
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import os
import shutil
import json
from datetime import datetime
from pathlib import Path
import threading
from PIL import Image
import time
import queue

from stats import StatsTracker
from recovery import FailedFilesTracker
from utils import sanitize_folder_name, validate_file_type, create_dated_folder

import ctypes
try:
    myappid = 'screenshot.architect.pro.v1'
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
except:
    pass

try:
    import pygetwindow as gw
    WINDOW_DETECTION_AVAILABLE = True
except ImportError:
    WINDOW_DETECTION_AVAILABLE = False

CONFIG_FILE = "screenshot_architect_config.json"

import logging
from logging.handlers import RotatingFileHandler

def setup_logging():
    logger = logging.getLogger('ScreenshotArchitect')
    logger.setLevel(logging.DEBUG)
    
    if os.name == 'nt':
        log_dir = Path(os.getenv('LOCALAPPDATA')) / 'ScreenshotArchitect'
    else:
        log_dir = Path.home() / '.screenshot_architect'
    
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / 'screenshot_architect.log'
    
    # CRITICAL FIX: Use UTF-8 encoding for Windows compatibility
    handler = RotatingFileHandler(
        str(log_file), 
        maxBytes=5*1024*1024, 
        backupCount=3,
        encoding='utf-8'  # Force UTF-8 to handle all Unicode characters
    )
    
    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s', 
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    handler.setFormatter(formatter)
    handler.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    
    return logger

app_logger = setup_logging()
app_logger.info("="*50)
app_logger.info("Application Starting")
app_logger.info("="*50)


class FileHandler(FileSystemEventHandler):
    def __init__(self, app):
        self.app = app
        self.processed_files = set()  # Track recently processed files
    
    def on_created(self, event):
        if not event.is_directory:
            app_logger.info(f"EVENT: File created - {event.src_path}")
            self.app.queue_file_for_processing(event.src_path)
    
    def on_modified(self, event):
        if not event.is_directory and event.src_path not in self.processed_files:
            app_logger.info(f"EVENT: File modified - {event.src_path}")
            self.app.queue_file_for_processing(event.src_path)
            self.processed_files.add(event.src_path)
            # Clean up old entries after 10 seconds
            threading.Timer(10.0, lambda: self.processed_files.discard(event.src_path)).start()


class ScreenshotApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Screenshot Architect Pro")
        self.geometry("800x700")
        
        # Core variables
        self.is_monitoring = False
        self.source_paths = []
        self.dest_path = ""
        self.observers = []
        self.files_processed = 0
        self.dry_run_mode = False
        self.file_types = [".png", ".jpg", ".jpeg", ".gif", ".bmp", ".pdf"]
        self.duplicate_action = "rename"
        
        # Tracking systems
        self.failed_tracker = FailedFilesTracker()
        self.stats = StatsTracker()
        
        # Thread-safe UI queue
        self.ui_queue = queue.Queue()
        self.after(100, self.process_ui_queue)
        
        # Prevent duplicate processing
        self.processing_files = set()
        self.processing_lock = threading.Lock()
        
        # Simplified retry queue
        self.retry_queue = queue.Queue()
        self.max_retry_attempts = 5
        self.retry_base_seconds = 3
        
        # Load config and build UI
        self.load_config()
        self.build_ui()
        self.update_source_display()
        self.setup_shortcuts()
        
        # Start retry worker
        threading.Thread(target=self._retry_worker, daemon=True).start()
        
        app_logger.info("UI initialized, retry worker started")

    def build_ui(self):
        # Header
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(pady=10, padx=20, fill="x")
        
        self.label = ctk.CTkLabel(header_frame, text="Screenshot Architect Pro", font=("Roboto", 24, "bold"))
        self.label.pack(side="left")
        
        self.theme_switch = ctk.CTkSwitch(header_frame, text="Dark Mode", command=self.toggle_theme)
        self.theme_switch.pack(side="right")
        self.theme_switch.select()
        
        # Status
        status_frame = ctk.CTkFrame(self)
        status_frame.pack(pady=5, padx=20, fill="x")
        
        self.status_dot = ctk.CTkLabel(status_frame, text="●", text_color="gray", font=("Roboto", 20))
        self.status_dot.pack(side="left", padx=5)
        
        self.status_label = ctk.CTkLabel(status_frame, text="Idle", font=("Roboto", 12))
        self.status_label.pack(side="left")
        
        self.counter_label = ctk.CTkLabel(status_frame, text="Files Processed: 0", font=("Roboto", 12, "bold"))
        self.counter_label.pack(side="right", padx=10)

        # Folders
        self.config_frame = ctk.CTkFrame(self)
        self.config_frame.pack(pady=10, padx=20, fill="x")

        ctk.CTkLabel(self.config_frame, text="Source Folders:", font=("Roboto", 12, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", padx=10, pady=(10,5))
        
        self.btn_add_source = ctk.CTkButton(self.config_frame, text="+ Add Source", command=self.add_source, width=120)
        self.btn_add_source.grid(row=1, column=0, padx=10, pady=5)
        
        self.source_listbox = ctk.CTkTextbox(self.config_frame, height=80, width=400)
        self.source_listbox.grid(row=1, column=1, padx=10, pady=5)
        
        self.btn_clear_sources = ctk.CTkButton(self.config_frame, text="Clear All", command=self.clear_sources, width=100, fg_color="#e74c3c")
        self.btn_clear_sources.grid(row=1, column=2, padx=10, pady=5)

        ctk.CTkLabel(self.config_frame, text="Destination Folder:", font=("Roboto", 12, "bold")).grid(row=2, column=0, columnspan=3, sticky="w", padx=10, pady=(10,5))
        
        self.btn_dest = ctk.CTkButton(self.config_frame, text="Select Destination", command=self.select_dest, width=120)
        self.btn_dest.grid(row=3, column=0, padx=10, pady=5)
        
        self.lbl_dest = ctk.CTkLabel(self.config_frame, text="No folder selected", text_color="gray")
        self.lbl_dest.grid(row=3, column=1, columnspan=2, sticky="w", padx=10, pady=5)

        # Settings
        settings_frame = ctk.CTkFrame(self)
        settings_frame.pack(pady=10, padx=20, fill="x")
        
        ctk.CTkLabel(settings_frame, text="Settings", font=("Roboto", 14, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", padx=10, pady=5)
        
        self.file_type_var = ctk.StringVar(value="All Images")
        ctk.CTkOptionMenu(settings_frame, values=["All Images", "PNG Only", "JPG Only", "PDF Only"], 
                         variable=self.file_type_var, command=self.update_file_types).grid(row=1, column=0, padx=10, pady=5)
        
        self.duplicate_var = ctk.StringVar(value="Auto-rename")
        ctk.CTkOptionMenu(settings_frame, values=["Auto-rename", "Skip", "Ask Each Time"],
                         variable=self.duplicate_var, command=self.update_duplicate_action).grid(row=1, column=1, padx=10, pady=5)
        
        self.dry_run_var = ctk.CTkCheckBox(settings_frame, text="Dry Run Mode", command=self.toggle_dry_run)
        self.dry_run_var.grid(row=1, column=2, padx=10, pady=5)

        # Progress
        progress_frame = ctk.CTkFrame(self)
        progress_frame.pack(pady=10, padx=20, fill="x")
        
        self.progress_label = ctk.CTkLabel(progress_frame, text="Ready", font=("Roboto", 11))
        self.progress_label.pack(pady=(5,0))
        
        self.progress_bar = ctk.CTkProgressBar(progress_frame, width=750)
        self.progress_bar.pack(pady=5, padx=10)
        self.progress_bar.set(0)

        # Buttons
        button_frame = ctk.CTkFrame(self, fg_color="transparent")
        button_frame.pack(pady=10)
        
        self.btn_toggle = ctk.CTkButton(button_frame, text="START MONITORING", fg_color="#2ecc71", 
                                       command=self.toggle_service, height=50, width=250, font=("Roboto", 16, "bold"))
        self.btn_toggle.pack(side="left", padx=5)
        
        ctk.CTkButton(button_frame, text="Process Existing", command=self.process_existing_files,
                     height=50, width=200, font=("Roboto", 14)).pack(side="left", padx=5)
        
        ctk.CTkButton(button_frame, text="📊 Stats", command=self.show_stats,
                     height=50, width=120, font=("Roboto", 14)).pack(side="left", padx=5)
        
        ctk.CTkButton(button_frame, text="⚠ Failed", command=self.show_failed_files,
                     height=50, width=120, font=("Roboto", 14), fg_color="#e67e22").pack(side="left", padx=5)
        
        # Log
        ctk.CTkLabel(self, text="Activity Log", font=("Roboto", 12, "bold")).pack(pady=(10,5), padx=20, anchor="w")
        
        self.log_box = ctk.CTkTextbox(self, width=750, height=180)
        self.log_box.pack(pady=5, padx=20)
        self.write_to_log("System Ready. Configure settings and start monitoring.")
        self.write_to_log("⌨️ Shortcuts: Ctrl+S (Start/Stop), Ctrl+P (Process), F1 (Help)")

    def setup_shortcuts(self):
        self.bind('<Control-s>', lambda e: self.toggle_service())
        self.bind('<Control-p>', lambda e: self.process_existing_files())
        self.bind('<Control-q>', lambda e: self.on_closing())
        self.bind('<Control-d>', lambda e: self.toggle_dry_run_shortcut())
        self.bind('<F1>', lambda e: self.show_help())

    # Thread-safe UI
    def safe_ui(self, func, *args, **kwargs):
        self.ui_queue.put((func, args, kwargs))
    
    def process_ui_queue(self):
        try:
            while True:
                func, args, kwargs = self.ui_queue.get_nowait()
                func(*args, **kwargs)
        except queue.Empty:
            pass
        finally:
            self.after(100, self.process_ui_queue)

    # File processing queue
    def queue_file_for_processing(self, file_path):
        with self.processing_lock:
            if file_path in self.processing_files:
                app_logger.debug(f"Already queued: {file_path}")
                return
            self.processing_files.add(file_path)
        
        app_logger.info(f"Queued for processing: {file_path}")
        threading.Thread(target=self._process_file_worker, args=(file_path,), daemon=True).start()

    def _process_file_worker(self, file_path):
        try:
            time.sleep(0.5)
            success = self.process_file(file_path, attempt=1)
            if not success:
                next_time = time.time() + self.retry_base_seconds
                self.retry_queue.put((next_time, 1, file_path))
                self.safe_ui(self.write_to_log, f"⏳ Will retry: {os.path.basename(file_path)}")
                app_logger.info(f"Scheduled retry for: {file_path}")
        finally:
            with self.processing_lock:
                self.processing_files.discard(file_path)

    def process_file(self, file_path, attempt=1):
        try:
            if not os.path.exists(file_path):
                app_logger.info(f"File gone: {file_path}")
                return True
            
            filename = os.path.basename(file_path)
            app_logger.info(f"Processing (attempt {attempt}): {filename}")
            
            if not validate_file_type(file_path, self.file_types):
                app_logger.debug(f"File type not matched: {filename}")
                return True
            
            if not self._wait_for_file_ready(file_path, max_wait=5.0):
                app_logger.warning(f"File not ready (attempt {attempt}): {filename}")
                return False
            
            if not self._is_valid_file(file_path):
                app_logger.warning(f"Validation failed (attempt {attempt}): {filename}")
                return False
            
            app_name = self._get_app_context()
            
            if not self.dry_run_mode:
                target_dir = create_dated_folder(self.dest_path, app_name)
            else:
                target_dir = Path(self.dest_path) / datetime.now().strftime('%Y-%m-%d') / app_name
            
            dest_file = target_dir / filename
            
            if dest_file.exists():
                result = self.handle_duplicate(file_path, str(dest_file))
                if result is None:
                    return True
                dest_file = Path(result)
            
            if self.dry_run_mode:
                self.safe_ui(self.write_to_log, f"[DRY RUN] → {app_name}/{filename}")
                app_logger.info(f"DRY RUN: {filename} → {app_name}")
            else:
                file_size = os.path.getsize(file_path)
                shutil.move(file_path, str(dest_file))
                self.stats.record_file(app_name, file_size)
                self.safe_ui(self.write_to_log, f"✓ {app_name} → {filename}")
                app_logger.info(f"SUCCESS: Moved {filename} → {dest_file}")
            
            self.files_processed += 1
            self.safe_ui(self.counter_label.configure, text=f"Files Processed: {self.files_processed}")
            
            return True
            
        except Exception as e:
            self.safe_ui(self.write_to_log, f"✗ Error: {str(e)}")
            self.failed_tracker.add_failed(file_path, str(e))
            app_logger.error(f"ERROR processing {file_path}: {e}", exc_info=True)
            return False

    def _wait_for_file_ready(self, file_path, max_wait=5.0):
        start = time.time()
        last_size = -1
        stable_count = 0
        
        while time.time() - start < max_wait:
            try:
                # Check if file exists and is accessible
                if not os.path.exists(file_path):
                    app_logger.warning(f"File disappeared: {file_path}")
                    return False
                
                current_size = os.path.getsize(file_path)
                
                # File must have content
                if current_size == 0:
                    app_logger.debug(f"File empty, waiting... {file_path}")
                    time.sleep(0.2)
                    continue
                
                if current_size == last_size and current_size > 0:
                    stable_count += 1
                    if stable_count >= 4:
                        # Final validation: try to open
                        try:
                            with open(file_path, 'rb') as f:
                                data = f.read(100)
                                if len(data) < 10:
                                    app_logger.warning(f"File too small: {len(data)} bytes")
                                    time.sleep(0.2)
                                    continue
                            app_logger.debug(f"File ready: {file_path} ({current_size} bytes)")
                            return True
                        except Exception as e:
                            app_logger.debug(f"File open failed: {e}")
                            time.sleep(0.2)
                            stable_count = 0
                else:
                    stable_count = 0
                
                last_size = current_size
                time.sleep(0.2)
            except (PermissionError, IOError, OSError) as e:
                app_logger.debug(f"File access error (will retry): {e}")
                time.sleep(0.2)
        
        app_logger.warning(f"File not ready after {max_wait}s: {file_path} (last size: {last_size})")
        return False

    def _is_valid_file(self, file_path):
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext == ".pdf":
            try:
                with open(file_path, 'rb') as f:
                    return f.read(5).startswith(b'%PDF-')
            except:
                return False
        
        try:
            with Image.open(file_path) as img:
                img.verify()
            app_logger.debug(f"Image validated: {file_path}")
            return True
        except Exception as e:
            app_logger.warning(f"Image validation failed: {e}")
            return False

    def _get_app_context(self):
        if not WINDOW_DETECTION_AVAILABLE:
            return "General"

        # Sample active window over longer period for accuracy
        results = []
        for _ in range(5):  # Increased from 3 to 5 samples
            try:
                win = gw.getActiveWindow()
                if win and win.title:
                    results.append(win.title)
            except:
                pass
            time.sleep(0.12)  # Increased from 0.1s to 0.15s

        if not results:
            return "System_Capture"

        # Get most common window (mode)
        window_title = max(set(results), key=results.count)
        app_logger.debug(f"Detected window: {window_title}")
        return self._extract_app_name(window_title)

    def _extract_app_name(self, window_title):
        # Remove zero-width spaces and trim
        window_title = window_title.replace('\u200b', '').strip()
        
        known_apps = {
            "chrome": "Chrome", "firefox": "Firefox", "edge": "Edge", 
            "clock": "Clock", "code": "VSCode", "notepad": "Notepad",
            "explorer": "File_Explorer", "file explorer": "File_Explorer",
            "discord": "Discord", "slack": "Slack", "spotify": "Spotify",
            "terminal": "Terminal", "powershell": "PowerShell",
            "cmd": "Command_Prompt", "photoshop": "Photoshop",
            "illustrator": "Illustrator", "figma": "Figma",
            "word": "Word", "excel": "Excel", "powerpoint": "PowerPoint",
            "teams": "Teams", "zoom": "Zoom", "obs": "OBS",
            "calculator": "Calculator", "settings": "Settings",
            "paint": "Paint", "snipping tool": "Snipping_Tool",
            "copilot": "Copilot"
        }

        title_lower = window_title.lower()
        
        # Check known apps first
        for key, name in known_apps.items():
            if key in title_lower:
                app_logger.debug(f"Matched known app: {name} from '{window_title}'")
                return name

        # Ignore generic/useless titles
        ignore_list = ["screenshot", "microsoft", "windows", "lenovo", 
                      "hp", "dell", "asus", "acer", "program manager","snip", "snipping"]
        
        for ignore in ignore_list:
            if title_lower == ignore or title_lower.startswith(ignore + " "):
                app_logger.debug(f"Ignoring generic title '{window_title}', using General")
                return "General"

        # Parse window title separators (prioritize last segment)
        for sep in [' - ', ' — ', '|', '•']:
            if sep in window_title:
                parts = window_title.split(sep)
                # Try last part first (usually app name)
                for part in reversed(parts):
                    cleaned = sanitize_folder_name(part.strip())
                    if len(cleaned) > 2 and cleaned.lower() not in ignore_list:
                        app_logger.debug(f"Extracted '{cleaned}' from separator in '{window_title}'")
                        return cleaned[:30]

        # If title is very short (< 5 chars), likely not useful
        if len(window_title.strip()) < 5:
            return "General"
        
        # Use first meaningful word (skip articles/common words)
        skip_words = ["the", "a", "an", "my", "new", "untitled"]
        words = window_title.split()
        
        for word in words:
            if len(word) > 2 and word.lower() not in skip_words:
                cleaned = sanitize_folder_name(word)
                if len(cleaned) > 2 and cleaned.lower() not in ignore_list:
                    app_logger.debug(f"Using first word '{cleaned}' from '{window_title}'")
                    return cleaned[:30]
        app_logger.warning(f"No app matched, using General for: '{window_title}'")
        return "General"

    def _retry_worker(self):
        app_logger.info("Retry worker started")
        while True:
            try:
                next_time, attempt, file_path = self.retry_queue.get(timeout=1.0)
                
                wait_time = next_time - time.time()
                if wait_time > 0:
                    time.sleep(wait_time)
                
                if not os.path.exists(file_path):
                    app_logger.info(f"File gone before retry: {file_path}")
                    continue
                
                if attempt >= self.max_retry_attempts:
                    self.safe_ui(self.write_to_log, f"✗ Max retries: {os.path.basename(file_path)}")
                    self.failed_tracker.add_failed(file_path, f"Max retries ({attempt})")
                    app_logger.error(f"Max retries exceeded: {file_path}")
                    continue
                
                app_logger.info(f"Retry #{attempt}: {file_path}")
                success = self.process_file(file_path, attempt=attempt)
                
                if not success:
                    next_attempt = attempt + 1
                    delay = self.retry_base_seconds * (2 ** attempt)
                    next_retry = time.time() + delay
                    self.retry_queue.put((next_retry, next_attempt, file_path))
                    self.safe_ui(self.write_to_log, f"⏳ Retry #{next_attempt} in {int(delay)}s")
                    app_logger.info(f"Scheduled retry #{next_attempt} in {delay}s")
                
            except queue.Empty:
                continue
            except Exception as e:
                app_logger.exception(f"Retry worker error: {e}")

    def handle_duplicate(self, source_file, dest_file):
        if self.duplicate_action == "skip":
            self.safe_ui(self.write_to_log, f"⊘ Skipped: {os.path.basename(dest_file)}")
            return None
        elif self.duplicate_action == "rename":
            base, ext = os.path.splitext(dest_file)
            counter = 1
            new_dest = f"{base}_{counter}{ext}"
            while os.path.exists(new_dest):
                counter += 1
                new_dest = f"{base}_{counter}{ext}"
            return new_dest
        else:
            response = messagebox.askyesnocancel("Duplicate File",
                f"{os.path.basename(dest_file)} exists\nYes=Overwrite, No=Rename, Cancel=Skip")
            if response is True:
                return dest_file
            elif response is False:
                return f"{os.path.splitext(dest_file)[0]}_{int(time.time())}{os.path.splitext(dest_file)[1]}"
            return None

    def process_existing_files(self):
        if not self.source_paths or not self.dest_path:
            self.write_to_log("ERROR: Configure folders first!")
            return
        
        def worker():
            files = []
            for source in self.source_paths:
                if os.path.exists(source):
                    for f in os.listdir(source):
                        fp = os.path.join(source, f)
                        if os.path.isfile(fp) and validate_file_type(fp, self.file_types):
                            files.append(fp)
            
            if not files:
                self.safe_ui(self.write_to_log, "No files found")
                return
            
            total = len(files)
            self.safe_ui(self.write_to_log, f"Processing {total} files...")
            
            for i, fp in enumerate(files, 1):
                self.process_file(fp)
                self.safe_ui(self.progress_bar.set, i/total)
                self.safe_ui(self.progress_label.configure, text=f"{i}/{total}")
            
            self.safe_ui(self.write_to_log, f"Complete! {total} files processed")
        
        threading.Thread(target=worker, daemon=True).start()

    def toggle_service(self):
        if not self.source_paths or not self.dest_path:
            messagebox.showerror("Error", "Configure folders first!")
            return
        
        if not self.is_monitoring:
            self.start_monitoring()
        else:
            self.stop_monitoring()
    
    def start_monitoring(self):
        self.is_monitoring = True
        self.btn_toggle.configure(text="STOP MONITORING", fg_color="#e74c3c")
        self.status_dot.configure(text_color="#2ecc71")
        self.status_label.configure(text="Active")
        
        mode = " [DRY RUN]" if self.dry_run_mode else ""
        self.write_to_log(f"STARTED{mode}: Monitoring {len(self.source_paths)} folder(s)")
        app_logger.info(f"Monitoring started for: {self.source_paths}")
        
        for source in self.source_paths:
            if not os.path.exists(source):
                self.write_to_log(f"⚠ Folder not found: {source}")
                app_logger.warning(f"Source not found: {source}")
                continue
            
            handler = FileHandler(self)
            observer = Observer()
            observer.schedule(handler, source, recursive=False)
            observer.start()
            self.observers.append(observer)
            app_logger.info(f"Observing: {source}")
    
    def stop_monitoring(self):
        self.is_monitoring = False
        self.btn_toggle.configure(text="START MONITORING", fg_color="#2ecc71")
        self.status_dot.configure(text_color="gray")
        self.status_label.configure(text="Idle")
        self.write_to_log("STOPPED")
        app_logger.info("Monitoring stopped")
        
        for obs in self.observers:
            obs.stop()
            obs.join()
        self.observers = []

    def write_to_log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_box.insert("end", f"[{ts}] {msg}\n")
        self.log_box.see("end")
    
    # Config management
    def save_config(self):
        config = {"source_paths": self.source_paths, "dest_path": self.dest_path,
                 "file_types": self.file_types, "duplicate_action": self.duplicate_action,
                 "dry_run_mode": self.dry_run_mode}
        with open(CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=4)
    
    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    config = json.load(f)
                self.source_paths = [p for p in config.get("source_paths", []) if os.path.isdir(p)]
                self.dest_path = config.get("dest_path", "") if os.path.isdir(config.get("dest_path", "")) else ""
                self.file_types = config.get("file_types", self.file_types)
                self.duplicate_action = config.get("duplicate_action", "rename")
                self.dry_run_mode = config.get("dry_run_mode", False)
                app_logger.info(f"Config loaded: {len(self.source_paths)} sources")
            except Exception as e:
                app_logger.error(f"Config load failed: {e}")
                self.source_paths = []
                self.dest_path = ""

    def add_source(self):
        path = filedialog.askdirectory()
        if path and path not in self.source_paths:
            self.source_paths.append(path)
            self.update_source_display()
            self.write_to_log(f"Added: {path}")
            self.save_config()
    
    def clear_sources(self):
        self.source_paths = []
        self.update_source_display()
        self.write_to_log("Sources cleared")
        self.save_config()
    
    def update_source_display(self):
        self.source_listbox.delete("1.0", "end")
        for p in self.source_paths:
            self.source_listbox.insert("end", f"• {p}\n")
    
    def select_dest(self):
        path = filedialog.askdirectory()
        if path:
            self.dest_path = path
            self.lbl_dest.configure(text=f"...{path[-40:]}", text_color="white")
            self.write_to_log(f"Destination: {path}")
            self.save_config()

    def update_file_types(self, choice):
        types = {"All Images": [".png", ".jpg", ".jpeg", ".gif", ".bmp"],
                "PNG Only": [".png"], "JPG Only": [".jpg", ".jpeg"], "PDF Only": [".pdf"]}
        self.file_types = types.get(choice, self.file_types)
        self.save_config()
    
    def update_duplicate_action(self, choice):
        actions = {"Auto-rename": "rename", "Skip": "skip", "Ask Each Time": "ask"}
        self.duplicate_action = actions.get(choice, "rename")
        self.save_config()
    
    def toggle_dry_run(self):
        self.dry_run_mode = self.dry_run_var.get()
        self.write_to_log(f"Dry Run: {'ON' if self.dry_run_mode else 'OFF'}")
        self.save_config()

    def show_stats(self):
        s = self.stats.get_summary()
        messagebox.showinfo("Stats", f"Total: {s['total']}\nTop App: {s['top_app']}\nSize: {s['size_mb']} MB")

    def show_failed_files(self):
        count = self.failed_tracker.get_failed_count()
        if count == 0:
            messagebox.showinfo("Failed Files", "✓ No failures!")
            return
        
        win = ctk.CTkToplevel(self)
        win.title("Failed Files")
        win.geometry("600x400")
        
        ctk.CTkLabel(win, text=f"⚠ {count} Failed Files", font=("Roboto", 16, "bold")).pack(pady=10)
        
        tb = ctk.CTkTextbox(win, width=550, height=250)
        tb.pack(pady=10, padx=20)
        
        for item in self.failed_tracker.failed:
            tb.insert("end", f"📄 {item['file']}\n   {item['error']}\n   {item['timestamp']}\n\n")
        
        tb.configure(state="disabled")
        
        btn_frame = ctk.CTkFrame(win, fg_color="transparent")
        btn_frame.pack(pady=10)
        
        ctk.CTkButton(btn_frame, text="Clear", command=lambda: self.clear_failed(win)).pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="Close", command=win.destroy).pack(side="left", padx=5)
    
    def clear_failed(self, win):
        self.failed_tracker.clear_failed()
        self.write_to_log("Failed list cleared")
        win.destroy()
    
    def retry_failed_files(self, win):
        """Retry all files in failed list that still exist"""
        files_to_retry = []
        for item in self.failed_tracker.failed:
            if os.path.exists(item['file']):
                files_to_retry.append(item['file'])
        
        if not files_to_retry:
            messagebox.showinfo("Retry", "No failed files exist to retry")
            return
        
        # Clear failed list
        self.failed_tracker.clear_failed()
        win.destroy()
        
        # Process files
        self.write_to_log(f"Retrying {len(files_to_retry)} failed files...")
        
        def retry_worker():
            for fp in files_to_retry:
                self.queue_file_for_processing(fp)
                time.sleep(0.5)  # Small delay between files
        
        threading.Thread(target=retry_worker, daemon=True).start()

    def toggle_dry_run_shortcut(self):
        if self.dry_run_var.get():
            self.dry_run_var.deselect()
        else:
            self.dry_run_var.select()
        self.toggle_dry_run()

    def show_help(self):
        help_text = """⌨️ Keyboard Shortcuts
        
Ctrl + S    Start/Stop Monitoring
Ctrl + P    Process Existing Files
Ctrl + D    Toggle Dry Run Mode
Ctrl + Q    Quit Application
F1          Show This Help"""
        messagebox.showinfo("Help", help_text)
    
    def create_tooltip(self, widget, text):
        def on_enter(e):
            tooltip = ctk.CTkToplevel(self)
            tooltip.wm_overrideredirect(True)
            tooltip.wm_geometry(f"+{e.x_root+10}+{e.y_root+10}")
            ctk.CTkLabel(tooltip, text=text, fg_color="#333333", corner_radius=6, padx=10, pady=5).pack()
            widget.tooltip = tooltip
        
        def on_leave(e):
            if hasattr(widget, 'tooltip'):
                widget.tooltip.destroy()
                del widget.tooltip
        
        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)

    def toggle_theme(self):
        ctk.set_appearance_mode("dark" if self.theme_switch.get() else "light")
    
    def on_closing(self):
        if self.is_monitoring:
            self.stop_monitoring()
        self.save_config()
        app_logger.info("Application closing")
        self.destroy()


if __name__ == "__main__":
    app = ScreenshotApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()