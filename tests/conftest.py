import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A throwaway copy, so tests never read or change anyone's real files."""
    for name in ("config", "templates"):
        (tmp_path / name).mkdir()
        for source in (REPO / name).glob("*.example.*"):
            shutil.copy(source, tmp_path / name / source.name)
    (tmp_path / "extension").mkdir()
    monkeypatch.setenv("JOBAGENT_ROOT", str(tmp_path))
    return tmp_path


class Response:
    def __init__(self, status=200, body=None, text=""):
        self.status_code, self.body, self.text = status, body, text

    def json(self):
        if self.body is None:
            raise ValueError("not JSON")
        return self.body


class Session:
    """Stands in for the internet. `routes` maps part of an address to a response."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        for part, response in self.routes.items():
            if part in url:
                return response.pop(0) if isinstance(response, list) else response
        return Response(404)
