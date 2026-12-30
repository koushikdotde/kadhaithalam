"""KadhaiThalam: add, edit or delete books, then push to GitHub. Run: python add_story.py"""
import json, re, shutil, subprocess, time
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parent
BOOKDIR, COVERS = ROOT / "books", ROOT / "covers"

def slug(title):
    return re.sub(r'[\\/:*?"<>|#%&]', "", "_".join(title.split())).strip(".")

def read_js(path):
    js = path.read_text(encoding="utf-8")
    return json.loads(js[js.index("=") + 1:].strip().rstrip(";"))

def write_js(path, name, data):
    path.write_text(f"{name}={json.dumps(data, ensure_ascii=False, indent=1)};\n", encoding="utf-8")

def catalog():
    f = BOOKDIR / "index.js"
    return read_js(f) if f.exists() else []

def save_cover(src):
    COVERS.mkdir(exist_ok=True)
    name = f"covers/{int(time.time() * 1000)}"
    try:
        from PIL import Image, ImageOps
        img = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
        img.thumbnail((600, 900))
        name += ".webp"
        img.save(ROOT / name, quality=82)
    except ImportError:
        name += Path(src).suffix.lower()
        shutil.copy(src, ROOT / name)
    return name

def remove(book):
    (BOOKDIR / f"{book['id']}.js").unlink(missing_ok=True)

def drop_cover(path):
    if path:
        (ROOT / path).unlink(missing_ok=True)

def save(old_id, title, author, text, image):
    """old_id is None for a new book."""
    BOOKDIR.mkdir(exist_ok=True)
    books, new_id = catalog(), slug(title)
    if not new_id or new_id.lower() == "index":
        raise ValueError("Please choose another title.")
    if any(b["id"].lower() == new_id.lower() and b["id"] != old_id for b in books):
        raise ValueError("A book with this title already exists.")
    old = next((b for b in books if b["id"] == old_id), None)
    cover = old["cover"] if old else ""
    if image:
        new_cover = save_cover(image)
        drop_cover(cover)
        cover = new_cover
    if old:
        remove(old)
    entry = {"id": new_id, "title": title, "author": author, "cover": cover}
    write_js(BOOKDIR / f"{new_id}.js", "window.BOOK", {**entry, "text": text})
    if old:
        books[books.index(old)] = entry
    else:
        books.append(entry)
    write_js(BOOKDIR / "index.js", "const BOOKS", books)

def delete(book_id):
    books = catalog()
    old = next(b for b in books if b["id"] == book_id)
    remove(old)
    drop_cover(old["cover"])
    books.remove(old)
    write_js(BOOKDIR / "index.js", "const BOOKS", books)

def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(r.stderr or r.stdout)

def push(message):
    try:
        COVERS.mkdir(exist_ok=True)
        (COVERS / ".gitkeep").touch()
        git("add", "-A", "books", "covers")
        git("rm", "-q", "--ignore-unmatch", "stories.js")
        if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode:
            git("commit", "-m", message)
        git("push")
        messagebox.showinfo("Done", "Saved and pushed.")
    except Exception as e:
        messagebox.showwarning("Saved on this computer, not pushed", str(e))

def main():
    win = tk.Tk()
    win.title("KadhaiThalam")
    image = tk.StringVar()
    pick = ttk.Combobox(win, state="readonly")
    pick.pack(fill="x", padx=10, pady=8)

    def field(label):
        tk.Label(win, text=label).pack(anchor="w", padx=10)
        e = tk.Entry(win, width=60)
        e.pack(fill="x", padx=10)
        return e

    title, author = field("Title"), field("Author")
    tk.Button(win, text="Choose cover image", command=lambda: image.set(filedialog.askopenfilename(
        filetypes=[("Images", "*.jpg *.jpeg *.png *.webp")]))).pack(pady=(8, 0))
    tk.Label(win, textvariable=image).pack()
    box = tk.Text(win, width=70, height=18, wrap="word", undo=True)

    def fill(t="", a="", s=""):
        for entry, v in ((title, t), (author, a)):
            entry.delete(0, "end")
            entry.insert(0, v)
        box.delete("1.0", "end")
        box.insert("1.0", s)
        image.set("")

    def selected():
        i = pick.current() - 1
        return catalog()[i] if i >= 0 else None

    def refresh():
        pick["values"] = ["New book"] + [b["title"] for b in catalog()]
        pick.current(0)
        fill()

    def load(_=None):
        b = selected()
        if not b:
            return fill()
        d = read_js(BOOKDIR / f"{b['id']}.js")
        fill(d["title"], d["author"], d["text"])

    def open_txt():
        f = filedialog.askopenfilename(filetypes=[("Text", "*.txt")])
        if f:
            box.delete("1.0", "end")
            box.insert("1.0", Path(f).read_text(encoding="utf-8-sig"))

    def publish():
        t, a, s = title.get().strip(), author.get().strip(), box.get("1.0", "end").strip()
        if not (t and s):
            return messagebox.showwarning("Missing", "Enter a title and a story.")
        b = selected()
        try:
            save(b and b["id"], t, a, s, image.get())
        except Exception as e:
            return messagebox.showerror("Not saved", str(e))
        refresh()
        # push(f"Book: {t}")

    def on_delete():
        b = selected()
        if b and messagebox.askyesno("Delete", f"Delete '{b['title']}'?"):
            delete(b["id"])
            refresh()
            # push(f"Delete: {b['title']}")

    tk.Button(win, text="Open story from .txt file", command=open_txt).pack()
    tk.Label(win, text="Story: blank line between paragraphs. Start a chapter line with ##").pack(anchor="w", padx=10)
    box.pack(fill="both", expand=True, padx=10)
    tk.Button(win, text="Publish", command=publish).pack(side="left", padx=10, pady=10)
    tk.Button(win, text="Delete book", command=on_delete).pack(side="right", padx=10)
    pick.bind("<<ComboboxSelected>>", load)
    refresh()
    win.mainloop()

if __name__ == "__main__":
    main()
