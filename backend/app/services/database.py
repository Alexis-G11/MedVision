"""Thin data-access layer over Supabase Postgres (PostgREST).

The backend talks to Supabase with the server-only secret key, which bypasses
Row Level Security. Every query issued from the routers therefore filters by
``user_id`` explicitly; RLS policies in the migration are a second line of
defence for anything that reaches the database another way.

``InMemoryDatabase`` implements the same interface for automated tests.
"""
from __future__ import annotations

import copy
import fnmatch
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol

import httpx
from fastapi import HTTPException, status


@dataclass
class Filter:
    column: str
    op: str  # eq | neq | in | is | gte | lte
    value: Any


def eq(column: str, value: Any) -> Filter:
    return Filter(column, "eq", value)


@dataclass
class Query:
    filters: list[Filter] = field(default_factory=list)
    search_columns: list[str] = field(default_factory=list)
    search_term: str | None = None
    order_by: str | None = "created_at"
    descending: bool = True
    limit: int | None = None
    offset: int = 0
    columns: str = "*"


class Database(Protocol):
    async def select(self, table: str, query: Query) -> tuple[list[dict], int]: ...
    async def insert(self, table: str, row: dict) -> dict: ...
    async def update(self, table: str, filters: list[Filter], values: dict) -> list[dict]: ...
    async def upsert(self, table: str, row: dict, on_conflict: str) -> dict: ...
    async def delete(self, table: str, filters: list[Filter]) -> list[dict]: ...
    async def ping(self) -> bool: ...


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def supabase_headers(secret_key: str) -> dict[str, str]:
    headers = {"apikey": secret_key}
    # Legacy service_role keys are JWTs and may also be sent as a bearer token.
    # New sb_secret_ keys are not JWTs and must only travel in the apikey header.
    if secret_key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {secret_key}"
    return headers


class SupabaseDatabase:
    def __init__(self, base_url: str, secret_key: str, client: httpx.AsyncClient | None = None) -> None:
        self._rest = f"{base_url}/rest/v1"
        self._client = client or httpx.AsyncClient(timeout=20.0)
        self._headers = supabase_headers(secret_key)

    async def aclose(self) -> None:
        await self._client.aclose()

    @staticmethod
    def _encode(f: Filter) -> tuple[str, str]:
        if f.op == "in":
            inner = ",".join(f'"{v}"' for v in f.value)
            return f.column, f"in.({inner})"
        if f.op == "is":
            return f.column, f"is.{'null' if f.value is None else str(f.value).lower()}"
        return f.column, f"{f.op}.{f.value}"

    def _params(self, filters: list[Filter]) -> list[tuple[str, str]]:
        return [self._encode(f) for f in filters]

    async def _request(self, method: str, table: str, **kwargs: Any) -> httpx.Response:
        headers = {**self._headers, **kwargs.pop("headers", {})}
        try:
            response = await self._client.request(method, f"{self._rest}/{table}", headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The database is unreachable.") from exc
        if response.status_code >= 400:
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY,
                f"Database request failed ({response.status_code}). Check the Supabase migration has been applied.",
            )
        return response

    async def select(self, table: str, query: Query) -> tuple[list[dict], int]:
        params = self._params(query.filters)
        params.append(("select", query.columns))
        if query.search_term and query.search_columns:
            term = query.search_term.replace(",", " ").replace("(", " ").replace(")", " ").strip()
            if term:
                params.append(("or", "(" + ",".join(f"{c}.ilike.*{term}*" for c in query.search_columns) + ")"))
        if query.order_by:
            params.append(("order", f"{query.order_by}.{'desc' if query.descending else 'asc'}"))
        if query.limit is not None:
            params.append(("limit", str(query.limit)))
        if query.offset:
            params.append(("offset", str(query.offset)))
        response = await self._request("GET", table, params=params, headers={"Prefer": "count=exact"})
        total = len(response.json())
        content_range = response.headers.get("content-range", "")
        if "/" in content_range:
            tail = content_range.split("/")[-1]
            if tail.isdigit():
                total = int(tail)
        return response.json(), total

    async def insert(self, table: str, row: dict) -> dict:
        response = await self._request("POST", table, json=row, headers={"Prefer": "return=representation"})
        return response.json()[0]

    async def upsert(self, table: str, row: dict, on_conflict: str) -> dict:
        response = await self._request(
            "POST",
            table,
            json=row,
            params={"on_conflict": on_conflict},
            headers={"Prefer": "return=representation,resolution=merge-duplicates"},
        )
        return response.json()[0]

    async def update(self, table: str, filters: list[Filter], values: dict) -> list[dict]:
        if not filters:
            raise ValueError("Refusing to update without filters.")
        response = await self._request(
            "PATCH", table, params=self._params(filters), json=values, headers={"Prefer": "return=representation"}
        )
        return response.json()

    async def delete(self, table: str, filters: list[Filter]) -> list[dict]:
        if not filters:
            raise ValueError("Refusing to delete without filters.")
        response = await self._request(
            "DELETE", table, params=self._params(filters), headers={"Prefer": "return=representation"}
        )
        return response.json()

    async def ping(self) -> bool:
        try:
            await self.select("analyses", Query(limit=1, columns="id", order_by=None))
            return True
        except HTTPException:
            return False


