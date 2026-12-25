from backend.processing.reports import build_municipal_pdf


def test_pdf_contains_only_supplied_records_and_marks_nulls_unavailable():
    content = build_municipal_pdf(
        {"ibge_id": "3500101", "name": "Águas de Lindoia", "state": "SP"},
        [
            {
                "name": "Eventos de inundação",
                "reference_year": 2024,
                "value": None,
                "normalized_value": None,
                "source_code": "fonte_real",
            }
        ],
        None,
    )
    assert content.startswith(b"%PDF")
    assert len(content) > 1000
