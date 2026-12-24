"""Custom decorators."""

from collections.abc import Callable
from functools import wraps
from typing import Any

from .exceptions import CredentialsMissingError


def credentials_required(method_func: Callable[..., Any]) -> Callable[..., Any]:
    """Return a decorator for methods that checks that the client has credentials.

    Throws a CredentialsMissingError when they are absent.

    Args:
        method_func: The method to guard.

    Returns:
        The method wrapped with the credentials check.

    Examples:
        >>> credentials_required(lambda self: "ok")  # doctest: +ELLIPSIS
        <function <lambda> at ...>
    """

    def _checkcredentials(self: Any, *args: Any, **kwargs: Any) -> Any:
        """Call the method if the client has a username and password.

        Args:
            self: The client the method belongs to.
            *args: Positional arguments for the method.
            **kwargs: Keyword arguments for the method.

        Returns:
            Whatever the method returns.

        Raises:
            CredentialsMissingError: If the client has no username and password.

        Examples:
            >>> credentials_required(lambda self: "ok")  # doctest: +ELLIPSIS
            <function <lambda> at ...>
        """
        if self.username and self.password:
            return method_func(self, *args, **kwargs)
        raise CredentialsMissingError(
            "This is a private method. You must provide a username and password."
        )

    return wraps(method_func)(_checkcredentials)
