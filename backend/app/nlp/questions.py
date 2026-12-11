"""Questions d'entretien à partir du CV et des écarts. Aucune expérience inventée."""

from app.nlp.anonymize import contains_sensitive
from app.nlp.match import SkillHit
from app.nlp.score import ScoreCard

MAX_QUESTIONS = 8


def build_questions(hits: list[SkillHit], card: ScoreCard, full_name: str) -> list[tuple[str, str]]:
    drafted: list[tuple[str, str]] = []
    for hit in hits:
        if hit.status == "presente":
            continue
        if hit.status == "non_detectee":
            text = (
                f"Le poste mentionne « {hit.label} », qui est non détectée dans le CV. "
                "Pouvez-vous décrire une réalisation professionnelle qui s'en rapproche, si vous en avez une ?"
            )
        else:
            text = (
                f"« {hit.label} » n'est pas formulée clairement dans le CV. "
                "Quel contexte professionnel vous permet d'en parler ?"
            )
        drafted.append((text, hit.label))
    if card.experience_excerpt:
        drafted.append(
            (
                f"Concernant cet extrait du parcours : « {card.experience_excerpt} ». Quel résultat concret en est sorti ?",
                "parcours",
            )
        )
    elif not drafted:
        drafted.append(
            (
                "Quelle réalisation professionnelle récente illustre le mieux votre façon de travailler sur ce type de poste ?",
                "parcours",
            )
        )
    kept: list[tuple[str, str]] = []
    for text, basis in drafted:
        if contains_sensitive(text, full_name):
            continue
        kept.append((text, basis))
        if len(kept) >= MAX_QUESTIONS:
            break
    return kept


def question_is_allowed(text: str, full_name: str) -> bool:
    cleaned = text.strip()
    if len(cleaned) < 10 or len(cleaned) > 400:
        return False
    return not contains_sensitive(cleaned, full_name)
