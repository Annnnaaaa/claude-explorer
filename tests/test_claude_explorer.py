"""Tests for claude_explorer. Run with `python -m pytest tests/` or `python -m unittest`."""

import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import claude_explorer as ce  # noqa: E402

SID = '11111111-2222-3333-4444-555555555555'
CWD = r'C:\repos\my-app' if os.name == 'nt' else '/home/me/repos/my-app'


def rec(**kw):
    base = {'sessionId': SID, 'cwd': CWD, 'gitBranch': 'main', 'version': '2.1.0',
            'userType': 'external', 'entrypoint': 'claude-desktop'}
    base.update(kw)
    return base


def write_jsonl(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
        f.write('not json\n')  # malformed lines must be skipped


def usage(inp, out, cr=0, cw=0):
    return {'input_tokens': inp, 'output_tokens': out,
            'cache_read_input_tokens': cr, 'cache_creation_input_tokens': cw}


def make_fixture(root):
    claude = root / '.claude'
    desktop = root / 'desktop'
    proj = claude / 'projects' / ce.encode_project_key(CWD)
    records = [
        {'type': 'custom-title', 'customTitle': 'Transcript title', 'sessionId': SID},
        rec(type='user', uuid='u1', timestamp='2026-10-01T10:00:00.000Z',
            message={'role': 'user', 'content': 'Привет — Բարև — 你好, please fix the bug'}),
        rec(type='user', uuid='m1', isMeta=True, timestamp='2026-10-01T10:00:00.500Z',
            message={'role': 'user', 'content': 'Caveat: meta message'}),
        # one API response streamed as two records with the same message id
        rec(type='assistant', uuid='a1', timestamp='2026-10-01T10:00:01.000Z',
            message={'id': 'msg_1', 'role': 'assistant', 'model': 'claude-opus-5',
                     'content': [{'type': 'thinking', 'thinking': 'Let me look'}], 'usage': usage(10, 5, 100, 20)}),
        rec(type='assistant', uuid='a2', timestamp='2026-10-01T10:00:02.000Z',
            message={'id': 'msg_1', 'role': 'assistant', 'model': 'claude-opus-5',
                     'content': [{'type': 'tool_use', 'id': 'tu1', 'name': 'Bash', 'input': {'command': 'ls'}}],
                     'usage': usage(10, 50, 100, 20)}),
        rec(type='user', uuid='r1', timestamp='2026-10-01T10:00:03.000Z',
            message={'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': 'tu1', 'content': 'file.txt'}]}),
        rec(type='assistant', uuid='a3', timestamp='2026-10-01T10:00:04.000Z',
            message={'id': 'msg_2', 'role': 'assistant', 'model': 'claude-opus-5',
                     'content': [{'type': 'tool_use', 'id': 'tu2', 'name': 'Agent',
                                  'input': {'description': 'Explore', 'prompt': 'look around'}}],
                     'usage': usage(1, 2)}),
        rec(type='user', uuid='r2', timestamp='2026-10-01T10:00:09.000Z',
            message={'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': 'tu2', 'content': 'done'}]}),
        rec(type='user', uuid='c1', timestamp='2026-10-01T10:01:00.000Z',
            message={'role': 'user', 'content': '<command-name>/review</command-name><command-args>now</command-args>'}),
        rec(type='user', uuid='e1', timestamp='2026-10-01T10:01:01.000Z', origin={'kind': 'task-notification'},
            message={'role': 'user', 'content': '<task-notification><summary>Agent done</summary></task-notification>'}),
        rec(type='assistant', uuid='a4', timestamp='2026-10-01T10:02:00.000Z',
            message={'id': 'msg_3', 'role': 'assistant', 'model': 'claude-sonnet-5',
                     'content': [{'type': 'text', 'text': 'Fixed it.\n\nShould I also add tests?'}],
                     'usage': usage(3, 7)}),
    ]
    write_jsonl(proj / (SID + '.jsonl'), records)
    # subagent transcript linked to the Agent tool call
    sub = proj / SID / 'subagents'
    write_jsonl(sub / 'agent-abc123.jsonl', [
        rec(type='user', uuid='s1', isSidechain=True, timestamp='2026-10-01T10:00:05.000Z',
            message={'role': 'user', 'content': 'look around'}),
        rec(type='assistant', uuid='s2', isSidechain=True, timestamp='2026-10-01T10:00:06.000Z',
            message={'id': 'msg_s', 'role': 'assistant', 'model': 'claude-haiku-4-5',
                     'content': [{'type': 'text', 'text': 'Found 3 files'}], 'usage': usage(4, 8)}),
    ])
    (sub / 'agent-abc123.meta.json').write_text(json.dumps(
        {'agentType': 'Explore', 'description': 'Explore', 'toolUseId': 'tu2'}), encoding='utf-8')
    # memory, tasks, settings
    (proj / 'memory').mkdir()
    (proj / 'memory' / 'MEMORY.md').write_text('- [Note](note.md) — Ünïcödé', encoding='utf-8')
    tasks = claude / 'tasks' / SID
    tasks.mkdir(parents=True)
    (tasks / '1.json').write_text(json.dumps({'id': '1', 'subject': 'Write docs', 'status': 'pending'}), encoding='utf-8')
    (tasks / '2.json').write_text(json.dumps({'id': '2', 'subject': 'Ship', 'status': 'completed'}), encoding='utf-8')
    (claude / 'settings.json').write_text('{"model": "opus"}', encoding='utf-8')
    (claude / 'CLAUDE.md').write_text('# Global rules', encoding='utf-8')
    # desktop app metadata
    meta_dir = desktop / 'claude-code-sessions' / 'acct' / 'org'
    meta_dir.mkdir(parents=True)
    (meta_dir / 'local_x.json').write_text(json.dumps({
        'sessionId': 'local_x', 'cliSessionId': SID, 'title': 'Desktop title', 'isArchived': False,
        'model': 'claude-opus-5', 'createdAt': 1790000000000, 'lastActivityAt': 1790000100000,
        'postTurnSummary': {'status_category': 'blocked', 'status_detail': 'Waiting', 'needs_action': 'Approve the deploy'},
        'backgroundTaskSuggestions': [{'id': 't1', 'title': 'Add CI', 'prompt': 'Set up CI'},
                                      {'id': 't2', 'title': 'Started already', 'prompt': 'x'}],
        'resolvedBackgroundTaskSuggestions': {'t2': 'started'},
    }), encoding='utf-8')
    (desktop / 'plan-usage-history.json').write_text(json.dumps(
        {'version': 2, 'samples': [{'t': 1790000000000, 'u': {'fh': 10, 'sd': 40}}]}), encoding='utf-8')
    return claude, desktop


class ExplorerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.claude, self.desktop = make_fixture(self.tmp)
        self.store = ce.Store(self.claude, self.desktop, use_cache=False, checklist_path=self.tmp / 'checklist.json')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_reads_utf8_regardless_of_locale(self):
        items = ce.safe_read_jsonl(self.claude / 'projects' / ce.encode_project_key(CWD) / (SID + '.jsonl'))
        self.assertTrue(any('Привет' in json.dumps(i, ensure_ascii=False) for i in items))

    def test_index_summary(self):
        idx = self.store.public_index()
        self.assertEqual(len(idx['sessions']), 1)
        s = idx['sessions'][0]
        self.assertEqual(s['title'], 'Desktop title')           # desktop title wins
        self.assertEqual(s['projectName'], 'my-app')            # from cwd, not the dashed dir name
        self.assertEqual(s['prompts'], 2)                        # prompt + slash command; meta/events excluded
        self.assertEqual(s['agents'], 1)
        # msg_1 counted once using its last usage; subagent usage merged in
        self.assertEqual(s['models']['claude-opus-5'], [11, 52, 100, 20])
        self.assertEqual(s['models']['claude-haiku-4-5'], [4, 8, 0, 0])
        self.assertEqual(s['needsAction'], 'Approve the deploy')
        self.assertEqual([x['title'] for x in s['suggestions']], ['Add CI'])
        self.assertIn('Should I also add tests?', s['lastQuestion'])
        self.assertEqual(s['tools'].get('Bash'), 1)

    def test_conversation_structure(self):
        conv = self.store.conversation(SID)
        kinds = [i['kind'] for i in conv['items']]
        self.assertEqual(kinds, ['user', 'assistant', 'assistant', 'command', 'event', 'assistant'])
        first = conv['items'][1]
        self.assertEqual(first['uuids'], ['a1', 'a2'])          # merged by message id
        tool = first['blocks'][1]
        self.assertEqual((tool['name'], tool['result']), ('Bash', 'file.txt'))
        agent = conv['items'][2]['blocks'][0]
        self.assertEqual(agent['agentId'], 'abc123')
        self.assertEqual(conv['items'][3]['text'], '/review now')

    def test_subagent_and_path_safety(self):
        sub = self.store.subagent(SID, 'abc123')
        self.assertEqual(sub['meta']['agentType'], 'Explore')
        self.assertEqual(sub['items'][-1]['blocks'][0]['text'], 'Found 3 files')
        self.assertIsNone(self.store.subagent(SID, '../../etc'))
        self.assertIsNone(self.store.conversation('../secret'))

    def test_search(self):
        r = self.store.search('ПРИВЕТ bug')
        self.assertEqual(r['total'], 1)
        self.assertEqual(r['results'][0]['hits'][0]['uuid'], 'u1')
        self.assertEqual(self.store.search('file.txt')['total'], 0)
        self.assertEqual(self.store.search('file.txt', include_tools=True)['total'], 1)

    def test_misc(self):
        m = self.store.misc()
        self.assertEqual(m['settings'], {'model': 'opus'})
        self.assertEqual(m['tasks'][0]['items'][0]['subject'], 'Write docs')
        names = [d['name'] for d in m['memory']]
        self.assertIn('CLAUDE.md', names)
        self.assertIn('MEMORY.md', names)
        self.assertEqual(m['planUsage'][0]['fh'], 10)

    def test_index_cache_roundtrip(self):
        cache = self.tmp / 'cache.json'
        orig = ce.get_cache_path
        ce.get_cache_path = lambda: cache
        try:
            ce.Store(self.claude, self.desktop).index()
            self.assertTrue(cache.exists())
            idx = ce.Store(self.claude, self.desktop).public_index()
            self.assertEqual(idx['sessions'][0]['prompts'], 2)
        finally:
            ce.get_cache_path = orig

    def test_static_export(self):
        out = self.tmp / 'out.html'
        ce.build_static(self.store, out)
        html = out.read_text(encoding='utf-8')
        self.assertIn('Привет', html)
        self.assertNotIn('%%STATIC_DATA%%', html)
        self.assertNotIn('</script><', html.split('window.__STATIC__ = ', 1)[1].split(';</script>', 1)[0])

    def test_server_endpoints(self):
        server = ce.ThreadingServer(('127.0.0.1', 0), ce.make_handler(self.store))
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        base = 'http://127.0.0.1:%d' % server.server_address[1]
        try:
            get = lambda p: json.loads(urllib.request.urlopen(base + p).read().decode('utf-8'))
            self.assertEqual(len(get('/api/index')['sessions']), 1)
            self.assertEqual(get('/api/session/' + SID)['id'], SID)
            self.assertEqual(get('/api/search?q=bug')['total'], 1)
            self.assertEqual(len(get('/api/prompts')), 2)
            html = urllib.request.urlopen(base + '/').read().decode('utf-8')
            self.assertIn('window.__STATIC__ = null', html)
            req = urllib.request.Request(base + '/api/index', headers={'Host': 'evil.example.com'})
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(req)
            self.assertEqual(cm.exception.code, 403)
        finally:
            server.shutdown()
            server.server_close()

    def test_extract_handoffs(self):
        text = """All done and tested.

## What I did
- Fixed the build

## What's left for you
1. **Push the repo.** CI needs it.
   ```bash
   git push
   ```

2. Buy a test ticket
   - on a phone
3. [x] Merge

Publish it first, or CI fails.
- not part of the list

**Still left:**
- Renew the domain
- Payment is untested

**Before you deploy:**
- The old bundle still works

## Two things you need to know
- It is slow
"""
        got = ce.extract_handoffs(text)
        self.assertEqual([(s['head'], [i['you'] for i in s['items']]) for s in got],
                         [("What's left for you", [True, True]), ('Still left', [True, False]), ('Before you deploy', [False])])
        first = got[0]['items'][0]
        self.assertIn('git push', first['d'])
        self.assertIn('on a phone', got[0]['items'][1]['d'])
        # the same item keeps its key when only markup or links change
        self.assertEqual(ce.item_key('**Push** [the repo](a.md)'), ce.item_key('push [the repo](b.md)'))
        self.assertTrue(ce.extract_handoffs('**Ուղարկելու համար**\n1. Սեղմեք կոճակը')[0]['items'][0]['you'])
        self.assertTrue(ce.extract_handoffs('Вам нужно сделать:\n- Обновить ключ')[0]['items'][0]['you'])
        self.assertTrue(ce.extract_handoffs('**Fill these in before you present:**\n- Slide 12')[0]['items'][0]['you'])
        self.assertTrue(ce.extract_handoffs('## Not done\n- Pushing is left to you')[0]['items'][0]['you'])
        self.assertEqual(ce.extract_handoffs('Plain answer:\n- one\n- two'), [])

    def test_handoffs_come_from_the_end_of_a_turn(self):
        p = self.tmp / 'h.jsonl'
        say = lambda u, text: rec(type='assistant', uuid=u, timestamp='2026-10-01T10:00:00Z',
                                  message={'id': u, 'role': 'assistant', 'content': [{'type': 'text', 'text': text}]})
        ask = lambda u, text: rec(type='user', uuid=u, timestamp='2026-10-01T10:00:00Z', message={'role': 'user', 'content': text})
        write_jsonl(p, [ask('1', 'go'), say('2', 'Still to do:\n- Write the parser'), say('3', 'To deploy:\n1. Set the key'),
                        ask('4', 'thanks'), say('5', 'To deploy:\n1. Set the key\n2. Run it'), ask('6', 'done'), say('7', 'Great.')])
        s = ce.summarize_transcript(p)
        self.assertEqual([h['uuid'] for h in s['handoffs']], ['3', '5'])
        self.assertEqual([h['prompts'] for h in s['handoffs']], [1, 2])
        self.assertEqual(s['prompts'], 3)       # so one reply followed the newest list

    def test_checklist_file(self):
        path = self.tmp / 'state' / 'checklist.json'
        c = ce.Checklist(path)
        self.assertEqual(c.read(), {'done': {}, 'notes': []})
        c.update({'op': 'tick', 'keys': ['a', 'b'], 'on': True})
        c.update({'op': 'tick', 'keys': ['a'], 'on': False})
        c.update({'op': 'import', 'done': {'old': 5}})
        note = c.update({'op': 'add', 'text': ' Զանգել ', 'project': 'p'})['notes'][0]
        self.assertEqual((note['text'], note['project']), ('Զանգել', 'p'))
        d = ce.Checklist(path).read()
        self.assertEqual((sorted(d['done']), d['done']['old']), (['b', 'old'], 5))
        self.assertEqual(c.update({'op': 'remove', 'id': note['id']})['notes'], [])
        with self.assertRaises(ValueError):
            c.update({'op': 'nope'})
        # a damaged file is reported, never overwritten
        path.write_text('{broken', encoding='utf-8')
        with self.assertRaises(ValueError):
            c.update({'op': 'tick', 'keys': ['x'], 'on': True})
        self.assertEqual(path.read_text(encoding='utf-8'), '{broken')

    def test_checklist_endpoint(self):
        server = ce.ThreadingServer(('127.0.0.1', 0), ce.make_handler(self.store))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = 'http://127.0.0.1:%d/api/checklist' % server.server_address[1]
        body = json.dumps({'op': 'tick', 'keys': ['k'], 'on': True}).encode()
        try:
            req = urllib.request.Request(url, body, {'Content-Type': 'application/json'})
            self.assertIn('k', json.loads(urllib.request.urlopen(req).read())['done'])
            self.assertIn('k', json.loads(urllib.request.urlopen(url).read())['done'])
            evil = urllib.request.Request(url, body, {'Content-Type': 'application/json', 'Origin': 'http://evil.example.com'})
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(evil)
            self.assertEqual(cm.exception.code, 403)
        finally:
            server.shutdown()
            server.server_close()

    def test_parse_ts_variants(self):
        self.assertIsNotNone(ce.parse_ts('2026-10-01T10:00:00.1Z'))
        self.assertIsNotNone(ce.parse_ts(1790000000000))
        self.assertIsNone(ce.parse_ts('garbage'))

    def test_project_root_collapses_worktrees(self):
        self.assertEqual(ce.project_root(r'C:\repos\app\.claude\worktrees\brave-fox'), r'C:\repos\app')
        self.assertEqual(ce.project_root('/repos/app/.claude/worktrees/x'), '/repos/app')


