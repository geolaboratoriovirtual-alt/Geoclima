def test_state_summary_and_ibge_code_search(client):
    summary = client.get("/api/v1/territories/states/summary")
    assert summary.status_code == 200
    body = summary.json()
    assert {item["abbreviation"] for item in body} == {"SP", "RJ"}
    assert {item["abbreviation"]: item["municipality_count"] for item in body} == {"SP": 3, "RJ": 1}
    assert all(item["indicators_available"] is None for item in body)

    by_code = client.get("/api/v1/territories/municipios", params={"search": "3500101"})
    assert by_code.status_code == 200
    assert by_code.json()["total"] == 1
    assert by_code.json()["items"][0]["name"] == "Águas de Lindoia"


def test_spatial_endpoint_requires_database_instead_of_simulating_analysis(client):
    response = client.post(
        "/api/v1/spatial-analysis/moran",
        json={
            "state": "SP",
            "indicator_code": "temperature",
            "methodology_version": "0.1.0",
            "reference_year": 2022,
            "contiguity": "queen",
            "permutations": 99,
            "seed": 42,
        },
    )
    assert response.status_code == 503
    assert response.json()["code"] == "database_not_configured"
