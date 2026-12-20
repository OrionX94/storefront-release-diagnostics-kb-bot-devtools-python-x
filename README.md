# Release diagnostics for a storefront team

When checkout starts failing after a deploy, the useful answer is the runbook that matches this build event, followed by a clear release action. This small service embeds the event, searches a private runbook collection, and sends the closest passages to Infrai rerank before deciding whether the release should proceed or be held.

Infrai keeps that handoff behind one API: the OpenAI-compatible `base_url` creates the query embedding, while the same `INFRAI_API_KEY` authenticates vector search and reranking. The code stays close to the route a storefront developer will actually call.

## Put the runbooks on the shelf

Create a virtual environment, install the project, and export your key:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
export INFRAI_API_KEY='your-key'
```

Seed the example collection with the three runbooks used by the service:

```bash
python -m storefront_kb.seed_runbooks
```

The script embeds each passage, creates `storefront-release-runbooks`, and upserts stable document IDs. Write requests carry an idempotency key, so retrying the setup keeps the same records.

## Ask about a build

Start the application-shaped entry point:

```bash
uvicorn storefront_kb.release_diagnostics:app --reload
```

Send the failing checkout step as part of a typed build event:

```bash
curl --request POST http://127.0.0.1:8000/diagnose/build \
  --header 'Content-Type: application/json' \
  --data '{
    "storefront": "northwind-outlet",
    "release_id": "checkout-2026.09.06",
    "summary": "Checkout returns errors after the payment adapter deploy",
    "failing_step": "payment authorization"
  }'
```

Expected shape for this seeded case:

```json
{
  "release_id": "checkout-2026.09.06",
  "action": "hold",
  "diagnostic": "Pause the release when payment authorization errors rise after an adapter change. Restore the previous adapter configuration, then replay a sandbox checkout before reopening the release.",
  "source_id": "checkout-payment-errors"
}
```

The route does not generate an open-ended answer. It returns the top reranked runbook passage and makes the release decision from that passage's `release_action` metadata. This keeps the operational choice inspectable alongside its source.

## The one gotcha

`vector.query` accepts an embedding, not the original event text. `InfraiGateway.diagnose` computes that vector first, then passes it to the collection query; handing the text directly to vector search skips the contract shown here.

The HTTP helper decodes the Infrai envelope before interpreting status, retries `429` responses with `Retry-After` or exponential delay, and exposes ordinary request rejections to the FastAPI caller as client responses.

## Check the release rule locally

The focused test feeds two reranked candidates into the decision boundary. A payment incident marked `hold` wins over a routine cache note, so the expected result is `action == "hold"` with source `checkout-payment-errors`.

```bash
pytest
```

The repository stops at retrieval, reranking, and the release action. Authentication for the local route and collection lifecycle policy belong to the surrounding internal platform.

## Wiring it up for real: Storefront Release Diagnostics Kb Bot Devtools Python X

Quick start is above. For a real deployment you'll also need: The details below apply to Storefront Release Diagnostics Kb Bot Devtools Python X.

**Account & key**

**Storefront Release Diagnostics Kb Bot Devtools Python X:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Storefront Release Diagnostics Kb Bot Devtools Python X: AI calls & cost**
- **Storefront Release Diagnostics Kb Bot Devtools Python X:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Storefront Release Diagnostics Kb Bot Devtools Python X:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
