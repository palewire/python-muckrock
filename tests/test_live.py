"""Test the muckrock module against the real MuckRock API."""

import os

import pytest

from muckrock import MuckRock
from muckrock.exceptions import ObjectNotFound

# The API now answers "Authentication credentials were not provided" to every
# call without a token, so each live test needs one.
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not os.getenv("MUCKROCK_API_TOKEN"), reason="MUCKROCK_API_TOKEN is not set"
    ),
]

PRIVATE_REQUEST_ID = 67271


@pytest.fixture
def client() -> MuckRock:
    """Return a client that reads MUCKROCK_API_TOKEN if it is set."""
    return MuckRock()


def test_jurisdiction_get(client: MuckRock):
    obj = client.jurisdiction.get(1)
    assert obj["name"] == "Massachusetts"
    with pytest.raises(ObjectNotFound):
        client.jurisdiction.get(999999999999999)


def test_jurisdiction_filter(client: MuckRock):
    jurisdiction = client.jurisdiction.filter(name="Massachusetts")
    assert jurisdiction[0]["id"] == 1

    fed_list = client.jurisdiction.filter(level="Federal")
    assert len(fed_list) == 1
    assert fed_list[0]["name"] == "United States of America"


def test_agency_get(client: MuckRock):
    obj = client.agency.get(1)
    assert obj["name"] == "Suffolk County Sheriff's Department"
    with pytest.raises(ObjectNotFound):
        client.agency.get(999999999999999)


def test_agency_filter(client: MuckRock):
    agency = client.agency.filter(name="Suffolk County Sheriff's Department")
    assert agency[0]["id"] == 1

    requires_proxy_list = client.agency.filter(requires_proxy=True)
    assert all(a["requires_proxy"] is True for a in requires_proxy_list)


def test_foia_get(client: MuckRock):
    obj = client.foia.get(100)
    assert obj["title"] == "Cyber Security Analyst's Regular Reports"
    with pytest.raises(ObjectNotFound):
        client.foia.get(999999999999999)


def test_foia_get_private(client: MuckRock):
    obj = client.foia.get(PRIVATE_REQUEST_ID)
    assert obj["title"] == "@MayorOfLA Direct Messages"


def test_foia_filter(client: MuckRock):
    default_list = client.foia.latest()
    assert len(default_list) == 50

    done_list = client.foia.filter(status="done")
    assert all(done["status"] == "done" for done in done_list)

    client.foia.filter(status="done", has_datetime_done=True, ordering="-datetime_done")
    client.foia.filter(has_datetime_submitted=True, ordering="-datetime_submitted")
