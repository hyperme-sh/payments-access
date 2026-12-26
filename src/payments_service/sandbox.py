"""Single-process, disposable TEST VM fixture. No service grants or payment transports."""
import os
import re
import time
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

ISSUER = "https://auth.test.hyperme.sh/realms/controlplane"
KEY = re.compile(r"[A-Za-z0-9_-]{64}[.][A-Za-z0-9_-]{64}")


class Fixture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource: str = Field(pattern=r"^fixture:[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")


class Receipt(Fixture):
    intent: UUID


async def principal(request, tenant, validator, operation):
    headers = request.headers
    auth = headers.getlist("authorization")
    if (headers.getlist("x-tenant-id") != [tenant] or len(auth) != 1
            or "cookie" in headers or "x-api-key" in headers
            or not auth[0].startswith("Bearer ") or len(auth[0]) > 16384):
        raise HTTPException(403)
    try:
        claims = await validator.validate(auth[0][7:])
    except Exception:
        raise HTTPException(403) from None
    audience = claims.get("aud")
    if isinstance(audience, str):
        audience = [audience]
    if (claims.get("iss") != ISSUER or claims.get("azp") != "s3rch-web"
            or not isinstance(audience, list) or "s3rch-web" not in audience
            or claims.get("typ") != "Bearer" or "purpose" in claims or "spanopticon_auth" in claims
            or not isinstance(claims.get("sub"), str) or not claims["sub"].strip()
            or type(claims.get("exp")) is not int or claims["exp"] <= time.time()
            or not isinstance(claims.get("scope"), str)
            or f"payments:sandbox:{operation}" not in claims["scope"].split()
            or any(claims.get(k, tenant) != tenant for k in ("tenant_id", "https://spanopticon.dev/tenant_id"))
            or any(not isinstance(claims.get(k), str) or not KEY.fullmatch(claims[k])
                   for k in ("principal", "currentKey"))):
        raise HTTPException(403)
    return claims["principal"]


def create_sandbox(*, validator=None):
    if (os.getenv("S3RCH_ACCESS_ENV") != "test-vm-synthetic"
            or os.getenv("PAYMENTS_UPSTREAM") != "mock" or os.getenv("KEYCLOAK_ISSUER") != ISSUER):
        raise RuntimeError("Requires an isolated TEST VM fixture")
    tenant_id = UUID(os.environ["S3RCH_SPANOPTICON_TENANT_ID"])
    if not tenant_id.int:
        raise RuntimeError("Invalid tenant")
    tenant = str(tenant_id)
    if validator is None:
        from controlplane_api.config import settings
        from controlplane_identity.configuration import configure_identity
        from controlplane_identity.security.keycloak_jwt import KeycloakJWTValidator
        # This factory runs in a dedicated process, outside the service app.
        configure_identity(settings.model_copy(update={
            "keycloak_allowed_client_ids": "s3rch-web",
            "keycloak_allowed_audiences": "s3rch-web",
            "keycloak_client_id": "s3rch-web",
            "keycloak_issuer": ISSUER,
        }))
        validator = KeycloakJWTValidator(ISSUER + "/protocol/openid-connect/certs", ISSUER, "s3rch-web", None)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    pending = {}
    active = {}

    def prune():
        now = int(time.time())
        for store in (pending, active):
            for key in list(store):
                if store[key][2] <= now:
                    del store[key]
        return now

    @app.get("/health/ready")
    async def ready():
        return {"sandbox": True}

    @app.post("/api/v1/payments/v0/intent")
    async def intent(request: Request, response: Response, body: Fixture):
        actor = await principal(request, tenant, validator, "intent")
        response.headers["Cache-Control"] = "no-store"
        now = prune()
        if len(pending) + len(active) >= 1024:
            raise HTTPException(429)
        identifier = uuid4()
        pending[identifier] = (actor, body.resource, now + 60)
        return {"sandbox": True, "intent": identifier, "resource": body.resource}

    @app.post("/api/v1/payments/v0/receipt")
    async def receipt(request: Request, response: Response, body: Receipt):
        actor = await principal(request, tenant, validator, "receipt")
        response.headers["Cache-Control"] = "no-store"
        now = prune()
        binding = active.get(body.intent) or pending.get(body.intent)
        if not binding or binding[:2] != (actor, body.resource):
            raise HTTPException(403)
        if body.intent in pending:
            del pending[body.intent]
            active[body.intent] = (actor, body.resource, now + 300)
        return {"sandbox": True, "resource": body.resource, "expires": active[body.intent][2]}

    return app
