"""Variants: the same categories with bulk lists trimmed by popularity.

Curated rules are always kept. Bulk rules (the full registry etc.) are kept in
CrUX rank order up to the variant's limit.
"""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .resolve import Origin
from .rules import Rule, suffixes

UNRANKED = 10**7
ABROAD = 10**6  # offset for non-Russian ranks, CrUX buckets go up to 1M


@dataclass
class Variant:
    name: str
    description: str = ""
    bulk: int | str = "all"  # a number, "popular" or "all"
    skip: list[str] = field(default_factory=list)


def load_config(path):
    config = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    return [Variant(name, **spec) for name, spec in config.items()]


def popularity(values, ranks) -> dict[str, int]:
    """{domain: best rank of any host under it}, for domains in `values`."""
    wanted = set(values)
    best = {}
    for host, rank in ranks:
        for suffix in suffixes(host):
            if suffix in wanted and rank < best.get(suffix, UNRANKED):
                best[suffix] = rank
    return best


def russia_first(cache):
    """CrUX ranks for Russia, then other countries ranked after all Russian ones."""
    yield from cache.ranks(countries=["ru"])
    others = [c for c in cache.source("crux").countries if c != "ru"]
    for host, rank in cache.ranks(countries=others):
        yield host, ABROAD + rank


def bulk_domains(categories):
    return {r.value for entries in categories.values() for r, o in entries.items() if o.bulk}


def apply(variant: Variant, categories: dict[str, dict[Rule, Origin]],
          rank: dict[str, int]) -> dict[str, dict[Rule, Origin]]:
    """Trim bulk rules to the variant's limit.

    The limit is global, so a domain in several categories is kept or dropped in
    all of them. Unranked bulk domains are always dropped unless bulk = "all"."""
    categories = {n: e for n, e in categories.items() if n not in variant.skip}
    if variant.bulk == "all":
        return categories

    bulk = {r for entries in categories.values() for r, o in entries.items() if o.bulk}
    ordered = sorted((r for r in bulk if r.value in rank), key=lambda r: (rank[r.value], r.value))
    if variant.bulk != "popular":
        ordered = ordered[: variant.bulk]
    keep = set(ordered)
    return {n: {r: o for r, o in e.items() if not o.bulk or r in keep} for n, e in categories.items()}
