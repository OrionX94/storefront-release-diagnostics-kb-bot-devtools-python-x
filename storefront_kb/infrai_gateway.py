from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any, Callable

import httpx
from openai import OpenAI


COLLECTION = "storefront-release-runbooks"


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: dict[str, Any], status_code: int) -> None:
        super().__init__(str(detail.get("message", code)))
        self.code = code
        self.detail = detail
        self.status_code = status_code


@dataclass(frozen=True)
class RunbookMatch:
    source_id: str
    text: str
    release_action: str


class InfraiGateway:
    def __init__(
        self,
        api_key: str | None = None,
        http_client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        key = api_key or os.environ["INFRAI_API_KEY"]
        self._openai = OpenAI(
            api_key=key,
            base_url="https://api.infrai.cc/v1",
            max_retries=3,
            timeout=30.0,
        )
        self._http = http_client or httpx.Client(
            base_url="https://api.infrai.cc",
            headers={"Authorization": f"Bearer {key}"},
            timeout=30.0,
        )
        self._sleep = sleep

    def embed(self, text: str) -> list[float]:
        response = self._openai.embeddings.create(
            model="text-embedding-3-small",
            input=text,
        )
        return list(response.data[0].embedding)

    def create_collection(self, dimension: int) -> None:
        self._post(
            "/v1/vector/collection/create",
            {
                "collection": COLLECTION,
                "dimension": dimension,
                "metric": "cosine",
                "metadata": {"domain": "storefront-release-diagnostics"},
            },
            idempotency_key=f"collection:{COLLECTION}",
        )

    def upsert_runbooks(self, vectors: list[dict[str, Any]]) -> None:
        self._post(
            "/v1/vector/upsert",
            {"collection": COLLECTION, "vectors": vectors},
            idempotency_key="runbooks:storefront:v1",
        )

    def diagnose(self, query: str, top_k: int = 3) -> list[RunbookMatch]:
        embedding = self.embed(query)
        search_data = self._post(
            "/v1/vector/query",
            {
                "collection": COLLECTION,
                "embedding": embedding,
                "top_k": top_k,
                "filter": {},
                "include_metadata": True,
            },
        )
        matches = search_data.get("matches", [])
        candidates = [str(match.get("metadata", {}).get("text", "")) for match in matches]
        if not candidates:
            return []

        rerank_data = self._post(
            "/v1/ai/rerank",
            {
                "query": query,
                "candidates": candidates,
                "top_k": top_k,
                "model": "auto",
            },
        )
        ranked = rerank_data.get("results", rerank_data if isinstance(rerank_data, list) else [])
        output: list[RunbookMatch] = []
        for item in ranked:
            index = int(item.get("index", 0))
            if 0 <= index < len(matches):
                match = matches[index]
                metadata = match.get("metadata", {})
                output.append(
                    RunbookMatch(
                        source_id=str(match.get("id", "")),
                        text=str(metadata.get("text", candidates[index])),
                        release_action=str(metadata.get("release_action", "review")),
                    )
                )
        return output

    def _post(
        self,
        path: str,
        payload: dict[str, Any],
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        for attempt in range(4):
            response = self._http.request(
                method="POST",
                url=path,
                json=payload,
                headers=headers,
            )
            try:
                envelope = response.json()
            except ValueError:
                response.raise_for_status()
                raise RuntimeError("Infrai response was not a JSON envelope")

            if response.status_code == 429 and attempt < 3:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else float(2**attempt)
                self._sleep(delay)
                continue
            if not envelope.get("ok"):
                detail = envelope.get("error") or {}
                raise InfraiError(str(detail.get("code", "unknown")), detail, response.status_code)
            if response.status_code >= 500:
                response.raise_for_status()
            data = envelope.get("data")
            return data if isinstance(data, dict) else {"results": data or []}
        raise RuntimeError("Infrai request retry budget exhausted")

