from fpdf import FPDF

from app.nlp.score import DECISION_WARNING, VERDICT_READY

VALID_PASSWORD = "Analyse1!"
JOB = {
    "title": "Développeur fullstack",
    "description": "Concevoir des interfaces et des API pour une équipe produit.",
    "experience_level": "confirme",
    "requirements": [
        {"label": "React", "kind": "obligatoire"},
        {"label": "PostgreSQL", "kind": "souhaitee"},
    ],
}


def register(client, email, role="candidat", company_name=None):
    return client.post(
        "/auth/register",
        json={
            "full_name": "Amina Benali",
            "email": email,
            "password": VALID_PASSWORD,
            "role": role,
            "company_name": company_name,
        },
    )


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def cv_pdf() -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.multi_cell(
        0,
        8,
        "Amina Benali, 29 ans, femme, nationalite francaise.\n"
        "Competences\n"
        "Python, React et PostgreSQL.\n"
        "Experience\n"
        "5 ans de developpement d'interfaces et d'API.\n"
        "Formation\n"
        "Master informatique.",
    )
    return bytes(pdf.output())


def weak_pdf() -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.multi_cell(0, 8, "Experience\nAccueil du public en librairie pendant deux saisons.\nFormation\nBac litteraire.")
    return bytes(pdf.output())


def walk_keys(value, forbidden: set[str]) -> None:
    if isinstance(value, dict):
        assert forbidden.isdisjoint(value)
        for item in value.values():
            walk_keys(item, forbidden)
    elif isinstance(value, list):
        for item in value:
            walk_keys(item, forbidden)


def scenario(client):
    company = register(client, "studio@example.com", role="entreprise", company_name="Studio Nord")
    other = register(client, "autre@example.com", role="entreprise", company_name="Atelier Sud")
    candidate = register(client, "amina@example.com")
    company_token = company.json()["access_token"]
    other_token = other.json()["access_token"]
    candidate_token = candidate.json()["access_token"]
    created = client.post("/jobs", json=JOB, headers=auth(company_token))
    return company_token, other_token, candidate_token, created.json()["id"]


def post_cv(client, path, token, payload):
    return client.post(path, headers=auth(token), data={"consent": "true"}, files={"cv": ("cv.pdf", payload, "application/pdf")})


def test_candidature_classe_et_fiche_sans_fuite(client):
    company_token, other_token, candidate_token, job_id = scenario(client)
    denied = client.post(
        f"/jobs/{job_id}/applications",
        headers=auth(candidate_token),
        data={"consent": "false"},
        files={"cv": ("cv.pdf", cv_pdf(), "application/pdf")},
    )
    assert denied.status_code == 422

    created = post_cv(client, f"/jobs/{job_id}/applications", candidate_token, cv_pdf())
    assert created.status_code == 201
    body = created.json()
    walk_keys(body, {"score", "points", "similarity", "subscores"})
    assert body["transmitted"] is True
    assert "score" in body["message"]

    again = post_cv(client, f"/jobs/{job_id}/applications", candidate_token, cv_pdf())
    assert again.status_code == 409

    hidden = client.get(f"/jobs/{job_id}/applications", headers=auth(candidate_token))
    assert hidden.status_code == 403
    foreign = client.get(f"/jobs/{job_id}/applications", headers=auth(other_token))
    assert foreign.status_code == 404

    listed = client.get(f"/jobs/{job_id}/applications", headers=auth(company_token))
    assert listed.status_code == 200
    company_body = listed.json()
    assert company_body["warning"] == DECISION_WARNING
    assert company_body["weights"]["technical"] == 0.45
    assert company_body["applications"][0]["score"] > 0
    assert company_body["applications"][0]["verdict"] == VERDICT_READY

    top = client.get(f"/jobs/{job_id}/top10", headers=auth(company_token))
    assert top.status_code == 200
    assert top.json()["applications"][0]["rank"] == 1

    detail = client.get(f"/applications/{body['id']}", headers=auth(company_token))
    assert detail.status_code == 200
    sheet = detail.json()["application"]
    excerpts = " ".join(item["excerpt"] for item in sheet["matches"] + sheet["criteria"])
    assert "Amina" not in excerpts
    assert "29" not in excerpts
    assert any(item["status_label"] == "présente" for item in sheet["matches"])
    questions = client.get(f"/applications/{body['id']}/questions", headers=auth(company_token))
    assert questions.status_code == 200
    assert all("Amina" not in item["text"] for item in questions.json())

    edited = client.put(
        f"/applications/{body['id']}/questions/{questions.json()[0]['id']}",
        headers=auth(company_token),
        json={"text": "Décrivez une API que vous avez conçue."},
    )
    assert edited.status_code == 200
    blocked = client.put(
        f"/applications/{body['id']}/questions/{questions.json()[0]['id']}",
        headers=auth(company_token),
        json={"text": "Quel est votre âge ?"},
    )
    assert blocked.status_code == 422

    second = register(client, "lina@example.com")
    assert post_cv(client, f"/jobs/{job_id}/applications", second.json()["access_token"], cv_pdf()).status_code == 201
    exported = client.get(f"/jobs/{job_id}/ranking.pdf", headers=auth(company_token))
    assert exported.status_code == 200
    assert exported.content.startswith(b"%PDF")
    assert b"Outil" in exported.content


