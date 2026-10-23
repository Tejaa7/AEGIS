def test_health_reports_backend_without_claiming_models_ready(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "aegis-backend",
        "analysis_available": False,
    }
