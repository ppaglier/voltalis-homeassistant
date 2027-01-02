from typing import Any, TypeVar, cast

from aiohttp import ClientConnectorError, ClientError, ClientResponse, ClientResponseError, ClientSession

from custom_components.voltalis.lib.domain.shared.providers.http_client import (
    HttpClient,
    HttpClientException,
    HttpClientResponse,
)

T = TypeVar("T")
TData = TypeVar("TData")


class HttpClientAiohttp(HttpClient):
    """Concrete implementation of the HttpClient using the aiohttp library."""

    def __init__(
        self,
        *,
        session: ClientSession,
        base_url: str | None = None,
    ) -> None:
        self._session = session
        self._base_url = base_url

    @staticmethod
    async def _from_response(*, response: ClientResponse) -> HttpClientResponse[T]:
        """Convert a aiohttp Response to a HttpClientResponse."""

        data: Any = None
        if response.content_type == "application/json":
            data = await response.json()

        return HttpClientResponse(
            data=data,
            status=response.status,
            url=str(response.url),
            headers=dict(response.headers),
        )

    @staticmethod
    def _from_exception(
        *, exception: ClientConnectorError | ClientError | ClientResponseError
    ) -> HttpClientException[T]:
        """
        Convert an aiohttp exception (ClientConnectorError, ClientError, or ClientResponseError)
        to a HttpClientException.
        """

        response: HttpClientResponse[T] | None = None
        if isinstance(exception, ClientResponseError):
            response = HttpClientResponse(
                data=cast(T, None),
                status=exception.status,
                url=str(exception.request_info.url),
                headers=dict(exception.headers) if exception.headers else {},
            )

        return HttpClientException(
            message=str(exception),
            request={
                "url": str(exception.request_info.url),  # pyright: ignore[reportAttributeAccessIssue]
                "method": exception.request_info.method,  # pyright: ignore[reportAttributeAccessIssue]
                # Never keep the bearer token in an exception that may end up in logs
                "headers": {
                    key: "***" if key.lower() == "authorization" else value
                    for key, value in exception.request_info.headers.items()  # pyright: ignore[reportAttributeAccessIssue]
                },
            }
            if hasattr(exception, "request_info")
            else {},
            response=response,
        )

    def _get_full_url(self, url: str) -> str:
        """Get the full url. If the url is relative, it will be appended to the base url."""

        return "/".join(s.strip("/") for s in [self._base_url, url] if isinstance(s, str))

    async def send_request(
        self,
        *,
        url: str,
        method: str,
        body: Any | None = None,
        query_params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> HttpClientResponse[TData]:
        """Send an HTTP request to the server."""

        full_url = self._get_full_url(url)
        full_headers = headers or {}
        try:
            response = await self._session.request(
                method=method,
                url=full_url,
                params=query_params,
                json=body,
                headers=full_headers,
                **kwargs,
            )
            response.raise_for_status()
            return await self._from_response(response=response)
        except (ClientConnectorError, ClientError, ClientResponseError) as e:
            raise self._from_exception(exception=e) from e
        except TimeoutError as e:
            # The total timeout of aiohttp is not a ClientError, and has no message
            raise HttpClientException(
                message=f"Timeout during {method} {full_url}", request={"url": full_url, "method": method}
            ) from e
        except ValueError as e:
            # The server answered, but not with the JSON it announced
            raise HttpClientException(
                message=f"Unreadable answer to {method} {full_url}", request={"url": full_url, "method": method}
            ) from e
