# src/stats.py
import json
from datetime import datetime
from pathlib import Path

class StatsTracker:
    def __init__(self, stats_file="stats.json"):
        self.stats_file = stats_file
        self.stats = self.load_stats()
    
    def load_stats(self):
        """Load stats from file"""
        if Path(self.stats_file).exists():
            with open(self.stats_file, 'r') as f:
                return json.load(f)
        return {
            "total_processed": 0,
            "files_by_app": {},
            "files_by_date": {},
            "total_size_moved": 0
        }
    
    def save_stats(self):
        """Save stats to file"""
        with open(self.stats_file, 'w') as f:
            json.dump(self.stats, f, indent=4)
    
    def record_file(self, app_name, file_size):
        """Record a processed file"""
        self.stats["total_processed"] += 1
        
        # Track by app
        if app_name not in self.stats["files_by_app"]:
            self.stats["files_by_app"][app_name] = 0
        self.stats["files_by_app"][app_name] += 1
        
        # Track by date
        today = datetime.now().strftime('%Y-%m-%d')
        if today not in self.stats["files_by_date"]:
            self.stats["files_by_date"][today] = 0
        self.stats["files_by_date"][today] += 1
        
        # Track size
        self.stats["total_size_moved"] += file_size
        
        self.save_stats()
    
    def get_summary(self):
        """Get formatted summary"""
        return {
            "total": self.stats["total_processed"],
            "top_app": max(self.stats["files_by_app"].items(), 
                          key=lambda x: x[1])[0] if self.stats["files_by_app"] else "None",
            "size_mb": round(self.stats["total_size_moved"] / (1024*1024), 2)
        }