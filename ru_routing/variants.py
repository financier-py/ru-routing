"""Variants: the same categories, with bulk lists cut down to a size.

Bulk lists (the full registry and the like) hold millions of domains, most of
which nobody opens. A variant keeps every curated entry and takes bulk entries
in order of popularity in Russia, as seen by Chrome (CrUX), until its limit.
"""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .rules import suffixes

UNRANKED = 10**7
ABROAD = 10**6  # added to ranks from outside Russia: CrUX buckets stop at a million


@dataclass
class Variant:
    name: str
    description: str = ""
    bulk: int | str = "all"  # a number, "popular" or "all"
    skip: list[str] = field(default_factory=list)


def load_config(path):
    config = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    return [Variant(name, **spec) for name, spec in config.items()]


def popularity(values, ranks):
    """Best rank of any visited host under each domain.

    `ranks` yields (host, rank). The cost depends on the number of ranked hosts,
    not on the size of the lists."""
    wanted = set(values)
    best = {}
    for host, rank in ranks:
        for suffix in suffixes(host):
            if suffix in wanted and rank < best.get(suffix, UNRANKED):
                best[suffix] = rank
    return best


def russia_first(cache):
    """CrUX ranks with Russia ahead: a top-1000 site in Germany comes after
    every ranked site in Russia."""
    yield from cache.ranks(countries=["ru"])
    others = [c for c in cache.source("crux").countries if c != "ru"]
    for host, rank in cache.ranks(countries=others):
        yield host, ABROAD + rank


def bulk_domains(categories):
    return {r.value for entries in categories.values() for r, o in entries.items() if o.bulk}


def apply(variant, categories, rank):
    """Cut bulk entries of every category down to what the variant allows.

    `categories` maps a name to {Rule: Origin}, and so does the result. `rank` holds
    the popularity of bulk domains (see `popularity`); unranked ones nobody visits.
    The limit is shared by all categories, so a domain that sits in several of them
    counts once and is kept or dropped everywhere."""
    categories = {n: e for n, e in categories.items() if n not in variant.skip}
    if variant.bulk == "all":
        return categories

    bulk = {r for entries in categories.values() for r, o in entries.items() if o.bulk}
    ordered = sorted((r for r in bulk if r.value in rank), key=lambda r: (rank[r.value], r.value))
    if variant.bulk != "popular":
        ordered = ordered[: variant.bulk]
    keep = set(ordered)
    return {n: {r: o for r, o in e.items() if not o.bulk or r in keep} for n, e in categories.items()}
