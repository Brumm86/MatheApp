import random
import yaml
from pathlib import Path

import sympy as sp
from sympy.physics.units import (
    gram, kilogram, minute, hour,
    meter, centimeter, liter, milliliter,
    convert_to
)
from data import MÄDCHENNAMEN, JUNGENNAMEN, ITEMS, LEBENSMITTEL


# ====================== KONSTANTEN ======================

UNIT_MAP = {
    "gram":       gram,
    "kilogram":   kilogram,
    "minute":     minute,
    "hour":       hour,
    "meter":      meter,
    "centimeter": centimeter,
    "liter":      liter,
    "milliliter": milliliter,
}

UNIT_LABELS = {
    "gram":       "g",
    "kilogram":   "kg",
    "minute":     "Minuten",
    "hour":       "Stunden",
    "meter":      "m",
    "centimeter": "cm",
    "liter":      "l",
    "milliliter": "ml",
}

OPERATION_DIFFICULTY = {"add": 1, "sub": 2, "mul": 3, "div": 4}

VARIABLE_DIFFICULTY = {1: 1, 2: 1, 3: 2, 4: 3, 5: 4}

OPERATIONS = {
    "add": lambda v: v["a"] + v["b"],
    "sub": lambda v: v["a"] - v["b"],
    "mul": lambda v: v["a"] * v["b"],
    "div": lambda v: v["a"] // v["b"],
}

GEO_SHAPES = {"rectangle", "square", "triangle"}


# ====================== HILFSFUNKTIONEN ======================

def scale_ranges(ranges: dict, level: int, no_scale: bool = False) -> dict:
    """Skaliert Zahlenbereiche abhängig vom Level – außer no_scale=True."""
    if no_scale:
        return ranges
    factor = 1 + level * 0.5
    return {k: (low, int(high * factor)) for k, (low, high) in ranges.items()}


def random_values(ranges: dict) -> dict:
    return {var: random.randint(low, high) for var, (low, high) in ranges.items()}


def random_name() -> str:
    return random.choice(MÄDCHENNAMEN + JUNGENNAMEN)


def random_item() -> str:
    return random.choice(ITEMS + LEBENSMITTEL)


# ====================== BASISKLASSEN ======================

class BaseProblem:
    def __init__(self, spec: dict):
        self.ranges    = {k: tuple(v) for k, v in spec["ranges"].items()}
        self.min_level = spec.get("min_level", 1)
        self.no_scale  = spec.get("no_scale", False)

    def generate(self, level: int = 1):
        raise NotImplementedError


# ====================== SYMBOLISCHE AUFGABEN ======================

class SymbolicProblem(BaseProblem):
    def __init__(self, spec: dict):
        super().__init__(spec)
        self.template = spec["template"]

    def generate(self, level: int = 1):
        ranges = scale_ranges(self.ranges, level, self.no_scale)

        if "/" in self.template and set(self.ranges) == {"a", "b"}:
            b = random.randint(*ranges["b"])
            max_factor = ranges["a"][1] // max(b, 1)
            factor = random.randint(2, max(max_factor, 2))  # min 2: result never 1
            values = {"a": b * factor, "b": b}
        else:
            values = random_values(ranges)

        expr_str = self.template.format(**values)

        try:
            result = sp.simplify(sp.sympify(expr_str))
            answer = int(result) if result.is_integer else round(float(result), 2)
        except Exception:
            answer = None

        diff = VARIABLE_DIFFICULTY.get(len(values), len(values) - 1)
        return f"{expr_str} = ?", answer, None, "Rechnen", diff


# ====================== EINHEITENAUFGABEN ======================

class UnitProblem(BaseProblem):
    def __init__(self, spec: dict):
        super().__init__(spec)
        self.template         = spec.get("template")
        self.display_template = spec.get("display_template")
        self.unit_expr        = spec["unit_expr"]
        self.target_unit_key  = spec["target_unit"]

    def _compute(self, values: dict):
        target  = UNIT_MAP[self.target_unit_key]
        expr    = eval(self.unit_expr, {**UNIT_MAP, **values})   # noqa: S307
        numeric = sp.simplify(convert_to(expr, target) / target)
        answer  = int(numeric) if numeric.is_integer else round(float(numeric), 1)
        return answer, UNIT_LABELS.get(self.target_unit_key, self.target_unit_key)

    def generate(self, level: int = 1):
        values = random_values(scale_ranges(self.ranges, level, self.no_scale))
        answer, unit_label = self._compute(values)
        diff = VARIABLE_DIFFICULTY.get(len(values), len(values) - 1)

        if self.template:
            text = self.template.format(**values, name=random_name())
        else:
            text = self.display_template.format(**values, unit=unit_label)

        return text, answer, unit_label, "Einheiten", diff


