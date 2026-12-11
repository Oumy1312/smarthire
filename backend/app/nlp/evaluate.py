"""Petit jeu annoté pour la précision, le rappel et le F1 de l'extraction."""

from app.nlp.extract import extract_skills

GOLD: list[tuple[str, set[str]]] = [
    (
        "Développeur Python et React, bases SQL. Travail d'équipe.",
        {"Python", "React", "SQL", "Travail d'équipe"},
    ),
    (
        "JS, Node.js et PostgreSQL au quotidien.",
        {"JavaScript", "Node.js", "PostgreSQL"},
    ),
    (
        "Expérience Kubernetes (k8s) et Docker.",
        {"Kubernetes", "Docker"},
    ),
]


def precision_recall_f1(predicted: set[str], expected: set[str]) -> tuple[float, float, float]:
    if not predicted and not expected:
        return 1.0, 1.0, 1.0
    true_positive = len(predicted & expected)
    precision = true_positive / len(predicted) if predicted else 0.0
    recall = true_positive / len(expected) if expected else 0.0
    if precision + recall == 0:
        return precision, recall, 0.0
    f1 = 2 * precision * recall / (precision + recall)
    return precision, recall, f1


def gold_scores() -> list[tuple[float, float, float]]:
    scores = []
    for text, expected in GOLD:
        scores.append(precision_recall_f1(set(extract_skills(text)), expected))
    return scores
