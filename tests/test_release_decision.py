from dataclasses import dataclass

from storefront_kb.release_policy import decide_release


@dataclass(frozen=True)
class RankedRunbook:
    source_id: str
    text: str
    release_action: str


def test_top_payment_runbook_holds_checkout_release() -> None:
    reranked_matches = [
        RankedRunbook(
            source_id="checkout-payment-errors",
            text="Pause and restore the previous payment adapter configuration.",
            release_action="hold",
        ),
        RankedRunbook(
            source_id="catalog-cache-delay",
            text="Watch the next catalog cache refresh.",
            release_action="proceed",
        ),
    ]

    result = decide_release("checkout-2026.09.06", reranked_matches)

    assert result.action == "hold"
    assert result.source_id == "checkout-payment-errors"
