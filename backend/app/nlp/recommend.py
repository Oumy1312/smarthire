"""Conseils de reformulation. Le mot « absente » n'est pas utilisé."""

from app.nlp.match import SkillHit
from app.nlp.score import ScoreCard


def build_recommendations(hits: list[SkillHit], card: ScoreCard) -> list[str]:
    advice: list[str] = []
    for hit in hits:
        if hit.status != "non_detectee":
            continue
        advice.append(
            f"La compétence « {hit.label} » est non détectée. "
            "Si vous l'avez pratiquée, ajoutez-la avec un exemple concret."
        )
    if card.subscores["experience"] == 0:
        advice.append("Précisez vos années d'expérience et le contexte de vos missions.")
    if card.subscores["education"] == 0:
        advice.append("Indiquez vos diplômes ou certifications dans une section Formation.")
    if not advice and card.verdict.endswith("modifier"):
        advice.append("Rendez plus explicites les compétences proches de celles demandées par le poste.")
    return advice
