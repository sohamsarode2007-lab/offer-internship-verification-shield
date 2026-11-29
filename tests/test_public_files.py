"""Manifest, worker and icons are served as files, not as the app shell."""
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app, frontend_dist

pytestmark = pytest.mark.skipif(not os.path.isfile(os.path.join(frontend_dist, "manifest.webmanifest")),
                                reason="frontend build not present")


def test_public_files_have_their_own_types():
    client = TestClient(app)
    manifest = client.get("/manifest.webmanifest")
    assert manifest.headers["content-type"].startswith("application/manifest+json")
    assert manifest.json()["share_target"]["method"] == "POST"
    assert "javascript" in client.get("/sw.js").headers["content-type"]
    assert client.get("/icon-192.png").headers["content-type"] == "image/png"


def test_other_single_segment_paths_still_return_the_app_shell():
    client = TestClient(app)
    response = client.get("/how-it-works")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
