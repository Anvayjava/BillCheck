from typing import Any

import httpx

from app.core.config import Settings


class CongressAPIError(RuntimeError):
    pass


class CongressAPIKeyMissingError(CongressAPIError):
    def __init__(self) -> None:
        super().__init__(
            "CONGRESS_API_KEY is not set. Get a key at https://api.congress.gov/sign-up/ "
            "and add it to backend/.env before syncing bills."
        )


class CongressGovClient:
    """Thin async wrapper around api.congress.gov v3.

    Only exposes the endpoints this app actually uses. All data returned
    comes directly from congress.gov responses — nothing here is cached
    or fabricated; caching happens one layer up in bill_sync.py.
    """

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        if not settings.congress_api_key:
            raise CongressAPIKeyMissingError()
        self._api_key = settings.congress_api_key
        self._base_url = settings.congress_api_base_url
        self._client = client or httpx.AsyncClient(base_url=self._base_url, timeout=30.0)
        self._owns_client = client is None

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> "CongressGovClient":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        query = {"api_key": self._api_key, "format": "json", **(params or {})}
        response = await self._client.get(path, params=query)
        if response.status_code == 401 or response.status_code == 403:
            raise CongressAPIError(
                f"congress.gov API rejected the request ({response.status_code}). "
                "Check that CONGRESS_API_KEY is valid."
            )
        response.raise_for_status()
        return response.json()

    async def list_bills(
        self,
        congress: int,
        *,
        offset: int = 0,
        limit: int = 20,
        sort: str = "updateDate+desc",
    ) -> list[dict[str, Any]]:
        """GET /bill/{congress} — paginated, sorted list. No topic/state filter
        is available server-side; that's applied later against synced data."""
        data = await self._get(
            f"/bill/{congress}",
            {"offset": offset, "limit": limit, "sort": sort},
        )
        return data.get("bills", [])

    async def get_bill_detail(self, congress: int, bill_type: str, number: int) -> dict[str, Any]:
        """GET /bill/{congress}/{billType}/{number} — includes policyArea and sponsors."""
        data = await self._get(f"/bill/{congress}/{bill_type}/{number}")
        return data.get("bill", {})

    async def get_bill_text_versions(
        self, congress: int, bill_type: str, number: int
    ) -> list[dict[str, Any]]:
        """GET /bill/{congress}/{billType}/{number}/text — text versions + format URLs."""
        data = await self._get(f"/bill/{congress}/{bill_type}/{number}/text")
        return data.get("textVersions", [])

    async def get_bill_subjects(
        self, congress: int, bill_type: str, number: int
    ) -> dict[str, Any]:
        """GET /bill/{congress}/{billType}/{number}/subjects — legislativeSubjects + policyArea."""
        return await self._get(f"/bill/{congress}/{bill_type}/{number}/subjects")
