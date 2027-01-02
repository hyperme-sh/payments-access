# Mock transfer amounts

The service looks up the requested transfer by its transaction reference in
an in-memory set of seeded transfers. It does not contact a payment network
or move funds.
See the [service handoff rules](https://github.com/hyperme-sh/docs/blob/main/architecture/delivery-shapes.md)
and the separate [synthetic TEST fixture](synthetic-access.md).

When supplied, the amount must match the seeded USDC value exactly. Both
amounts use the positive decimal format with at most six fractional digits.
For a transfer of `1.00`, the amounts `1`, `1.0` and `1.000000` match.
A difference of one micro-USDC in either direction returns `unverified`
without recording access. Omitting the amount skips only the amount check.
The transfer must still exist, be unexpired and match the resource and asset.
