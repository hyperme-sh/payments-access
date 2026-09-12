# Payments access v0

Integrator contract for s3r.ch (and later peers). In-repo only. Do not copy this onto s3r.ch pages.

Locks: FyberLabs/hypermesh-docs `open-services.md` (2026-09-02). This service is the **paid access / crypto-stablecoin product shape** after TURN allocate and oracles. Wallet door parked. ACA env wire stays held. Plane spine: [`docs/multi-plane-spine-v0.md`](../../../docs/multi-plane-spine-v0.md) §C — payments access receipt (crypto later; optional thin fiat later).

Folder id **`payments`** (OpenAPI id `payments`, package `payments_service`). Unused under `products/`. **Not** Hypermesh Phase 1 Stripe Checkout / `core/payment-service` (OpenAPI id `payment`, compose 8003). Cash path stays untouched.

## Verb proposal (for Product lock)

Both hops ship in this slice because they are small. Product should lock:

1. **Keep `POST /api/v1/payments/v0/receipt`** (required plane hop) — verify a mockable USDC transfer and record `{ ok, status, accessUntil? }`. This is the hop that cannot honestly stay client-side.
2. **Keep `POST /api/v1/payments/v0/intent`** (optional / client-side-capable) — quote + pay-to address / memo. A client that already knows the pay-to can skip this and go straight to receipt.

If one verb must win for minimalism: **receipt**. Intent can stay documented as optional.

v0 rail is **USDC** (same spirit as Hypermesh host payout currency). No protocol token. No Fyber chip. No invented tokenomics.

## Endpoints

```
POST /api/v1/payments/v0/intent
POST /api/v1/payments/v0/receipt
```

Compose host **8014**. Gateway / Caddy prefix `/api/v1/payments/v0` (longer than Stripe `/api/v1/payments`, so cash billing/checkout stays on `payment-service` :8003). Merged OpenAPI id `payments` (`/_upstream/payments/…`).

Health reuses the existing unauthenticated pattern: `GET /api/v1/health/`.

### Auth

Reuse Panopticon product patterns (marketplace tenant + API key / purpose grant), same family as TURN allocate / oracles — **machine/service**, not a Hypermesh lease.

| Header | Required | Notes |
| --- | --- | --- |
| `X-Tenant-ID` | yes | Marketplace tenant UUID |
| `X-Api-Key` | one of | `prefix.secret` product API key. Hold this **server-side** in the Next app (or a thin product client). Never Gun. Never `localStorage`. Never `NEXT_PUBLIC_*`. |
| `Authorization: Bearer` | one of | Same API key, **or** a gateway-minted API-key exchange JWT with `purpose=service` |

Rejects: missing key (401), Hypermesh `hm_rtr_` / `hm_dev_` / `hm_site_` / `hm1.` identities, exchange JWT with `purpose=renter` or `purpose=ir`.

**s3r.ch SIWE hop (later, not this slice):** s3r.ch login stays SIWE on the s3r.ch origin. That app verifies the session itself, then the **Next server** calls intent/receipt with the product API key. Do not invent SIWE-as-Panopticon-login. Do not use Keycloak as s3r.ch login. Wallet door (SIWE↔Keycloak) stays parked.

Production gateway already validates `X-Api-Key` via `api-keys-service` and can mint the exchange JWT. This service also gates so it can run standalone for tests.

### Intent request

```json
{
  "resource": "content:essay:welcome",
  "asset": "USDC",
  "amount": "1.00",
  "clientHint": "s3rch-next"
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `resource` | string, 1–256 | Content/connection identifier (`[A-Za-z0-9:._/-]`). No credentials. No `://`. Not a fetch URL. |
| `asset` | `"USDC"` | v0 rail only. |
| `amount` | string, optional | Positive decimal, up to 6 fraction digits. Mock quotes `1.00` when omitted. |
| `clientHint` | string, optional | Integrator label. Sanitized by schema length only in v0. Not persisted. Not written to Gun. |

### Intent response

```json
{
  "ok": true,
  "status": "quoted",
  "intentId": "pay_ab12…",
  "resource": "content:essay:welcome",
  "asset": "USDC",
  "amount": "1.00",
  "payTo": "0x1111111111111111111111111111111111111111",
  "memo": "pay_ab12…",
  "expiresAt": "2026-09-09T14:05:00+00:00",
  "upstream": "mock"
}
```

| Field | Notes |
| --- | --- |
| `ok` | `true` only when `status` is `quoted` |
| `status` | `quoted` \| `unavailable` \| `error` |
| `intentId` / `payTo` / `memo` / `expiresAt` | Null on fail-soft |
| `upstream` | `"mock"` in v0 |

A client that already knows `payTo` + amount may skip intent and POST receipt with a `txRef`.

### Receipt request

