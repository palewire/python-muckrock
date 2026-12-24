"""Test the muckrock client without calling the real API."""

from typing import Any

import pytest

import muckrock
from muckrock import MuckRock
from muckrock.exceptions import (
    CredentialsMissingError,
    CredentialsWrongError,
    ObjectNotFound,
)


class FakeResponse:
    """A stand-in for a requests response."""

    def __init__(self, payload: Any, status_code: int = 200):
        self.payload = payload
        self.status_code = status_code

    def json(self) -> Any:
        return self.payload


class FakeRequests:
    """Record calls to requests.get and requests.post and return canned replies."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.reply = FakeResponse({"results": [{"id": 1}]})

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"method": "get", "url": url, **kwargs})
        return self.reply

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"method": "post", "url": url, **kwargs})
        return self.reply


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeRequests:
    monkeypatch.delenv("MUCKROCK_API_TOKEN", raising=False)
    fake = FakeRequests()
    monkeypatch.setattr(muckrock.requests, "get", fake.get)
    monkeypatch.setattr(muckrock.requests, "post", fake.post)
    return fake


@pytest.mark.unit
def test_token_from_environment(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("MUCKROCK_API_TOKEN", "fake-token")
    assert MuckRock().token == "fake-token"
    assert MuckRock(token="other").token == "other"


@pytest.mark.unit
def test_no_token(fake: FakeRequests):
    assert MuckRock().token is None


@pytest.mark.unit
def test_get_sends_headers(fake: FakeRequests):
    client = MuckRock(token="fake-token")
    fake.reply = FakeResponse({"id": 100})
    assert client.foia.get(100) == {"id": 100}
    call = fake.calls[0]
    assert call["url"] == "https://www.muckrock.com/api_v1/foia/100/"
    assert call["headers"]["Authorization"] == "Token fake-token"
    assert "python-muckrock" in call["headers"]["User-Agent"]


@pytest.mark.unit
def test_get_not_found(fake: FakeRequests):
    fake.reply = FakeResponse({"detail": "Not found."}, 404)
    with pytest.raises(ObjectNotFound):
        MuckRock().agency.get(1)


@pytest.mark.unit
def test_get_not_found_with_ok_status(fake: FakeRequests):
    fake.reply = FakeResponse({"detail": "Not found."})
    with pytest.raises(ObjectNotFound):
        MuckRock().agency.get(1)


@pytest.mark.unit
def test_get_bad_token(fake: FakeRequests):
    fake.reply = FakeResponse({"detail": "Invalid token."}, 401)
    with pytest.raises(CredentialsWrongError):
        MuckRock(token="bad").foia.get(1)


@pytest.mark.unit
def test_get_other_error(fake: FakeRequests):
    fake.reply = FakeResponse({"detail": "Boom"}, 500)
    with pytest.raises(ValueError, match="Boom"):
        MuckRock().foia.get(1)


@pytest.mark.unit
def test_jurisdiction_filter_params(fake: FakeRequests):
    results = MuckRock().jurisdiction.filter(
        name="Massachusetts",
        abbreviation="MA",
        parent_id=3,
        level="Federal",
        requires_proxy=True,
    )
    assert results == [{"id": 1}]
    assert fake.calls[0]["params"] == {
        "name": "Massachusetts",
        "abbrev": "MA",
        "parent": 3,
        "level": "f",
        "law__requires_proxy": 2,
    }


@pytest.mark.unit
def test_agency_filter_params(fake: FakeRequests):
    MuckRock().agency.filter(
        name="Sheriff", status="approved", jurisdiction_id=1, requires_proxy=False
    )
    assert fake.calls[0]["params"] == {
        "name": "Sheriff",
        "status": "approved",
        "jurisdiction": 1,
        "requires_proxy": 3,
    }


@pytest.mark.unit
def test_foia_filter_params(fake: FakeRequests):
    MuckRock().foia.filter(
        user="a",
        title="b",
        status="done",
        embargo="c",
        jurisdiction_id=1,
        agency_id="248",
        has_datetime_submitted=True,
        has_datetime_done=False,
        ordering="-datetime_done",
    )
    assert fake.calls[0]["params"] == {
        "user": "a",
        "title": "b",
        "status": "done",
        "embargo": "c",
        "jurisdiction": 1,
        "agency": "248",
        "has_datetime_submitted": 2,
        "has_datetime_done": 3,
        "ordering": "-datetime_done",
    }


@pytest.mark.unit
def test_foia_latest_uses_defaults(fake: FakeRequests):
    assert MuckRock().foia.latest() == [{"id": 1}]
    assert fake.calls[0]["params"] == {
        "has_datetime_submitted": 1,
        "has_datetime_done": 1,
        "ordering": "-datetime_submitted",
    }


@pytest.mark.unit
def test_foia_filter_rejects_bad_agency_id(fake: FakeRequests):
    with pytest.raises(AssertionError):
        MuckRock().foia.filter(agency_id="abc")


@pytest.mark.unit
def test_foia_create_requires_token(fake: FakeRequests):
    with pytest.raises(CredentialsMissingError):
        MuckRock().foia.create(title="t", document_request="d", agency_ids=[1])


@pytest.mark.unit
@pytest.mark.parametrize(
    "kwargs",
    [
        {"document_request": "d", "agency_ids": [1]},
        {"title": "t", "agency_ids": [1]},
        {"title": "t", "document_request": "d"},
    ],
)
def test_foia_create_requires_fields(fake: FakeRequests, kwargs: dict):
    with pytest.raises(TypeError):
        MuckRock(token="fake-token").foia.create(**kwargs)


@pytest.mark.unit
def test_foia_create(fake: FakeRequests):
    fake.reply = FakeResponse({"id": 5}, 201)
    result = MuckRock(token="fake-token").foia.create(
        title="t",
        document_request="d",
        full_text="f",
        agency_ids=[1],
        attachments=["a"],
        organization=9,
    )
    assert result == {"id": 5}
    call = fake.calls[0]
    assert call["method"] == "post"
    assert call["json"] == {
        "title": "t",
        "document_request": "d",
        "agency": [1],
        "embargo": False,
        "permanent_embargo": False,
        "full_text": "f",
        "attachments": ["a"],
        "organization": 9,
    }


@pytest.mark.unit
def test_foia_create_bad_token(fake: FakeRequests):
    fake.reply = FakeResponse({"detail": "Invalid token."}, 401)
    with pytest.raises(CredentialsWrongError):
        MuckRock(token="bad").foia.create(
            title="t", document_request="d", agency_ids=[1]
        )


@pytest.mark.unit
def test_foia_create_other_error(fake: FakeRequests):
    fake.reply = FakeResponse({"detail": "Boom"}, 400)
    with pytest.raises(ValueError, match="Boom"):
        MuckRock(token="t").foia.create(title="t", document_request="d", agency_ids=[1])
