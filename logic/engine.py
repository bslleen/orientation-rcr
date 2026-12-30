"""Exécute les trois raisonnements, indépendants les uns des autres, puis les explique."""
from . import classical_logic, default_reasoning, explanation, fuzzy_logic


def run_analysis(student, kb):
    classical = classical_logic.analyze(student, kb)
    default = default_reasoning.analyze(student, kb)
    fuzzy = fuzzy_logic.analyze(student, kb)
    return {
        "classical": classical,
        "default": default,
        "fuzzy": fuzzy,
        "explanations": {code: explanation.specialization(student, code, kb, classical, default, fuzzy)
                         for code in kb["specializations"]},
        "summary": explanation.summary(student, kb, classical, default, fuzzy),
        "comparison": explanation.differences(kb, classical, default, fuzzy),
    }
