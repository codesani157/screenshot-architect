# src/utils.py
import re
import os
from pathlib import Path

def sanitize_folder_name(name):
    """Make string safe for folder names"""
    name = name.replace('..', '').replace('/', '').replace('\\', '')
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', name)
    name = name[:50].strip()
    
    if not name or name.isspace():
        return "General"
    
    reserved = ['CON', 'PRN', 'AUX', 'NUL', 'COM1', 'COM2', 'LPT1', 'LPT2']
    if name.upper() in reserved:
        return f"_{name}"
    
    return name

def validate_file_type(file_path, allowed_extensions):
    """Check if file extension is allowed"""
    ext = os.path.splitext(file_path)[1].lower()
    return ext in allowed_extensions

def create_dated_folder(base_path, app_name):
    """Create organized folder structure: base/YYYY-MM-DD/AppName"""
    from datetime import datetime
    date_folder = datetime.now().strftime('%Y-%m-%d')
    target_dir = Path(base_path) / date_folder / app_name
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir