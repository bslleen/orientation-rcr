"""Tests du système. Lancer : python -m pytest -q"""
import re
import shutil
from pathlib import Path

import pytest

from app import create_app
from logic.engine import run_analysis
from logic.fuzzy_logic import membership
from logic.storage import Storage, validate_student
from plain import difference, explain, level, score_sentence
from wording import accord

DATA = Path(__file__).resolve().parents[1] / "data"
STORE = Storage(DATA)
KB = STORE.knowledge_base()


def profile(**changes):
    base = {k: 10 for k in KB["attributes"]}
    return {"id": "TEST", "full_name": "Profil Test", **base, **changes}


def result(student_id):
    student = STORE.get_student(student_id)
    if student is None:
        pytest.skip(f"{student_id} supprimé de la base")
    return run_analysis(student, KB)


def test_fifteen_unique_profiles():
    students = STORE.students()
    assert len(students) >= 15
    assert len({s["id"] for s in students}) == len(students)


@pytest.mark.parametrize("student_id,accessible", [
    ("STU-001", ["AI", "SE", "CS"]), ("STU-002", ["AI"]), ("STU-003", ["SE"]), ("STU-004", ["CS"]),
    ("STU-005", []), ("STU-006", []), ("STU-009", ["AI", "SE"]), ("STU-010", ["SE", "CS"]),
])
def test_access(student_id, accessible):
    assert result(student_id)["classical"]["accessible"] == accessible


def test_accessible_is_not_recommended():
    classical = result("STU-007")["classical"]
    assert classical["accessible"] == ["AI"] and classical["recommended"] == []


def test_recommended_implies_accessible():
    for student in STORE.students():
        classical = run_analysis(student, KB)["classical"]
        assert set(classical["recommended"]) <= set(classical["accessible"])


def test_forward_chaining_cycles():
    fired = {r["id"]: r["cycle"] for r in result("STU-002")["classical"]["activated_rules"]}
    assert fired["R1"] < fired["R2"] < fired["R3"]


def test_thresholds_are_inclusive():
    exact = profile(average=12, mathematics=14, statistics=12, algorithmic=13)
    assert "AI" in run_analysis(exact, KB)["classical"]["accessible"]
    assert "AI" not in run_analysis({**exact, "mathematics": 13.99}, KB)["classical"]["accessible"]


def test_default_is_revised_by_exception():
    default = result("STU-007")["default"]
    assert {p["default"] for p in default["provisional"] if p["spec"] == "AI"} == {"D1", "D4"}
    assert all(p["status"] == "rejetée" for p in default["provisional"])
    assert "AI" not in default["extension"]


def test_new_information_retracts_conclusion():
    """Non-monotonie : ajouter des faits retire une conclusion."""
    unknown = profile(average=12, interest_cs=17, networking=None, operating_systems=None)
    assert "CS" in run_analysis(unknown, KB)["default"]["extension"]
    known = {**unknown, "networking": 6, "operating_systems": 7}
    assert "CS" not in run_analysis(known, KB)["default"]["extension"]


def test_unknown_values():
    analysis = run_analysis(profile(networking=None), KB)
    assert analysis["fuzzy"]["specializations"]["CS"]["score"] is None
    assert "CS" not in analysis["classical"]["accessible"]


@pytest.mark.parametrize("x,expected", [(0, (1, 0, 0)), (8.5, (0.375, 0.375, 0)), (11, (0, 1, 0)), (20, (0, 0, 1))])
def test_membership(x, expected):
    sets = KB["fuzzy"]["input_sets"]
    assert tuple(membership(x, sets[n]) for n in ("low", "medium", "high")) == pytest.approx(expected)


def test_fuzzy_complete_and_bounded():
    """Aucune zone de l'espace d'entrée ne reste sans règle."""
    values = [0, 6, 8, 10, 11, 13.5, 16, 20]
    for a in values:
        for b in values:
            for c in values:
                student = profile(mathematics=a, networking=a, programming=b, software_design=b,
                                  algorithmic=b, operating_systems=b, statistics=c,
                                  interest_ai=c, interest_se=c, interest_cs=c)
                for data in run_analysis(student, KB)["fuzzy"]["specializations"].values():
                    assert data["score"] is not None and 0 <= data["score"] <= 20


def test_rankings_differ():
    firsts = {result(i)["fuzzy"]["ranking"][0]["spec"] for i in ("STU-002", "STU-003", "STU-004")}
    assert firsts == {"AI", "SE", "CS"}


def test_all_twenty_scores():
    student = profile(**{key: 20 for key in KB["attributes"]})
    scores = run_analysis(student, KB)["fuzzy"]["specializations"]
    for data in scores.values():
        assert data["score"] == pytest.approx(18.15, abs=0.01)


def test_lower_statistics_does_not_raise_perfect_ai_score():
    student = profile(**{key: 20 for key in KB["attributes"]})
    before = run_analysis(student, KB)["fuzzy"]["specializations"]["AI"]["score"]
    after = run_analysis({**student, "statistics": 10}, KB)["fuzzy"]["specializations"]["AI"]["score"]
    assert after <= before


@pytest.mark.parametrize("mathematics,expected", [(13, True), (12.99, False), (None, False)])
def test_close_profile_requires_every_gap_known_and_within_one(mathematics, expected):
    student = profile(average=12, mathematics=mathematics, algorithmic=13,
                      statistics=12, programming=12, interest_ai=16)
    analysis = run_analysis(student, KB)
    # Supply an available fuzzy score so the unknown-condition guard is tested independently.
    from logic.explanation import differences
    analysis["fuzzy"]["specializations"]["AI"]["score"] = 12
    comparison = differences(KB, analysis["classical"], analysis["default"], analysis["fuzzy"])
    assert ("profil proche des conditions" in comparison["AI"]) is expected
    assert "profil proche des conditions" not in result("STU-005")["comparison"]["AI"]


@pytest.mark.parametrize("exception,code,defaults,changes", [
    ("E3", "SE", {"D2", "D5"}, dict(programming=15, software_design=14, interest_se=16, algorithmic=8)),
    ("E6", "CS", {"D3"}, dict(networking=15, operating_systems=14, interest_cs=7)),
    ("E8", "AI", {"D4"}, dict(mathematics=7, interest_ai=16)),
])
def test_exception_retracts_candidate(exception, code, defaults, changes):
    default = run_analysis(profile(**changes), KB)["default"]
    affected = [p for p in default["provisional"] if p["default"] in defaults]
    assert {p["default"] for p in affected} == defaults
    assert all(p["status"] == "rejetée" and exception in {e["id"] for e in p["defeated_by"]}
               for p in affected)
    assert code not in default["extension"]


@pytest.mark.parametrize("raw", ["-1", "20.5", "abc", "", "nan", "inf", "12.555"])
def test_invalid_grade_rejected(raw):
    form = {k: "10" for k in KB["attributes"]} | {"full_name": "Nom Valide", "mathematics": raw}
    assert "mathematics" in validate_student(form, KB["attributes"])[1]


def test_decimal_comma_accepted():
    form = {k: "12,5" for k in KB["attributes"]} | {"full_name": "Nom Valide"}
    clean, errors = validate_student(form, KB["attributes"])
    assert not errors and clean["average"] == 12.5


@pytest.fixture
def client(tmp_path):
    for name in ("students.json", "rules.json"):
        shutil.copy(DATA / name, tmp_path / name)
    app = create_app(tmp_path)
    web = app.test_client()
    page = web.get("/analysis").get_data(as_text=True)
    web.token = re.search(r'name="csrf" value="(\w+)"', page).group(1)
    web.store = Storage(tmp_path)
    return web


def test_full_workflow_persists(client):
    form = {k: "15" for k in KB["attributes"]} | {"full_name": "Nouvel Étudiant", "csrf": client.token}
    response = client.post("/students/add", data=form)
    student_id = response.headers["Location"].rsplit("/", 1)[1]
    assert client.store.get_student(student_id)["mathematics"] == 15
    client.post(f"/students/{student_id}/edit", data=form | {"mathematics": "9"})
    assert client.store.get_student(student_id)["mathematics"] == 9
    response = client.post("/analysis/run", data={"student_id": student_id, "csrf": client.token})
    assert client.get(response.headers["Location"]).status_code == 200
    assert len(client.store.analyses()) == 1
    client.post(f"/students/{student_id}/delete", data={"csrf": client.token})
    assert client.store.get_student(student_id) is None
    assert client.store.add_student({"full_name": "Suivant"})["id"] != student_id