class InMemoryDatabase:
    """Test double with the same semantics as ``SupabaseDatabase``."""

    def __init__(self) -> None:
        self.tables: dict[str, list[dict]] = {}

    @staticmethod
    def _match(row: dict, f: Filter) -> bool:
        value = row.get(f.column)
        if f.op == "eq":
            return str(value) == str(f.value)
        if f.op == "neq":
            return str(value) != str(f.value)
        if f.op == "in":
            return str(value) in {str(v) for v in f.value}
        if f.op == "is":
            return value is None if f.value is None else value == f.value
        if f.op == "gte":
            return value is not None and value >= f.value
        if f.op == "lte":
            return value is not None and value <= f.value
        raise ValueError(f.op)

    def _rows(self, table: str, filters: list[Filter]) -> list[dict]:
        return [r for r in self.tables.setdefault(table, []) if all(self._match(r, f) for f in filters)]

    async def select(self, table: str, query: Query) -> tuple[list[dict], int]:
        rows = self._rows(table, query.filters)
        if query.search_term and query.search_columns:
            pattern = f"*{query.search_term.lower()}*"
            rows = [r for r in rows if any(fnmatch.fnmatch(str(r.get(c) or "").lower(), pattern) for c in query.search_columns)]
        if query.order_by:
            rows = sorted(rows, key=lambda r: str(r.get(query.order_by) or ""), reverse=query.descending)
        total = len(rows)
        end = None if query.limit is None else query.offset + query.limit
        return copy.deepcopy(rows[query.offset:end]), total

    async def insert(self, table: str, row: dict) -> dict:
        stored = {"id": str(uuid.uuid4()), "created_at": _now(), **row}
        self.tables.setdefault(table, []).append(stored)
        return copy.deepcopy(stored)

    async def upsert(self, table: str, row: dict, on_conflict: str) -> dict:
        existing = self._rows(table, [eq(on_conflict, row[on_conflict])])
        if existing:
            existing[0].update(row)
            return copy.deepcopy(existing[0])
        return await self.insert(table, row)

    async def update(self, table: str, filters: list[Filter], values: dict) -> list[dict]:
        rows = self._rows(table, filters)
        for r in rows:
            r.update(values)
        return copy.deepcopy(rows)

    async def delete(self, table: str, filters: list[Filter]) -> list[dict]:
        rows = self._rows(table, filters)
        self.tables[table] = [r for r in self.tables.get(table, []) if r not in rows]
        return copy.deepcopy(rows)

    async def ping(self) -> bool:
        return True
