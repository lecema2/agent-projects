import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.services.event_journal import EventJournal, ReplayExpired, FutureCursor, parse_cursor
from backend.services.event_stream import stream_events
from backend.services.job_registry import JobRegistry
from backend.services.citation_gate import validate_report


class WorkspaceTemp:
    def __init__(self):
        self.root = ROOT/'tests'/'runtime-tests'
        self.root.mkdir(exist_ok=True)
        self.path = self.root/uuid.uuid4().hex
        self.path.mkdir()
        self.name = str(self.path)

    def cleanup(self):
        assert self.path.resolve().parent == self.root.resolve()
        for file in self.path.iterdir():
            file.unlink()
        self.path.rmdir()


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = WorkspaceTemp()
        self.path = Path(self.tmp.name)/'events.db'
        self.j = EventJournal(self.path, max_events=10)
        self.j.create('job')

    def tearDown(self):
        self.tmp.cleanup()

    def test_persistence_survives_reopening(self):
        self.j.append('job', {'type':'query','text':'业务'})
        self.assertEqual(EventJournal(self.path).read_after('job',0)[0][1]['text'], '业务')

    def test_two_subscribers_read_same_events(self):
        self.j.append('job', {'type':'chunk','chunk':'one'})
        self.assertEqual(self.j.read_after('job',0), self.j.read_after('job',0))
        self.assertEqual(len(self.j.read_after('job',0)),1)

    def test_resume_skips_acknowledged_event(self):
        self.j.append('job', {'chunk':'one'})
        self.j.append('job', {'chunk':'two'})
        self.assertEqual(self.j.read_after('job',1),[(2,{'chunk':'two'})])

    def test_jobs_have_independent_cursors(self):
        self.j.create('other')
        self.j.append('job', {'data':'private-a'})
        self.j.append('other', {'data':'private-b'})
        self.assertEqual(self.j.read_after('other',0),[(1,{'data':'private-b'})])

    def test_concurrent_publishers_get_unique_ordered_ids(self):
        j = EventJournal(self.path,max_events=100)
        with ThreadPoolExecutor(max_workers=5) as pool:
            ids = list(pool.map(lambda i:j.append('job',{'i':i}),range(30)))
        self.assertEqual(sorted(ids),list(range(1,31)))
        self.assertEqual([x[0] for x in j.read_after('job',0)],list(range(1,31)))

    def test_expired_cursor_and_bounded_retention(self):
        for i in range(15): self.j.append('job',{'i':i})
        self.assertEqual(len(self.j.read_after('job',0)),10)
        with self.assertRaises(ReplayExpired): self.j.read_after('job',1)
        self.assertEqual(len(self.j.read_after('job',5)),10)

    def test_future_cursor_is_rejected(self):
        with self.assertRaises(FutureCursor): self.j.read_after('job',1)

    def test_malformed_cursor_is_rejected(self):
        for value in ['', '-1','01','1.0','x','9223372036854775808']:
            with self.subTest(value=value), self.assertRaises(ValueError): parse_cursor(value)
        self.assertEqual(parse_cursor(None),0)
        self.assertEqual(parse_cursor('2'),2)

    def test_unknown_job_is_not_created_by_read(self):
        with self.assertRaises(KeyError): self.j.read_after('missing',0)
        self.assertIsNone(self.j.snapshot('missing'))

    def test_transaction_rolls_back_state_when_event_cannot_be_written(self):
        j=EventJournal(self.path,max_bytes=80)
        with self.assertRaises(ValueError): j.transition('job',{'status':'completed','report':'x'*200})
        self.assertEqual(j.snapshot('job')['status'],'pending')
        self.assertEqual(j.read_after('job',0),[])

    def test_terminal_is_immutable_and_duplicate_is_idempotent(self):
        self.j.transition('job',{'status':'completed','report':'done'})
        self.j.transition('job',{'status':'completed','report':'done','last_update':'new'})
        self.assertEqual(len(self.j.read_after('job',0)),1)
        with self.assertRaises(ValueError): self.j.transition('job',{'status':'processing'})
        with self.assertRaises(ValueError): self.j.append('job',{'chunk':'late'})

    def test_producer_cannot_forge_terminal(self):
        self.j.append('job',{'type':'error','terminal':True})
        self.assertNotIn('terminal',self.j.read_after('job',0)[0][1])

    def test_payload_is_detached_from_producer(self):
        payload={'nested':{'value':'old'}}
        self.j.append('job',payload)
        payload['nested']['value']='changed'
        self.assertEqual(self.j.read_after('job',0)[0][1]['nested']['value'],'old')

    def test_registry_restores_report_without_storing_api_keys(self):
        a=JobRegistry(self.j)
        a['job'].update({'status':'processing','openrouter_api_key':'DO-NOT-STORE'})
        a['job']['events'].append({'type':'research_query'})
        a['job'].update({'status':'completed','report':'saved'})
        b=JobRegistry(EventJournal(self.path))
        self.assertIn('job',b)
        self.assertEqual(b['job']['report'],'saved')
        self.assertNotIn('openrouter_api_key',b['job'])
        self.assertNotIn('DO-NOT-STORE',self.path.read_bytes().decode('utf-8',errors='ignore'))


class StreamTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=WorkspaceTemp()
        self.j=EventJournal(Path(self.tmp.name)/'e.db')
        self.j.create('job')

    async def asyncTearDown(self): self.tmp.cleanup()

    async def test_two_complete_streams_are_identical(self):
        self.j.append('job',{'type':'chunk','chunk':'第一行\n第二行'})
        self.j.transition('job',{'status':'completed','report':'done'})
        async def collect(): return [frame async for frame in stream_events(self.j,'job')]
        a,b=await asyncio.gather(collect(),collect())
        self.assertEqual(a,b)
        self.assertEqual(len(a),2)
        self.assertTrue(a[0].startswith('id: 1\n'))
        self.assertEqual(json.loads(a[0].split('data: ',1)[1])['chunk'],'第一行\n第二行')

    async def test_reconnection_receives_only_remaining_events(self):
        self.j.append('job',{'chunk':'one'})
        self.j.transition('job',{'status':'failed','error':'timeout'})
        frames=[x async for x in stream_events(self.j,'job',1)]
        self.assertEqual(len(frames),1)
        self.assertTrue(frames[0].startswith('id: 2\n'))

    async def test_heartbeat_is_comment_and_stream_can_be_cancelled(self):
        stream=stream_events(self.j,'job',heartbeat_interval=0)
        self.assertEqual(await anext(stream),': heartbeat\n\n')
        await stream.aclose()

    async def test_recoverable_node_error_does_not_end_stream(self):
        self.j.append('job',{'type':'error','error':'optional source unavailable'})
        self.j.transition('job',{'status':'completed','report':'done'})
        self.assertEqual(len([x async for x in stream_events(self.j,'job')]),2)

    async def test_completion_racing_with_empty_read_is_not_lost(self):
        original=self.j.read_after
        raced=False
        def racing_read(job,after):
            nonlocal raced
            rows=original(job,after)
            if not raced:
                raced=True
                self.j.transition(job,{'status':'completed','report':'raced'})
            return rows
        self.j.read_after=racing_read
        frames=[x async for x in stream_events(self.j,'job')]
        self.assertEqual(len(frames),1)
        self.assertIn('raced',frames[0])


class CitationTests(unittest.TestCase):
    def test_registered_link_and_fragment(self):
        result=validate_report('材料 [来源](https://example.org/a#section)', ['https://example.org/a'])
        self.assertEqual(result['linked_sources'],1)

    def test_unregistered_url_is_rejected(self):
        with self.assertRaises(ValueError): validate_report('https://invented.example/a',['https://example.org/a'])

    def test_query_document_ids_are_not_collapsed(self):
        with self.assertRaises(ValueError): validate_report('https://example.org/a?id=2',['https://example.org/a?id=1'])

    def test_missing_references_and_missing_links_are_rejected(self):
        with self.assertRaises(ValueError): validate_report('https://example.org/a',[])
        with self.assertRaises(ValueError): validate_report('无来源文本',['https://example.org/a'])

    def test_source_credentials_are_rejected(self):
        with self.assertRaises(ValueError): validate_report('https://user:secret@example.org/a',['https://user:secret@example.org/a'])


if __name__=='__main__': unittest.main(verbosity=2)
