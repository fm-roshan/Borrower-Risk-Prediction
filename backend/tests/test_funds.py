def test_funds_empty_and_unknown(client):
    assert client.get("/api/funds").get_json() == []
    assert client.get("/api/funds/99").status_code == 404