# ====================== TEXTAUFGABEN ======================

class WordProblem(BaseProblem):
    """
    Textaufgabe.

    Optionale YAML-Felder:
      geo_shape  – "rectangle" | "square" | "triangle"
                   -> GUI zeichnet eine Skizze neben die Aufgabe
      no_scale   – true -> Zahlenbereiche werden NICHT skaliert
                   (wichtig fuer Uhrzeit- und Geometrieaufgaben)

    generate() gibt ein 6-Tupel zurück:
      (text, answer, unit_label, task_type, difficulty, values_dict)
    """
    def __init__(self, spec: dict):
        super().__init__(spec)
        self.templates       = spec["templates"]
        self.operation       = spec["operation"]
        self.formula         = spec.get("formula")
        self.unit_expr       = spec.get("unit_expr")
        self.target_unit_key = spec.get("target_unit")
        self.unit            = spec.get("unit")
        self.geo_shape: str | None = spec.get("geo_shape")

    def generate(self, level: int = 1):
        scaled = scale_ranges(self.ranges, level, self.no_scale)
        values = random_values(scaled)

        # Multiplikation: b mindestens 2 (nur wenn Range es erlaubt)
        if self.operation == "mul" and values.get("b", 2) < 2:
            if scaled.get("b", (0, 1))[1] >= 2:
                values["b"] = random.randint(2, scaled["b"][1])

        # Division: a muss Vielfaches von b sein; Faktor >= 2 (Ergebnis nie 1)
        if self.operation == "div" and "a" in values and "b" in values:
            b = max(values["b"], 2)
            max_factor = scaled["a"][1] // b
            factor = random.randint(2, max(max_factor, 2))  # min 2: result never 1
            values["a"] = b * factor
            values["b"] = b

        name = random_name()
        item = random_item()
        text = random.choice(self.templates).format(**values, name=name, item=item)

        if self.unit_expr and self.target_unit_key:
            target  = UNIT_MAP[self.target_unit_key]
            expr    = eval(self.unit_expr, {**UNIT_MAP, **values})   # noqa: S307
            numeric = sp.simplify(convert_to(expr, target) / target)
            answer  = int(numeric) if numeric.is_integer else round(float(numeric), 1)
            unit_label = UNIT_LABELS.get(self.target_unit_key, self.target_unit_key)
        elif self.formula:
            try:
                answer = eval(self.formula, {"__builtins__": {}}, dict(values))
                answer = int(answer)
            except Exception:
                answer = None
            unit_label = self.unit
        else:
            answer     = OPERATIONS[self.operation](values)
            unit_label = self.unit

        op_diff  = OPERATION_DIFFICULTY.get(self.operation, 1)
        var_diff = VARIABLE_DIFFICULTY.get(len(values), len(values) - 1)
        diff     = max(op_diff, var_diff)

        # 6-Tupel: letztes Element = konkrete Zahlenwerte fuer die Geo-Skizze
        return text, answer, unit_label, "Textaufgabe", diff, values


# ====================== FACTORY & LOADER ======================

PROBLEM_CLASSES = {
    "symbolic": SymbolicProblem,
    "unit":     UnitProblem,
    "word":     WordProblem,
}


def load_problems(yaml_path: str | Path = "problems.yaml") -> list[BaseProblem]:
    with open(yaml_path, encoding="utf-8") as f:
        specs = yaml.safe_load(f)

    problems = []
    for spec in specs:
        cls = PROBLEM_CLASSES.get(spec["type"])
        if cls is None:
            raise ValueError(f"Unbekannter Problem-Typ: {spec['type']!r}")
        problems.append(cls(spec))

    return problems


PROBLEM_TEMPLATES: list[BaseProblem] = load_problems()