```json
{
  "resource": "content:essay:welcome",
  "txRef": "0xreceiptstub",
  "intentId": "pay_ab12…",
  "asset": "USDC",
  "amount": "1.00",
  "clientHint": "s3rch-next"
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `resource` | string, 1–256 | Same identifier rules as intent |
| `txRef` | string, 1–256 | Mock transfer id (`[A-Za-z0-9:._/-]`). No live chain hash required in v0 |
| `intentId` | string, optional | Binds to a prior quote when the client used intent |
| `asset` | `"USDC"` | v0 rail only |
| `amount` | string, optional | When set, must match the mock transfer or status is `unverified` |
| `clientHint` | string, optional | Same as intent |

### Receipt response

```json
{
  "ok": true,
  "status": "verified",
  "resource": "content:essay:welcome",
  "accessUntil": "2026-09-09T15:05:00+00:00",
  "upstream": "mock"
}
```

| Field | Notes |
| --- | --- |
| `ok` | `true` only when `status` is `verified` |
| `status` | `verified` \| `not_found` \| `unverified` \| `expired` \| `error` |
| `accessUntil` | UTC end of the in-memory access **record**. Null when not verified. Not a SociACL see-grant. |

v0 publishes **no** domain events. No prompt bodies, API keys, private keys, or transfer payloads on the bus or Gun.

### Fail-soft vs hard-fail

When the quote or transfer cannot be observed, hops still return **HTTP 200** with `ok: false` and a status enum. That is **fail-soft for the consumer** — same spirit as TURN → STUN + `/gun` and oracles `ok: false`. Do not hard-paywall the lab.

```json
{
  "ok": false,
  "status": "not_found",
  "resource": "content:essay:welcome",
  "accessUntil": null,
  "upstream": "mock"
}
```

Consumer (s3r.ch Next later) should treat that like TURN / oracles fail-soft:

- Keep the public page / connection usable.
- Do not invent a grant from a missing receipt. Do not persist `null` as proof.
- Optional UI honesty that the payment hop did not verify. Do not copy this contract onto s3r.ch pages. No live feed paywall UI in this slice.

Auth and config failures still **hard-fail**. Those are not soft:

| HTTP | When |
| --- | --- |
| 400 | Missing/invalid `X-Tenant-ID`, or `resource` / `txRef` / `amount` fails identifier rules |
| 401 | Missing product API key, Hypermesh `hm_*` identity, or JWT `purpose` other than `service` |
| 503 | `PAYMENTS_UPSTREAM` missing/unknown (or other fail-closed config) |

| Observation | HTTP | `ok` | `status` |
| --- | --- | --- | --- |
| Quote issued | 200 | true | `quoted` |
| Resource not quotable | 200 | false | `unavailable` |
| Transfer matches | 200 | true | `verified` |
| Unknown `txRef` | 200 | false | `not_found` |
| Transfer exists but resource/amount/asset mismatch | 200 | false | `unverified` |
| Known transfer marked expired | 200 | false | `expired` |
| Upstream raised | 200 | false | `error` |
| Missing/forbidden credential | 401 | — | — |
| Unknown `PAYMENTS_UPSTREAM` | 503 | — | — |

Do not change live s3r.ch in this PR.

### How s3r.ch Next would hop later

```ts
// Next server only. Product API key stays server-side.
const quote = await intent({
  resource: "content:essay:welcome",
  asset: "USDC",
  clientHint: "s3rch-next",
})
// HTTP 200 + ok === false (unavailable | error): fail-soft. Do not hard-paywall.

const { ok, status, accessUntil } = await receipt({
  resource: "content:essay:welcome",
  txRef,
  intentId: quote.intentId,
  asset: "USDC",
  clientHint: "s3rch-next",
})
// HTTP 200 + ok === false (not_found | unverified | expired | error): fail-soft.
// Do not invent a SociACL grant. Do not put the API key on Gun.
```

## Config

| Env | Role |
| --- | --- |
| `PAYMENTS_UPSTREAM` | `mock` only in v0. Unknown values **fail closed** (503). |
| `PAYMENTS_PAY_TO` | Mock USDC pay-to. Default `0x1111111111111111111111111111111111111111`. |
| `PAYMENTS_QUOTE_TTL_SEC` | Intent `expiresAt`. Default `900`. |
| `PAYMENTS_ACCESS_TTL_SEC` | Receipt `accessUntil`. Default `3600`. |

Tests inject a fake transfer map / unavailable set. Compose stays on `mock`. No live chain RPC.

## Non-goals (this product / this PR)

- No change to Hypermesh Phase 1 Stripe Checkout / USDC host payout / `core/payment-service` (cash path stays)
- No AIL, Avalanche subnet, TGE, Fyber chip, or published token distribution
- No invented tokenomics or protocol token
- No SIWE-as-Panopticon-login; no Keycloak as s3r.ch login; wallet door parked
- No Gun seed / snapshot, chat, rooms, or grant minting
- No SociACL see-grant minting (access is an in-memory **record** only)
- No growing the s3r.ch Azure App Service into the payment plane
- No customer-hosted crypto-bar / full OSS this slice
- No s3r.ch public-page essays or live feed paywall UI
- No ACA env invent / prod wire
- No live chain RPC in CI
- No domain events in v0 (if later: `controlplane.events.v1` only)

## Graduation

A later slice may swap the mock transfer map for an injected chain observer (still mockable in CI) and persist the access record. Cutover is this base URL, not a second client protocol. The API stays public/open so others can offer the same shape.

Sequence: TURN allocate → oracles → payments (this). Wallet door parked.
