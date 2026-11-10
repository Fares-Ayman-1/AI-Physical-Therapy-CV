def test_health_reports_the_database(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok", "version": "dev"}


def test_unknown_api_path_uses_the_error_format(client):
    r = client.get("/api/v1/no-such-thing")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_openapi_docs_are_served(client):
    assert client.get("/api/v1/openapi.json").status_code == 200
