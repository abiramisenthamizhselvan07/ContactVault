"""ContactVault - Contact Book using a custom Hash Table (single-file version)
Run:  python contact_vault.py
Needs only Python 3 (Tkinter is built in). Data is saved in a 'data' folder next to this file.
"""
import csv, hashlib, hmac, json, os, random, re, secrets, string, time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog


# ======================================================================
# 1. HASH TABLE (core data structure)
# ======================================================================

def _djb2(s):
    h = 5381
    for ch in s:
        h = ((h << 5) + h + ord(ch)) & 0xFFFFFFFF
    return h

def _poly(s):
    h = 0
    for ch in s:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return h

def _fnv1a(s):
    h = 2166136261
    for ch in s:
        h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return h

def _sum_chars(s):  # deliberately weak -> many collisions (good for demo)
    return sum(map(ord, s))

HASHES = {"djb2": _djb2, "polynomial": _poly, "fnv1a": _fnv1a, "sum_chars (weak)": _sum_chars}
STRATEGIES = ["chaining", "linear", "quadratic"]
TOMB = object()  # marker for deleted slot in open addressing


class HashTable:
    def __init__(self, capacity=8, strategy="chaining", hash_name="djb2", max_load=0.7):
        self.strategy, self.hash_name, self.max_load = strategy, hash_name, max_load
        self.size = self.tombs = self.collisions = self.resizes = self.last_probes = 0
        self._make(capacity)

    # ---------- internals ----------
    def _make(self, cap):
        self.capacity = cap  # always a power of 2 (needed for quadratic probing)
        self.slots = [[] for _ in range(cap)] if self.strategy == "chaining" else [None] * cap

    def _hash(self, key):
        return HASHES[self.hash_name](key) % self.capacity

    def _probe(self, key):
        h = self._hash(key)
        for i in range(self.capacity):
            yield (h + i) % self.capacity if self.strategy == "linear" else (h + i * (i + 1) // 2) % self.capacity

    def _resize(self, new_cap):
        items = list(self.items())
        saved = self.collisions
        self.size = self.tombs = 0
        self._make(new_cap)
        for k, v in items:
            self.put(k, v)
        self.collisions = saved
        self.resizes += 1

    # ---------- public API ----------
    def put(self, key, value):
        """Insert or update. Returns True if a new key was added."""
        if (self.size + self.tombs + 1) / self.capacity > self.max_load:
            self._resize(self.capacity * 2)
        if self.strategy == "chaining":
            bucket = self.slots[self._hash(key)]
            for e in bucket:
                if e[0] == key:
                    e[1] = value
                    return False
            if bucket:
                self.collisions += 1
            bucket.append([key, value])
            self.size += 1
            return True
        free = None
        for idx in self._probe(key):
            s = self.slots[idx]
            if s is None:
                free = idx if free is None else free
                break
            if s is TOMB:
                free = idx if free is None else free
            elif s[0] == key:
                s[1] = value
                return False
        home = self.slots[self._hash(key)]
        if home is not None and home is not TOMB:
            self.collisions += 1
        if self.slots[free] is TOMB:
            self.tombs -= 1
        self.slots[free] = [key, value]
        self.size += 1
        return True

    def get(self, key, default=None):
        self.last_probes = 0
        if self.strategy == "chaining":
            for e in self.slots[self._hash(key)]:
                self.last_probes += 1
                if e[0] == key:
                    return e[1]
            return default
        for idx in self._probe(key):
            self.last_probes += 1
            s = self.slots[idx]
            if s is None:
                return default
            if s is not TOMB and s[0] == key:
                return s[1]
        return default

    def delete(self, key):
        if self.strategy == "chaining":
            bucket = self.slots[self._hash(key)]
            for i, e in enumerate(bucket):
                if e[0] == key:
                    del bucket[i]
                    self.size -= 1
                    return True
            return False
        for idx in self._probe(key):
            s = self.slots[idx]
            if s is None:
                return False
            if s is not TOMB and s[0] == key:
                self.slots[idx] = TOMB
                self.size -= 1
                self.tombs += 1
                return True
        return False

    def items(self):
        for s in self.slots:
            if self.strategy == "chaining":
                for e in s:
                    yield e[0], e[1]
            elif s is not None and s is not TOMB:
                yield s[0], s[1]

    def __len__(self):
        return self.size

    def trace(self, key):
        """Step-by-step lookup path (for the GUI 'Trace lookup' demo)."""
        raw = HASHES[self.hash_name](key)
        home, steps = raw % self.capacity, []
        if self.strategy == "chaining":
            for e in self.slots[home]:
                steps.append((home, e[0]))
                if e[0] == key:
                    return raw, home, steps, True
            return raw, home, steps, False
        for idx in self._probe(key):
            s = self.slots[idx]
            if s is None:
                steps.append((idx, "empty"))
                return raw, home, steps, False
            if s is TOMB:
                steps.append((idx, "<deleted>"))
                continue
            steps.append((idx, s[0]))
            if s[0] == key:
                return raw, home, steps, True
        return raw, home, steps, False

    # ---------- visualisation / stats ----------
    def buckets(self):
        """[(index, [(label, collided?), ...]), ...] for the GUI."""
        out = []
        for i, s in enumerate(self.slots):
            if self.strategy == "chaining":
                out.append((i, [(e[0], n > 0) for n, e in enumerate(s)]))
            elif s is None:
                out.append((i, []))
            elif s is TOMB:
                out.append((i, [("<deleted>", False)]))
            else:
                out.append((i, [(s[0], self._hash(s[0]) != i)]))
        return out

    def stats(self):
        if self.strategy == "chaining":
            longest = max((len(b) for b in self.slots), default=0)
        else:
            longest = run = 0
            for s in self.slots:
                run = run + 1 if s is not None else 0
                longest = max(longest, run)
        return {"size": self.size, "capacity": self.capacity,
                "load": round(self.size / self.capacity, 2), "collisions": self.collisions,
                "resizes": self.resizes, "longest": longest,
                "longest_label": "longest chain" if self.strategy == "chaining" else "longest cluster"}


# ======================================================================
# 2. AUTHENTICATION (login / register)
# ======================================================================

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


class AuthManager:
    MAX_TRIES, LOCK_SECS = 3, 30

    def __init__(self):
        os.makedirs(BASE, exist_ok=True)
        self.path = os.path.join(BASE, "users.json")
        self.users = HashTable()
        self.fails = {}  # username -> (failed_count, locked_until)
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                for u, rec in json.load(f).items():
                    self.users.put(u, rec)

    def _save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(dict(self.users.items()), f, indent=2)

    @staticmethod
    def _hash(pw, salt_hex):
        return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt_hex), 150_000).hex()

    @staticmethod
    def strength(pw):
        score = sum([len(pw) >= 8, any(c.isdigit() for c in pw), any(c.isalpha() for c in pw),
                     any(c.isupper() for c in pw) and any(c.islower() for c in pw),
                     any(not c.isalnum() for c in pw)])
        return ("Weak", "danger") if score <= 2 else ("Medium", "muted") if score == 3 else ("Strong", "ok")

    def register(self, username, pw):
        u = username.strip().lower()
        if not re.fullmatch(r"[a-z0-9_]{3,20}", u):
            raise ValueError("Username: 3-20 letters, digits or underscore.")
        if self.users.get(u):
            raise ValueError("Username already taken.")
        if len(pw) < 6 or not any(c.isdigit() for c in pw) or not any(c.isalpha() for c in pw):
            raise ValueError("Password needs 6+ characters with letters and a number.")
        salt = secrets.token_hex(16)
        self.users.put(u, {"salt": salt, "hash": self._hash(pw, salt), "created": time.strftime("%Y-%m-%d")})
        self._save()

    def login(self, username, pw):
        u = username.strip().lower()
        count, until = self.fails.get(u, (0, 0))
        if time.time() < until:
            raise ValueError(f"Too many attempts. Try again in {int(until - time.time()) + 1}s.")
        rec = self.users.get(u)
        ok = bool(rec) and hmac.compare_digest(self._hash(pw, rec["salt"]), rec["hash"])
        if not ok:
            count += 1
            until = time.time() + self.LOCK_SECS if count >= self.MAX_TRIES else 0
            self.fails[u] = (0 if until else count, until)
            left = self.MAX_TRIES - count
            raise ValueError("Invalid username or password." + (f" ({left} attempt(s) left)" if left > 0 else " Locked for 30s."))
        self.fails.pop(u, None)
        return u

    @staticmethod
    def data_path(user):
        return os.path.join(BASE, f"contacts_{user}.json")


