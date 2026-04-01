import json
from pathlib import Path
from datetime import date

SAVE_FILE = Path("progress.json")

# Badge-Definition: (id, name, emoji, description, condition_fn)
BADGE_DEFINITIONS = [
    ("first_correct",    "Erste Richtige",    "🌟", "Erste Aufgabe korrekt gelöst",          lambda p: p.total_correct >= 1),
    ("ten_correct",      "Fleißige Biene",    "🐝", "10 Aufgaben korrekt gelöst",            lambda p: p.total_correct >= 10),
    ("fifty_correct",    "Mathe-Star",        "⭐", "50 Aufgaben korrekt gelöst",            lambda p: p.total_correct >= 50),
    ("hundred_correct",  "Mathe-Profi",       "🏆", "100 Aufgaben korrekt gelöst",           lambda p: p.total_correct >= 100),
    ("streak_3",         "3 Tage dabei",      "🔥", "3 Tage in Folge geübt",                 lambda p: p.streak >= 3),
    ("streak_7",         "Eine ganze Woche",  "🗓️", "7 Tage in Folge geübt",                lambda p: p.streak >= 7),
    ("level_3",          "Level 3 erreicht",  "🚀", "Level 3 erreicht",                       lambda p: p.level >= 3),
    ("level_5",          "Level 5 erreicht",  "💎", "Level 5 erreicht",                       lambda p: p.level >= 5),
    ("level_10",         "Mathe-Legende",     "👑", "Level 10 erreicht",                      lambda p: p.level >= 10),
    ("perfect_sheet",    "Perfektes Blatt",   "✨", "Ein ganzes Blatt fehlerfrei gelöst",     lambda p: p.perfect_sheets >= 1),
    ("geo_fan",          "Geo-Fan",           "📐", "10 Geometrie-Aufgaben gelöst",           lambda p: p.geo_correct >= 10),
    ("time_keeper",      "Zeitmeister",       "⏰", "5 Uhrzeit-Aufgaben gelöst",              lambda p: p.time_correct >= 5),
    ("euro_saver",       "Sparfuchs",         "💰", "10 Euro-Aufgaben gelöst",                lambda p: p.euro_correct >= 10),
    ("fraction_friend",  "Bruch-Profi",       "🔢", "5 Bruch-Aufgaben gelöst",               lambda p: p.fraction_correct >= 5),
    ("speed_demon",      "Blitzrechner",      "⚡", "Ein Blatt in unter 3 Minuten gelöst",    lambda p: 0 < p.best_time_sec <= 180),
]


class Progress:

    def __init__(self):
        self.points           = 0
        self.level            = 1
        self.streak           = 0
        self.last_played      = None     # "YYYY-MM-DD"
        self.total_correct    = 0
        self.total_wrong      = 0
        self.perfect_sheets   = 0
        self.geo_correct      = 0
        self.time_correct     = 0
        self.euro_correct     = 0
        self.fraction_correct = 0
        self.best_time_sec    = 0        # 0 = noch kein Rekord
        self.sound_enabled    = True
        self.badges           = set()
        self._new_badges: list[tuple] = []
        self.load()
        self._update_streak()

    # ── Punkte & Level ──────────────────────────────────────────

    def add_points(self, amount: int, category: str = ""):
        self.points        += amount
        self.total_correct += amount
        if   category == "Geometrie": self.geo_correct      += amount
        elif category == "Uhrzeit":   self.time_correct     += amount
        elif category == "Euro":      self.euro_correct     += amount
        elif category == "Bruch":     self.fraction_correct += amount
        self.update_level()
        self._check_badges()
        self.save()

    def remove_points(self, amount: int):
        self.points      -= amount
        self.total_wrong += amount
        self.update_level()
        self.save()

    def update_level(self):
        self.level = 1 + self.points // 100

    # ── Rekorde ─────────────────────────────────────────────────

    def record_perfect_sheet(self):
        self.perfect_sheets += 1
        self._check_badges()
        self.save()

    def record_time(self, seconds: int):
        """Speichert die Blatt-Zeit, wenn sie eine neue Bestzeit ist."""
        if seconds > 0 and (self.best_time_sec == 0 or seconds < self.best_time_sec):
            self.best_time_sec = seconds
        self._check_badges()
        self.save()

    # ── Streak ──────────────────────────────────────────────────

    def _update_streak(self):
        today = date.today().isoformat()
        if self.last_played is None:
            self.streak = 1
        elif self.last_played == today:
            return  # heute bereits gezählt
        else:
            from datetime import timedelta
            last = date.fromisoformat(self.last_played)
            diff = (date.today() - last).days
            self.streak = self.streak + 1 if diff == 1 else 1
        self.last_played = today
        self._check_badges()
        self.save()

    # ── Abzeichen ───────────────────────────────────────────────

    def _check_badges(self):
        for bid, name, emoji, desc, condition in BADGE_DEFINITIONS:
            if bid not in self.badges and condition(self):
                self.badges.add(bid)
                self._new_badges.append((bid, name, emoji, desc))

    def pop_new_badges(self) -> list[tuple]:
        earned, self._new_badges = list(self._new_badges), []
        return earned

    # ── Genauigkeit ─────────────────────────────────────────────

    @property
    def accuracy(self) -> int:
        total = self.total_correct + self.total_wrong
        return int(100 * self.total_correct / total) if total else 0

    # ── Persistenz ──────────────────────────────────────────────

    def save(self):
        data = {
            "points":           self.points,
            "level":            self.level,
            "streak":           self.streak,
            "last_played":      self.last_played,
            "total_correct":    self.total_correct,
            "total_wrong":      self.total_wrong,
            "perfect_sheets":   self.perfect_sheets,
            "geo_correct":      self.geo_correct,
            "time_correct":     self.time_correct,
            "euro_correct":     self.euro_correct,
            "fraction_correct": self.fraction_correct,
            "best_time_sec":    self.best_time_sec,
            "sound_enabled":    self.sound_enabled,
            "badges":           list(self.badges),
        }
        with open(SAVE_FILE, "w") as f:
            json.dump(data, f, indent=2)

    def load(self):
        if not SAVE_FILE.exists():
            return
        with open(SAVE_FILE) as f:
            data = json.load(f)
        self.points           = data.get("points",           0)
        self.level            = data.get("level",            1)
        self.streak           = data.get("streak",           0)
        self.last_played      = data.get("last_played",      None)
        self.total_correct    = data.get("total_correct",    0)
        self.total_wrong      = data.get("total_wrong",      0)
        self.perfect_sheets   = data.get("perfect_sheets",   0)
        self.geo_correct      = data.get("geo_correct",      0)
        self.time_correct     = data.get("time_correct",     0)
        self.euro_correct     = data.get("euro_correct",     0)
        self.fraction_correct = data.get("fraction_correct", 0)
        self.best_time_sec    = data.get("best_time_sec",    0)
        self.sound_enabled    = data.get("sound_enabled",    True)
        self.badges           = set(data.get("badges",       []))