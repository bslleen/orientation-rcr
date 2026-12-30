"""Logique des défauts (inspirée de Reiter).

Un défaut s'écrit   α(x) : ¬anormal_d(x) / candidat(x, S)
  α            prérequis, à prouver à partir des faits ;
  ¬anormal_d   justification, qui doit rester cohérente avec les faits connus ;
  candidat     conclusion provisoire.

Une exception prouve anormal_d : la justification devient incohérente et la
conclusion provisoire est rétractée. Une information inconnue ne prouve aucune
exception : le défaut reste applicable (raisonnement non monotone).
"""
from .common import check, condition_text, fact_text


def formula(default, kb):
    premise = " ∧ ".join(condition_text(c, kb) for c in default["prerequisite"])
    short = kb["specializations"][default["spec"]]["short"]
    return f"{premise} : ¬anormal_{default['id']}(x) / candidat(x, {short})"


def _exception_state(exception, student):
    """'proven', 'absent' ou 'unknown' (conjonction à trois valeurs)."""
    results = [check(c, student) for c in exception["conditions"]]
    if False in results:
        return "absent"
    if None in results:
        return "unknown"
    return "proven"


def analyze(student, kb):
    # Étape 1 : faits initiaux utiles aux prérequis.
    initial_facts, seen = [], set()
    for default in kb["default_rules"]:
        for cond in default["prerequisite"]:
            var = cond["var"]
            if var not in seen and student.get(var) is not None:
                seen.add(var)
                initial_facts.append(fact_text(cond, student, kb))

    # Étape 2 : conclusions provisoires (prérequis prouvé, exceptions pas encore examinées).
    provisional = []
    for default in kb["default_rules"]:
        if all(check(c, student) is True for c in default["prerequisite"]):
            provisional.append({
                "default": default["id"], "name": default["name"], "spec": default["spec"],
                "text": default["text"], "formula": formula(default, kb),
                "facts": [f"{fact_text(c, student, kb)} vérifie {condition_text(c, kb)}"
                          for c in default["prerequisite"]],
                "status": "retenue", "defeated_by": [], "unverified": [],
            })

    # Étape 3 : recherche d'exceptions et révision.
    detected = []
    for conclusion in provisional:
        for exception in kb["exceptions"]:
            if conclusion["default"] not in exception["defeats"]:
                continue
            state = _exception_state(exception, student)
            if state == "unknown":
                conclusion["unverified"].append(exception["id"])
            elif state == "proven":
                conclusion["status"] = "rejetée"
                entry = {
                    "id": exception["id"], "name": exception["name"], "reason": exception["reason"],
                    "facts": [f"{fact_text(c, student, kb)} vérifie {condition_text(c, kb)}"
                              for c in exception["conditions"]],
                }
                conclusion["defeated_by"].append(entry)
                detected.append({**entry, "default": conclusion["default"], "spec": conclusion["spec"]})

    # Étape 4 : extension finale.
    specs = {}
    for code in kb["specializations"]:
        mine = [c for c in provisional if c["spec"] == code]
        kept = [c["default"] for c in mine if c["status"] == "retenue"]
        rejected = [c["default"] for c in mine if c["status"] == "rejetée"]
        if not mine:
            status = "non déclenchée"
        elif not kept:
            status = "rejetée après révision"
        elif rejected:
            status = "maintenue après révision partielle"
        else:
            status = "retenue (non contredite)"
        specs[code] = {"candidate": bool(kept), "status": status, "kept": kept, "rejected": rejected,
                       "provisional": bool(mine),
                       "unverified": sorted({e for c in mine for e in c["unverified"]})}
    return {
        "initial_facts": initial_facts,
        "provisional": provisional,
        "exceptions": detected,
        "extension": [c for c, s in specs.items() if s["candidate"]],
        "revised": [c for c, s in specs.items() if s["rejected"]],
        "specializations": specs,
    }
