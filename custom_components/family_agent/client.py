"""HTTP client for the Family Agent Assist listener."""

from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout
from yarl import URL

_ERRORS = {
    401: "invalid_auth",
    409: "busy",
    502: "agent_failed",
    504: "reply_timeout",
}


class AssistError(Exception):
    """A connection, authentication, or reply error from Family Agent."""


def normalize_url(value: str) -> str:
    """Accept a bare HTTP(S) origin on the local network."""
    try:
        url = URL(value.strip())
        if (
            url.scheme not in {"http", "https"}
            or not url.host
            or url.user is not None
            or url.password is not None
            or url.path != "/"
            or url.query_string
            or url.fragment
            or not 0 < url.port <= 65535
        ):
            raise ValueError
    except (ValueError, UnicodeError):
        raise ValueError("Enter an HTTP or HTTPS origin") from None
    return str(url.origin())


class AssistClient:
    """Make authenticated calls using Home Assistant's HTTP session."""

    def __init__(self, session: ClientSession, url: str, token: str) -> None:
        self._session = session
        self._url = normalize_url(url)
        self._headers = {"Authorization": f"Bearer {token}"}

    async def async_check(self) -> None:
        """Validate the address and token without starting a conversation."""
        data = await self._request("GET", "/v1/health", timeout=5)
        if data.get("service") != "family-agent-assist":
            raise AssistError("cannot_connect")

    async def async_ask(self, text: str, conversation_id: str, language: str) -> str:
        """Send one Assist turn and return the reply for spoken output."""
        data = await self._request(
            "POST",
            "/v1/conversation",
            timeout=30,
            payload={"text": text, "conversationId": conversation_id, "language": language},
        )
        speech = data.get("speech")
        if not isinstance(speech, str) or not speech.strip():
            raise AssistError("agent_failed")
        return speech.strip()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        timeout: int,
        payload: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        try:
            async with self._session.request(
                method,
                f"{self._url}{path}",
                headers=self._headers,
                json=payload,
                timeout=ClientTimeout(total=timeout),
                allow_redirects=False,
            ) as response:
                if response.status != 200:
                    raise AssistError(_ERRORS.get(response.status, "cannot_connect"))
                data = await response.json()
                if not isinstance(data, dict):
                    raise AssistError("cannot_connect")
                return data
        except TimeoutError:
            error = "reply_timeout" if payload is not None else "cannot_connect"
            raise AssistError(error) from None
        except (ClientError, ValueError):
            raise AssistError("cannot_connect") from None
