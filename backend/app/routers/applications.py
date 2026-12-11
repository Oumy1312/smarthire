"""Candidatures, test privé, classement, questions et suppression des données."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import get_current_user, require_role
from app.models import Application, CompatibilityCheck, InterviewQuestion, JobPost, User, now_utc
from app.nlp.embed import embedder_name, get_embedder
from app.nlp.ingest import IngestError, extract_pdf_text
from app.nlp.pipeline import analyze
from app.nlp.questions import question_is_allowed
from app.nlp.score import DECISION_WARNING, SCORE_THRESHOLD, WEIGHTS
from app.schemas import (
    ApplicationDetail,
    ApplicationDetailOut,
    ApplicationSummary,
    CandidateApplicationOut,
    CheckOut,
    CompanyListOut,
    HistoryApplication,
    HistoryCheck,
    HistoryJob,
    HistoryOut,
    InterviewGrantOut,
    MatchOut,
    QuestionIn,
    QuestionOut,
)
from app.services.ranking_pdf import ranking_pdf
from app.services.records import (
    delete_account,
    effective_of,
    match_payload,
    remove_application,
    save_pdf,
    store_application,
    store_check,
    store_document,
    subscores_of,
    unlink_all,
)

router = APIRouter(tags=["applications"])
MAX_PDF = 5 * 1024 * 1024
CANDIDATE_MESSAGE = "Votre candidature a été transmise. Aucun score ne vous est communiqué."
CHECK_MESSAGE = "Ce résultat reste chez vous. Il n'est pas envoyé à l'entreprise."


def fail(status: int, message: str) -> None:
    raise HTTPException(status_code=status, detail={"message": message, "criteria": []})


def open_job(db: Session, job_id: int) -> JobPost:
    job = db.scalar(
        select(JobPost)
        .where(JobPost.id == job_id)
        .options(selectinload(JobPost.requirements), selectinload(JobPost.company))
    )
    if job is None or job.status != "ouvert":
        fail(404, "Ce poste n'est pas ouvert.")
    return job


def owned_job(db: Session, user: User, job_id: int) -> JobPost:
    if user.company is None:
        fail(404, "Ce poste est introuvable.")
    job = db.scalar(
        select(JobPost)
        .where(JobPost.id == job_id, JobPost.company_id == user.company.id)
        .options(
            selectinload(JobPost.requirements),
            selectinload(JobPost.company),
            selectinload(JobPost.applications).selectinload(Application.candidate),
        )
    )
    if job is None:
        fail(404, "Ce poste est introuvable.")
    return job


async def read_pdf(upload: UploadFile) -> tuple[str, bytes]:
    filename = (upload.filename or "cv.pdf").replace("\\", "/").split("/")[-1]
    payload = await upload.read()
    if not filename.lower().endswith(".pdf"):
        fail(422, "Déposez un fichier PDF.")
    if not payload or len(payload) > MAX_PDF:
        fail(422, "Le PDF doit faire entre 1 octet et 5 Mo.")
    return filename, payload


def accepted_consent(consent: str) -> bool:
    return consent.strip().lower() in {"true", "1", "oui", "yes"}


def run_analysis(user: User, job: JobPost, payload: bytes):
    try:
        text = extract_pdf_text(payload)
    except IngestError as error:
        fail(422, str(error))
    return analyze(
        text,
        requirements=[(item.label, item.kind) for item in job.requirements],
        experience_level=job.experience_level,
        description=job.description,
        full_name=user.full_name,
        embedder=get_embedder(),
    ), text


@router.post("/jobs/{job_id}/applications", response_model=CandidateApplicationOut, status_code=201)
async def apply(
    job_id: int,
    consent: str = Form(""),
    cv: UploadFile = File(...),
    user: User = Depends(require_role("candidat")),
    db: Session = Depends(get_db),
):
    if not accepted_consent(consent):
        fail(422, "Le consentement à l'analyse automatisée est requis.")
    job = open_job(db, job_id)
    existing = db.scalar(
        select(Application.id).where(Application.job_id == job.id, Application.candidate_id == user.id)
    )
    if existing:
        fail(409, "Vous avez déjà postulé à ce poste. Vous pouvez retirer votre candidature.")
    filename, payload = await read_pdf(cv)
    analysis, text = run_analysis(user, job, payload)
    path = save_pdf(user.id, payload)
    document = store_document(db, user, filename, path, text, analysis)
    application = store_application(db, job, user, document, analysis)
    db.commit()
    return CandidateApplicationOut(
        id=application.id,
        job_title=job.title,
        company_name=job.company.name,
        created_at=application.created_at,
        message=CANDIDATE_MESSAGE,
    )


@router.post("/jobs/{job_id}/check", response_model=CheckOut, status_code=201)
async def check_compatibility(
    job_id: int,
    consent: str = Form(""),
    cv: UploadFile = File(...),
    user: User = Depends(require_role("candidat")),
    db: Session = Depends(get_db),
):
    if not accepted_consent(consent):
        fail(422, "Le consentement à l'analyse automatisée est requis.")
    job = open_job(db, job_id)
    filename, payload = await read_pdf(cv)
    analysis, text = run_analysis(user, job, payload)
    path = save_pdf(user.id, payload)
    document = store_document(db, user, filename, path, text, analysis)
    check = store_check(db, job, user, document, analysis)
    db.commit()
    db.refresh(check)
    return _check_out(db, check)


@router.get("/jobs/{job_id}/applications", response_model=CompanyListOut)
def list_applications(
    job_id: int,
    user: User = Depends(require_role("entreprise")),
    db: Session = Depends(get_db),
):
    job = owned_job(db, user, job_id)
    return _company_list(job.applications)


@router.get("/jobs/{job_id}/top10", response_model=CompanyListOut)
def top10(
    job_id: int,
    user: User = Depends(require_role("entreprise")),
    db: Session = Depends(get_db),
):
    job = owned_job(db, user, job_id)
    return _company_list(job.applications, limit=10)


@router.get("/jobs/{job_id}/ranking.pdf")
def export_ranking(
    job_id: int,
    user: User = Depends(require_role("entreprise")),
    db: Session = Depends(get_db),
):
    job = owned_job(db, user, job_id)
    ordered = _ordered(job.applications)
    payload = ranking_pdf(
        job.title,
        [(item.candidate.full_name, item.score, item.verdict) for item in ordered],
    )
    return Response(content=payload, media_type="application/pdf")


@router.get("/applications/{application_id}", response_model=ApplicationDetailOut)
def application_detail(
    application_id: int,
    user: User = Depends(require_role("entreprise")),
    db: Session = Depends(get_db),
):
    application = _owned_application(db, user, application_id)
    return ApplicationDetailOut(
        warning=DECISION_WARNING,
        weights=WEIGHTS,
        threshold=SCORE_THRESHOLD,
        embedder=embedder_name(),
        application=_detail(application),
    )


@router.get("/applications/{application_id}/questions", response_model=list[QuestionOut])
def list_questions(
    application_id: int,
    user: User = Depends(require_role("entreprise")),
    db: Session = Depends(get_db),
):
    application = _owned_application(db, user, application_id)
    return [_question_out(item) for item in application.questions]


@router.post("/applications/{application_id}/interview", response_model=InterviewGrantOut)
def grant_interview(
    application_id: int,
    user: User = Depends(require_role("entreprise")),
    db: Session = Depends(get_db),
):
    """L'entreprise autorise le candidat à préparer l'entretien. Aucun score n'est transmis."""
    application = _owned_application(db, user, application_id)
    if not application.interview_granted:
        application.interview_granted = True
        application.interview_granted_at = now_utc()
        db.commit()
    return InterviewGrantOut(
        interview_granted=True,
        message="Le candidat peut préparer l'entretien avec les questions de cette fiche. Aucun score ne lui est transmis.",
    )


