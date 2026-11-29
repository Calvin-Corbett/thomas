"""Only DuckDuckGo's own hosts have their /l/?uddg= redirect unwrapped.

The search broker turns a DuckDuckGo redirect link into the page it points at, so the ticket names the real page.
A host that merely ends in the same letters (evilduckduckgo.com) is someone else's site and keeps its own URL.
"""

from __future__ import annotations

from scripts.cage.search_broker import _unwrapped

TARGET = "https%3A%2F%2Fexample.com%2Fpage"


def test_duckduckgo_and_its_subdomains_are_unwrapped() -> None:
    assert _unwrapped(f"https://duckduckgo.com/l/?uddg={TARGET}") == "https://example.com/page"
    assert _unwrapped(f"//html.duckduckgo.com/l/?uddg={TARGET}") == "https://example.com/page"


def test_a_lookalike_host_keeps_its_own_url() -> None:
    url = f"https://evilduckduckgo.com/l/?uddg={TARGET}"
    assert _unwrapped(url) == url


def test_the_host_is_read_without_port_or_credentials() -> None:
    url = f"https://duckduckgo.com.evil.test:443/l/?uddg={TARGET}"
    assert _unwrapped(url) == url
