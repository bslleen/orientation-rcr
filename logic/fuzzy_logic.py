"""Système d'inférence floue de type Mamdani, écrit sans bibliothèque externe.

Fuzzification -> évaluation des règles (ET = min, OU = max)
-> implication (min) -> agrégation (max) -> défuzzification par centroïde.
"""


def membership(x, fuzzy_set):
    """Degré d'appartenance pour un triangle [a,b,c] ou un trapèze [a,b,c,d]."""
    points = fuzzy_set["points"]
    if fuzzy_set["type"] == "triangle":
        a, b, c, d = points[0], points[1], points[1], points[2]
    else:
        a, b, c, d = points
    if b <= x <= c:
        return 1.0
    if a < x < b:
        return (x - a) / (b - a)
    if c < x < d:
        return (d - x) / (d - c)
    return 0.0


def evaluate(node, degrees):
    """Retourne (force de la règle, texte du calcul)."""
    if "var" in node:
        value = degrees[node["var"]][node["set"]]
        return value, f"{value:.3f}"
    operator, function = ("and", min) if "and" in node else ("or", max)
    parts = [evaluate(child, degrees) for child in node[operator]]
    name = "min" if function is min else "max"
    return function(p[0] for p in parts), f"{name}({', '.join(p[1] for p in parts)})"


def expression_text(node, kb, nested=False):
    if "var" in node:
        label = kb["attributes"][node["var"]]["label"]
        return f"{label} est {kb['fuzzy']['input_sets'][node['set']]['label'].upper()}"
    operator = "and" if "and" in node else "or"
    joined = (" ET " if operator == "and" else " OU ").join(
        expression_text(child, kb, True) for child in node[operator])
    return f"({joined})" if nested else joined


def centroid(activations, kb):
    """Centroïde discret : Σ x·μ(x) / Σ μ(x), avec μ = max(min(force, μ_sortie))."""
    fuzzy = kb["fuzzy"]
    low, high = fuzzy["universe"]
    step = fuzzy["step"]
    steps = int(round((high - low) / step))
    numerator = denominator = 0.0
    curve = []
    every = max(1, steps // 100)
    for i in range(steps + 1):
        x = low + i * step
        mu = max((min(strength, membership(x, fuzzy["output_sets"][name]))
                  for name, strength in activations.items() if strength > 0), default=0.0)
        numerator += x * mu
        denominator += mu
        if i % every == 0:
            curve.append([round(x, 2), round(mu, 4)])
    score = numerator / denominator if denominator else None
    return score, numerator, denominator, curve


def infer(student, code, kb):
    fuzzy = kb["fuzzy"]
    system = fuzzy["systems"][code]
    unknown = [v for v in system["inputs"] if student.get(v) is None]
    if unknown:
        return {"score": None, "unknown": [kb["attributes"][v]["label"] for v in unknown],
                "memberships": [], "rules": [], "activations": {}, "curve": []}

    # 1. Fuzzification
    degrees = {v: {name: membership(student[v], s) for name, s in fuzzy["input_sets"].items()}
               for v in system["inputs"]}
    # 2. Évaluation des règles et 3. agrégation par ensemble de sortie
    activations = {name: 0.0 for name in fuzzy["output_sets"]}
    activated = []
    for rule in system["rules"]:
        strength, calculation = evaluate(rule["if"], degrees)
        if strength > 0:
            activations[rule["then"]] = max(activations[rule["then"]], strength)
            activated.append({
                "id": rule["id"], "text": expression_text(rule["if"], kb),
                "then": fuzzy["output_sets"][rule["then"]]["label"],
                "strength": round(strength, 4), "calculation": calculation,
            })
    # 4. Défuzzification
    score, numerator, denominator, curve = centroid(activations, kb)
    return {
        "score": None if score is None else round(score, 2),
        "unknown": [],
        "memberships": [
            {"var": v, "label": kb["attributes"][v]["label"], "value": student[v],
             "degrees": {n: round(d, 4) for n, d in degrees[v].items()}}
            for v in system["inputs"]
        ],
        "rules": activated,
        "activations": {fuzzy["output_sets"][n]["label"]: round(s, 4) for n, s in activations.items()},
        "numerator": round(numerator, 2),
        "denominator": round(denominator, 2),
        "curve": curve,
    }


def analyze(student, kb):
    specs = {code: infer(student, code, kb) for code in kb["specializations"]}
    ranking = sorted(
        ({"spec": c, "score": s["score"]} for c, s in specs.items() if s["score"] is not None),
        key=lambda item: (-item["score"], item["spec"]))
    for position, item in enumerate(ranking, 1):
        previous = ranking[position - 2] if position > 1 else None
        item["rank"] = previous["rank"] if previous and previous["score"] == item["score"] else position
    return {"specializations": specs, "ranking": ranking}
