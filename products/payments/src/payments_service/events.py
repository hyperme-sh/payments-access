"""v0 publishes no domain events.

Prefer silence on the bus. If a later slice publishes, use
``controlplane.events.v1`` only — never a per-product topic.
Payloads must never include prompt bodies, API keys, private
keys, pay-to secrets, or transfer payloads. Do not write Gun.
This plane is not Hypermesh Phase 1 Stripe / ``core/payment-service``.
"""