# ======================================================================
# 3. CONTACT BOOK LOGIC
# ======================================================================

class ContactBook:
    def __init__(self, path, strategy="chaining", hash_name="djb2"):
        self.path = path
        self.strategy, self.hash_name = strategy, hash_name
        self._new_tables()
        self.load()

    def _new_tables(self):
        self.by_name = HashTable(strategy=self.strategy, hash_name=self.hash_name)
        self.by_phone = HashTable(strategy=self.strategy, hash_name=self.hash_name)

    def configure(self, strategy, hash_name):
        """Rebuild both indexes with a new collision strategy / hash function."""
        contacts = self.all()
        self.strategy, self.hash_name = strategy, hash_name
        self._new_tables()
        for c in contacts:
            self._index(c)

    def _index(self, c):
        self.by_name.put(c["name"].lower(), c)
        self.by_phone.put(c["phone"], c)

    def _unindex(self, c):
        self.by_name.delete(c["name"].lower())
        self.by_phone.delete(c["phone"])

    # ---------- CRUD ----------
    def add(self, name, phone, email="", group="", save=True, favorite=False):
        name, phone = name.strip(), phone.strip()
        if not name or not phone:
            raise ValueError("Name and phone are required.")
        if not phone.replace("+", "").replace("-", "").replace(" ", "").isdigit():
            raise ValueError("Phone may contain only digits, +, - and spaces.")
        if self.by_name.get(name.lower()):
            raise ValueError(f"'{name}' already exists.")
        owner = self.by_phone.get(phone)
        if owner:
            raise ValueError(f"Phone already belongs to '{owner['name']}'.")
        c = {"name": name, "phone": phone, "email": email.strip(), "group": group.strip(), "favorite": bool(favorite)}
        self._index(c)
        if save:
            self.save()
        return c

    def update(self, old_name, name, phone, email="", group="", favorite=None):
        old = self.by_name.get(old_name.lower())
        if not old:
            raise ValueError("Select a contact first.")
        self._unindex(old)
        try:
            self.add(name, phone, email, group,
                     favorite=old.get("favorite", False) if favorite is None else favorite)
        except ValueError:
            self._index(old)
            raise

    def delete(self, name):
        c = self.by_name.get(name.lower())
        if not c:
            return False
        self._unindex(c)
        self.save()
        return True

    def toggle_favorite(self, name):
        c = self.by_name.get(name.lower())
        if c:
            c["favorite"] = not c.get("favorite", False)
            self.save()
        return c

    def all(self):
        return sorted((v for _, v in self.by_name.items()), key=lambda c: c["name"].lower())

    def search(self, q):
        """Exact name / phone via O(1) hash lookup, then partial matches via scan."""
        q = q.strip().lower()
        if not q:
            return self.all(), "Showing all contacts", None
        found, note, hit_key = [], [], None
        c = self.by_name.get(q)
        if c:
            found.append(c); hit_key = q
            note.append(f"name hit in {self.by_name.last_probes} probe(s)")
        c = self.by_phone.get(q)
        if c and c not in found:
            found.append(c)
            note.append(f"phone hit in {self.by_phone.last_probes} probe(s)")
        for c in self.all():  # partial matches need a scan (hash tables can't do prefix search)
            if c not in found and (q in c["name"].lower() or q in c["phone"] or q in c["email"].lower()):
                found.append(c)
        info = " | ".join(note) if note else "No exact hash hit - partial matches via scan"
        return found, info, hit_key

    # ---------- persistence ----------
    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.all(), f, indent=2)

    def load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, encoding="utf-8") as f:
                    for c in json.load(f):
                        self.add(c["name"], c["phone"], c.get("email", ""), c.get("group", ""), save=False,
                             favorite=c.get("favorite", False))
            except (ValueError, KeyError, json.JSONDecodeError):
                pass

    def export_csv(self, path):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["name", "phone", "email", "group", "favorite"])
            w.writeheader()
            w.writerows(self.all())

    def import_csv(self, path):
        added = 0
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                try:
                    self.add(r["name"], r["phone"], r.get("email", ""), r.get("group", ""), save=False,
                                 favorite=r.get("favorite") == "True")
                    added += 1
                except (ValueError, KeyError):
                    pass
        self.save()
        return added


