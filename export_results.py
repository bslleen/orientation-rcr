"""Exporte les résultats vérifiables de tous les profils : python export_results.py"""
import csv
from pathlib import Path

from logic.engine import run_analysis
from logic.storage import Storage

ROOT = Path(__file__).parent
store = Storage(ROOT / "data")
kb = store.knowledge_base()
(ROOT / "resultats").mkdir(exist_ok=True)


def names(codes):
    return " ".join(kb["specializations"][c]["short"] for c in codes) or "-"


with open(ROOT / "resultats" / "resultats.csv", "w", newline="", encoding="utf-8-sig") as handle:
    writer = csv.writer(handle, delimiter=";")
    writer.writerow(["ID", "Nom", "Règles classiques", "Accessibles", "Recommandées", "Candidatures par défaut",
                     "Révisées", "Exceptions", "Score IA /20", "Score GL /20", "Score Cyber /20"])
    for student in store.students():
        r = run_analysis(student, kb)
        writer.writerow([
            student["id"], student["full_name"],
            " ".join(a["id"] for a in r["classical"]["activated_rules"]) or "-",
            names(r["classical"]["accessible"]), names(r["classical"]["recommended"]),
            names(r["default"]["extension"]), names(r["default"]["revised"]),
            " ".join(sorted({e["id"] for e in r["default"]["exceptions"]})) or "-",
            *[r["fuzzy"]["specializations"][c]["score"] for c in kb["specializations"]],
        ])
print("Résultats écrits dans resultats/resultats.csv")
