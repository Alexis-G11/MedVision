"""Private image storage in a Supabase Storage bucket."""
from __future__ import annotations

from typing import Protocol
from urllib.parse import quote

import httpx
from fastapi import HTTPException, status

from .database import supabase_headers


class Storage(Protocol):
    async def upload(self, path: str, data: bytes, content_type: str) -> None: ...
    async def download(self, path: str) -> bytes: ...
    async def signed_url(self, path: str, expires_in: int) -> str | None: ...
    async def remove(self, paths: list[str]) -> None: ...


class SupabaseStorage:
    def __init__(self, base_url: str, secret_key: str, bucket: str, client: httpx.AsyncClient | None = None) -> None:
        self._base = f"{base_url}/storage/v1"
        self._bucket = bucket
        self._headers = supabase_headers(secret_key)
        self._client = client or httpx.AsyncClient(timeout=60.0)

    async def aclose(self) -> None:
        await self._client.aclose()

    def _object(self, path: str) -> str:
        return f"{self._base}/object/{self._bucket}/{quote(path)}"

    async def upload(self, path: str, data: bytes, content_type: str) -> None:
        try:
            response = await self._client.post(
                self._object(path),
                content=data,
                headers={**self._headers, "Content-Type": content_type, "x-upsert": "false"},
            )
        except httpx.HTTPError as exc:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Image storage is unreachable.") from exc
        if response.status_code >= 400:
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY,
                f"Image storage rejected the upload ({response.status_code}). Check that the '{self._bucket}' bucket exists.",
            )

    async def download(self, path: str) -> bytes:
        response = await self._client.get(f"{self._base}/object/authenticated/{self._bucket}/{quote(path)}", headers=self._headers)
        if response.status_code >= 400:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "The stored image could not be retrieved.")
        return response.content

    async def signed_url(self, path: str, expires_in: int) -> str | None:
        try:
            response = await self._client.post(
                f"{self._base}/object/sign/{self._bucket}/{quote(path)}",
                json={"expiresIn": expires_in},
                headers=self._headers,
            )
        except httpx.HTTPError:
            return None
        if response.status_code >= 400:
            return None
        signed = response.json().get("signedURL") or response.json().get("signedUrl")
        return f"{self._base}{signed}" if signed else None

    async def remove(self, paths: list[str]) -> None:
        if not paths:
            return
        await self._client.request(
            "DELETE", f"{self._base}/object/{self._bucket}", json={"prefixes": paths}, headers=self._headers
        )


class InMemoryStorage:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    async def upload(self, path: str, data: bytes, content_type: str) -> None:
        self.objects[path] = (data, content_type)

    async def download(self, path: str) -> bytes:
        if path not in self.objects:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "The stored image could not be retrieved.")
        return self.objects[path][0]

    async def signed_url(self, path: str, expires_in: int) -> str | None:
        return f"memory://{path}?ttl={expires_in}" if path in self.objects else None

    async def remove(self, paths: list[str]) -> None:
        for p in paths:
            self.objects.pop(p, None)
