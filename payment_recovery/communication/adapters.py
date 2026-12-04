"""Explicit provider boundary. No network transport is installed by default.

A future live adapter must support a durable provider idempotency key, classify
rejected versus uncertain requests, and use approved encrypted configuration.
Never log destinations, message bodies or provider exception text.
"""
from dataclasses import dataclass
from hashlib import sha256
from typing import Protocol


@dataclass(frozen=True)
class Acceptance:
    reference: str


class Rejected(Exception):
    """Provider confirms it did not accept this request. Safe bounded retry."""


class Uncertain(Exception):
    """Acceptance is unknown. No automatic resend; reconcile by webhook."""


class Provider(Protocol):
    def send(self, *, key: str, channel: str, destination: str, body: str) -> Acceptance: ...


class MockProvider:
    """Deterministic acceptance only; no network IO and no delivered assertion."""
    def send(self, *, key, channel, destination, body):
        return Acceptance('mock-' + sha256(key.encode()).hexdigest())


def get_provider(configuration):
    import frappe
    # Deliberately no dynamic import, dotted path, arbitrary URL or credentials.
    if configuration.provider == 'Mock' and frappe.local.site.endswith('.invalid'):
        return MockProvider()
    frappe.throw('No approved external communication provider is configured.')
