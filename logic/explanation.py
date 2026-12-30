"""Explications en français, construites uniquement à partir des résultats des moteurs."""
from .common import grade, number


def _join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " et " + items[-1]


def _missing_line(entry):
    if entry["actual"] is None:
        return f"{entry['text']} (règle {entry['rule']}) : information non renseignée"
    return (f"{entry['text']} (règle {entry['rule']}) : valeur actuelle {grade(entry['actual'])}, "
            f"il manque {number(entry['gap'])} point(s)")


def specialization(student, code, kb, classical, default, fuzzy):
    spec = kb["specializations"][code]
    c, d, f = classical["specializations"][code], default["specializations"][code], fuzzy["specializations"][code]
    used = ["average"] + spec["core"] + [spec["interest"]]
    facts = [f"{kb['attributes'][v]['label']} : {grade(student.get(v))}" for v in used]

    if c["recommended"]:
        head = f"Le système recommande la spécialité {spec['name']} pour les raisons suivantes :"
        conclusion = f"La spécialité {spec['name']} est accessible et recommandée."
        reasons = [f"Les règles {_join(c['rules'])} ont été activées."]
    elif c["accessible"]:
        head = f"La spécialité {spec['name']} est accessible mais n'est pas recommandée :"
        conclusion = f"La spécialité {spec['name']} est accessible, sans être recommandée."
        reasons = [f"Les règles {_join(c['rules'])} ont établi l'accès."]
        reasons += [f"Recommandation bloquée : {_missing_line(m)}." for m in c["missing_recommendation"]]
    else:
        head = f"La spécialité {spec['name']} n'est pas accessible :"
        conclusion = f"La spécialité {spec['name']} n'est ni accessible ni recommandée."
        reasons = [f"Condition manquante : {_missing_line(m)}." for m in c["missing_access"]]

    if d["kept"] and d["rejected"]:
        reasons.append(f"Par défaut : {_join(d['rejected'])} rejeté(s) par exception, mais {_join(d['kept'])} reste valide.")
    elif d["kept"]:
        reasons.append(f"Par défaut : candidature retenue via {_join(d['kept'])}, aucune exception prouvée.")
    elif d["rejected"]:
        why = []
        for item in default["provisional"]:
            if item["spec"] == code:
                why += [f"{e['id']} ({e['reason']})" for e in item["defeated_by"]]
        reasons.append(f"Par défaut : conclusion provisoire de {_join(d['rejected'])} révisée à cause de "
                       f"{_join(dict.fromkeys(why))}.")
    else:
        reasons.append("Par défaut : aucun défaut n'a son prérequis satisfait.")
    if d["unverified"] and d["kept"]:
        reasons.append(f"Exception(s) {_join(d['unverified'])} non vérifiable(s) faute d'information.")

    if f["score"] is None:
        reasons.append(f"Logique floue : score non calculable ({_join(f['unknown'])} non renseigné).")
    else:
        strongest = sorted(f["rules"], key=lambda r: -r["strength"])[:3]
        detail = _join(f"{r['id']} → {r['then']} ({r['strength']:.2f})" for r in strongest)
        reasons.append(f"Logique floue : degré d'adéquation {number(f['score'])}/20 ; "
                       f"règles les plus actives : {detail}.")
    return {"head": head, "facts": facts, "reasons": reasons, "conclusion": f"Conclusion : {conclusion}"}


def summary(student, kb, classical, default, fuzzy):
    names = {c: s["name"] for c, s in kb["specializations"].items()}
    accessible, recommended = classical["accessible"], classical["recommended"]
    lines = []
    if not accessible:
        lines.append(f"Aucune spécialité n'est accessible à {student['full_name']} selon la logique classique : "
                     "aucune recommandation n'est formulée.")
        for code, data in classical["specializations"].items():
            gaps = _join(m["text"] for m in data["missing_access"])
            lines.append(f"{names[code]} : conditions non satisfaites : {gaps}.")
    else:
        lines.append(f"{len(accessible)} spécialité(s) accessible(s) : {_join(names[c] for c in accessible)}. "
                     + (f"Recommandée(s) : {_join(names[c] for c in recommended)}." if recommended
                        else "Aucune n'est recommandée."))
    if len(accessible) > 1:
        lines.append("Comparaison des spécialités accessibles :")
        for code in accessible:
            spec = kb["specializations"][code]
            data = classical["specializations"][code]
            margins = [m for m in data["margins"]
                       if m["margin"] is not None and m["var"] not in ("average", spec["interest"])]
            best = max(margins, key=lambda m: m["margin"])
            score = fuzzy["specializations"][code]["score"]
            lines.append(
                f"{names[code]} : intérêt {grade(student.get(spec['interest']))}, point fort "
                f"{best['label']} ({grade(best['value'])}, soit {number(best['margin'])} au-dessus du seuil), "
                f"score flou {grade(score) if score is not None else 'non calculable'}, "
                f"{'recommandée' if data['recommended'] else 'non recommandée'}.")
    return lines


def differences(kb, classical, default, fuzzy):
    """Phrase de comparaison des trois approches pour chaque spécialité."""
    rows = {}
    for code in kb["specializations"]:
        c = classical["specializations"][code]["accessible"]
        d = default["specializations"][code]["candidate"]
        score = fuzzy["specializations"][code]["score"]
        notes = []
        if c and d:
            notes.append("Logiques classique et par défaut concordent.")
        elif d:
            notes.append("Candidature par défaut alors que l'accès classique n'est pas prouvé.")
        elif c:
            rejected = default["specializations"][code]["rejected"]
            notes.append("Accès classique prouvé, mais le défaut est révisé par une exception." if rejected
                         else "Accès classique prouvé, sans défaut applicable.")
        else:
            notes.append("Ni accès classique ni candidature par défaut.")
        if score is None:
            notes.append("Le flou ne peut pas conclure : entrée inconnue.")
        elif (not c and score >= 10
              and classical["specializations"][code]["missing_access"]
              and all(m["actual"] is not None and m["gap"] is not None and 0 <= m["gap"] <= 1
                      for m in classical["specializations"][code]["missing_access"])):
            notes.append("Le score flou nuance le refus : profil proche des conditions.")
        elif c and score < 10:
            notes.append("Le score flou relativise l'accès classique.")
        rows[code] = " ".join(notes)
    return rows