def benchmark(strategy, hash_name, n=10000, lookups=300):
    names = ["".join(random.choices(string.ascii_lowercase, k=6)) + str(i) for i in range(n)]
    t = HashTable(strategy=strategy, hash_name=hash_name)
    for x in names:
        t.put(x, 1)
    targets = random.sample(names, lookups)
    s = time.perf_counter()
    for x in targets:
        t.get(x)
    hash_t = time.perf_counter() - s
    s = time.perf_counter()
    for x in targets:
        names.index(x)
    list_t = time.perf_counter() - s
    st = t.stats()
    return (f"{n:,} contacts, {lookups} lookups\n\n"
            f"Hash table ({strategy}, {hash_name}): {hash_t*1000:.2f} ms\n"
            f"Plain list linear search: {list_t*1000:.2f} ms\n"
            f"Speed-up: {list_t / max(hash_t, 1e-9):.1f}x\n\n"
            f"Collisions: {st['collisions']:,} | {st['longest_label']}: {st['longest']} | resizes: {st['resizes']}")


# ======================================================================
# 4. GUI (Tkinter)
# ======================================================================

LIGHT = dict(bg="#f4f6fb", card="#ffffff", fg="#1f2937", muted="#6b7280", accent="#4f46e5", accent2="#4338ca",
             border="#e5e7eb", danger="#dc2626", ok="#16a34a", sel="#e0e7ff")
