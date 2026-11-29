"""Scan sites from a Russian connection and compare the results with a scan from abroad.

A scan only records raw results; verdict() decides later whether a site is
blocked, throttled or geoblocked.
"""

import json
import sys
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

from . import direct, probe

# Any Cloudflare site answers /cdn-cgi/trace with the client's country. The last
# three are ones a split-tunnel VPN would route through the tunnel.
TRACE_SITES = ["www.cloudflare.com", "chatgpt.com", "discord.com", "rutracker.org"]


def exit_countries(route=None, resolver=None):
    """{site: country or None}"""
    out = {}
    for host in TRACE_SITES:
        sock = None
        try:
            sock, _ = probe.connect(host, 443, route, resolver)
            sock = probe.TLS.wrap_socket(sock, server_hostname=host)
            sock.sendall(f"GET /cdn-cgi/trace HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n".encode())
            data = b""
            while chunk := sock.recv(4096):
                data += chunk
            out[host] = next((line[4:] for line in data.decode(errors="replace").splitlines()
                              if line.startswith("loc=")), None)
        except OSError:
            out[host] = None
        finally:
            if sock:
                sock.close()
    return out


def prepare(route=None):
    """Return (route, resolver) for scanning from a Russian IP.

    If a VPN is up, bind to the physical interface and check that every trace
    site sees RU. Exits if that's not possible."""
    if route:
        resolver = probe.resolve_via(route.dns, route) if route.dns else None
        _expect_russia(exit_countries(route, resolver), f"through {route}")
        return route, resolver

    seen = exit_countries()
    if all(c in (None, "RU") for c in seen.values()):
        if "RU" not in seen.values():
            print("warning: could not confirm the country, going on anyway", file=sys.stderr)
        return None, None

    route = direct.find()
    if route is None:
        sys.exit("A VPN is on and there is no home connection to go around it. Turn the VPN off and run again.")
    resolver = probe.resolve_via(route.dns, route) if route.dns else None
    _expect_russia(exit_countries(route, resolver), "with the VPN still on")
    print(f"A VPN is on; scanning around it through {route}", file=sys.stderr)
    return route, resolver


def _expect_russia(seen, how):
    if "RU" not in seen.values() or any(c and c != "RU" for c in seen.values()):
        where = ", ".join(f"{h}: {c or 'no answer'}" for h, c in seen.items())
        sys.exit(f"Can't scan as a user in Russia {how} ({where}). Turn the VPN off and run again.")


def load_targets(path, limit=None):
    """Hosts from a file, one per line, in order. A leading rank column is ignored."""
    hosts = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        parts = line.split("#", 1)[0].split()
        if parts:
            hosts.append(parts[-1].lower())
    return hosts[:limit]


def run(targets, out, jobs=64, route=None, resolver=None):
    """Fetch every target not yet in `out` and append the results as JSON lines."""
    out = Path(out)
    done = set()
    if out.exists():
        done = set(records(out))
    todo = [t for t in targets if t not in done]
    print(f"{len(todo)} to check, {len(done)} already done", file=sys.stderr)
    # keep at most jobs*2 futures in flight, submitting 500k at once eats memory
    pending, queue, n = set(), iter(todo), 0
    with out.open("a", encoding="utf-8") as f, ThreadPoolExecutor(jobs) as pool:
        while True:
            for host in queue:
                future = pool.submit(probe.fetch, host, route, resolver)
                future.host = host
                pending.add(future)
                if len(pending) >= jobs * 2:
                    break
            if not pending:
                break
            done_now, pending = wait(pending, return_when=FIRST_COMPLETED)
            for future in done_now:
                f.write(json.dumps(_result(future), ensure_ascii=False) + "\n")
                n += 1
                if n % 100 == 0:
                    f.flush()
                if n % 1000 == 0:
                    print(f"{n}/{len(todo)}", file=sys.stderr)


def _result(future):
    try:
        return future.result()
    except Exception as e:  # noqa: BLE001
        return {"host": future.host, "status": None, "bytes": 0, "stage": "scanner", "ip": None,
                "error": f"{type(e).__name__}: {e}"[:120]}


def records(path):
    """{host: record}. Skips a truncated last line from an interrupted scan."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        out[record["host"]] = record
    return out


def load(*paths):
    out = {}
    for path in paths:
        out.update(records(path))
    return out


def verdict(home: dict, abroad: dict | None) -> str:
    """works, blocked, throttled, geoblocked or unknown."""
    if not abroad or abroad["status"] is None or abroad["status"] >= 500 or abroad.get("error") \
            or "challenge" in abroad.get("marks", []):
        return "unknown"  # broken abroad too, or a bot check
    if home.get("error") and home["status"] is not None:
        home = {**home, "status": None}  # old scans kept the 301 when the redirect target stalled
    if home["status"] is None:
        if _no_answer(home) or _local_error(home.get("error")):
            # DNS timeouts under load; about half of these open on a rerun
            return "unknown"
        if home["stage"] == "body" and 0 < home["bytes"] < abroad["bytes"]:
            return "throttled"
        return "blocked"
    marks, abroad_marks = home.get("marks", []), abroad.get("marks", [])
    if "block" in marks:
        return "blocked"
    if "challenge" in marks:
        return "unknown"
    if "geo" in marks and "geo" not in abroad_marks:
        return "geoblocked"
    # 403/451 at home vs a page (or an API's 401) abroad
    if home["status"] in (403, 451) and abroad["status"] in (200, 401):
        return "geoblocked"
    if home["status"] >= 400 and home["status"] != abroad["status"]:
        return "unknown"  # different errors on each side, can't tell
    return "works"


def _no_answer(record):
    # DNS timeout. An empty answer is different: some services return no A record
    # to Russian resolvers on purpose.
    return record["stage"] == "dns" and "no A record" not in (record.get("error") or "")


def _local_error(error):
    # the scanner lost its own network
    return any(e in (error or "") for e in ("No such device", "Network is unreachable", "No route to host"))


def resource_verdicts(home, abroad):
    """Verdicts for third-party hosts that failed at home.

    Compared against any successful fetch from the same host abroad, since the
    two sides don't always load the same URLs. Returns (verdicts, unchecked)."""
    seen_abroad = {}
    for record in abroad.values():
        # resources of pages, and resources rescanned as targets
        for r in record.get("resources", []) + [record]:
            host = probe.split_target(r["host"])[0]
            if r["status"] and r["status"] < 400:
                seen_abroad.setdefault(host, r)
    out, unchecked = {}, set()
    for record in home.values():
        for r in record.get("resources", []):
            host = probe.split_target(r["host"])[0]
            if r["status"] is not None:
                continue
            if host in seen_abroad:
                out[host] = verdict(r, seen_abroad[host])
            else:
                unchecked.add(r["host"])
    return out, unchecked
