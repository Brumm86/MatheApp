import tkinter as tk
import ttkbootstrap as ttk
import platform
import random
import time
import math

from worksheet import (
    PROBLEM_TEMPLATES, make_task, generate_worksheet,
    _is_geo, _is_time, _is_euro, _is_plain_text,
)
from problems import SymbolicProblem, UnitProblem, WordProblem, GEO_SHAPES
from progress import Progress, BADGE_DEFINITIONS
import sounds

THEMES = {
    "🌑 Dunkel": "cyborg",
    "🌸 Hell":   "flatly",
    "💜 Lila":   "vapor",
    "🟢 Grün":  "darkly",
}

KONFETTI_COLORS = ["#ff6b6b", "#ffd93d", "#6bcb77", "#4d96ff",
                   "#ff922b", "#cc5de8", "#20c997", "#f06595"]


# ====================== KONFETTI ======================

class KonfettiCanvas(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        try:
            self.attributes("-transparentcolor", "black")
        except Exception:
            pass
        w = parent.winfo_screenwidth()
        h = parent.winfo_screenheight()
        self.geometry(f"{w}x{h}+0+0")
        self.canvas = tk.Canvas(self, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.particles = [
            {"x": random.randint(0, w), "y": random.randint(-250, -10),
             "vx": random.uniform(-2.5, 2.5), "vy": random.uniform(4, 10),
             "color": random.choice(KONFETTI_COLORS),
             "size": random.randint(8, 18)}
            for _ in range(130)
        ]
        self._animate()
        self.after(3000, self.destroy)

    def _animate(self):
        if not self.winfo_exists():
            return
        c = self.canvas
        c.delete("all")
        alive = False
        h = self.winfo_screenheight()
        for p in self.particles:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vy"] += 0.18
            if p["y"] < h + 20:
                alive = True
            s = p["size"]
            c.create_rectangle(p["x"]-s//2, p["y"]-s//2,
                                p["x"]+s//2, p["y"]+s//2,
                                fill=p["color"], outline="")
        if alive:
            self.after(28, self._animate)
        else:
            self.destroy()


# ====================== GEO-SKIZZE ======================

def draw_geo_sketch(parent: tk.Widget, shape: str, values: dict, bg: str):
    """Zeichnet eine beschriftete Geometrie-Skizze als tk.Canvas."""
    W, H = 200, 130
    PAD  = 20
    LINE = "#4d96ff"
    FILL = "#0d1b3e"
    LBL  = "#c8d8ff"
    FONT = ("Helvetica", 9, "bold")

    c = tk.Canvas(parent, width=W, height=H, bg=bg, highlightthickness=0)
    c.pack(side="left", padx=(0, 16), pady=2)

    a  = int(values.get("a", 8))
    b  = int(values.get("b", 5))
    cv = int(values.get("c", 6))

    if shape == "rectangle":
        ratio = min((W - 2*PAD) / max(a, 1), (H - 2*PAD) / max(b, 1))
        rw = max(int(a * ratio), 4)
        rh = max(int(b * ratio), 4)
        x0 = (W - rw) // 2
        y0 = (H - rh) // 2
        c.create_rectangle(x0, y0, x0+rw, y0+rh, fill=FILL, outline=LINE, width=2)
        c.create_text(W//2, y0-11, text=f"{a}", fill=LBL, font=FONT)
        c.create_text(x0-14, H//2, text=f"{b}", fill=LBL, font=FONT)

    elif shape == "square":
        side = min(W - 2*PAD, H - 2*PAD)
        x0 = (W - side) // 2
        y0 = (H - side) // 2
        c.create_rectangle(x0, y0, x0+side, y0+side, fill=FILL, outline=LINE, width=2)
        c.create_text(W//2, y0-11, text=f"{a}", fill=LBL, font=FONT)
        # rechter Winkelmarker
        m = 8
        c.create_line(x0+m, y0, x0+m, y0+m, x0, y0+m, fill=LINE, width=1)

    elif shape == "triangle":
        sa = float(a); sb = float(b); sc = float(cv)
        # Dreiecksungleichung prüfen – Fallback auf gleichseitig
        if sa + sb <= sc or sa + sc <= sb or sb + sc <= sa:
            sb = sa; sc = sa
        try:
            cos_C = (sa**2 + sb**2 - sc**2) / (2 * sa * sb)
            cos_C = max(-0.98, min(0.98, cos_C))
        except ZeroDivisionError:
            cos_C = 0.5
        tri_h  = sb * math.sqrt(max(1 - cos_C**2, 0))
        foot   = sb * cos_C
        scale  = min((W - 2*PAD) / max(sa, 1), (H - 2*PAD) / max(tri_h, 1))
        sa_s   = sa * scale
        foot_s = foot * scale
        h_s    = tri_h * scale
        x1     = (W - sa_s) / 2
        x2     = x1 + sa_s
        y_base = H - PAD
        xp     = x1 + foot_s
        yp     = y_base - h_s
        c.create_polygon(x1, y_base, x2, y_base, xp, yp,
                         fill=FILL, outline=LINE, width=2)
        c.create_text(W//2,            y_base+12,          text=f"a={a}", fill=LBL, font=FONT)
        c.create_text((x1+xp)//2 - 14, (y_base+yp)//2,    text=f"b={b}", fill=LBL, font=FONT)
        c.create_text((x2+xp)//2 + 14, (y_base+yp)//2,    text=f"c={cv}",fill=LBL, font=FONT)


# ====================== STATISTIK-FENSTER ======================

class StatsWindow(tk.Toplevel):
    def __init__(self, parent, progress: Progress):
        super().__init__(parent)
        self.title("Statistiken & Abzeichen")
        self.geometry("700x680")
        self.resizable(False, False)

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=10, pady=10)

        # Tab 1 – Statistiken
        sf = ttk.Frame(nb)
        nb.add(sf, text="  Statistiken  ")

        best     = progress.best_time_sec
        best_str = f"{best//60:02d}:{best%60:02d}" if best else "–"
        rows = [
            ("⭐ Punkte gesamt",       str(progress.points)),
            ("🏅 Level",               str(progress.level)),
            ("🔥 Tages-Streak",        f"{progress.streak} Tag{'e' if progress.streak != 1 else ''}"),
            ("✅ Richtig beantwortet", str(progress.total_correct)),
            ("❌ Falsch beantwortet",  str(progress.total_wrong)),
            ("🎯 Genauigkeit",         f"{progress.accuracy} %"),
            ("✨ Perfekte Blätter",    str(progress.perfect_sheets)),
            ("⚡ Beste Zeit",          best_str),
            ("📐 Geometrie-Aufgaben",  str(progress.geo_correct)),
            ("⏰ Uhrzeit-Aufgaben",    str(progress.time_correct)),
            ("💰 Geld-Aufgaben",       str(progress.euro_correct)),
        ]
        for r, (label, value) in enumerate(rows):
            ttk.Label(sf, text=label, font=("Helvetica", 13)).grid(
                row=r, column=0, sticky="w", padx=30, pady=7)
            ttk.Label(sf, text=value, font=("Helvetica", 13, "bold"),
                      bootstyle="primary").grid(row=r, column=1, sticky="w", padx=20)

        # Tab 2 – Abzeichen
        bo  = ttk.Frame(nb)
        nb.add(bo, text="  Abzeichen  ")
        cvs = tk.Canvas(bo, highlightthickness=0)
        sb  = ttk.Scrollbar(bo, orient="vertical", command=cvs.yview)
        bf  = ttk.Frame(cvs)
        bf.bind("<Configure>", lambda e: cvs.configure(scrollregion=cvs.bbox("all")))
        cvs.create_window((0, 0), window=bf, anchor="nw")
        cvs.configure(yscrollcommand=sb.set)
        cvs.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        def _badge_scroll(event):
            if platform.system() == "Windows":
                cvs.yview_scroll(int(-1 * (event.delta / 120)), "units")
            elif platform.system() == "Darwin":
                cvs.yview_scroll(int(-1 * event.delta), "units")
            else:
                cvs.yview_scroll(-1 if event.num == 4 else 1, "units")

        cvs.bind("<MouseWheel>", _badge_scroll)
        cvs.bind("<Button-4>",   _badge_scroll)
        cvs.bind("<Button-5>",   _badge_scroll)
        bf.bind("<MouseWheel>",  _badge_scroll)
        bf.bind("<Button-4>",    _badge_scroll)
        bf.bind("<Button-5>",    _badge_scroll)

        earned = sum(1 for bid, *_ in BADGE_DEFINITIONS if bid in progress.badges)
        ttk.Label(bf, text=f"  {earned} von {len(BADGE_DEFINITIONS)} Abzeichen freigeschaltet",
                  font=("Helvetica", 11, "italic")).pack(anchor="w", padx=15, pady=(8, 4))

        for bid, name, emoji, desc, _ in BADGE_DEFINITIONS:
            is_earned = bid in progress.badges
            style     = "success" if is_earned else "secondary"
            suffix    = "" if is_earned else " (noch nicht erreicht)"
            fr        = ttk.Frame(bf, padding=6)
            fr.pack(fill="x", padx=15, pady=3)
            ttk.Label(fr, text=emoji, font=("Helvetica", 22)).pack(side="left", padx=(0, 10))
            inner = ttk.Frame(fr)
            inner.pack(side="left")
            ttk.Label(inner, text=name + suffix,
                      font=("Helvetica", 12, "bold"), bootstyle=style).pack(anchor="w")
            ttk.Label(inner, text=desc, font=("Helvetica", 10)).pack(anchor="w")


# ====================== HAUPTAPP ======================

class MatheApp:
    def __init__(self):
        self.theme_name = "🌑 Dunkel"
        self.root = ttk.Window(themename=THEMES[self.theme_name])
        self.root.title("Hannah's Mathe-App")
        self.root.geometry("1320x880")
        self.progress      = Progress()
        self.current_sheet: list[dict] = []
        self.timer_running = False
        self.timer_start   = 0.0
        self.timer_seconds = 0
        self._timer_job    = None
        self.create_widgets()

    def _play(self, name: str):
        if self.progress.sound_enabled:
            sounds.play(name)

    # ── Widgets ─────────────────────────────────────────────────

    def create_widgets(self):
        # Titelzeile
        header = ttk.Frame(self.root)
        header.pack(fill="x", padx=20, pady=(14, 0))

        ttk.Label(header, text="✨ Hannah's Mathe-App ✨",
                  font=("Helvetica", 26, "bold"),
                  bootstyle="primary").pack(side="left")

        # Sound-Toggle
        self.sound_var = tk.BooleanVar(value=self.progress.sound_enabled)
        ttk.Checkbutton(header, text="🎵 Sound",
                        variable=self.sound_var,
                        bootstyle="success-round-toggle",
                        command=self._toggle_sound).pack(side="right", padx=(10, 0))

        # Theme-Wähler
        tf = ttk.Frame(header)
        tf.pack(side="right", padx=(0, 12))
        ttk.Label(tf, text="Theme:", font=("Helvetica", 10)).pack(side="left", padx=(0, 5))
        self.theme_var = tk.StringVar(value=self.theme_name)
        cb = ttk.Combobox(tf, textvariable=self.theme_var,
                          values=list(THEMES.keys()), width=12, state="readonly")
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", self._change_theme)

        # Info-Leiste (Punkte / Streak / Timer)
        info = ttk.Frame(self.root)
        info.pack(fill="x", padx=20, pady=4)
        self.points_label = ttk.Label(info, text=self._points_text(),
                                      font=("Helvetica", 12))
        self.points_label.pack(side="left")
        self.streak_label = ttk.Label(info, text=self._streak_text(),
                                      font=("Helvetica", 12), bootstyle="warning")
        self.streak_label.pack(side="left", padx=18)
        self.timer_label = ttk.Label(info, text="⏱  --:--",
                                     font=("Helvetica", 12, "bold"), bootstyle="info")
        self.timer_label.pack(side="right", padx=10)

        # Button-Zeile 1: Hauptmodi
        row1 = ttk.Frame(self.root)
        row1.pack(pady=(6, 1))
        for text, style, mode in [
            ("🌈 Gemischtes Blatt", "success-outline", "gemischt"),
            ("➕ Rechnen",          "info-outline",    "rechnen"),
            ("⚖️ Einheiten",        "warning-outline", "einheiten"),
            ("📖 Textaufgaben",     "primary-outline", "text"),
        ]:
            ttk.Button(row1, text=text, bootstyle=style,
                       command=lambda m=mode: self._start_mode(m)
                       ).pack(side="left", padx=4)

        # Button-Zeile 2: Spezialmodi
        row2 = ttk.Frame(self.root)
        row2.pack(pady=(1, 1))
        for text, style, mode in [
            ("📐 Geometrie", "secondary-outline", "geometrie"),
            ("⏰ Uhrzeit",   "secondary-outline", "uhrzeit"),
            ("💰 Geld",      "secondary-outline", "euro"),
        ]:
            ttk.Button(row2, text=text, bootstyle=style,
                       command=lambda m=mode: self._start_mode(m)
                       ).pack(side="left", padx=4)

        # Button-Zeile 3: Aktionen
        row3 = ttk.Frame(self.root)
        row3.pack(pady=(1, 6))
        ttk.Button(row3, text="✅ Alle prüfen", bootstyle="success", width=16,
                   command=self.check_all).pack(side="left", padx=4)
        ttk.Button(row3, text="📊 Statistiken & Abzeichen",
                   bootstyle="light-outline", width=28,
                   command=self.show_stats).pack(side="left", padx=4)

        # Scroll-Bereich
        self.canvas = tk.Canvas(self.root, bg=self.root.cget("background"),
                                highlightthickness=0)
        sb = ttk.Scrollbar(self.root, orient="vertical",
                           command=self.canvas.yview, bootstyle="round")
        self.scroll_frame = ttk.Frame(self.canvas)
        self.scroll_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True, padx=20, pady=8)
        sb.pack(side="right", fill="y")
        self._bind_mousewheel()

    # ── Helfer ──────────────────────────────────────────────────

    def _start_mode(self, mode: str):
        self._play("click")
        if mode == "gemischt":
            self.generate_mixed_sheet()
        else:
            self.generate_sheet(mode)

    def _change_theme(self, _=None):
        name = self.theme_var.get()
        if name != self.theme_name:
            self.theme_name = name
            self.root.style.theme_use(THEMES[name])
            self.canvas.configure(bg=self.root.cget("background"))

    def _toggle_sound(self):
        self.progress.sound_enabled = self.sound_var.get()
        self.progress.save()
        if self.progress.sound_enabled:
            sounds.play("click")

    def _on_mousewheel(self, event):
        if platform.system() == "Windows":
            delta = int(-1 * (event.delta / 120))
        elif platform.system() == "Darwin":
            delta = int(-1 * event.delta)
        else:
            delta = -1 if event.num == 4 else 1 if event.num == 5 else 0
        self.canvas.yview_scroll(delta, "units")

    def _bind_mousewheel(self):
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind_all("<Button-4>",   self._on_mousewheel)
        self.canvas.bind_all("<Button-5>",   self._on_mousewheel)

    def _points_text(self) -> str:
        pts = self.progress.points - (self.progress.level - 1) * 100
        return (f"⭐ {self.progress.points} Pkt  │  "
                f"Level {self.progress.level}  │  "
                f"{pts}/100 zum nächsten Level")

    def _streak_text(self) -> str:
        s = self.progress.streak
        return f"🔥 Streak: {s} Tag{'e' if s != 1 else ''}"

    def _card_bg(self) -> str:
        try:
            bg = self.root.style.lookup("dark.TFrame", "background")
            return bg if bg else "#111827"
        except Exception:
            return "#111827"

    # ── Timer ───────────────────────────────────────────────────

    def _start_timer(self):
        self._stop_timer()
        self.timer_start   = time.time()
        self.timer_running = True
        self._tick()

    def _stop_timer(self):
        self.timer_running = False
        if self._timer_job:
            self.root.after_cancel(self._timer_job)
            self._timer_job = None

    def _tick(self):
        if not self.timer_running:
            return
        elapsed = int(time.time() - self.timer_start)
        self.timer_seconds = elapsed
        m, s = divmod(elapsed, 60)
        self.timer_label.config(text=f"⏱  {m:02d}:{s:02d}")
        self._timer_job = self.root.after(1000, self._tick)

    # ── Blatt anzeigen ──────────────────────────────────────────

    def display_sheet(self):
        for w in self.scroll_frame.winfo_children():
            w.destroy()

        TITLES = {
            "Rechnen":     "➕ Rechenaufgaben",
            "Einheiten":   "⚖️  Einheiten-Aufgaben",
            "Textaufgabe": "📖 Textaufgaben",
            "Geometrie":   "📐 Geometrie-Aufgaben",
            "Uhrzeit":     "⏰ Uhrzeit-Aufgaben",
            "Euro":        "💰 Geld & Rechnen",
        }
        current_type = None
        bg = self._card_bg()

        for i, task in enumerate(self.current_sheet, 1):
            t = task["type"]

            if t != current_type:
                current_type = t
                blk = ttk.Frame(self.scroll_frame, padding=(15, 8))
                blk.pack(fill="x", pady=(18, 4), padx=20)
                ttk.Label(blk, text=TITLES.get(t, t),
                          font=("Helvetica", 17, "bold"),
                          bootstyle="primary").pack(anchor="w")

            card = ttk.Frame(self.scroll_frame, padding=8,
                             relief="flat", bootstyle="dark")
            card.pack(fill="x", pady=4, padx=20)

            ttk.Label(card,
                      text=f"Aufgabe {i}  {int(task['diff']) * '★'}",
                      font=("Helvetica", 11, "bold"),
                      bootstyle="dark-inverse").pack(anchor="center", pady=(0, 2))

            # Geo-Skizze + Fragetext nebeneinander
            content_row = ttk.Frame(card, bootstyle="dark")
            content_row.pack(fill="x", anchor="w")

            geo = task.get("geo_shape")
            if geo in GEO_SHAPES:
                try:
                    draw_geo_sketch(content_row, geo, task.get("values", {}), bg)
                except Exception:
                    pass

            ttk.Label(content_row,
                      text=task["question"],
                      wraplength=900,
                      font=("Helvetica", 15),
                      bootstyle="dark-inverse",
                      justify="left").pack(side="left", anchor="w", pady=4)

            ttk.Separator(card, orient="horizontal",
                          bootstyle="light").pack(fill="x", pady=5)

            row = ttk.Frame(card, bootstyle="dark")
            row.pack(fill="x")

            ttk.Label(row, text="Antwort:",
                      font=("Helvetica", 12),
                      bootstyle="dark-inverse").pack(side="left", padx=(0, 8))

            entry = ttk.Entry(row, width=14,
                              font=("Helvetica", 17, "bold"),
                              bootstyle="primary")
            entry.pack(side="left", padx=5)
            entry.bind("<Return>", lambda e, t=task: self._check_single(t))
            task["entry"] = entry

            if task.get("unit"):
                ttk.Label(row, text=f"  {task['unit']}",
                          font=("Helvetica", 12),
                          bootstyle="dark-inverse").pack(side="left")

            feedback = ttk.Label(card, text="",
                                 font=("Helvetica", 11),
                                 bootstyle="dark-inverse")
            feedback.pack(anchor="w", padx=4, pady=(3, 0))
            task["hint_label"] = feedback

    # ── Enter-Sofortfeedback ─────────────────────────────────────

    def _check_single(self, task: dict):
        if task.get("solved"):
            return
        raw  = task["entry"].get().strip().replace(",", ".")
        fb   = task.get("hint_label")
        try:
            user = float(raw)
        except ValueError:
            if fb:
                fb.config(text="⚠️ Bitte eine Zahl eingeben.", bootstyle="warning-inverse")
            return
        if abs(user - task["answer"]) < 0.1:
            task["entry"].configure(bootstyle="success")
            if task["attempts"] == 0:
                # Erster Versuch richtig → Punkt gutschreiben
                self.progress.add_points(1, category=task.get("type", ""))
                if fb:
                    fb.config(text="✅ Richtig! +1 Punkt", bootstyle="success-inverse")
            else:
                if fb:
                    fb.config(text="✅ Richtig!", bootstyle="success-inverse")
            task["solved"] = True
            self.update_points_display()
            self._play("correct")
        else:
            task["attempts"] += 1
            task["entry"].configure(bootstyle="danger")
            self.progress.remove_points(1)
            self.update_points_display()
            if fb:
                fb.config(text="❌ Nicht ganz – versuch's nochmal! −1 Punkt",
                          bootstyle="danger-inverse")
            self._play("wrong")

    # ── Blatt-Generierung ───────────────────────────────────────

    def clear_sheet(self):
        for w in self.scroll_frame.winfo_children():
            w.destroy()
        self.current_sheet = []
        self._stop_timer()
        self.timer_label.config(text="⏱  --:--")

    def generate_mixed_sheet(self):
        self.clear_sheet()
        self.current_sheet = generate_worksheet(level=self.progress.level)
        self.display_sheet()
        self._start_timer()

    def generate_sheet(self, mode: str):
        self.clear_sheet()
        level = self.progress.level

        type_override = {"geometrie": "Geometrie", "uhrzeit": "Uhrzeit", "euro": "Euro"}.get(mode)

        filters = {
            "rechnen":   lambda p: isinstance(p, SymbolicProblem),
            "einheiten": lambda p: isinstance(p, UnitProblem) and not _is_time(p),
            "text":      _is_plain_text,
            "geometrie": _is_geo,
            "uhrzeit":   _is_time,
            "euro":      _is_euro,
        }

        eligible = [
            p for p in PROBLEM_TEMPLATES
            if p.min_level <= level and filters.get(mode, lambda _: True)(p)
        ]

        if not eligible:
            ttk.dialogs.Messagebox.show_info(
                "Noch keine Aufgaben für diesen Modus verfügbar.\n"
                "Übe weiter und steig im Level auf! 💪", "Kein Ergebnis")
            return

        chosen = random.choices(eligible, k=min(10, len(eligible) * 4))[:10]
        block  = [make_task(p, level, type_override) for p in chosen]
        block.sort(key=lambda x: x["diff"])
        self.current_sheet.extend(block)
        self.display_sheet()
        self._start_timer()

    # ── Prüfen ──────────────────────────────────────────────────

    def check_all(self):
        if not self.current_sheet:
            return

        self._stop_timer()
        level_before  = self.progress.level
        correct_count = 0
        total         = len(self.current_sheet)

        for task in self.current_sheet:
            if not task["entry"]:
                continue
            raw  = task["entry"].get().strip().replace(",", ".")
            fb   = task.get("hint_label")
            try:
                user = float(raw)
            except ValueError:
                if fb:
                    fb.config(text="⚠️ Bitte eine Zahl eingeben.", bootstyle="warning-inverse")
                continue

            correct = abs(user - task["answer"]) < 0.1

            if correct:
                correct_count += 1
                task["entry"].configure(bootstyle="success")
                if not task["solved"]:
                    if task["attempts"] == 0:
                        # Erster Versuch richtig → Punkt
                        self.progress.add_points(1, category=task.get("type", ""))
                        if fb:
                            fb.config(text="✅ Richtig! +1 Punkt", bootstyle="success-inverse")
                    else:
                        if fb:
                            fb.config(text="✅ Richtig!", bootstyle="success-inverse")
                    task["solved"] = True
            else:
                task["entry"].configure(bootstyle="danger")
                task["attempts"] += 1
                unit_str = f" {task['unit']}" if task.get("unit") else ""
                if fb:
                    fb.config(
                        text=f"❌ Falsch. Richtige Antwort: {task['answer']}{unit_str}",
                        bootstyle="danger-inverse")
                # Jeder Fehlversuch kostet sofort einen Punkt
                self.progress.remove_points(1)

        self.progress.record_time(self.timer_seconds)
        if correct_count == total and total > 0:
            self.progress.record_perfect_sheet()

        self.update_points_display()
        new_badges = self.progress.pop_new_badges()

        if correct_count == total and total > 0:
            self._play("perfect")
        elif correct_count > 0:
            self._play("correct")
        else:
            self._play("wrong")

        if new_badges:
            self._play("badge")
            self._show_badges(new_badges)

        if self.progress.level > level_before:
            self._show_level_up(self.progress.level)
        else:
            self._show_result(correct_count, total)

    # ── Dialoge ─────────────────────────────────────────────────

    def _show_result(self, correct: int, total: int):
        score = correct / total if total > 0 else 0
        if score == 1.0:
            stars, mood = "⭐⭐⭐", "Perfekt! Alles richtig – einfach toll! 🎉"
            KonfettiCanvas(self.root)
        elif score >= 0.75:
            stars, mood = "⭐⭐", "Super gemacht! Fast alles richtig! 💪"
        elif score >= 0.5:
            stars, mood = "⭐",   "Guter Versuch! Weiter üben! 😊"
        else:
            stars, mood = "",    "Nicht aufgeben – du schaffst das! 💡"

        m, s     = divmod(self.timer_seconds, 60)
        best     = self.progress.best_time_sec
        best_str = f"{best//60:02d}:{best%60:02d}" if best else "--:--"

        ttk.dialogs.Messagebox.show_info(
            f"{mood}\n\n"
            f"Richtig:  {correct} von {total}\n"
            f"Falsch:   {total - correct} von {total}\n"
            f"⏱  Zeit: {m:02d}:{s:02d}   (Bestzeit: {best_str})\n\n"
            f"{stars}\n\n"
            f"Punkte: {self.progress.points}   Level: {self.progress.level}",
            "Ergebnis")

    def _show_level_up(self, new_level: int):
        KonfettiCanvas(self.root)
        self._play("levelup")
        ttk.dialogs.Messagebox.show_info(
            f"🎉 Level {new_level} erreicht! 🎉\n\n"
            f"Wow Hannah, du bist jetzt auf Level {new_level}!\n"
            f"Die Aufgaben werden etwas kniffliger – du schaffst das! 💪\n\n"
            f"Punkte gesamt: {self.progress.points}",
            "Level Up!")

    def _show_badges(self, badges: list[tuple]):
        lines = ["🏆 Neue Abzeichen freigeschaltet!\n"]
        for _, name, emoji, desc in badges:
            lines.append(f"{emoji}  {name}\n   {desc}\n")
        ttk.dialogs.Messagebox.show_info("\n".join(lines), "Abzeichen!")

    def show_stats(self):
        StatsWindow(self.root, self.progress)

    def update_points_display(self):
        self.points_label.config(text=self._points_text())
        self.streak_label.config(text=self._streak_text())

    def run(self):
        self.root.mainloop()