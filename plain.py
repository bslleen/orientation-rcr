"""Phrases simples pour un lecteur qui n'a pas suivi le cours.

Ce module lit une analyse déjà calculée et la base de règles. Il ne calcule aucune
décision et ne modifie aucun résultat : il sert uniquement à l'affichage.
"""
from logic.common import grade
from logic.fuzzy_logic import membership

NOUNS = {
    "average": "la moyenne académique", "mathematics": "les mathématiques", "statistics": "les statistiques",
    "algorithmic": "l'algorithmique", "programming": "la programmation", "networking": "les réseaux",
    "operating_systems": "les systèmes d'exploitation", "software_design": "la conception logicielle",
    "interest_ai": "l'intérêt pour l'IA", "interest_se": "l'intérêt pour le génie logiciel",
    "interest_cs": "l'intérêt pour la cybersécurité",
}
UP, DOWN = ("very_high", "high"), ("very_low", "low")


def _join(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " et " + items[-1]


def _noun(var):
    return NOUNS.get(var, f"le critère « {var} »")


def _with(preposition, noun):
    """« à » ou « de » suivi d'un nom : à + les = aux, de + les = des, à + le = au, de + le = du."""
    short = {("à", "les "): "aux ", ("de", "les "): "des ", ("à", "le "): "au ", ("de", "le "): "du "}
    for article in ("les ", "le "):
        if noun.startswith(article):
            return short[preposition, article] + noun[len(article):]
    return f"{preposition} {noun}"


# ---------- Niveau d'adéquation ----------
def level_name(score, kb):
    """Ensemble flou de sortie où le score a la plus grande appartenance (le plus bas en cas d'égalité)."""
    if score is None:
        return None
    sets = kb["fuzzy"]["output_sets"]
    return max(sets, key=lambda name: round(membership(score, sets[name]), 9))


def level(score, kb):
    name = level_name(score, kb)
    return None if name is None else kb["fuzzy"]["output_sets"][name]["label"].lower()


# ---------- Ce qui fait monter ou baisser le score ----------
def _literals(node, degrees):
    """Force d'une condition et critères qui la rendent vraie."""
    if "var" in node:
        value = degrees[node["var"]][node["set"]]
        return value, [(node["var"], node["set"])] if value > 0 else []
    children = [_literals(child, degrees) for child in node.get("and") or node["or"]]
    if "and" in node:
        value = min(child[0] for child in children)
        return value, [item for child in children for item in child[1]] if value > 0 else []
    value = max(child[0] for child in children)
    return value, [item for child in children if child[0] == value for item in child[1]] if value > 0 else []


def influences(fuzzy, code, kb):
    """Critères élevés des règles qui montent, faibles des règles qui baissent, moyens des autres."""
    degrees = {m["var"]: m["degrees"] for m in fuzzy["memberships"]}
    rules = {rule["id"]: rule for rule in kb["fuzzy"]["systems"][code]["rules"]}
    up, down, middle = {}, {}, {}
    for activated in sorted(fuzzy["rules"], key=lambda r: -r["strength"]):
        rule = rules.get(activated["id"])
        if rule is None:
            continue
        for var, name in _literals(rule["if"], degrees)[1]:
            if rule["then"] in UP and name == "high":
                up[var] = True
            elif rule["then"] in DOWN and name == "low":
                down[var] = True
            elif name == "medium":
                middle[var] = True
    return list(up), list(down), list(middle)


def score_sentence(student, fuzzy, code, kb):
    if fuzzy["score"] is None:
        return None
    up, down, middle = influences(fuzzy, code, kb)

    def named(items, preposition):
        return _join(f"{_with(preposition, _noun(v))} ({grade(student[v])})" for v in items)

    if up and down:
        return f"Le score monte grâce {named(up, 'à')} ; il baisse à cause {named(down, 'de')}."
    if up:
        if middle:
            part = "une valeur est encore en partie moyenne" if len(middle) == 1 else "des valeurs sont encore en partie moyennes"
            end = f"il est un peu freiné, car {part} : {_join(f'{_noun(v)} ({grade(student[v])})' for v in middle)}"
        else:
            end = "aucun point faible ne le fait baisser"
        return f"Le score monte grâce {named(up, 'à')} ; {end}."
    if down:
        return f"Le score baisse à cause {named(down, 'de')} ; les autres valeurs ne suffisent pas à le faire monter."
    return "Le score reste au milieu : aucune règle ne le tire nettement vers le haut ni vers le bas."


# ---------- Pourquoi les trois logiques diffèrent ----------
def _access_variables(code, kb):
    """Critères réellement utilisés par la règle d'accès, y compris via ses règles préalables."""
    rules = kb["classical_rules"]
    todo = [rule for rule in rules if rule["kind"] == "access" and rule["spec"] == code]
    found = set()
    while todo:
        for condition in todo.pop()["if"]:
            if "var" in condition:
                found.add(condition["var"])
            else:
                todo += [rule for rule in rules if rule["then"] == condition["fact"]]
    return found


def _missing(entries):
    known = [f"{_with('de', _noun(m['var']))} ({grade(m['actual'])}, il faut au moins {grade(m['required'])})"
             for m in entries if m["actual"] is not None]
    unknown = [_noun(m["var"]) for m in entries if m["actual"] is None]
    parts = []
    if known:
        parts.append(f" à cause {_join(known)}")
    if unknown:
        parts.append(f", car on ne connaît pas {_join(unknown)}")
    return "".join(parts)


def difference(student, results, code, kb):
    """Une phrase si les trois réponses ne vont pas dans le même sens, sinon None."""
    classical = results["classical"]["specializations"][code]
    default = results["default"]["specializations"][code]
    fuzzy = results["fuzzy"]["specializations"][code]
    access, candidate = classical["accessible"], default["candidate"]
    name = level_name(fuzzy["score"], kb)
    favourable = {**dict.fromkeys(UP, True), **dict.fromkeys(DOWN, False)}.get(name)   # None : moyen ou inconnu
    if access == candidate and favourable in (None, access):
        return None

    missing = classical["missing_access"]
    if access:
        first = "L'accès est prouvé"
    else:
        first = f"L'accès n'est pas prouvé{_missing(missing)}"

    if candidate:
        second = "la candidature par défaut est gardée, car rien ne la contredit"
    elif default["provisional"]:
        proven = {e["id"] for item in results["default"]["provisional"] if item["spec"] == code
                  for e in item["defeated_by"]}
        blocking = list(dict.fromkeys(c["var"] for e in kb["exceptions"] if e["id"] in proven for c in e["conditions"]))
        cause = _join(f"{_with('de', _noun(v))} ({grade(student[v])})" for v in blocking)
        if access and not set(blocking) & _access_variables(code, kb):
            first += f" sans tenir compte {_join(_with('de', _noun(v)) for v in blocking)}"
            if len(blocking) == 1:
                cause = f"de ce critère ({grade(student[blocking[0]])})"
        second = f"la candidature par défaut est retirée à cause {cause}"
    else:
        second = "aucune règle par défaut ne s'applique"

    if name is None:
        third = ("le score flou est impossible à calculer, car il manque "
                 + ("une valeur" if len(fuzzy["unknown"]) == 1 else "des valeurs"))
    else:
        up, down, _ = influences(fuzzy, code, kb)
        ignored = [m["var"] for m in missing if m["var"] not in kb["fuzzy"]["systems"][code]["inputs"]]
        gaps = [m["gap"] for m in missing]
        if favourable and not access and missing and len(ignored) == len(missing):
            reason = f"le score flou ne regarde pas {_join(_noun(v) for v in ignored)}"
        elif favourable and not access and all(g is not None and g <= 1 for g in gaps):
            reason = "le score flou tolère les petits écarts"
        elif up and down:
            reason = "le score flou mélange points forts et points faibles"
        elif favourable:
            reason = "le score flou voit surtout des points forts"
        elif down:
            reason = f"le score flou baisse à cause {_join(_with('de', _noun(v)) for v in down)}"
        else:
            reason = "le score flou voit surtout des valeurs moyennes"
        third = f"{reason}, d'où une adéquation {level(fuzzy['score'], kb)}"

    if access != candidate:
        return f"{first}, mais {second} ; {third}."
    return f"{first} et {second} ; pourtant, {third}."


def explain(student, results, kb):
    fuzzy = results["fuzzy"]["specializations"]
    return {code: {"level": level(fuzzy[code]["score"], kb),
                   "score": score_sentence(student, fuzzy[code], code, kb),
                   "difference": difference(student, results, code, kb)}
            for code in kb["specializations"]}
