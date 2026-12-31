#!/usr/bin/env python3
"""Shows which folders and files take up space on a Mac. Deletes nothing itself."""
import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


# (name, folder, what happens, official cleanup command or None)
CANDIDATES = [
    ("nvm download cache", "~/.nvm/.cache",
     "Downloads only. Installed Node versions stay.", "nvm cache clear"),
    ("npm cache", "~/.npm",
     "Packages are downloaded again when needed.", "npm cache clean --force"),
    ("Chrome on-device AI model",
     "~/Library/Application Support/Google/Chrome/OptGuideOnDeviceModel",
     "Turn off On-device AI in Chrome > Settings > System first, or it may "
     "be downloaded again.", None),
    ("Xcode DerivedData", "~/Library/Developer/Xcode/DerivedData",
     "Build output. Xcode rebuilds it. Quit Xcode first.", None),
    ("App caches", "~/Library/Caches",
     "Quit your apps first. Caches get rebuilt.", None),
    ("Colima", "~/.colima",
     "WARNING: the command deletes the Colima VM and may destroy containers, "
     "images and data.", "colima delete"),
    ("Mountain Duck cache",
     "~/Library/Group Containers/G69SCX94XU.duck/Library/Application Support/duck/Cache",
     "WARNING: changes not yet uploaded live only here. Free files from "
     "within Mountain Duck.", None),
    ("Downloads", "~/Downloads", "Your own files. Check each one.", None),
]