def test_invalid_form_not_saved(client):
    before = len(client.store.students())
    form = {k: "25" for k in KB["attributes"]} | {"full_name": "X Y Z", "csrf": client.token}
    assert client.post("/students/add", data=form).status_code == 422
    assert len(client.store.students()) == before


def test_all_pages_and_results(client):
    client.post("/analysis/run-all", data={"csrf": client.token})
    for url in ["/", "/students", "/students?q=amina&access=multi", "/students/add", "/analysis",
                "/comparison?student=STU-007", "/rules"]:
        assert client.get(url).status_code == 200, url
    for record in client.store.analyses():
        assert client.get(f"/results/{record['id']}?sim_var=programming&sim_value=5").status_code == 200
    assert client.get("/results/inconnu").status_code == 404


def test_post_without_token_refused(client):
    assert client.post("/students/STU-001/delete").status_code == 400


@pytest.mark.parametrize("saved,shown", [
    ("1 spécialité(s) accessible(s) : Génie Logiciel. Recommandée(s) : Génie Logiciel.",
     "1 spécialité accessible : Génie Logiciel. Recommandée : Génie Logiciel."),
    ("2 spécialité(s) accessible(s) : A et B. Recommandée(s) : A et B.",
     "2 spécialités accessibles : A et B. Recommandées : A et B."),
    ("il manque 0.25 point(s).", "il manque 0.25 point."),
    ("il manque 1.5 point(s).", "il manque 1.5 point."),
    ("il manque 6 point(s).", "il manque 6 points."),
    ("Exception(s) E5 non vérifiable(s) faute d'information.", "Exception E5 non vérifiable faute d'information."),
    ("Par défaut : D1 et D2 rejeté(s) par exception, mais D4 reste valide.",
     "Par défaut : D1 et D2 rejetés par exception, mais D4 reste valide."),
    ("score non calculable (Réseaux et Systèmes non renseigné).",
     "score non calculable (valeurs non renseignées : Réseaux et Systèmes)."),
])
def test_french_agreement(saved, shown):
    assert accord(saved).replace("\u00a0", " ") == shown


def test_no_optional_plural_on_pages(client):
    client.post("/analysis/run-all", data={"csrf": client.token})
    pages = ["/", "/students", "/students?q=STU-007", "/analysis", "/comparison?student=STU-007", "/rules"]
    pages += [f"/results/{record['id']}" for record in client.store.analyses()]
    for url in pages:
        assert not re.search(r"\w\((s|e|es)\)", client.get(url).get_data(as_text=True)), url


@pytest.mark.parametrize("score,word", [
    (3.75, "très faible"), (6, "faible"), (10, "moyenne"), (11.62, "moyenne"), (13.28, "élevée"), (18.15, "très élevée"), (None, None)])
def test_level_is_strongest_output_set(score, word):
    assert level(score, KB) == word


def plain(student_id):
    student = STORE.get_student(student_id)
    return explain(student, run_analysis(student, KB), KB)


def test_plain_sentences_follow_the_analysis():
    ai = plain("STU-007")["AI"]
    assert "programmation, mais la candidature par défaut est retirée" in ai["difference"]
    assert "baisse à cause de la programmation (6/20)" in ai["score"] and "mathématiques (18.5/20)" in ai["score"]
    cyber = plain("STU-012")["CS"]
    assert "moyenne académique (10.5/20, il faut au moins 11/20)" in cyber["difference"]
    assert "très élevée" in cyber["difference"]
    # Le même étudiant sans la faiblesse : la phrase change avec les faits.
    student = {**STORE.get_student("STU-007"), "programming": 13}
    changed = explain(student, run_analysis(student, KB), KB)["AI"]
    assert changed["difference"] is None and "baisse" not in changed["score"]


def test_difference_only_when_answers_differ():
    for student in STORE.students():
        results = run_analysis(student, KB)
        before = repr(results)
        for code in KB["specializations"]:
            access = results["classical"]["specializations"][code]["accessible"]
            candidate = results["default"]["specializations"][code]["candidate"]
            sentence = difference(student, results, code, KB)
            if access != candidate:
                assert sentence
            score = results["fuzzy"]["specializations"][code]["score"]
            assert (score_sentence(student, results["fuzzy"]["specializations"][code], code, KB) is None) == (score is None)
        assert repr(results) == before
