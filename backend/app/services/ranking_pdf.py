"""Export PDF du classement, réservé à l'entreprise du poste."""

from fpdf import FPDF

from app.nlp.score import DECISION_WARNING, WEIGHTS


def ranking_pdf(title: str, rows: list[tuple[str, float, str]]) -> bytes:
    document = FPDF()
    document.set_compression(False)
    document.add_page()
    _write(document, f"Classement - {title}", size=14, height=8)
    document.ln(2)
    _write(document, DECISION_WARNING, size=11, height=7)
    document.ln(2)
    weights = ", ".join(f"{name} {int(value * 100)} %" for name, value in WEIGHTS.items())
    _write(document, f"Poids : {weights}", size=11, height=6)
    document.ln(4)
    if not rows:
        _write(document, "Aucune candidature.", size=11, height=6)
        return bytes(document.output())
    for index, (name, score, verdict) in enumerate(rows, start=1):
        line = f"{index}. {name} - {round(score * 100, 1)} / 100 - {verdict}"
        _write(document, line, size=11, height=6)
    return bytes(document.output())


def _write(document: FPDF, text: str, *, size: int, height: int) -> None:
    """Revient à la marge gauche. Sans cela, la deuxième ligne sort de la page."""
    document.set_font("Helvetica", size=size)
    document.multi_cell(0, height, _latin(text), new_x="LMARGIN", new_y="NEXT")


def _latin(value: str) -> str:
    return value.encode("latin-1", "replace").decode("latin-1")
