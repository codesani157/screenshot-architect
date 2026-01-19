# src/recovery.py
import json
from datetime import datetime
from pathlib import Path

class FailedFilesTracker:
    def __init__(self, failed_file="failed_files.json"):
        self.failed_file = failed_file
        self.failed = self.load_failed()
    
    def load_failed(self):
        if Path(self.failed_file).exists():
            with open(self.failed_file, 'r') as f:
                return json.load(f)
        return []
    
    def add_failed(self, file_path, error_msg):
        """Record a failed file"""
        self.failed.append({
            "file": str(file_path),
            "error": error_msg,
            "timestamp": datetime.now().isoformat()
        })
        self.save_failed()
    
    def save_failed(self):
        with open(self.failed_file, 'w') as f:
            json.dump(self.failed, f, indent=4)
    
    def get_failed_count(self):
        return len(self.failed)
    
    def clear_failed(self):
        self.failed = []
        self.save_failed()