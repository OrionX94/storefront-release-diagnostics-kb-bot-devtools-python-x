from __future__ import annotations

import json

from .infrai_gateway import InfraiGateway


RUNBOOKS = [
    {
        "id": "checkout-payment-errors",
        "text": (
            "Pause the release when payment authorization errors rise after an adapter change. "
            "Restore the previous adapter configuration, then replay a sandbox checkout before "
            "reopening the release."
        ),
        "release_action": "hold",
    },
    {
        "id": "catalog-cache-delay",
        "text": (
            "Continue the release when only catalog cache refresh is delayed and checkout remains "
            "healthy. Record the affected storefront and watch the next refresh cycle."
        ),
        "release_action": "proceed",
    },
    {
        "id": "inventory-contract-mismatch",
        "text": (
            "Pause the release when the build reports an inventory response contract mismatch. "
            "Compare the generated client with the deployed schema before rerunning the build."
        ),
        "release_action": "hold",
    },
]


def main() -> None:
    gateway = InfraiGateway()
    embeddings = [gateway.embed(item["text"]) for item in RUNBOOKS]
    gateway.create_collection(len(embeddings[0]))
    vectors = [
        {
            "id": item["id"],
            "values": embedding,
            "metadata": {
                "text": item["text"],
                "release_action": item["release_action"],
            },
        }
        for item, embedding in zip(RUNBOOKS, embeddings)
    ]
    gateway.upsert_runbooks(vectors)
    print(json.dumps({"collection": "storefront-release-runbooks", "runbooks_indexed": len(vectors)}))


if __name__ == "__main__":
    main()

