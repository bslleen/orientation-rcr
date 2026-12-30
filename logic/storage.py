"""Persistance JSON : écriture atomique, verrou, validation et identifiants uniques."""
import json
import math
import os
import tempfile
import threading
import uuid
from datetime import datetime
from pathlib import Path


class StorageError(Exception):
    pass


def validate_student(data, attributes):
    """Valide les champs d'un formulaire. Retourne (étudiant_propre, erreurs)."""
    errors, clean = {}, {}
    name = " ".join(str(data.get("full_name", "")).split())
    if not 3 <= len(name) <= 80 or not any(ch.isalpha() for ch in name):
        errors["full_name"] = "Le nom complet doit contenir entre 3 et 80 caractères."
    clean["full_name"] = name
    for key, meta in attributes.items():
        if key != "average" and data.get(f"unknown_{key}"):
            clean[key] = None
            continue
        raw = str(data.get(key, "")).strip().replace(",", ".")
        if not raw:
            errors[key] = f"{meta['label']} : valeur obligatoire."
            continue
        try:
            value = float(raw)
        except ValueError:
            errors[key] = f"{meta['label']} : « {raw} » n'est pas un nombre."
            continue
        if not math.isfinite(value) or not 0 <= value <= 20:
            errors[key] = f"{meta['label']} : la valeur doit être comprise entre 0 et 20."
            continue
        if abs(value * 100 - round(value * 100)) > 1e-6:
            errors[key] = f"{meta['label']} : deux décimales au maximum."
            continue
        clean[key] = round(value, 2)
    return clean, errors


class Storage:
    def __init__(self, data_dir):
        self.dir = Path(data_dir)
        self.lock = threading.RLock()

    def _read(self, name, default=None):
        path = self.dir / name
        if not path.exists():
            if default is None:
                raise StorageError(f"Fichier manquant : {path}")
            return default
        try:
            with open(path, encoding="utf-8-sig") as handle:
                return json.load(handle)
        except (OSError, ValueError) as error:
            raise StorageError(f"Impossible de lire {name} : {error}") from error

    def _write(self, name, content):
        """Écrit dans un fichier temporaire puis remplace l'original en une opération."""
        self.dir.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(dir=self.dir, suffix=".tmp")
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(content, handle, ensure_ascii=False, indent=2, allow_nan=False)
            os.replace(temporary, self.dir / name)
        except OSError as error:
            raise StorageError(f"Impossible d'écrire {name} : {error}") from error
        finally:
            if os.path.exists(temporary):
                os.remove(temporary)

    def knowledge_base(self):
        return self._read("rules.json")

    # ----- Étudiants -----
    def students(self):
        return self._read("students.json", {"next_id": 1, "students": []})["students"]

    def get_student(self, student_id):
        return next((s for s in self.students() if s["id"] == student_id), None)

    def add_student(self, fields):
        with self.lock:
            data = self._read("students.json", {"next_id": 1, "students": []})
            used = {s["id"] for s in data["students"]}
            number = data.get("next_id", 1)
            while f"STU-{number:03d}" in used:
                number += 1
            student = {"id": f"STU-{number:03d}", **fields}
            data["students"].append(student)
            data["next_id"] = number + 1          # un identifiant supprimé n'est jamais réutilisé
            self._write("students.json", data)
            return student

    def update_student(self, student_id, fields):
        with self.lock:
            data = self._read("students.json")
            for index, student in enumerate(data["students"]):
                if student["id"] == student_id:
                    data["students"][index] = {"id": student_id, **fields}
                    self._write("students.json", data)
                    return data["students"][index]
            return None

    def delete_student(self, student_id):
        with self.lock:
            data = self._read("students.json")
            remaining = [s for s in data["students"] if s["id"] != student_id]
            if len(remaining) == len(data["students"]):
                return False
            data["students"] = remaining
            self._write("students.json", data)
            return True

    # ----- Analyses -----
    def analyses(self):
        return self._read("analyses.json", [])

    def get_analysis(self, analysis_id):
        return next((a for a in self.analyses() if a["id"] == analysis_id), None)

    def add_analysis(self, student, results):
        with self.lock:
            history = self.analyses()
            record = {
                "id": f"AN-{uuid.uuid4().hex[:10]}",
                "date": datetime.now().isoformat(timespec="seconds"),
                "student": dict(student),
                "results": results,
            }
            history.append(record)
            self._write("analyses.json", history)
            return record
