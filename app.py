"""Système Intelligent d'Orientation Universitaire - application Flask."""
import secrets
from collections import Counter
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from logic import classical_logic, default_reasoning, fuzzy_logic
from logic.common import SYMBOLS, condition_text, grade, number
from logic.engine import run_analysis
from logic.storage import Storage, StorageError, validate_student
from plain import explain, level
from wording import accord, plural


def chart(kind, labels, datasets, **options):
    return {"type": kind, "data": {"labels": labels, "datasets": datasets}, "options": options}


def create_app(data_dir=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = secrets.token_hex(32)
    storage = Storage(data_dir or Path(__file__).parent / "data")
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 86400
    app.jinja_env.filters.update(grade=grade, num=number, accord=accord)
    app.jinja_env.globals.update(plural=plural)

    # ---------- Sécurité et contexte ----------
    @app.before_request
    def csrf_protect():
        if request.method == "POST":
            token = session.get("csrf")
            if not token or not secrets.compare_digest(token, request.form.get("csrf", "")):
                abort(400, "Session expirée : rechargez la page puis réessayez.")

    @app.context_processor
    def globals_():
        session.setdefault("csrf", secrets.token_hex(16))
        kb = storage.knowledge_base()
        return {"kb": kb, "specs": kb["specializations"], "csrf_token": session["csrf"],
                "condition_text": lambda c: condition_text(c, kb), "SYMBOLS": SYMBOLS,
                "fuzzy_level": lambda score: level(score, kb)}

    def student_or_404(student_id):
        return storage.get_student(student_id) or abort(404)

    def latest_by_student():
        """Dernière analyse de chaque étudiant existant, seulement si le profil n'a pas changé."""
        current = {s["id"]: s for s in storage.students()}
        latest = {}
        for record in storage.analyses():
            latest[record["student"]["id"]] = record
        return {i: r for i, r in latest.items() if current.get(i) == r["student"]}

    # ---------- Tableau de bord ----------
    @app.route("/")
    def dashboard():
        kb = storage.knowledge_base()
        specs = kb["specializations"]
        students, analyses = storage.students(), storage.analyses()
        latest = list(latest_by_student().values())
        names = [s["name"] for s in specs.values()]
        colors = [s["color"] for s in specs.values()]

        def count(getter):
            counter = Counter(code for r in latest for code in getter(r["results"]))
            return [counter[c] for c in specs]

        recommended = count(lambda r: r["classical"]["recommended"])
        accessible = count(lambda r: r["classical"]["accessible"])
        by_default = count(lambda r: r["default"]["extension"])
        nothing = sum(not r["results"]["classical"]["recommended"] for r in latest)
        averages = []
        for code in specs:
            scores = [r["results"]["fuzzy"]["specializations"][code]["score"] for r in latest]
            scores = [s for s in scores if s is not None]
            averages.append(round(sum(scores) / len(scores), 2) if scores else 0)
        charts = {
            "distribution": chart("doughnut", names + ["Aucune recommandation"],
                                  [{"data": recommended + [nothing], "backgroundColor": colors + ["#cbd5e1"]}]),
            "approaches": chart("bar", names, [
                {"label": "Accessibles (classique)", "data": accessible, "backgroundColor": "#0f2a52"},
                {"label": "Recommandées (classique)", "data": recommended, "backgroundColor": "#2f6bff"},
                {"label": "Candidatures (défaut)", "data": by_default, "backgroundColor": "#9cc2ff"}]),
            "fuzzy": chart("bar", names, [{"label": "Score flou moyen /20", "data": averages,
                                           "backgroundColor": colors}],
                           indexAxis="y", scales={"x": {"min": 0, "max": 20}}),
        }
        return render_template(
            "dashboard.html", charts=charts, total_students=len(students), total_analyses=len(analyses),
            total_accessible=sum(accessible), analysed=len(latest),
            no_access=sum(not r["results"]["classical"]["accessible"] for r in latest),
            recent=list(reversed(analyses))[:8])

    # ---------- Gestion des étudiants ----------
    @app.route("/students")
    def students():
        kb = storage.knowledge_base()
        query = request.args.get("q", "").strip()
        access = request.args.get("access", "")
        level = request.args.get("level", "")
        rows = []
        for student in storage.students():
            accessible = classical_logic.analyze(student, kb)["accessible"]
            if query and query.casefold() not in f"{student['full_name']} {student['id']}".casefold():
                continue
            if access == "none" and accessible:
                continue
            if access == "multi" and len(accessible) < 2:
                continue
            if access in kb["specializations"] and access not in accessible:
                continue
            average = student["average"]
            if level == "good" and average < 14:
                continue
            if level == "mid" and not 10 <= average < 14:
                continue
            if level == "low" and average >= 10:
                continue
            rows.append((student, accessible))
        return render_template("students.html", rows=rows, q=query, access=access, level=level,
                               total=len(storage.students()))

    @app.route("/students/add", methods=["GET", "POST"])
    @app.route("/students/<student_id>/edit", methods=["GET", "POST"])
    def student_form(student_id=None):
        kb = storage.knowledge_base()
        student = student_or_404(student_id) if student_id else None
        values, errors = {}, {}
        if request.method == "POST":
            values = request.form.to_dict()
            fields, errors = validate_student(values, kb["attributes"])
            if not errors:
                saved = (storage.update_student(student_id, fields) if student_id
                         else storage.add_student(fields))
                if saved is None:
                    abort(404)
                flash(f"{saved['full_name']} ({saved['id']}) enregistré avec succès.", "success")
                return redirect(url_for("student_details", student_id=saved["id"]))
        elif student:
            for key, value in student.items():
                if value is None:
                    values[f"unknown_{key}"] = "1"
                else:
                    values[key] = number(value) if isinstance(value, (int, float)) else value
        return render_template("add_student.html", student=student, values=values, errors=errors), (
            422 if errors else 200)

    @app.route("/students/<student_id>")
    def student_details(student_id):
        kb = storage.knowledge_base()
        student = student_or_404(student_id)
        keys = [k for k in kb["attributes"] if k != "average"]
        radar = chart("radar", [kb["attributes"][k]["label"] for k in keys],
                      [{"label": student["full_name"], "data": [student[k] for k in keys],
                        "borderColor": "#2f6bff", "backgroundColor": "rgba(47,107,255,.18)"}],
                      scales={"r": {"min": 0, "max": 20}})
        history = [a for a in reversed(storage.analyses()) if a["student"]["id"] == student_id]
        return render_template("student_details.html", student=student, radar=radar, history=history)

    @app.post("/students/<student_id>/delete")
    def delete_student(student_id):
        if not storage.delete_student(student_id):
            abort(404)
        flash(f"Étudiant {student_id} supprimé. Ses analyses restent dans l'historique.", "success")
        return redirect(url_for("students"))

    # ---------- Analyse ----------
    @app.route("/analysis")
    def analysis():
        return render_template("analysis.html", students=storage.students(),
                               selected=request.args.get("student", ""),
                               history=list(reversed(storage.analyses()))[:30])

    @app.post("/analysis/run")
    def run():
        student = student_or_404(request.form.get("student_id", ""))
        record = storage.add_analysis(student, run_analysis(student, storage.knowledge_base()))
        if request.form.get("next") == "comparison":
            return redirect(url_for("comparison", student=student["id"]))
        return redirect(url_for("results", analysis_id=record["id"]))

    @app.post("/analysis/run-all")
    def run_all():
        kb = storage.knowledge_base()
        everyone = storage.students()
        for student in everyone:
            storage.add_analysis(student, run_analysis(student, kb))
        count = len(everyone)
        flash(f"{count} {plural(count, 'analyse exécutée et enregistrée', 'analyses exécutées et enregistrées')}.", "success")
        return redirect(url_for("dashboard"))

    @app.route("/results/<analysis_id>")
    def results(analysis_id):
        kb = storage.knowledge_base()
        record = storage.get_analysis(analysis_id) or abort(404)
        data = record["results"]
        specs = kb["specializations"]
        margin_charts, curve_charts = {}, {}
        for code, spec in specs.items():
            margins = [m for m in data["classical"]["specializations"][code]["margins"] if m["margin"] is not None]
            margin_charts[code] = chart(
                "bar", [m["label"] for m in margins],
                [{"label": "Écart au seuil (points /20)", "data": [m["margin"] for m in margins],
                  "backgroundColor": ["#12a594" if m["margin"] >= 0 else "#e5484d" for m in margins]}],
                indexAxis="y", plugins={"legend": {"display": False}},
                scales={"x": {"suggestedMin": -8, "suggestedMax": 8}})
            curve = data["fuzzy"]["specializations"][code]["curve"]
            if curve:
                curve_charts[code] = chart(
                    "line", [], [{"label": "μ agrégé", "data": [{"x": x, "y": y} for x, y in curve],
                                  "borderColor": spec["color"], "backgroundColor": spec["color"] + "33",
                                  "fill": True, "pointRadius": 0}],
                    scales={"x": {"type": "linear", "min": 0, "max": 20}, "y": {"min": 0, "max": 1}})

        # Simulation d'une nouvelle information (non enregistrée) : montre la non-monotonie.
        simulation = None
        variable, raw = request.args.get("sim_var", ""), request.args.get("sim_value", "")
        if variable in kb["attributes"] and raw:
            probe = {**{k: str(v) for k, v in record["student"].items() if v is not None},
                     variable: raw}
            probe.update({f"unknown_{k}": "1" for k, v in record["student"].items()
                          if v is None and k != variable})
            fields, errors = validate_student(probe, kb["attributes"])
            if errors:
                simulation = {"error": " ".join(errors.values())}
            else:
                after = default_reasoning.analyze({"id": record["student"]["id"], **fields}, kb)
                simulation = {"label": kb["attributes"][variable]["label"], "value": fields[variable],
                              "old": record["student"][variable], "after": after}
        current = storage.get_student(record["student"]["id"])
        return render_template("results.html", plain=explain(record["student"], data, kb), record=record, student=record["student"], r=data,
                               margin_charts=margin_charts, curve_charts=curve_charts,
                               simulation=simulation, sim_var=variable, sim_value=raw,
                               stale=current != record["student"], exists=current is not None)

    # ---------- Comparaison ----------
    @app.route("/comparison")
    def comparison():
        kb = storage.knowledge_base()
        everyone = storage.students()
        selected = request.args.get("student") or (everyone[0]["id"] if everyone else "")
        student = storage.get_student(selected)
        record = latest_by_student().get(selected)
        charts = None
        if record:
            data = record["results"]
            names = [s["name"] for s in kb["specializations"].values()]
            codes = list(kb["specializations"])
            charts = {
                "binary": chart("bar", names, [
                    {"label": "Accessible (classique)", "backgroundColor": "#0f2a52",
                     "data": [int(c in data["classical"]["accessible"]) for c in codes]},
                    {"label": "Recommandée (classique)", "backgroundColor": "#2f6bff",
                     "data": [int(c in data["classical"]["recommended"]) for c in codes]},
                    {"label": "Candidate (défaut)", "backgroundColor": "#9cc2ff",
                     "data": [int(c in data["default"]["extension"]) for c in codes]}],
                    scales={"y": {"min": 0, "max": 1, "ticks": {"stepSize": 1}}}),
                "fuzzy": chart("bar", names, [
                    {"label": "Score flou /20", "backgroundColor": [s["color"] for s in kb["specializations"].values()],
                     "data": [data["fuzzy"]["specializations"][c]["score"] for c in codes]}],
                    scales={"y": {"min": 0, "max": 20}}),
            }
        return render_template("comparison.html", students=everyone, student=student, record=record,
                               charts=charts, selected=selected)

    # ---------- Base de règles ----------
    @app.route("/rules")
    def rules():
        kb = storage.knowledge_base()

        def sets_chart(sets):
            colors = ["#e5484d", "#f5a524", "#12a594", "#2f6bff", "#8b5cf6"]
            datasets = []
            for (name, s), color in zip(sets.items(), colors):
                p = s["points"]
                if s["type"] == "triangle":
                    pts = [(0, 0), (p[0], 0), (p[1], 1), (p[2], 0), (20, 0)]
                else:
                    pts = [(0, 0), (p[0], 0), (p[1], 1), (p[2], 1), (p[3], 0), (20, 0)]
                # Points confondus aux bornes : on les retire pour tracer les épaules.
                if p[0] == p[1] == 0:
                    pts = pts[2:]
                if p[-1] == 20 and p[-2] == 20:
                    pts = pts[:-2]
                datasets.append({"label": s["label"], "data": [{"x": x, "y": y} for x, y in pts],
                                 "borderColor": color, "tension": 0})
            return chart("line", [], datasets, scales={"x": {"type": "linear", "min": 0, "max": 20},
                                                       "y": {"min": 0, "max": 1.05}})

        return render_template(
            "rules.html", formulas={r["id"]: classical_logic.rule_formula(r, kb) for r in kb["classical_rules"]},
            default_formulas={d["id"]: default_reasoning.formula(d, kb) for d in kb["default_rules"]},
            fuzzy_text=lambda node: fuzzy_logic.expression_text(node, kb),
            input_chart=sets_chart(kb["fuzzy"]["input_sets"]),
            output_chart=sets_chart(kb["fuzzy"]["output_sets"]))

    # ---------- Erreurs ----------
    @app.errorhandler(400)
    @app.errorhandler(404)
    def http_error(error):
        message = "Page ou ressource introuvable." if error.code == 404 else error.description
        return render_template("error.html", code=error.code, message=message), error.code

    @app.errorhandler(StorageError)
    def storage_error(error):
        # Page autonome : la base de règles elle-même peut être illisible.
        from markupsafe import escape
        return f"<h1>Erreur de données JSON</h1><p>{escape(error)}</p>", 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
