# 📸 Screenshot Architect Pro

> AI-powered screenshot organization tool with intelligent context detection and automatic categorization.

![Status](https://img.shields.io/badge/status-in%20development-yellow.svg)
![Python](https://img.shields.io/badge/python-3.9+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

**⚠️ This project is currently under active development. Features and documentation may change.**

## 🎯 Planned Features

- **🤖 Smart Organization**: Automatically organizes screenshots by date and application context
- **👁️ Window Detection**: Detects active application when screenshot is taken
- **📊 Analytics Dashboard**: Track processing statistics and usage patterns
- **⚡ Real-time Monitoring**: Watches folders and processes files instantly
- **🎨 Modern UI**: Clean, dark-mode interface built with CustomTkinter
- **🔒 Secure**: Path sanitization and input validation
- **📂 Drag & Drop**: Drop files directly into the app for instant processing
- **⚠️ Error Recovery**: Tracks and displays failed operations
- **🔄 Batch Processing**: Process existing files in bulk
- **💾 Dry Run Mode**: Preview changes before execution

### ✅ Currently Implemented
- [x] Basic file organization
- [x] Window detection
- [x] UI framework
- [x] Real-time monitoring
- [x] Statistics tracking
- [x] Error recovery
- [ ] Batch processing
- [x] Dry run mode

## 📋 Requirements

- Python 3.9 or higher
- Windows/Linux/macOS

## 🚀 Installation

### Option 1: From Source
```bash
# Clone repository
git clone https://github.com/codesani157/screenshot-architect.git
cd screenshot-architect

# Install dependencies
pip install -r requirements.txt

# Run application
python src/main.py
```

### Option 2: Standalone Executable (Windows)

Download the latest `.exe` from [Releases](https://github.com/codesani157/screenshot-architect/releases) and run directly.

**Note**: The executable is available but some features are still in development.

## 📖 Usage

> **Development Notice**: Some features may not be fully functional yet. Please report any issues.

### Quick Start

1. **Add Source Folders**: Click "+ Add Source" to select folders to monitor
2. **Set Destination**: Click "Select Destination" for organized output
3. **Start Monitoring**: Click "START MONITORING" 
4. Take screenshots - they'll be auto-organized! 📸

### Organization Structure

Files are organized as:
```
Destination/
├── 2025-01-12/
│   ├── Chrome/
│   │   └── screenshot1.png
│   ├── VSCode/
│   │   └── screenshot2.png
│   └── Discord/
│       └── screenshot3.png
└── 2025-01-13/
    └── ...
```

## 🏗️ Architecture
```
src/
├── main.py           # Main application & UI
├── utils.py          # Utility functions (sanitization, validation)
├── stats.py          # Statistics tracking
└── recovery.py       # Error recovery system
```

## 🔧 Configuration

Settings are automatically saved to `screenshot_architect_config.json`:
```json
{
    "source_paths": ["C:/Users/You/Downloads"],
    "dest_path": "C:/Users/You/Organized",
    "file_types": [".png", ".jpg", ".jpeg"],
    "duplicate_action": "rename"
}
```

## 🚧 Known Issues & Limitations

- **Accuracy Variance**: Detection accuracy can vary depending on processing time and system load
- **No Combined Window Capture**: Currently lacks support for detecting multiple window captures simultaneously
- **Classification Challenges**: May have difficulty distinguishing between system and third-party software windows
- **UI Improvements Needed**: Statistics display and overall UI require significant enhancements
- **OneDrive Sync Conflicts**: Performance issues when both source and destination folders are synced with OneDrive

## 🛣️ Roadmap

### Completed ✅
- [x] Complete core file organization logic
- [x] Finish basic UI implementation
- [x] Add comprehensive error handling
- [x] Create documentation
- [x] Build standalone executables
- [x] Add configuration options
- [x] Implement analytics dashboard

### In Progress 🚧
- [ ] Improve window detection accuracy
- [ ] Enhance UI/UX and statistics visualization
- [ ] Add batch processing functionality
- [ ] Optimize cloud storage compatibility

### Future Plans 📅
- [ ] Support for combined window capture detection
- [ ] Machine learning-based classification improvements
- [ ] Cross-platform testing and optimization
- [ ] Plugin system for custom organization rules

## 🧪 Testing

```bash
# Run tests
pytest tests/ --cov=src
```

## 🤝 Contributing

This project is in active development. Contributions, ideas, and feedback are welcome!

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📝 License

MIT License - see [LICENSE](LICENSE) for details

## 👤 Author

**Sani**
- GitHub: [@codesani157](https://github.com/codesani157)
- Email: sani14316sj@gmail.com

## 🙏 Acknowledgments

- Built with [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter)
- File monitoring by [Watchdog](https://github.com/gorakhargosh/watchdog)
- Window detection via [PyGetWindow](https://github.com/asweigart/pygetwindow)

---

**Development Status**: Active development | Last Updated: January 2026

💡 Have suggestions? Open an issue or start a discussion!