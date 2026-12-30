"""Accords en français pour l'affichage. Ne modifie ni les données ni les résultats."""
import re


def plural(count, singular, plural_form):
    """En français, le pluriel commence à 2 : 0 point, 1.5 point, 2 points."""
    return plural_form if abs(count) >= 2 else singular


def _several(items):
    return ", " in items or " et " in items


def _accessible(match):
    count = int(match[1])
    return f"{count} {plural(count, 'spécialité accessible', 'spécialités accessibles')}"


def _rejected(match):
    rejected, kept = match[1], match[2]
    return (f"{rejected} {'rejetés' if _several(rejected) else 'rejeté'} par exception, "
            f"mais {kept} {'restent valides' if _several(kept) else 'reste valide'}")


RULES = [
    (r"(\d+) spécialité\(s\) accessible\(s\)", _accessible),
    (r"Recommandée\(s\) : ([^.]+)", lambda m: f"{'Recommandées' if _several(m[1]) else 'Recommandée'} : {m[1]}"),
    (r"(\d+(?:\.\d+)?) point\(s\)", lambda m: f"{m[1]} {plural(float(m[1]), 'point', 'points')}"),
    (r"(D\d.*?) rejeté\(s\) par exception, mais (.+?) reste valide", _rejected),
    (r"Exception\(s\) (.+?) non vérifiable\(s\)", lambda m: (
        f"Exceptions {m[1]} non vérifiables" if _several(m[1]) else f"Exception {m[1]} non vérifiable")),
    (r"\(([^()]+) non renseigné\)", lambda m: (
        f"({'valeurs non renseignées' if _several(m[1]) else 'valeur non renseignée'} : {m[1]})")),
    (r" (?=[:;?!])", "\u00a0"),          # le signe ne passe jamais seul à la ligne
]


def accord(text):
    """Accorde les phrases d'une analyse, y compris celles déjà enregistrées avec « (s) »."""
    for pattern, replacement in RULES:
        text = re.sub(pattern, replacement, text)
    return text
