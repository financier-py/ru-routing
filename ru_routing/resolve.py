"""Resolve categories: includes, excludes, attributes, ASNs."""

import ipaddress
import re
from typing import NamedTuple

from .rules import DOMAIN_KINDS, FormatError, Rule, suffixes


class Origin(NamedTuple):
    where: str  # file:line or upstream list
    bulk: bool  # from a bulk list, so smaller variants may drop it


def merge(out, rule, origin):
    """Add a rule; a curated origin replaces a bulk one."""
    old = out.get(rule)
    if old is None or (old.bulk and not origin.bulk):
        out[rule] = origin


def excluder(excluded):
    exact = {(r.kind, r.value) for r in excluded}
    domains = {r.value for r in excluded if r.kind == "domain"}
    nets = [ipaddress.ip_network(r.value) for r in excluded if r.kind == "ip"]

    def hit(rule):
        if (rule.kind, rule.value) in exact:
            return True
        if rule.kind in ("domain", "full"):
            return any(s in domains for s in suffixes(rule.value))
        if rule.kind == "ip" and nets:
            net = ipaddress.ip_network(rule.value)
            return any(net.version == n.version and net.subnet_of(n) for n in nets)
        return False

    return hit


def matches(rule: Rule, target: str) -> bool:
    if rule.kind == "ip":
        try:
            return ipaddress.ip_address(target) in ipaddress.ip_network(rule.value)
        except ValueError:
            return False
    if rule.kind == "domain":
        return target == rule.value or target.endswith("." + rule.value)
    if rule.kind == "full":
        return target == rule.value
    if rule.kind == "keyword":
        return rule.value in target
    if rule.kind == "regexp":
        return re.search(rule.value, target) is not None
    return False


def minimize(entries: dict[Rule, Origin]) -> dict[Rule, Origin]:
    """Drop duplicates and rules covered by a wider domain or network."""
    out = {}
    for rule, origin in entries.items():
        merge(out, rule if not rule.attrs else Rule(rule.kind, rule.value), origin)

    domains = {r.value for r in out if r.kind == "domain"}
    redundant = []
    for rule in out:
        if rule.kind not in ("domain", "full"):
            continue
        parents = suffixes(rule.value)
        if rule.kind == "domain":
            next(parents)
        if any(s in domains for s in parents):
            redundant.append(rule)
    for rule in redundant:
        del out[rule]

    nets = [ipaddress.ip_network(r.value) for r in out if r.kind == "ip"]
    if nets:
        collapsed = {str(n) for v in (4, 6) for n in ipaddress.collapse_addresses(x for x in nets if x.version == v)}
        for rule in [r for r in out if r.kind == "ip" and r.value not in collapsed]:
            del out[rule]
        for value in collapsed - {r.value for r in out if r.kind == "ip"}:
            out[Rule("ip", value)] = Origin("merged", False)
    return out


class Resolver:
    def __init__(self, local, upstream):
        self.local = local  # name -> Category
        self.upstream = upstream  # sources.Cache
        self._done = {}

    def _category(self, ref):
        namespace, _, name = ref.rpartition("/")
        if not namespace:
            if name not in self.local:
                raise FormatError(f"unknown category: {name}")
            return self.local[name]
        return self.upstream.category(namespace, name)

    def _rules(self, ref, category):
        """Yield (rule, origin), expanding asn: and resolve: into ip rules."""
        namespace, _, name = ref.rpartition("/")
        bulk = bool(namespace) and self.upstream.source(namespace).is_bulk(name)
        origins = {}  # share Origin objects, lists can have millions of rules
        for rule, where in category.rules:
            if rule.kind == "asn":
                for prefix in self.upstream.asn(rule.value):
                    yield Rule("ip", prefix, rule.attrs), Origin(f"{where} AS{rule.value}", bulk)
            elif rule.kind == "resolve":
                for address in self.upstream.addresses(rule.value):
                    yield Rule("ip", address, rule.attrs), Origin(f"{where} {rule.value}", bulk)
            else:
                yield rule, origins.get(where) or origins.setdefault(where, Origin(where, bulk))

    def _items(self, ref, stack):
        # plain upstream lists have no includes, so stream them instead of resolving
        namespace = ref.rpartition("/")[0]
        if namespace and self.upstream.source(namespace).format != "v2fly":
            return self._rules(ref, self._category(ref))
        return self.resolve(ref, stack).items()

    def resolve(self, ref: str, _stack=()) -> dict[Rule, Origin]:
        """{Rule: Origin} for a category, local or upstream."""
        if ref in self._done:
            return self._done[ref]
        if ref in _stack:
            raise FormatError("include cycle: " + " -> ".join(_stack + (ref,)))
        category = self._category(ref)
        namespace = ref.rpartition("/")[0]

        out = {}
        for rule, origin in self._rules(ref, category):
            merge(out, rule, origin)

        excluded = []
        for link, _ in category.links:
            # in a v2fly list, include:google means v2fly/google
            target = link.target if "/" in link.target or not namespace else f"{namespace}/{link.target}"
            picked = ((r, o) for r, o in self._items(target, _stack + (ref,)) if link.accepts(r))
            if link.op == "include":
                for rule, origin in picked:
                    merge(out, rule, origin)
            else:
                excluded.extend(r for r, _ in picked)

        if excluded:
            hit = excluder(excluded)
            out = {r: o for r, o in out.items() if not hit(r)}
        if not namespace:  # upstream lists are only included once, don't cache them
            self._done[ref] = out
        return out


def _net_key(net):
    return net.version, net.network_address, net.prefixlen


def split(entries):
    domains = sorted(r for r in entries if r.kind in DOMAIN_KINDS)
    networks = sorted((r for r in entries if r.kind == "ip"), key=lambda r: _net_key(ipaddress.ip_network(r.value)))
    return domains, networks