DARK = dict(bg="#0f172a", card="#1e293b", fg="#e2e8f0", muted="#94a3b8", accent="#6366f1", accent2="#818cf8",
            border="#334155", danger="#f87171", ok="#4ade80", sel="#334155")
SAMPLE = [("Aarav Kumar", "Friends"), ("Divya Raj", "Family"), ("Karthik S", "Work"), ("Meena Devi", "Family"),
          ("Naveen R", "Friends"), ("Priya N", "Work"), ("Suresh M", "Friends"), ("Lakshmi V", "Family"),
          ("Arun Pandian", "Work"), ("Bharath K", "Friends"), ("Gokul R", "Work"), ("Harini S", "Friends"),
          ("Ilango T", "Family"), ("Janani P", "Work"), ("Kavin M", "Friends"), ("Madhan L", "Work"),
          ("Nithya B", "Family"), ("Oviya D", "Friends"), ("Prakash G", "Work"), ("Ramya C", "Family")]
F = "Segoe UI"


def apply_style(root, P):
    s = ttk.Style(root); s.theme_use("clam")
    s.configure(".", background=P["bg"], foreground=P["fg"], font=(F, 10), bordercolor=P["border"], focuscolor=P["bg"])
    s.configure("TFrame", background=P["bg"])
    s.configure("Card.TFrame", background=P["card"], relief="solid", borderwidth=1, bordercolor=P["border"])
    s.configure("TLabel", background=P["bg"], foreground=P["fg"])
    s.configure("Card.TLabel", background=P["card"])
    s.configure("Muted.TLabel", foreground=P["muted"])
    s.configure("CardMuted.TLabel", background=P["card"], foreground=P["muted"])
    s.configure("Title.TLabel", font=(F, 22, "bold"))
    s.configure("H.TLabel", font=(F, 15, "bold"))
    s.configure("CardH.TLabel", background=P["card"], font=(F, 12, "bold"))
    s.configure("Big.TLabel", background=P["card"], font=(F, 20, "bold"), foreground=P["accent"])
    s.configure("TButton", padding=(12, 7), background=P["card"], foreground=P["fg"], bordercolor=P["border"])
    s.map("TButton", background=[("active", P["sel"])])
    s.configure("Accent.TButton", background=P["accent"], foreground="#ffffff", bordercolor=P["accent"])
    s.map("Accent.TButton", background=[("active", P["accent2"])])
    s.configure("Danger.TButton", background=P["danger"], foreground="#ffffff", bordercolor=P["danger"])
    s.map("Danger.TButton", background=[("active", "#b91c1c")])
    s.configure("TEntry", fieldbackground=P["card"], foreground=P["fg"], padding=5, insertcolor=P["fg"])
    s.configure("TCombobox", fieldbackground=P["card"], background=P["card"], foreground=P["fg"], arrowcolor=P["fg"], padding=4)
    s.map("TCombobox", fieldbackground=[("readonly", P["card"])], foreground=[("readonly", P["fg"])])
    s.configure("TCheckbutton", background=P["bg"]); s.configure("Card.TCheckbutton", background=P["card"])
    s.configure("Treeview", background=P["card"], fieldbackground=P["card"], foreground=P["fg"], rowheight=30, borderwidth=0)
    s.map("Treeview", background=[("selected", P["accent"])], foreground=[("selected", "#ffffff")])
    s.configure("Treeview.Heading", background=P["border"], foreground=P["fg"], font=(F, 10, "bold"), padding=6, relief="flat")
    s.configure("TNotebook", background=P["bg"], borderwidth=0)
    s.configure("TNotebook.Tab", padding=(18, 8), background=P["border"], foreground=P["fg"])
    s.map("TNotebook.Tab", background=[("selected", P["accent"])], foreground=[("selected", "#ffffff")])
    root.configure(bg=P["bg"])
    root.option_add("*TCombobox*Listbox.background", P["card"]); root.option_add("*TCombobox*Listbox.foreground", P["fg"])


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ContactVault"); self.geometry("1240x760"); self.minsize(1050, 660)
        self.auth, self.dark, self.book, self.user = AuthManager(), False, None, None
        self.show_login()

    def P(self):
        return DARK if self.dark else LIGHT

    def reset(self):
        for w in self.winfo_children():
            w.destroy()
        apply_style(self, self.P())

    # ================= LOGIN / REGISTER =================
    def show_login(self, mode="login"):
        self.reset(); P = self.P(); reg = mode == "register"
        self.book = None
        for k in ("<Control-f>", "<Escape>"):
            self.unbind(k)
        brand = tk.Frame(self, bg=P["accent"], width=430); brand.pack(side="left", fill="y"); brand.pack_propagate(False)
        tk.Label(brand, text="📇", font=("Segoe UI Emoji", 60), bg=P["accent"], fg="white").pack(pady=(170, 6))
        tk.Label(brand, text="ContactVault", font=(F, 30, "bold"), bg=P["accent"], fg="white").pack()
        tk.Label(brand, text="Find any contact in O(1)\npowered by a custom hash table", font=(F, 12),
                 bg=P["accent"], fg="#e0e7ff", justify="center").pack(pady=12)
        right = ttk.Frame(self); right.pack(side="left", fill="both", expand=True)
        box = ttk.Frame(right); box.place(relx=.5, rely=.5, anchor="center")
        ttk.Label(box, text="Create account" if reg else "Welcome back", style="Title.TLabel").pack(anchor="w")
        ttk.Label(box, text="Register to get your own private contact book" if reg else "Login to open your contacts",
                  style="Muted.TLabel").pack(anchor="w", pady=(0, 18))
        u, p, c = tk.StringVar(), tk.StringVar(), tk.StringVar()
        entries = []
        def field(label, var, secret=False):
            ttk.Label(box, text=label).pack(anchor="w")
            e = ttk.Entry(box, textvariable=var, width=38, show="•" if secret else "")
            e.pack(pady=(2, 10), ipady=4); entries.append(e) if secret else None
            return e
        eu = field("Username", u); field("Password", p, True)
        strength = ttk.Label(box, text="", style="Muted.TLabel")
        if reg:
            strength.pack(anchor="w", pady=(0, 6)); field("Confirm password", c, True)
            def upd(*_):
                if p.get():
                    t, col = self.auth.strength(p.get())
                    strength.config(text=f"Strength: {t}", foreground=P[col])
                else:
                    strength.config(text="")
            p.trace_add("write", upd)
        show = tk.BooleanVar()
        ttk.Checkbutton(box, text="Show password", variable=show,
                        command=lambda: [e.config(show="" if show.get() else "•") for e in entries]).pack(anchor="w")
        msg = ttk.Label(box, text="", foreground=P["danger"], wraplength=300); msg.pack(anchor="w", pady=6)

        def submit(_e=None):
            try:
                if reg:
                    if p.get() != c.get():
                        raise ValueError("Passwords do not match.")
                    self.auth.register(u.get(), p.get())
                user = self.auth.login(u.get(), p.get())
                self.unbind("<Return>"); self.open_dashboard(user)
            except ValueError as err:
                msg.config(text=str(err))
        ttk.Button(box, text="Create account" if reg else "Login", style="Accent.TButton", command=submit).pack(fill="x", pady=(4, 10))
        link = ttk.Label(box, text="Already registered? Login" if reg else "New here? Create an account",
                         foreground=P["accent"], cursor="hand2")
        link.pack(); link.bind("<Button-1>", lambda _e: self.show_login("login" if reg else "register"))
        ttk.Button(box, text="🌙 / ☀ Toggle theme", command=lambda: (setattr(self, "dark", not self.dark), self.show_login(mode))).pack(pady=(14, 0))
        self.bind("<Return>", submit); eu.focus_set()

    # ================= DASHBOARD =================
    def open_dashboard(self, user):
        self.user = user
        self.book = ContactBook(self.auth.data_path(user))
        self.undo, self.sort, self.selected, self.hl = [], ("name", False), None, None
        self.build_dashboard()

    def build_dashboard(self):
        self.reset()
        top = ttk.Frame(self, padding=(16, 12)); top.pack(fill="x")
        ttk.Label(top, text="📇 ContactVault", style="H.TLabel").pack(side="left")
        ttk.Button(top, text="Logout", command=self.show_login).pack(side="right")
        ttk.Button(top, text="🌙 / ☀", command=self.toggle_theme).pack(side="right", padx=8)
        ttk.Label(top, text=f"Hi, {self.user} 👋", style="Muted.TLabel").pack(side="right", padx=8)
        row = ttk.Frame(self, padding=(16, 0)); row.pack(fill="x", pady=(0, 10))
        self.s_total, self.s_fav, self.s_groups, self.s_load = (self._stat(row, t) for t in
                                                                ("Contacts", "Favorites", "Groups", "Load factor"))
        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        self._contacts_tab(nb); self._lab_tab(nb)
        self.bind("<Control-f>", lambda _e: self.search.focus_set())
        self.bind("<Escape>", lambda _e: (self.q.set(""), self.refresh()))
        self.refresh()

    def toggle_theme(self):
        self.dark = not self.dark
        self.build_dashboard()

    def _stat(self, parent, title):
        f = ttk.Frame(parent, style="Card.TFrame", padding=(16, 10)); f.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ttk.Label(f, text=title, style="CardMuted.TLabel").pack(anchor="w")
        v = ttk.Label(f, text="0", style="Big.TLabel"); v.pack(anchor="w")
        return v

    # ---------- contacts tab ----------
    def _contacts_tab(self, nb):
        tab = ttk.Frame(nb, padding=12); nb.add(tab, text="  Contacts  ")
        left = ttk.Frame(tab); left.pack(side="left", fill="both", expand=True)
        bar = ttk.Frame(left); bar.pack(fill="x", pady=(0, 6))
        self.q, self.grp, self.favonly = tk.StringVar(), tk.StringVar(value="All groups"), tk.BooleanVar()
        ttk.Label(bar, text="🔍").pack(side="left", padx=(0, 6))
        self.search = ttk.Entry(bar, textvariable=self.q); self.search.pack(side="left", fill="x", expand=True, ipady=3)
        self.search.bind("<KeyRelease>", lambda _e: self.refresh())
        self.gbox = ttk.Combobox(bar, textvariable=self.grp, state="readonly", width=15); self.gbox.pack(side="left", padx=8)
        self.gbox.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        ttk.Checkbutton(bar, text="★ only", variable=self.favonly, command=self.refresh).pack(side="left")
        self.info = ttk.Label(left, style="Muted.TLabel"); self.info.pack(anchor="w", pady=(0, 4))
        wrap = ttk.Frame(left); wrap.pack(fill="both", expand=True)
        cols = ("favorite", "name", "phone", "email", "group")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="browse")
        for col, w in zip(cols, (44, 190, 130, 210, 100)):
            self.tree.heading(col, text="★" if col == "favorite" else col.title(), command=lambda c=col: self.sort_by(c))
            self.tree.column(col, width=w, anchor="center" if col == "favorite" else "w")
        sb = ttk.Scrollbar(wrap, command=self.tree.yview); self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda _e: self.toggle_fav())
        self.tree.bind("<Delete>", lambda _e: self.delete())
        tools = ttk.Frame(left); tools.pack(fill="x", pady=(8, 0))
        for t, cmd in [("↶ Undo delete", self.undo_delete), ("Import CSV", self.import_csv),
                       ("Export CSV", self.export_csv), ("Load sample data", self.sample)]:
            ttk.Button(tools, text=t, command=cmd).pack(side="left", padx=(0, 6))
        ttk.Label(tools, text="Tip: double-click a row = favorite | Del = delete | Ctrl+F = search",
                  style="Muted.TLabel").pack(side="right")

        form = ttk.Frame(tab, style="Card.TFrame", padding=16); form.pack(side="right", fill="y", padx=(12, 0))
        ttk.Label(form, text="Contact details", style="CardH.TLabel").pack(anchor="w", pady=(0, 8))
        self.vars = {k: tk.StringVar() for k in ("name", "phone", "email", "group")}
        self.fav = tk.BooleanVar()
        for k, label in (("name", "Name *"), ("phone", "Phone *"), ("email", "Email"), ("group", "Group")):
            ttk.Label(form, text=label, style="Card.TLabel").pack(anchor="w")
            if k == "group":
                w = ttk.Combobox(form, textvariable=self.vars[k], width=27, values=["Family", "Friends", "Work", "Other"])
            else:
                w = ttk.Entry(form, textvariable=self.vars[k], width=30)
            w.pack(pady=(2, 8), ipady=2)
        ttk.Checkbutton(form, text="★ Favorite", variable=self.fav, style="Card.TCheckbutton").pack(anchor="w", pady=4)
        self.msg = ttk.Label(form, text="", style="Card.TLabel", wraplength=250); self.msg.pack(anchor="w", pady=4)
        ttk.Button(form, text="Add contact", style="Accent.TButton", command=self.add).pack(fill="x", pady=2)
        ttk.Button(form, text="Update selected", command=self.update).pack(fill="x", pady=2)
        ttk.Button(form, text="Delete selected", style="Danger.TButton", command=self.delete).pack(fill="x", pady=2)
        ttk.Button(form, text="Clear form", command=self.clear).pack(fill="x", pady=2)

    # ---------- hash lab tab ----------
    def _lab_tab(self, nb):
        P = self.P()
        tab = ttk.Frame(nb, padding=12); nb.add(tab, text="  Hash Table Lab  ")
        left = ttk.Frame(tab, style="Card.TFrame", padding=16); left.pack(side="left", fill="y")
        ttk.Label(left, text="Configuration", style="CardH.TLabel").pack(anchor="w", pady=(0, 8))
        self.strategy, self.hname = tk.StringVar(value=self.book.strategy), tk.StringVar(value=self.book.hash_name)
        ttk.Label(left, text="Collision handling", style="Card.TLabel").pack(anchor="w")
        ttk.Combobox(left, textvariable=self.strategy, values=STRATEGIES, state="readonly", width=28).pack(pady=(2, 8))
        ttk.Label(left, text="Hash function", style="Card.TLabel").pack(anchor="w")
        ttk.Combobox(left, textvariable=self.hname, values=list(HASHES), state="readonly", width=28).pack(pady=(2, 8))
        ttk.Button(left, text="Apply (rehash everything)", style="Accent.TButton", command=self.apply_cfg).pack(fill="x")
        self.stats = ttk.Label(left, style="Card.TLabel", font=("Consolas", 10), justify="left"); self.stats.pack(anchor="w", pady=12)
        ttk.Label(left, text="Trace a lookup", style="CardH.TLabel").pack(anchor="w")
        self.tkey = tk.StringVar()
        ttk.Entry(left, textvariable=self.tkey, width=30).pack(pady=4, ipady=2)
        ttk.Button(left, text="Trace key (lowercase name)", command=self.trace).pack(fill="x")
        self.trace_out = ttk.Label(left, style="CardMuted.TLabel", font=("Consolas", 9), justify="left", wraplength=290)
        self.trace_out.pack(anchor="w", pady=8)
        ttk.Button(left, text="⚡ Benchmark vs list search", command=self.bench).pack(fill="x", side="bottom")

        right = ttk.Frame(tab); right.pack(side="left", fill="both", expand=True, padx=(12, 0))
        ttk.Label(right, text="Table view  (red = collision, green = traced/selected key)", style="Muted.TLabel").pack(anchor="w")
        box = ttk.Frame(right); box.pack(fill="both", expand=True, pady=4)
        self.view = tk.Text(box, font=("Consolas", 10), state="disabled", relief="flat", bg=P["card"], fg=P["fg"], padx=10, pady=8)
        sb = ttk.Scrollbar(box, command=self.view.yview); self.view.configure(yscrollcommand=sb.set)
        self.view.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        for tag, kw in (("idx", dict(foreground=P["muted"])), ("coll", dict(foreground=P["danger"])),
                        ("hit", dict(background=P["ok"], foreground="#000000")), ("tomb", dict(foreground=P["muted"]))):
            self.view.tag_config(tag, **kw)
        self.hist = tk.Canvas(right, width=360, height=150, highlightthickness=0, bg=P["card"]); self.hist.pack(anchor="w", pady=(6, 0))

    # ================= rendering =================
    def refresh(self):
        results, note, _ = self.book.search(self.q.get())
        allc = self.book.all()
        groups = sorted({c["group"] for c in allc if c["group"]})
        self.gbox.config(values=["All groups"] + groups)
        if self.grp.get() not in groups:
            self.grp.set("All groups")
        if self.grp.get() != "All groups":
            results = [c for c in results if c["group"] == self.grp.get()]
        if self.favonly.get():
            results = [c for c in results if c.get("favorite")]
        key, rev = self.sort
        results.sort(key=lambda c: str(c.get(key, "")).lower(), reverse=rev)
        self.info.config(text=f"{len(results)} shown  •  {note}")
        self.tree.delete(*self.tree.get_children())
        for c in results:
            self.tree.insert("", "end", iid=c["name"].lower(),
                             values=("★" if c.get("favorite") else "", c["name"], c["phone"], c["email"], c["group"]))
        s = self.book.by_name.stats()
        self.s_total.config(text=str(len(allc))); self.s_fav.config(text=str(sum(bool(c.get("favorite")) for c in allc)))
        self.s_groups.config(text=str(len(groups))); self.s_load.config(text=str(s["load"]))
        self.render_lab()

    def render_lab(self):
        t = self.book.by_name; s = t.stats(); v = self.view
        self.stats.config(text=(f"Contacts   : {s['size']}\nCapacity   : {s['capacity']}\nLoad factor: {s['load']}\n"
                                f"Collisions : {s['collisions']}\nResizes    : {s['resizes']}\n"
                                f"{s['longest_label'].title():<11}: {s['longest']}\nLast probes: {t.last_probes}"))
        v.config(state="normal"); v.delete("1.0", "end")
        show_empty = t.capacity <= 64
        for i, items in t.buckets():
            if not items and not show_empty:
                continue
            v.insert("end", f"[{i:>3}] ", "idx")
            if not items:
                v.insert("end", "-", "idx")
            for n, (label, coll) in enumerate(items):
                v.insert("end", " → " if n else "")
                tag = "tomb" if label == "<deleted>" else "hit" if label == self.hl else "coll" if coll else ""
                v.insert("end", label, tag)
            v.insert("end", "\n")
        if not show_empty:
            v.insert("end", "\n(empty slots hidden)", "idx")
        v.config(state="disabled")
        P, c = self.P(), self.hist
        c.delete("all"); cnt = [0] * 5
        for _, items in t.buckets():
            cnt[min(len(items), 4)] += 1
        mx = max(cnt) or 1
        for i, n in enumerate(cnt):
            x, h = 30 + i * 62, int(95 * n / mx)
            c.create_rectangle(x, 118 - h, x + 50, 118, fill=P["accent"], outline="")
            c.create_text(x + 25, 108 - h, text=str(n), fill=P["fg"], font=(F, 9))
            c.create_text(x + 25, 133, text=["0", "1", "2", "3", "4+"][i], fill=P["muted"])
        c.create_text(180, 8, text="Buckets by number of items (x = items, y = buckets)", fill=P["muted"], font=(F, 8))

    # ================= actions =================
    def flash(self, text, ok=False):
        self.msg.config(text=text, foreground=self.P()["ok" if ok else "danger"])
        self.after(4000, lambda: self.msg.winfo_exists() and self.msg.config(text=""))

    def fields(self):
        return [self.vars[k].get() for k in ("name", "phone", "email", "group")]

    def sort_by(self, col):
        self.sort = (col, not self.sort[1] if self.sort[0] == col else False)
        self.refresh()

    def add(self):
        try:
            self.book.add(*self.fields(), favorite=self.fav.get())
            self.flash("Contact added ✔", True); self.clear()
        except ValueError as e:
            self.flash(str(e))
        self.refresh()

    def update(self):
        if not self.selected:
            return self.flash("Select a contact from the list first.")
        try:
            self.book.update(self.selected, *self.fields(), favorite=self.fav.get())
            self.flash("Contact updated ✔", True); self.clear()
        except ValueError as e:
            self.flash(str(e))
        self.refresh()

    def delete(self):
        if not self.selected:
            return self.flash("Select a contact first.")
        c = self.book.by_name.get(self.selected.lower())
        if c and messagebox.askyesno("Delete", f"Delete '{c['name']}'?"):
            self.undo.append(dict(c)); self.book.delete(c["name"])
            self.clear(); self.flash("Deleted. Use ↶ Undo to restore.", True); self.refresh()

    def undo_delete(self):
        if not self.undo:
            return messagebox.showinfo("Undo", "Nothing to undo.")
        c = self.undo.pop()
        try:
            self.book.add(c["name"], c["phone"], c["email"], c["group"], favorite=c.get("favorite", False))
        except ValueError as e:
            messagebox.showwarning("Undo failed", str(e))
        self.refresh()

    def toggle_fav(self):
        if self.selected:
            self.book.toggle_favorite(self.selected); self.refresh()

    def clear(self):
        self.selected = None
        for v in self.vars.values():
            v.set("")
        self.fav.set(False)

    def on_select(self, _e):
        sel = self.tree.selection()
        if not sel:
            return
        c = self.book.by_name.get(sel[0])  # O(1) hash lookup
        if c:
            self.selected, self.hl = c["name"], sel[0]
            for k in self.vars:
                self.vars[k].set(c[k])
            self.fav.set(c.get("favorite", False)); self.render_lab()

    def apply_cfg(self):
        self.book.configure(self.strategy.get(), self.hname.get()); self.refresh()

    def trace(self):
        key = self.tkey.get().strip().lower()
        if not key:
            return
        t = self.book.by_name
        raw, home, steps, found = t.trace(key)
        path = "  →  ".join(f"[{i}] {lab}" for i, lab in steps) or "(empty bucket)"
        self.trace_out.config(text=(f"hash = {raw}\nindex = {raw} % {t.capacity} = {home}\npath: {path}\n"
                                    f"{'FOUND ✔' if found else 'NOT FOUND ✘'} in {len(steps)} step(s)"))
        self.hl = key; self.render_lab()

    def sample(self):
        for i, (name, grp) in enumerate(SAMPLE):
            try:
                self.book.add(name, f"9{(i * 7919 + 10000001) % 1000000000:09d}", name.split()[0].lower() + "@mail.com",
                              grp, save=False, favorite=i % 6 == 0)
            except ValueError:
                pass
        self.book.save(); self.refresh()

    def export_csv(self):
        p = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if p:
            self.book.export_csv(p); messagebox.showinfo("Export", "Contacts exported.")

    def import_csv(self):
        p = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if p:
            n = self.book.import_csv(p); self.refresh(); messagebox.showinfo("Import", f"{n} contacts imported.")

    def bench(self):
        self.config(cursor="watch"); self.update_idletasks()
        text = benchmark(self.strategy.get(), self.hname.get())
        self.config(cursor=""); messagebox.showinfo("Benchmark: hash table vs list", text)


if __name__ == "__main__":
    App().mainloop()
