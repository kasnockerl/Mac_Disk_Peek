# Storage Scanner

A small macOS window (Python + Tkinter) that shows what takes up disk space in your folders.

## Features

- Lists files and folders sorted by size, starting in your home folder
- Double-click to open a folder, **Up** to go back, or pick any folder
- **Show in Finder** for the selected item
- **Move to Trash** for the selected items, after a confirmation
- **Suggestions** lists common space hogs with their size and what cleaning them does

## Requirements

- macOS
- [Homebrew](https://brew.sh) Python with Tkinter: `brew install python-tk`

## Usage

```bash
python3 storage_scanner.py
```

The first scan can take a few minutes. If folders are missing or look too small, give your terminal **Full Disk Access** (System Settings → Privacy & Security).

## Safety

Items go to the Trash, so you can restore them; space is freed when you empty it. macOS may ask once to let your terminal control Finder. Commands you copy from **Suggestions** run outside this protection and delete directly.

Nothing outside your home folder, in cloud folders (CloudStorage, iCloud Drive, folders named `OneDrive…`) or in a few important Library folders can be trashed from the app. This list is not complete. Use at your own risk.
