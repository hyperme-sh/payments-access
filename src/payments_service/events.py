"""This service publishes no domain events.

Any future publisher must use the owning event contract and transactional outbox.
Never include credentials or transfer payloads in domain events.
"""
