"""A simple Python wrapper for the MuckRock API."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any

import requests

from .exceptions import CredentialsMissingError, CredentialsWrongError, ObjectNotFound

if TYPE_CHECKING:
    from collections.abc import Callable


class BaseMuckRockClient:
    """Create patterns common to all of the different API methods."""

    BASE_URI = "https://www.muckrock.com/api_v1/"
    USER_AGENT = "python-muckrock (https://github.com/palewire/python-muckrock)"

    def __init__(self, token: str | None = None, base_uri: str | None = None) -> None:
        """Create a new client object.

        Args:
            token: A MuckRock API token. Falls back to the `MUCKROCK_API_TOKEN`
                environment variable when it is not given.
            base_uri: The root URL of the API. Defaults to MuckRock's API.

        Examples:
            >>> client = BaseMuckRockClient(token="made-up-token")
            >>> client.token
            'made-up-token'
        """
        self.BASE_URI = base_uri or BaseMuckRockClient.BASE_URI
        if token:
            self.token: str | None = token
        else:
            self.token = os.getenv("MUCKROCK_API_TOKEN") or None

    def _get_request(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """Make a GET request to the MuckRock API.

        Args:
            url: The full URL to request.
            params: Query string parameters.
            headers: Extra request headers.

        Returns:
            The response body, decoded from JSON.

        Raises:
            CredentialsWrongError: If the API rejects the token.
            ObjectNotFound: If the API says the object does not exist.
            ValueError: If the API returns any other error.

        Examples:
            >>> BaseMuckRockClient()._get_request  # doctest: +ELLIPSIS
            <bound method BaseMuckRockClient._get_request of ...>
        """
        if not headers:
            headers = {}
        if self.token:
            headers.update({"Authorization": f"Token {self.token}"})
        if not params:
            params = {}
        headers.update({"User-Agent": self.USER_AGENT})
        response = requests.get(url, params=params, headers=headers)
        if response.status_code != 200:
            if response.json() == {"detail": "Invalid token."}:
                raise CredentialsWrongError(response.json()["detail"])
            if response.json() == {"detail": "Not found."}:
                raise ObjectNotFound(response.json()["detail"])
            raise ValueError(
                f"Muckrock API returned with this error: {response.json()}"
            )
        return response.json()

    def _post_request(
        self,
        url: str,
        data: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """Make a POST request to the MuckRock API.

        Args:
            url: The full URL to post to.
            data: The JSON body to send.
            headers: Extra request headers.

        Returns:
            The response body, decoded from JSON.

        Raises:
            CredentialsMissingError: If the client has no token.
            CredentialsWrongError: If the API rejects the token.
            ValueError: If the API returns any other error.

        Examples:
            >>> BaseMuckRockClient()._post_request  # doctest: +ELLIPSIS
            <bound method BaseMuckRockClient._post_request of ...>
        """
        if not self.token:
            raise CredentialsMissingError(
                "User login credentials are required to create a request."
            )
        if not data:
            data = {}
        if not headers:
            headers = {}
        headers.update({
            "Authorization": f"Token {self.token}",
            "User-Agent": self.USER_AGENT,
        })
        r = requests.post(url, json=data, headers=headers)

        rjson = r.json()
        if r.status_code != 201:
            if rjson == {"detail": "Invalid token."}:
                raise CredentialsWrongError(rjson["detail"])
            raise ValueError(f"Muckrock API returned with this error: {r.json()}")
        return rjson


class MuckRock(BaseMuckRockClient):
    """The public interface for the MuckRock API."""

    def __init__(
        self,
        username: str | None = None,
        password: str | None = None,
        token: str | None = None,
        base_uri: str | None = None,
    ) -> None:
        """Create an object.

        Args:
            username: Not used. Kept so existing calls keep working.
            password: Not used. Kept so existing calls keep working.
            token: A MuckRock API token. Falls back to the `MUCKROCK_API_TOKEN`
                environment variable when it is not given.
            base_uri: The root URL of the API. Defaults to MuckRock's API.

        Examples:
            >>> client = MuckRock(token="made-up-token")
            >>> client.foia.endpoint
            'foia'
        """
        # Set all the basic configuration options to this, the parent instance.
        super().__init__(token, base_uri)

        # Initialize the API endpoint methods that are children to this parent
        endpoint_args = (self.token, base_uri)
        self.foia = FoiaEndpoint(*endpoint_args)
        self.agency = AgencyEndpoint(*endpoint_args)
        self.jurisdiction = JurisdictionEndpoint(*endpoint_args)


class BaseEndpointMixin:
    """Methods shared by endpoint classes."""

    # Provided by the client class that this mixin is combined with.
    BASE_URI: str
    endpoint: str
    _get_request: Callable[..., Any]

    def get(self, id: str | int) -> Any:
        """Return a request with the specified identifier.

        Args:
            id: The identifier of the object.

        Returns:
            The object, decoded from JSON.

        Raises:
            ObjectNotFound: If no object has that identifier.

        Examples:
            >>> JurisdictionEndpoint.get  # doctest: +ELLIPSIS
            <function BaseEndpointMixin.get at ...>
        """
        url = self.BASE_URI + self.endpoint + f"/{id}/"
        r = self._get_request(url)
        if r == {"detail": "Not found."}:
            raise ObjectNotFound(f"Request {id} not found")
        return r


class JurisdictionEndpoint(BaseMuckRockClient, BaseEndpointMixin):
    """Methods for collecting jurisdictions."""

    endpoint = "jurisdiction"

    def filter(
        self,
        name: str | None = None,
        abbreviation: str | None = None,
        parent_id: str | int | None = None,
        level: str | None = None,
        requires_proxy: bool | None = None,
    ) -> Any:
        """Return a list of jurisdictions that match the provided filters.

        Args:
            name: Match jurisdictions with this name.
            abbreviation: Match jurisdictions with this abbreviation.
            parent_id: Match jurisdictions inside this parent jurisdiction.
            level: One of "federal", "state" or "local" (any capitalization).
            requires_proxy: Whether the jurisdiction's law requires a proxy.

        Returns:
            The matching objects, decoded from JSON.

        Examples:
            >>> JurisdictionEndpoint.filter  # doctest: +ELLIPSIS
            <function JurisdictionEndpoint.filter at ...>
        """
        params: dict[str, Any] = {}
        if name:
            params["name"] = name
        if abbreviation:
            params["abbrev"] = abbreviation
        if parent_id:
            params["parent"] = parent_id
        if level:
            level_choices = {"federal": "f", "state": "s", "local": "l"}
            params["level"] = level_choices[level.lower()]
        requires_proxy_choices = {
            None: 1,
            True: 2,
            False: 3,
        }
        params["law__requires_proxy"] = requires_proxy_choices[requires_proxy]
        return self._get_request(self.BASE_URI + self.endpoint, params)["results"]


class AgencyEndpoint(BaseMuckRockClient, BaseEndpointMixin):
    """Methods for collecting agencies."""

    endpoint = "agency"

    def filter(
        self,
        name: str | None = None,
        status: str | None = None,
        jurisdiction_id: str | int | None = None,
        requires_proxy: bool | None = None,
    ) -> Any:
        """Return a list of agencies that match the provided filters.

        Args:
            name: Match agencies with this name.
            status: Match agencies with this status.
            jurisdiction_id: Match agencies in this jurisdiction.
            requires_proxy: Whether the agency requires a proxy.

        Returns:
            The matching objects, decoded from JSON.

        Examples:
            >>> AgencyEndpoint.filter  # doctest: +ELLIPSIS
            <function AgencyEndpoint.filter at ...>
        """
        params: dict[str, Any] = {}
        if name:
            params["name"] = name
        if status:
            params["status"] = status
        if jurisdiction_id:
            params["jurisdiction"] = jurisdiction_id
        requires_proxy_choices = {
            None: 1,
            True: 2,
            False: 3,
        }
        params["requires_proxy"] = requires_proxy_choices[requires_proxy]
        return self._get_request(self.BASE_URI + self.endpoint, params)["results"]


class FoiaEndpoint(BaseMuckRockClient, BaseEndpointMixin):
    """Methods for collecting FOIA requests."""

    endpoint = "foia"

    def create(
        self,
        title: str = "",
        document_request: str = "",
        full_text: str = "",
        agency_ids: list[str | int] | None = None,
        embargo: bool = False,
        permanent_embargo: bool = False,
        attachments: Any | None = None,
        organization: str | int | None = None,
    ) -> Any:
        """Create a new request.

        Args:
            title: The title of the request. Required.
            document_request: The text of the request. Required unless
                `full_text` is given.
            full_text: The complete text of the request, in place of
                `document_request`.
            agency_ids: The agencies to send the request to. Required.
            embargo: Whether to embargo the request.
            permanent_embargo: Whether the embargo is permanent.
            attachments: Files to attach to the request.
            organization: The organization to file the request under.

        Returns:
            The new request, decoded from JSON.

        Raises:
            TypeError: If the title, the request text or the agencies are missing.

        Examples:
            >>> FoiaEndpoint.create  # doctest: +ELLIPSIS
            <function FoiaEndpoint.create at ...>
        """
        if not title:
            raise TypeError("title kwarg required")
        if not document_request and not full_text:
            raise TypeError("document_request or full_text kwarg required")
        if not agency_ids:
            raise TypeError("agency_id kwarg required")
        if not attachments:
            attachments = []
        data = {
            "title": title,
            "document_request": document_request,
            "agency": agency_ids,
            "embargo": embargo,
            "permanent_embargo": permanent_embargo,
        }
        if full_text:
            data["full_text"] = full_text
        if attachments:
            data["attachments"] = attachments
        if organization:
            data["organization"] = organization
        return self._post_request(self.BASE_URI + self.endpoint + "/", data)

    def filter(
        self,
        user: str | None = None,
        title: str | None = None,
        status: str | None = None,
        embargo: str | None = None,
        jurisdiction_id: str | int | None = None,
        agency_id: str | int | None = None,
        has_datetime_submitted: bool | None = None,
        has_datetime_done: bool | None = None,
        ordering: str = "-datetime_submitted",
    ) -> Any:
        """Return a list of requests that match the provided filters.

        Args:
            user: Match requests filed by this user.
            title: Match requests with this title.
            status: Match requests with this status.
            embargo: Match requests with this embargo setting.
            jurisdiction_id: Match requests in this jurisdiction.
            agency_id: Match requests sent to this agency. Must be an integer.
            has_datetime_submitted: Whether the request has a submitted date.
            has_datetime_done: Whether the request has a completed date.
            ordering: The field to sort by. Prefix with a minus to reverse.

        Returns:
            The matching requests, decoded from JSON.

        Examples:
            >>> FoiaEndpoint.filter  # doctest: +ELLIPSIS
            <function FoiaEndpoint.filter at ...>
        """
        params: dict[str, Any] = {}
        if user:
            params["user"] = user
        if title:
            params["title"] = title
        if status:
            params["status"] = status
        if embargo:
            params["embargo"] = embargo
        if jurisdiction_id:
            params["jurisdiction"] = jurisdiction_id
        if agency_id:
            assert isinstance(agency_id, int) or (
                isinstance(agency_id, str) and agency_id.isdigit()
            ), "agency_id must be a integer"
            params["agency"] = agency_id
        datetime_submitted_choices = {
            None: 1,
            True: 2,
            False: 3,
        }
        params["has_datetime_submitted"] = datetime_submitted_choices[
            has_datetime_submitted
        ]
        datetime_done_choices = {
            None: 1,
            True: 2,
            False: 3,
        }
        params["has_datetime_done"] = datetime_done_choices[has_datetime_done]
        params["ordering"] = ordering
        return self._get_request(self.BASE_URI + self.endpoint, params)["results"]

    def latest(self) -> Any:
        """Serve as an alias to the filter command with no input.

        Returns:
            The latest requests, decoded from JSON.

        Examples:
            >>> FoiaEndpoint.latest  # doctest: +ELLIPSIS
            <function FoiaEndpoint.latest at ...>
        """
        return self.filter()