def test_check_prive_ne_part_pas_a_l_entreprise(client):
    company_token, _other, candidate_token, job_id = scenario(client)
    checked = post_cv(client, f"/jobs/{job_id}/check", candidate_token, weak_pdf())
    assert checked.status_code == 201
    body = checked.json()
    walk_keys(body, {"score", "points", "similarity", "subscores"})
    assert body["transmitted"] is False
    assert body["verdict"]
    assert "React" in body["undetected_skills"]
    assert all("absente" not in advice for advice in body["recommendations"])
    assert any("non détectée" in advice for advice in body["recommendations"])

    listed = client.get(f"/jobs/{job_id}/applications", headers=auth(company_token))
    assert listed.json()["applications"] == []
    history = client.get("/me/history", headers=auth(candidate_token))
    assert history.status_code == 200
    walk_keys(history.json(), {"score", "points", "similarity"})
    assert history.json()["checks"][0]["transmitted"] is False


def test_questions_visibles_apres_accord_entretien(client):
    company_token, other_token, candidate_token, job_id = scenario(client)
    created = post_cv(client, f"/jobs/{job_id}/applications", candidate_token, cv_pdf())
    application_id = created.json()["id"]

    before = client.get("/me/history", headers=auth(candidate_token))
    application = before.json()["applications"][0]
    assert application["interview_granted"] is False
    assert application["questions"] == []
    blocked = client.get(f"/applications/{application_id}/preparation", headers=auth(candidate_token))
    assert blocked.status_code == 403

    foreign = client.post(f"/applications/{application_id}/interview", headers=auth(other_token))
    assert foreign.status_code == 404
    granted = client.post(f"/applications/{application_id}/interview", headers=auth(company_token))
    assert granted.status_code == 200
    assert granted.json()["interview_granted"] is True

    ready = client.get(f"/applications/{application_id}/preparation", headers=auth(candidate_token))
    assert ready.status_code == 200
    assert ready.json()
    walk_keys(ready.json(), {"score", "points", "similarity"})
    after = client.get("/me/history", headers=auth(candidate_token)).json()
    assert after["applications"][0]["interview_granted"] is True
    assert after["applications"][0]["questions"]


def test_retrait_et_suppression_du_compte(client):
    company_token, _other, candidate_token, job_id = scenario(client)
    created = post_cv(client, f"/jobs/{job_id}/applications", candidate_token, cv_pdf())
    application_id = created.json()["id"]
    removed = client.delete(f"/applications/{application_id}", headers=auth(candidate_token))
    assert removed.status_code == 204
    missing = client.get(f"/applications/{application_id}", headers=auth(company_token))
    assert missing.status_code == 404

    again = post_cv(client, f"/jobs/{job_id}/applications", candidate_token, cv_pdf())
    assert again.status_code == 201
    deleted = client.delete("/me", headers=auth(candidate_token))
    assert deleted.status_code == 204
    login = client.post("/auth/login", json={"email": "amina@example.com", "password": VALID_PASSWORD})
    assert login.status_code == 401
    company_list = client.get(f"/jobs/{job_id}/applications", headers=auth(company_token))
    assert company_list.json()["applications"] == []