@router.get("/applications/{application_id}/preparation", response_model=list[QuestionOut])
def preparation(
    application_id: int,
    user: User = Depends(require_role("candidat")),
    db: Session = Depends(get_db),
):
    application = db.scalar(
        select(Application)
        .where(Application.id == application_id, Application.candidate_id == user.id)
        .options(selectinload(Application.questions))
    )
    if application is None:
        fail(404, "Cette candidature est introuvable.")
    if not application.interview_granted:
        fail(403, "Les questions d'entretien seront disponibles lorsque l'entreprise vous aura accordé un entretien.")
    return [_question_out(item) for item in application.questions]


@router.put("/applications/{application_id}/questions/{question_id}", response_model=QuestionOut)
def edit_question(
    application_id: int,
    question_id: int,
    payload: QuestionIn,
    user: User = Depends(require_role("entreprise")),
    db: Session = Depends(get_db),
):
    application = _owned_application(db, user, application_id)
    question = next((item for item in application.questions if item.id == question_id), None)
    if question is None:
        fail(404, "Cette question est introuvable.")
    if not question_is_allowed(payload.text, application.candidate.full_name):
        fail(422, "Cette question contient un critère interdit (identité, âge, genre, photo, nationalité) ou une longueur invalide.")
    question.text = payload.text.strip()
    db.commit()
    return _question_out(question)


@router.delete("/applications/{application_id}", status_code=204)
def withdraw(
    application_id: int,
    user: User = Depends(require_role("candidat")),
    db: Session = Depends(get_db),
):
    application = db.scalar(
        select(Application).where(Application.id == application_id, Application.candidate_id == user.id)
    )
    if application is None:
        fail(404, "Cette candidature est introuvable.")
    paths = remove_application(db, application)
    db.commit()
    unlink_all(paths)


