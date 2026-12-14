"""本地基准：逐条写 vs 单事务批量写、重放、游标尾读、存储占用。"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.services.event_journal import EventJournal  # noqa: E402

PAYLOAD = {
    "type": "progress",
    "step": "collecting",
    "source": "news",
    "text": "企业调研节点返回的中间结果，用于模拟真实事件体量。",
}


def fresh(name, n):
    d = Path(__file__).resolve().parent / "_bench_tmp"
    d.mkdir(parents=True, exist_ok=True)
    db = d / f"{name}.db"
    if db.exists():
        db.unlink()
    for suffix in ("-wal", "-shm"):
        p = Path(str(db) + suffix)
        if p.exists():
            p.unlink()
    return db


def main():
    n = 2000

    db = fresh("single", n)
    j = EventJournal(db, max_events=n + 10)
    j.create("job")
    t0 = time.perf_counter()
    for i in range(n):
        j.append("job", {**PAYLOAD, "i": i})
    single_s = time.perf_counter() - t0
    print(f"single append {n}: {single_s*1000:.0f} ms -> {n/single_s:.0f} events/s")

    db = fresh("batch", n)
    k = EventJournal(db, max_events=n + 10)
    k.create("job")
    t0 = time.perf_counter()
    k.append_many("job", [{**PAYLOAD, "i": i} for i in range(n)])
    batch_s = time.perf_counter() - t0
    print(f"batch append {n}: {batch_s*1000:.0f} ms -> {n/batch_s:.0f} events/s (x{n/single_s and single_s/batch_s:.0f})")

    t0 = time.perf_counter()
    rows = k.read_after("job", 0)
    replay_ms = (time.perf_counter() - t0) * 1000
    print(f"replay {len(rows)}: {replay_ms:.1f} ms")

    t0 = time.perf_counter()
    for _ in range(200):
        k.read_after("job", n - 10)
    tail_ms = (time.perf_counter() - t0) * 1000
    print(f"tail read x200 (10 events each): {tail_ms:.0f} ms -> {tail_ms/200*1000:.0f} us/op")

    size = db.stat().st_size
    print(f"db bytes: {size} -> {size/n:.0f} B/event")

    cold = EventJournal(db, max_events=n + 10)
    t0 = time.perf_counter()
    cold.read_after("job", 0)
    print(f"cold replay after reopen: {(time.perf_counter()-t0)*1000:.1f} ms")

    print("status", json.dumps({"speedup": round(single_s / batch_s, 1)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
