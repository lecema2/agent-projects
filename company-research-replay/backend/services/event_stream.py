import asyncio
import json
import time
from .event_journal import ReplayExpired


async def stream_events(journal, job_id, after=0, poll_interval=.1, heartbeat_interval=15):
    """Each subscriber owns its cursor; reading never consumes another reader's events."""
    last_send = time.monotonic()
    while True:
        try:
            events = journal.read_after(job_id, after)
        except ReplayExpired as exc:
            yield 'data: ' + json.dumps({"type": "error", "code": "replay_expired", "error": str(exc)}) + '\n\n'
            return
        for seq, payload in events:
            yield f'id: {seq}\ndata: {json.dumps(payload, ensure_ascii=False, separators=(",", ":"))}\n\n'
            after = seq
            last_send = time.monotonic()
            if payload.get("terminal") is True:
                return
        if journal.snapshot(job_id).get("status") in journal.TERMINAL:
            # Completion may have committed after the read above. Drain its event first.
            if journal.read_after(job_id, after):
                continue
            return
        if time.monotonic() - last_send >= heartbeat_interval:
            yield ': heartbeat\n\n'
            last_send = time.monotonic()
        await asyncio.sleep(poll_interval)