def fmt(kb):
    size = float(kb)
    for unit in ("KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def protected(path):
    """True for locations that are never moved to the Trash."""
    home = os.path.expanduser("~")
    lib = os.path.join(home, "Library")
    exact = [home, lib] + [os.path.join(lib, n) for n in (
        "Application Support", "Group Containers", "Containers",
        "Mobile Documents", "Messages", "Mail", "Keychains", "Preferences")]
    cloud = os.path.join(lib, "CloudStorage")
    return (not path.startswith(home + os.sep) or path in exact
            or path == cloud or path.startswith(cloud + os.sep)
            or path.startswith(os.path.join(lib, "Mobile Documents") + os.sep)
            or os.path.basename(path).startswith("OneDrive"))


def scan(path):
    """List (KB, path) of all direct entries, largest first."""
    with os.scandir(path) as it:
        entries = [e.path for e in it if not e.is_symlink()]
    if not entries:
        return []
    # du reports locally used space; online-only cloud placeholders barely count
    out = subprocess.run(["du", "-skx", *entries], capture_output=True,
                         text=True, errors="replace").stdout
    rows = []
    for line in out.splitlines():
        kb, sep, name = line.partition("\t")
        if sep and kb.strip().isdigit():
            rows.append((int(kb), name))
    return sorted(rows, reverse=True)


class App:
    def __init__(self, root):
        self.root = root
        self.path = os.path.expanduser("~")
        self.results = queue.Queue()
        self.busy = False
        root.title("Storage Scanner")
        root.geometry("720x500")

        bar = ttk.Frame(root, padding=8)
        bar.pack(fill="x")
        for text, cmd in (("Up", self.up), ("Choose folder", self.choose),
                          ("Rescan", lambda: self.load(self.path)),
                          ("Show in Finder", self.reveal),
                          ("Move to Trash", self.trash),
                          ("Suggestions", self.suggestions)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=(0, 6))

        self.status = ttk.Label(root, padding=(8, 0, 8, 6))
        self.status.pack(fill="x")

        frame = ttk.Frame(root)
        frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(frame, columns=("size",))
        self.tree.heading("#0", text="Name")
        self.tree.heading("size", text="Size")
        self.tree.column("size", width=110, anchor="e", stretch=False)
        scroll = ttk.Scrollbar(frame, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", self.open_item)

        self.load(self.path)

    def load(self, path):
        if self.busy:
            return
        self.busy, self.path = True, path
        self.tree.delete(*self.tree.get_children())
        self.status.config(text=f"Scanning {path} … (may take a few minutes)")
        threading.Thread(target=self.work, args=(path,), daemon=True).start()
        self.root.after(200, self.poll)

    def work(self, path):
        try:
            self.results.put((scan(path), None))
        except OSError as err:
            self.results.put(([], str(err)))

    def poll(self):
        try:
            rows, error = self.results.get_nowait()
        except queue.Empty:
            self.root.after(200, self.poll)
            return
        self.busy = False
        for kb, p in rows:
            name = os.path.basename(p) + ("/" if os.path.isdir(p) else "")
            self.tree.insert("", "end", iid=p, text=name, values=(fmt(kb),))
        total = fmt(sum(kb for kb, _ in rows))
        self.status.config(text=error or f"{self.path}  –  {total}")

    def open_item(self, event):
        item = self.tree.identify_row(event.y)
        if item and os.path.isdir(item):
            self.load(item)

    def up(self):
        self.load(os.path.dirname(self.path))

    def choose(self):
        path = filedialog.askdirectory(initialdir=self.path)
        if path:
            self.load(path)

    def trash(self):
        paths = self.tree.selection()
        if self.busy or not paths:
            messagebox.showinfo("Move to Trash", "Please select something first.")
            return
        blocked = [p for p in paths if protected(p)]
        if blocked:
            messagebox.showwarning(
                "Protected", "These stay untouched (cloud or important "
                "folder):\n\n" + "\n".join(blocked))
            return
        if not messagebox.askyesno(
                "Move to Trash", "Move these to the Trash?\n\n" + "\n".join(paths),
                default="no", icon="warning"):
            return
        # Finder keeps "Put Back" and handles duplicate names
        script = ["on run argv", "repeat with p in argv",
                  "set f to POSIX file (contents of p) as alias",
                  'tell application "Finder" to delete f',
                  "end repeat", "end run"]
        args = [x for line in script for x in ("-e", line)]
        result = subprocess.run(["osascript", *args, *paths],
                                capture_output=True, text=True)
        if result.returncode:
            messagebox.showerror("Move to Trash", result.stderr)
        self.load(self.path)

    def suggestions(self):
        win = tk.Toplevel(self.root)
        win.title("Cleanup suggestions")
        table = ttk.Treeview(win, columns=("size",), height=10)
        table.heading("#0", text="Candidate")
        table.heading("size", text="Size")
        table.column("#0", width=420)
        table.column("size", width=110, anchor="e")
        table.pack(fill="both", expand=True)
        info = ttk.Label(win, padding=8, wraplength=520,
                         text="Measuring … this may take a while.")
        info.pack(fill="x")
        found = {}
        done = queue.Queue()

        def measure():
            for name, rel, advice, command in CANDIDATES:
                path = os.path.expanduser(rel)
                if os.path.isdir(path):
                    out = subprocess.run(["du", "-skx", path], capture_output=True,
                                         text=True, errors="replace").stdout
                    if out:
                        done.put((int(out.split()[0]), name, path, advice, command))
            done.put(None)

        def poll():
            if not win.winfo_exists():
                return
            while not done.empty():
                item = done.get()
                if item is None:
                    info.config(text="Select an entry to see what happens.")
                    return
                kb, name, path, advice, command = item
                found[name] = (path, advice, command)
                table.insert("", "end", iid=name, text=name, values=(fmt(kb),))
            win.after(200, poll)

        def show(_):
            path, advice, command = found[table.selection()[0]]
            info.config(text=f"{advice}\n\n{path}" +
                        (f"\n\nCommand: {command}" if command else ""))

        def copy():
            if table.selection() and found[table.selection()[0]][2]:
                self.root.clipboard_clear()
                self.root.clipboard_append(found[table.selection()[0]][2])

        def open_finder():
            if table.selection():
                subprocess.run(["open", found[table.selection()[0]][0]])

        table.bind("<<TreeviewSelect>>", show)
        ttk.Button(win, text="Open in Finder", command=open_finder).pack(side="left", padx=8, pady=8)
        ttk.Button(win, text="Copy command", command=copy).pack(side="left", pady=8)
        threading.Thread(target=measure, daemon=True).start()
        poll()

    def reveal(self):
        if self.tree.selection():
            subprocess.run(["open", "-R", self.tree.selection()[0]])


if __name__ == "__main__":
    window = tk.Tk()
    App(window)
    window.mainloop()
