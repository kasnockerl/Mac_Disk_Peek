#!/usr/bin/env python3
"""Shows which folders and files take up space on a Mac. Deletes nothing itself."""
import os
import queue
import shlex
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


def fmt(kb):
    size = float(kb)
    for unit in ("KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def protected(path):
    """True for locations that never get a delete command."""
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
                          ("Delete command", self.delete_command)):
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

    def delete_command(self):
        paths = self.tree.selection()
        if not paths:
            messagebox.showinfo("Delete command", "Please select something first.")
            return
        blocked = [p for p in paths if protected(p)]
        if blocked:
            messagebox.showwarning(
                "Protected", "No command for these (cloud or "
                "important folder):\n\n" + "\n".join(blocked))
            return
        command = "rm -rf -- " + " ".join(shlex.quote(p) for p in paths)
        win = tk.Toplevel(self.root)
        win.title("Delete command")
        ttk.Label(win, padding=8, text="Deletes permanently, bypassing the Trash. "
                  "Check before running!").pack(anchor="w")
        box = tk.Text(win, width=80, height=8, wrap="char")
        box.insert("1.0", command)
        box.config(state="disabled")
        box.pack(fill="both", expand=True, padx=8)

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(command)

        ttk.Button(win, text="Copy", command=copy).pack(pady=8)

    def reveal(self):
        if self.tree.selection():
            subprocess.run(["open", "-R", self.tree.selection()[0]])


if __name__ == "__main__":
    window = tk.Tk()
    App(window)
    window.mainloop()
