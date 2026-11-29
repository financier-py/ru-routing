"""Long-running scan of millions of sites, with state in SQLite.

Home sites get two passes at least GAP apart, plus a third if they disagree.
Abroad gets one pass. The two sides run on separate machines; `export` writes
each pass as a normal scan file for tools/findings.py and tools/hostings.py.
"""

import json
import os
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import probe

GAP = 6 * 3600  # between two home passes of the same site
ROUND = 20      # sites per job per round; pause and job count are rechecked between rounds
CONTROL = ["ya.ru", "www.google.com"]

SCHEMA = """
create table if not exists targets (
    host text primary key,
    priority integer not null,
    source text,
    passes integer not null default 0,
    last real,
    unsure integer not null default 0
);
create index if not exists targets_due on targets (passes, priority);
create index if not exists targets_unsure on targets (passes, priority) where unsure;
create table if not exists checks (host text not null, at real not null, record text not null);
create index if not exists checks_host on checks (host);
create index if not exists checks_at on checks (at);
"""


def connect(path):
    db = sqlite3.connect(path, timeout=60)
    db.executescript(SCHEMA)
    return db


def add(db, lines, source):
    """Queue "priority host" lines. Existing hosts keep the lower priority."""
    rows = []
    for line in lines:
        parts = line.split()
        if len(parts) == 2 and not line.startswith("#"):
            rows.append((parts[1].lower(), int(parts[0]), source))
    db.executemany("""insert into targets (host, priority, source) values (?, ?, ?)
                      on conflict (host) do update set priority = min(priority, excluded.priority)""", rows)
    db.commit()
    return len(rows)


def due(db, side, limit, now):
    """Hosts due for their next pass, lowest priority number first."""
    first = "select host, priority from targets where passes = 0 order by priority limit :n"
    if side == "abroad":
        return [host for host, _ in db.execute(first, {"n": limit})]
    # three LIMITed subqueries; a single OR query makes SQLite sort the whole table
    query = f"""select host from (
                    select * from ({first})
                    union all select * from (select host, priority from targets
                        where passes = 1 and last < :due order by priority limit :n)
                    union all select * from (select host, priority from targets
                        where passes = 2 and unsure and last < :due order by priority limit :n))
                order by priority limit :n"""
    return [row[0] for row in db.execute(query, {"n": limit, "due": now - GAP})]


def outcome(record):
    """Coarse result of a pass; a third pass is scheduled when two of these differ."""
    if record["status"] is None or record.get("error"):
        return f"failed at {record.get('stage')}"
    marks = ",".join(sorted(record.get("marks", [])))
    return f"{record['status'] // 100}xx {marks}"


def record_check(db, host, record, now):
    db.execute("insert into checks values (?, ?, ?)", (host, now, json.dumps(record, ensure_ascii=False)))
    passes, = db.execute("select passes from targets where host = ?", (host,)).fetchone()
    unsure = 0
    if passes == 1:
        first = json.loads(db.execute("select record from checks where host = ? order by at limit 1",
                                      (host,)).fetchone()[0])
        unsure = int(outcome(first) != outcome(record))
    db.execute("update targets set passes = passes + 1, last = ?, unsure = ? where host = ?",
               (now, unsure, host))


def jobs_now(day, night, hours, hour=None):
    start, end = hours
    hour = time.localtime().tm_hour if hour is None else hour
    at_night = start <= hour < end if start <= end else hour >= start or hour < end
    return night if at_night else day


def network_up(route, resolver):
    return any(probe.fetch(host, route, resolver, deep=False)["status"] for host in CONTROL)


def status(db, side, path, state):
    by_passes = dict(db.execute("select passes, count(*) from targets group by passes"))
    unsure, = db.execute("select count(*) from targets where unsure").fetchone()
    last_hour, = db.execute("select count(*) from checks where at > ?", (time.time() - 3600,)).fetchone()
    data = {"side": side, "targets": sum(by_passes.values()),
            "checked": sum(n for p, n in by_passes.items() if p > 0),
            "twice": sum(n for p, n in by_passes.items() if p > 1),
            "unsure": unsure, "last_hour": last_hour, "updated": int(time.time()), **state}
    tmp = Path(f"{path}.tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def run(path, side, day_jobs, night_jobs, night_hours, route=None, resolver=None, pause_file=None,
        status_file=None):
    db = connect(path)
    state = {}
    while True:
        if pause_file and Path(pause_file).exists():
            state = {"paused": Path(pause_file).read_text(encoding="utf-8").strip() or "paused"}
        elif side == "home" and not network_up(route, resolver):
            state = {"paused": "no home connection"}
        else:
            jobs = jobs_now(day_jobs, night_jobs, night_hours)
            hosts = due(db, side, jobs * ROUND, time.time())
            if not hosts:
                state = {"paused": "nothing due"}
            else:
                state = {"jobs": jobs, "at": hosts[-1]}
                with ThreadPoolExecutor(jobs) as pool:
                    for host, record in zip(hosts, pool.map(lambda h: _fetch(h, route, resolver), hosts)):
                        record_check(db, host, record, time.time())
                db.commit()
        if status_file:
            status(db, side, status_file, state)
        if "paused" in state:
            print(state["paused"], file=sys.stderr, flush=True)
            time.sleep(300)


def _fetch(host, route, resolver):
    try:
        return probe.fetch(host, route, resolver)
    except Exception as e:  # noqa: BLE001
        return {"host": host, "status": None, "bytes": 0, "stage": "scanner", "ip": None,
                "error": f"{type(e).__name__}: {e}"[:120]}


def export(path, out):
    """Write pass-1.jsonl, pass-2.jsonl, ... and return {pass: count}."""
    db = connect(path)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files, counts, seen = {}, {}, {}
    for host, record in db.execute("select host, record from checks order by host, at"):
        n = seen[host] = seen.get(host, 0) + 1
        if n not in files:
            files[n] = (out / f"pass-{n}.jsonl").open("w", encoding="utf-8")
        files[n].write(record + "\n")
        counts[n] = counts.get(n, 0) + 1
    for f in files.values():
        f.close()
    return counts
