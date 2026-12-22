def test_health_reports_checkpoint_availability(client):
    from app.api.routes import model_service

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "aegis-backend",
        "analysis_available": model_service.available,
    }
