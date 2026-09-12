# Payments (paid access to content/connections)

Third Panopticon **open product** on the client-mesh services plane (after TURN allocate and oracles). Copied from [`products/template/`](../template/), same family as [`products/turn/`](../turn/) and [`products/oracles/`](../oracles/). A thin hop for quote + USDC receipt verify we cannot honestly do only in the browser. This is **not** Hypermesh rental, not a Gun seed, not s3r.ch App Service.

Product folder id **`payments`** (OpenAPI id `payments`, package `payments_service`). Chosen because it was unused under `products/`. Distinct from Hypermesh Phase 1 Stripe Checkout / [`core/payment-service`](../../core/payment-service/) (OpenAPI id `payment`, compose **8003**, cash path). Do not merge the two.

Locks (do not amend): FyberLabs/hypermesh-docs `open-services.md` (2026-09-02). Integrator shape: [`docs/payments-access-v0.md`](docs/payments-access-v0.md). Plane spine §C (s3r.ch catalog): [`docs/multi-plane-spine-v0.md`](../../docs/multi-plane-spine-v0.md).

## What this service is

Compose host port **8014**. In-memory / no persist. Default upstream is **mock** (no live chain RPC). v0 publishes **no** domain events. If a later slice publishes, only `controlplane.events.v1`.

| Piece | Path |
|-------|------|
| Intent (optional / client-side-capable) | `POST /api/v1/payments/v0/intent` (HTTP 200 + `ok: false` is fail-soft; 401/503 stay hard) |
| Receipt (required plane hop) | `POST /api/v1/payments/v0/receipt` (HTTP 200 + `ok: false` is fail-soft; 401/503 stay hard) |
| Health | `GET /api/v1/health/` |

Auth: marketplace `X-Tenant-ID` + product API key (`X-Api-Key` or Bearer) or a purpose=`service` API-key exchange JWT. Same family as TURN / oracles. Not Hypermesh lease, not `hm_rtr_` / renter / ir.

v0 rail is **USDC** (stablecoin receipt verify). No protocol token. No Fyber chip. Access grant is an in-memory **record** (`accessUntil`) — not SociACL see-grant minting.

Gateway / Caddy: `/api/v1/payments/v0*` → this service (**8014**). Stripe cash `/api/v1/payments/*` (billing-records, checkout, webhook) stays on `payment-service` (**8003**). Longest prefix wins.

## Run locally

From the repo root (after `uv lock` if you just added this package):

```bash
docker compose up -d --build postgres kafka payments-service
```

- Health: http://localhost:8014/api/v1/health/
- OpenAPI / Swagger: http://localhost:8014/docs
- Gateway merge: `GATEWAY_PAYMENTS_SERVICE_URL` (compose sets it). Merged paths are prefixed `/_upstream/payments/…`.
- Edge / Caddy prefix: `/api/v1/payments/v0*` → :8014.

Without Docker:

```bash
cd products/payments
uv run pytest -q
uv run python -m payments_service.main
```

## Tests

Hermetic. No live chain RPC.

```bash
cd products/payments && uv run pytest --cov=payments_service --cov-report=term-missing -q
```

HTTP tests disable DB middleware (same idea as the template) so they run without Docker.