@router.get("/me/history", response_model=HistoryOut)
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role == "entreprise":
        if user.company is None:
            return HistoryOut(role="entreprise")
        jobs = db.scalars(
            select(JobPost)
            .where(JobPost.company_id == user.company.id)
            .options(selectinload(JobPost.applications))
            .order_by(JobPost.id.desc())
        ).all()
        return HistoryOut(
            role="entreprise",
            jobs=[
                HistoryJob(
                    id=job.id,
                    title=job.title,
                    status=job.status,
                    applications_count=len(job.applications),
                )
                for job in jobs
            ],
        )
    applications = db.scalars(
        select(Application)
        .where(Application.candidate_id == user.id)
        .options(selectinload(Application.job).selectinload(JobPost.company), selectinload(Application.questions))
        .order_by(Application.created_at.desc())
    ).all()
    checks = db.scalars(
        select(CompatibilityCheck)
        .where(CompatibilityCheck.candidate_id == user.id)
        .options(
            selectinload(CompatibilityCheck.job).selectinload(JobPost.company),
            selectinload(CompatibilityCheck.matches),
            selectinload(CompatibilityCheck.recommendations),
        )
        .order_by(CompatibilityCheck.created_at.desc())
    ).all()
    return HistoryOut(
        role="candidat",
        applications=[
            HistoryApplication(
                id=item.id,
                job_id=item.job_id,
                job_title=item.job.title,
                company_name=item.job.company.name,
                created_at=item.created_at,
                interview_granted=item.interview_granted,
                questions=[_question_out(question) for question in item.questions] if item.interview_granted else [],
            )
            for item in applications
        ],
        checks=[_history_check(item) for item in checks],
    )


@router.delete("/me", status_code=204)
def delete_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    paths = delete_account(db, user)
    db.commit()
    unlink_all(paths)


def _ordered(applications: list[Application]) -> list[Application]:
    return sorted(applications, key=lambda item: (-item.score, item.created_at))


def _company_list(applications: list[Application], limit: int | None = None) -> CompanyListOut:
    ordered = _ordered(applications)
    if limit is not None:
        ordered = ordered[:limit]
    return CompanyListOut(
        warning=DECISION_WARNING,
        weights=WEIGHTS,
        threshold=SCORE_THRESHOLD,
        embedder=embedder_name(),
        applications=[
            ApplicationSummary(
                id=item.id,
                rank=index,
                candidate_name=item.candidate.full_name,
                candidate_email=item.candidate.email,
                score=round(item.score, 4),
                verdict=item.verdict,
                interview_granted=item.interview_granted,
                created_at=item.created_at,
            )
            for index, item in enumerate(ordered, start=1)
        ],
    )


def _owned_application(db: Session, user: User, application_id: int) -> Application:
    if user.company is None:
        fail(404, "Cette candidature est introuvable.")
    application = db.scalar(
        select(Application)
        .where(Application.id == application_id)
        .options(
            selectinload(Application.candidate),
            selectinload(Application.job),
            selectinload(Application.matches),
            selectinload(Application.questions),
            selectinload(Application.recommendations),
        )
    )
    if application is None or application.job.company_id != user.company.id:
        fail(404, "Cette candidature est introuvable.")
    return application


def _detail(application: Application) -> ApplicationDetail:
    skills = [match_payload(item) for item in application.matches if item.kind != "critere"]
    criteria = [match_payload(item) for item in application.matches if item.kind == "critere"]
    return ApplicationDetail(
        id=application.id,
        candidate_name=application.candidate.full_name,
        candidate_email=application.candidate.email,
        score=round(application.score, 4),
        verdict=application.verdict,
        created_at=application.created_at,
        subscores=subscores_of(application),
        effective_weights=effective_of(application),
        matches=[MatchOut(**item) for item in skills],
        criteria=[MatchOut(**item) for item in criteria],
        questions=[_question_out(item) for item in application.questions],
        recommendations=[item.text for item in application.recommendations],
        interview_granted=application.interview_granted,
    )


def _question_out(question: InterviewQuestion) -> QuestionOut:
    return QuestionOut(id=question.id, text=question.text, basis=question.basis)


def _check_out(db: Session, check: CompatibilityCheck) -> CheckOut:
    loaded = db.scalar(
        select(CompatibilityCheck)
        .where(CompatibilityCheck.id == check.id)
        .options(
            selectinload(CompatibilityCheck.job).selectinload(JobPost.company),
            selectinload(CompatibilityCheck.matches),
            selectinload(CompatibilityCheck.recommendations),
        )
    )
    return CheckOut(
        id=loaded.id,
        job_id=loaded.job_id,
        job_title=loaded.job.title,
        company_name=loaded.job.company.name,
        verdict=loaded.verdict,
        undetected_skills=_undetected(loaded),
        recommendations=[item.text for item in loaded.recommendations],
        created_at=loaded.created_at,
        message=CHECK_MESSAGE,
    )


def _history_check(check: CompatibilityCheck) -> HistoryCheck:
    return HistoryCheck(
        id=check.id,
        job_id=check.job_id,
        job_title=check.job.title,
        company_name=check.job.company.name,
        verdict=check.verdict,
        undetected_skills=_undetected(check),
        recommendations=[item.text for item in check.recommendations],
        created_at=check.created_at,
    )


def _undetected(check: CompatibilityCheck) -> list[str]:
    return [item.label for item in check.matches if item.kind != "critere" and item.status == "non_detectee"]
