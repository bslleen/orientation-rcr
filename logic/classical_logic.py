"""Logique classique : faits, règles de Horn et chaînage avant.

Hypothèse du monde clos : ce qui n'est pas dérivable n'est pas conclu.
Une note inconnue ne produit aucun fait, donc la règle qui l'exige ne se déclenche pas.
"""
from .common import SYMBOLS, check, condition_text, fact_text, number


def generate_facts(student, kb):
    """Un prédicat unaire par attribut connu : predicat(étudiant, valeur)."""
    return [
        f"{meta['predicate']}({student['id']}, {number(student[key])})"
        for key, meta in kb["attributes"].items()
        if student.get(key) is not None
    ]


def rule_formula(rule, kb):
    """Écriture de la règle en logique des prédicats."""
    premises, variables = [], []
    for item in rule["if"]:
        if "fact" in item:
            premises.append(kb["literals"][item["fact"]].split(" :")[0])
        else:
            predicate = kb["attributes"][item["var"]]["predicate"]
            name = f"v{len(variables) + 1}"
            variables.append(name)
            premises.append(f"{predicate}(x, {name}) ∧ {name} {SYMBOLS[item['op']]} {number(item['value'])}")
    quantified = ", ".join(["x"] + variables)
    conclusion = kb["literals"][rule["then"]].split(" :")[0]
    return f"∀ {quantified} : {' ∧ '.join(premises)} → {conclusion}"


def _premise_holds(item, student, memory):
    if "fact" in item:
        return item["fact"] in memory
    return check(item, student) is True


def forward_chaining(student, kb):
    """Applique les règles par cycles jusqu'au point fixe.

    À chaque cycle, seules les conclusions des cycles précédents sont utilisables,
    ce qui rend visible la profondeur du raisonnement.
    """
    memory = {}          # littéral dérivé -> identifiants des règles qui le prouvent
    activated = []
    fired = set()
    cycle = 0
    while True:
        cycle += 1
        known = set(memory)
        new = [
            rule for rule in kb["classical_rules"]
            if rule["id"] not in fired and all(_premise_holds(i, student, known) for i in rule["if"])
        ]
        if not new:
            break
        for rule in new:
            fired.add(rule["id"])
            premises = []
            for item in rule["if"]:
                if "fact" in item:
                    origin = ", ".join(memory[item["fact"]])
                    premises.append(f"{kb['literals'][item['fact']].split(' :')[0]} (déduit par {origin})")
                else:
                    premises.append(f"{fact_text(item, student, kb)} vérifie {condition_text(item, kb)}")
            activated.append({
                "id": rule["id"], "name": rule["name"], "cycle": cycle, "kind": rule["kind"],
                "spec": rule["spec"], "conclusion": kb["literals"][rule["then"]],
                "premises": premises, "formula": rule_formula(rule, kb),
            })
        for rule in new:
            memory.setdefault(rule["then"], []).append(rule["id"])
    return memory, activated


def _missing_conditions(literal, student, kb, memory, seen=None):
    """Remonte les règles (chaînage arrière) pour expliquer un littéral non prouvé."""
    seen = set() if seen is None else seen
    missing = []
    for rule in kb["classical_rules"]:
        if rule["then"] != literal:
            continue
        for item in rule["if"]:
            if "fact" in item:
                if item["fact"] not in memory:
                    missing += _missing_conditions(item["fact"], student, kb, memory, seen)
                continue
            result = check(item, student)
            key = (item["var"], item["op"], item["value"])
            if result is True or key in seen:
                continue
            seen.add(key)
            actual = student.get(item["var"])
            missing.append({
                "rule": rule["id"], "var": item["var"], "text": condition_text(item, kb),
                "actual": actual, "required": item["value"],
                "gap": None if actual is None else round(item["value"] - actual, 2),
            })
    # Ne garder que le seuil le plus exigeant par attribut.
    strongest = {}
    for entry in missing:
        current = strongest.get(entry["var"])
        if current is None or entry["required"] > current["required"]:
            strongest[entry["var"]] = entry
    return list(strongest.values())


def analyze(student, kb):
    memory, activated = forward_chaining(student, kb)
    specs = {}
    for code in kb["specializations"]:
        access_key, rec_key = f"access_{code.lower()}", f"rec_{code.lower()}"
        accessible, recommended = access_key in memory, rec_key in memory
        chain = [r["id"] for r in activated if r["spec"] == code]
        if accessible:
            chain = (["R0"] if "admis" in memory else []) + chain
        margins = {}
        for rule in kb["classical_rules"]:
            if rule["spec"] != code:
                continue
            for item in rule["if"]:
                if "var" in item:
                    var = item["var"]
                    margins[var] = max(item["value"], margins.get(var, 0))
        specs[code] = {
            "accessible": accessible,
            "recommended": recommended,
            "rules": chain,
            "missing_access": [] if accessible else _missing_conditions(access_key, student, kb, memory),
            "missing_recommendation": [] if recommended else _missing_conditions(rec_key, student, kb, memory),
            "margins": [
                {"var": var, "label": kb["attributes"][var]["label"], "threshold": threshold,
                 "value": student.get(var),
                 "margin": None if student.get(var) is None else round(student[var] - threshold, 2)}
                for var, threshold in margins.items()
            ],
        }
    return {
        "facts": generate_facts(student, kb),
        "activated_rules": activated,
        "derived": [kb["literals"][k] for k in memory],
        "accessible": [c for c, s in specs.items() if s["accessible"]],
        "recommended": [c for c, s in specs.items() if s["recommended"]],
        "versatile": "polyvalent" in memory,
        "specializations": specs,
    }
