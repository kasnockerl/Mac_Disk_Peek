# Storage Scanner

A small macOS window (Python + Tkinter) that shows what takes up disk space in your folders.

## Features

- Lists files and folders sorted by size, starting in your home folder
- Double-click to open a folder, **Up** to go back, or pick any folder
- **Show in Finder** for the selected item
- **Delete command** builds a Terminal command for the selected items, ready to copy

## Requirements

- macOS
- [Homebrew](https://brew.sh) Python with Tkinter: `brew install python-tk`

## Usage

```bash
python3 storage_scanner.py
```

The first scan can take a few minutes. If folders are missing or look too small, give your terminal **Full Disk Access** (System Settings → Privacy & Security).

## Safety

The app never deletes anything itself. The generated `rm -rf` command **deletes permanently, without the Trash**, so check it before running it.

No command is generated for anything outside your home folder, for cloud folders (CloudStorage, iCloud Drive, folders named `OneDrive…`) or for a few important Library folders. This list is not complete: it does not protect all important data. Use at your own risk.
