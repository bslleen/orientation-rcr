"""Fonctions partagées par les moteurs de raisonnement.

Une valeur ``None`` signifie « information inconnue » : chaque moteur la traite
selon sa propre sémantique (voir README).
"""
import operator

OPERATORS = {">=": operator.ge, ">": operator.gt, "<=": operator.le, "<": operator.lt}
SYMBOLS = {">=": "≥", ">": ">", "<=": "≤", "<": "<"}


def number(value):
    """Affiche 14.0 comme « 14 » et 12.25 comme « 12.25 »."""
    if value is None:
        return "?"
    return f"{value:.2f}".rstrip("0").rstrip(".")


def grade(value):
    return "non évaluée" if value is None else f"{number(value)}/20"


def check(condition, student):
    """Retourne True, False, ou None si la valeur de l'étudiant est inconnue."""
    value = student.get(condition["var"])
    if value is None:
        return None
    return OPERATORS[condition["op"]](value, condition["value"])


def condition_text(condition, kb):
    label = kb["attributes"][condition["var"]]["label"]
    return f"{label} {SYMBOLS[condition['op']]} {number(condition['value'])}/20"


def fact_text(condition, student, kb):
    """Fait observé sous forme de prédicat, ex. maths(STU-001, 16)."""
    predicate = kb["attributes"][condition["var"]]["predicate"]
    return f"{predicate}({student['id']}, {number(student.get(condition['var']))})"
