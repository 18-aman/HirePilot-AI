from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.services.frontend_app import ReactApplication, SameOriginAPI


def test_built_app_supports_deep_links_and_same_origin_api(tmp_path):
    (tmp_path / "index.html").write_text("<h1>Synthetic React shell</h1>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("/* synthetic bundle */", encoding="utf-8")
    app = FastAPI()

    @app.post("/interview/example")
    async def example(request: Request):
        return await request.json()

    app.add_middleware(SameOriginAPI)
    app.mount("/app", ReactApplication(directory=tmp_path, html=True))
    client = TestClient(app)

    assert "Synthetic React shell" in client.get("/app/candidate").text
    assert client.get("/app/assets/app.js").status_code == 200
    assert client.get("/app/assets/missing.js").status_code == 404
    assert client.get("/app/models/missing.task").status_code == 404
    assert client.post("/api/interview/example", json={"synthetic": True}).json() == {"synthetic": True}
    assert client.post("/interview/example", json={"legacy": True}).json() == {"legacy": True}
