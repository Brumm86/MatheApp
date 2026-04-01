import random
from problems import (
    PROBLEM_TEMPLATES, BaseProblem,
    SymbolicProblem, UnitProblem, WordProblem,
    GEO_SHAPES,
)

# ── Kategorie-Helfer ─────────────────────────────────────────────────────────

_TIME_KW = {"Uhr", "Hausaufgaben", "Unterricht", "schläft", "joggt",
            "Schulweg", "wandert", "unterwegs"}
_EURO_KW = {"Euro", "Wechselgeld", "Taschengeld", "€", "Cent"}


def _tmpl(p) -> str:
    return p.templates[0] if hasattr(p, "templates") and p.templates else ""


def _is_geo(p) -> bool:
    return isinstance(p, WordProblem) and getattr(p, "geo_shape", None) in GEO_SHAPES


def _is_time(p) -> bool:
    if isinstance(p, UnitProblem):
        return "Uhr" in (p.display_template or "")
    return isinstance(p, WordProblem) and any(k in _tmpl(p) for k in _TIME_KW)


def _is_euro(p) -> bool:
    return (isinstance(p, WordProblem)
            and any(k in _tmpl(p) for k in _EURO_KW)
            and not _is_geo(p))


def _is_plain_text(p) -> bool:
    return (isinstance(p, WordProblem)
            and not _is_geo(p)
            and not _is_time(p)
            and not _is_euro(p))


# ── Task-Erzeugung ───────────────────────────────────────────────────────────

def make_task(problem: BaseProblem, level: int,
              type_override: str | None = None) -> dict:
    """
    Ruft problem.generate() auf und verpackt das Ergebnis in ein Task-Dict.
    Behandelt sowohl 5-Tupel (Symbolic/Unit) als auch 6-Tupel (Word).
    """
    result = problem.generate(level)

    if len(result) == 6:
        q, a, u, t, d, values = result
    else:
        q, a, u, t, d = result
        values = {}

    return {
        "question":  q,
        "answer":    a,
        "unit":      u,
        "type":      type_override or t,
        "geo_shape": getattr(problem, "geo_shape", None),
        "values":    values,
        "entry":     None,
        "diff":      d,
        "solved":    False,
        "attempts":  0,
    }


def _sample(pool: list[BaseProblem], n: int, level: int,
            type_override: str | None = None) -> list[dict]:
    eligible = [p for p in pool if p.min_level <= level]
    chosen   = random.sample(eligible, k=min(n, len(eligible)))
    block    = [make_task(p, level, type_override) for p in chosen]
    block.sort(key=lambda x: x["diff"])
    return block


# ── Gemischtes Arbeitsblatt ──────────────────────────────────────────────────

def generate_worksheet(level: int = 1) -> list[dict]:
    """Gemischtes Blatt: Rechnen · Einheiten · Textaufgaben · Geometrie."""
    all_p = PROBLEM_TEMPLATES
    sheet: list[dict] = []
    sheet += _sample([p for p in all_p if isinstance(p, SymbolicProblem)], 3, level)
    sheet += _sample([p for p in all_p if isinstance(p, UnitProblem) and not _is_time(p)], 3, level)
    sheet += _sample([p for p in all_p if _is_plain_text(p)], 3, level)
    sheet += _sample([p for p in all_p if _is_geo(p)], 2, level, "Geometrie")
    return sheet