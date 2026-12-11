"""Enchaîne anonymisation, extraction, rapprochement et score."""

from dataclasses import dataclass

from app.nlp.anonymize import anonymize
from app.nlp.embed import Embedder
from app.nlp.extract import extract_skills
from app.nlp.match import SkillHit, match_requirements
from app.nlp.questions import build_questions
from app.nlp.recommend import build_recommendations
from app.nlp.score import ScoreCard, build_score
from app.nlp.textutil import detect_language, split_sections


@dataclass
class Analysis:
    language: str
    anonymized_text: str
    skills: list[str]
    hits: list[SkillHit]
    card: ScoreCard
    recommendations: list[str]
    questions: list[tuple[str, str]]


def analyze(
    text: str,
    *,
    requirements: list[tuple[str, str]],
    experience_level: str,
    description: str,
    full_name: str,
    embedder: Embedder,
) -> Analysis:
    hidden = anonymize(text, full_name)
    language = detect_language(hidden)
    sections = split_sections(hidden)
    skills = extract_skills(hidden)
    hits = match_requirements(requirements, hidden, skills, embedder)
    card = build_score(
        hits,
        level=experience_level,
        description=description,
        text=hidden,
        sections=sections,
        embedder=embedder,
    )
    return Analysis(
        language=language,
        anonymized_text=hidden,
        skills=skills,
        hits=hits,
        card=card,
        recommendations=build_recommendations(hits, card),
        questions=build_questions(hits, card, full_name),
    )