class FakeOllama:
    """Tiny stand-in for the Ollama API: bag-of-words embeddings + a canned streamed chat."""

    def __init__(self, models=('embeddinggemma:latest', 'gemma3:4b')):
        import http.server
        import re as _re
        self.models = list(models)
        self.embed_calls = 0
        fake = self

        def vec(text):
            v = [0.0] * 64
            for w in _re.findall(r'\w+', text.lower()):
                v[sum(map(ord, w)) % 64] += 1.0
            return v

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _out(self, obj, ctype='application/json'):
                body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
                self.send_response(200)
                self.send_header('Content-Type', ctype)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self._out({'models': [{'name': m} for m in fake.models]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                if self.path == '/api/embed':
                    fake.embed_calls += 1
                    self._out({'embeddings': [vec(t) for t in body['input']]})
                elif self.path == '/api/chat':
                    lines = [{'message': {'content': 'You fixed it '}}, {'message': {'content': 'in [1].'}}, {'done': True}]
                    self._out(b''.join(json.dumps(x).encode() + b'\n' for x in lines), 'application/x-ndjson')

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
        self.url = 'http://127.0.0.1:%d' % self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.claude, self.desktop = make_fixture(self.tmp)
        self.store = ce.Store(self.claude, self.desktop, use_cache=False, checklist_path=self.tmp / 'checklist.json')
        self.fake = FakeOllama()
        self.sem = ce.SemanticIndex(self.store, ollama_url=self.fake.url, cache_dir=self.tmp / 'sem')

    def tearDown(self):
        self.fake.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self):
        self.assertTrue(self.sem.start_build())
        for _ in range(200):
            if not self.sem.progress['running']:
                break
            threading.Event().wait(0.02)
        self.assertIsNone(self.sem.progress['error'])

    def test_helpers(self):
        self.assertEqual(ce.match_model('embeddinggemma', ['embeddinggemma:latest']), 'embeddinggemma:latest')
        self.assertEqual(ce.match_model('gemma3:4b', ['gemma3:1b', 'gemma3:4b']), 'gemma3:4b')
        self.assertIsNone(ce.match_model('gemma3:4b', ['gemma3:1b']))
        self.assertTrue(ce.is_embedding_model('nomic-embed-text:latest'))
        self.assertFalse(ce.is_embedding_model('gemma3:4b'))
        chunks = ce.split_chunks(('para ' * 100 + '\n\n') * 10, size=1200)
        self.assertTrue(all(len(c) <= 1200 for c in chunks) and len(chunks) > 1)

    def test_keyword_boosts_favor_rare_words(self):
        texts = ['what did we do for the build', 'what did we do for the tests', 'postgres it is', 'what did they say']
        b = ce.keyword_boosts('What did we do about Postgres?', texts)
        self.assertEqual(max(range(4), key=b.__getitem__), 2)
        self.assertLessEqual(max(b), 0.1)
        # punctuation is ignored, and only word starts match
        b = ce.keyword_boosts('app?', ['the app works', 'happy path', 'none'])
        self.assertGreater(b[0], 0)
        self.assertEqual(b[1], 0)
        self.assertEqual(ce.keyword_boosts('??', ['a']), [0.0])

    def test_repeated_passages_are_returned_once(self):
        self.build()
        sem = self.sem
        sem._swap(sem.loaded_model, sem.meta * 2, sem.vecs * 2, sem.dim)
        texts = [m['t'] for _, m in sem._top('please fix bug', 50)]
        self.assertEqual(len(texts), len(set(texts)))

    def test_status_without_ollama(self):
        sem = ce.SemanticIndex(self.store, ollama_url='http://127.0.0.1:9', cache_dir=self.tmp / 'x')
        st = sem.status()
        self.assertFalse(st['ollama'])
        self.assertEqual(st['chunks'], 0)
        with self.assertRaises(RuntimeError):
            sem.search('anything')

    def test_build_search_and_incremental_reuse(self):
        self.build()
        st = self.sem.status()
        self.assertEqual((st['embedModel'], st['chatModel']), ('embeddinggemma:latest', 'gemma3:4b'))
        self.assertGreaterEqual(st['chunks'], 2)
        r = self.sem.search('please fix bug')
        self.assertEqual(r['results'][0]['hits'][0]['uuid'], 'u1')
        # a fresh index object reuses stored vectors and embeds nothing new
        calls = self.fake.embed_calls
        sem2 = ce.SemanticIndex(self.store, ollama_url=self.fake.url, cache_dir=self.tmp / 'sem')
        sem2.start_build()
        for _ in range(200):
            if not sem2.progress['running']:
                break
            threading.Event().wait(0.02)
        self.assertEqual(sem2.progress['total'], 0)
        self.assertEqual(self.fake.embed_calls, calls)

    def test_ask_streams_sources_then_answer(self):
        self.build()
        events = list(self.sem.ask('how did we fix the bug?'))
        self.assertIn('sources', events[0])
        self.assertEqual(events[0]['model'], 'gemma3:4b')
        self.assertEqual(''.join(e.get('delta', '') for e in events), 'You fixed it in [1].')
        self.assertTrue(events[-1].get('done'))

    def test_http_endpoints(self):
        self.build()
        server = ce.ThreadingServer(('127.0.0.1', 0), ce.make_handler(self.store, self.sem))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = 'http://127.0.0.1:%d' % server.server_address[1]
        try:
            st = json.loads(urllib.request.urlopen(base + '/api/semantic/status').read())
            self.assertTrue(st['ollama'])
            r = json.loads(urllib.request.urlopen(base + '/api/semantic/search?q=fix%20bug').read())
            self.assertTrue(r['semantic'])
            req = urllib.request.Request(base + '/api/ask', data=json.dumps({'question': 'fix?'}).encode(),
                                         headers={'Content-Type': 'application/json'})
            lines = [json.loads(l) for l in urllib.request.urlopen(req).read().decode().splitlines() if l.strip()]
            self.assertIn('sources', lines[0])
            self.assertTrue(lines[-1]['done'])
            # cross-site style request (text/plain, foreign Origin) is refused
            bad = urllib.request.Request(base + '/api/semantic/index', data=b'{}',
                                         headers={'Content-Type': 'text/plain'})
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(bad)
            self.assertEqual(cm.exception.code, 403)
            cm.exception.close()
            bad = urllib.request.Request(base + '/api/semantic/index', data=b'{}',
                                         headers={'Content-Type': 'application/json', 'Origin': 'https://evil.example'})
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(bad)
            cm.exception.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    unittest.main()
