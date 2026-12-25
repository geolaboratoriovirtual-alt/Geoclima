from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape


def build_municipal_pdf(
    municipality: dict[str, Any],
    indicators: list[dict[str, Any]],
    vulnerability: dict[str, Any] | None,
) -> bytes:
    """Gera PDF somente com os registros fornecidos; ausências são impressas como indisponíveis."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError as exc:
        raise RuntimeError("A exportação PDF requer reportlab; instale backend/requirements.txt.") from exc

    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Municipio {municipality['ibge_id']}",
        author="Observatorio de Vulnerabilidades e Resiliencia Climatica",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CenteredTitle", parent=styles["Title"], alignment=TA_CENTER, fontSize=15))
    unavailable = "Nao disponivel"

    def shown(value: Any) -> str:
        return unavailable if value is None else str(value)

    story = [
        Paragraph("Observatorio de Vulnerabilidades e Resiliencia Climatica", styles["CenteredTitle"]),
        Spacer(1, 6 * mm),
        Paragraph(
            f"<b>{escape(str(municipality['name']))}</b> — {escape(str(municipality['state']))}<br/>"
            f"Codigo IBGE: {escape(str(municipality['ibge_id']))}",
            styles["Normal"],
        ),
        Spacer(1, 5 * mm),
        Paragraph("Indice de vulnerabilidade", styles["Heading2"]),
    ]
    if vulnerability:
        rows = [
            ["Ano", shown(vulnerability.get("reference_year"))],
            ["Ameaca", shown(vulnerability.get("threat_score"))],
            ["Exposicao", shown(vulnerability.get("exposure_score"))],
            ["Sensibilidade", shown(vulnerability.get("sensitivity_score"))],
            ["Capacidade adaptativa", shown(vulnerability.get("adaptive_capacity_score"))],
            ["Indice composto", shown(vulnerability.get("overall_score"))],
            ["Classificacao", shown(vulnerability.get("classification"))],
            ["Versao metodologica", shown(vulnerability.get("methodology_version"))],
        ]
    else:
        rows = [["Indice de vulnerabilidade", unavailable]]
    table = Table(rows, colWidths=[65 * mm, 95 * mm])
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.extend([table, Spacer(1, 6 * mm), Paragraph("Indicadores municipais", styles["Heading2"])])
    if indicators:
        rows = [["Indicador", "Ano", "Valor", "Normalizado", "Fonte"]]
        for item in indicators:
            rows.append(
                [
                    str(item["name"]),
                    shown(item.get("reference_year")),
                    shown(item.get("value")),
                    shown(item.get("normalized_value")),
                    shown(item.get("source_code")),
                ]
            )
        indicator_table = Table(rows, repeatRows=1, colWidths=[57 * mm, 16 * mm, 25 * mm, 28 * mm, 34 * mm])
        indicator_table.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(indicator_table)
    else:
        story.append(Paragraph("Nenhum historico de indicador cadastrado.", styles["Normal"]))
    story.extend(
        [
            Spacer(1, 6 * mm),
            Paragraph(
                "Nota: valores indisponiveis representam ausencia de dados e nao zero. "
                "Este relatorio reproduz registros existentes, sem estimar ou completar lacunas.",
                styles["Italic"],
            ),
        ]
    )
    document.build(story)
    return output.getvalue()
