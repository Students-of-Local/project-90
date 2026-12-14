"""Tests for the repo-level d1-2B batch search and filter CLI (scripts/d1_search_filter.py).

A stub decision server stands in for d1-2B in the deterministic tests, and one live test runs the
real server on 127.0.0.1:8095 when it is up. A stub LFM server records every prompt it receives,
which is how the tests prove non-matches are dropped BEFORE the handoff.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import socket
import statistics
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "scripts" / "d1_search_filter.py"
_spec = importlib.util.spec_from_file_location("d1_search_filter", PATH)
cli = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = cli
_spec.loader.exec_module(cli)

LIVE_URL = "http://127.0.0.1:8095"

BATCH = [
    {
        "id": "eml-1187",
        "kind": "email",
        "source": "mail",
        "subject": "Approval needed for wire transfer 5521",
        "body": "Please approve the wire transfer of 41,250 dollars before 5pm today. This is urgent.",
    },
    {
        "id": "eml-9021",
        "kind": "email",
        "source": "mail",
        "subject": "Facilities newsletter, April",
        "body": "The quarterly facilities newsletter is attached. FYI only.",
    },
    {
        "id": "call-8831",
        "kind": "call",
        "source": "voicemail",
        "transcript": "This is Marcus. The lease renewal is ready and I need the wire transfer confirmed.",
    },
    {
        "id": "img-2291",
        "kind": "image",
        "source": "camera",
        "filename": "IMG_2291.heic",
        "caption": "Photo of a paper receipt from Harbor Hardware, total 84.17.",
    },
]


def write_batch(directory: Path, rows: list[dict]) -> Path:
    path = directory / "batch.jsonl"
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    return path


class StubServer(ThreadingHTTPServer):
    """A loopback HTTP server that records every POST body; role picks the reply shape."""

    def __init__(self, role: str) -> None:
        self.role = role
        self.requests: list[dict] = []
        self._lock = threading.Lock()
        super().__init__(("127.0.0.1", 0), StubHandler)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"

    def record(self, entry: dict) -> None:
        with self._lock:
            self.requests.append(entry)


class StubHandler(BaseHTTPRequestHandler):
    server: StubServer

    def log_message(self, *_args) -> None:
        pass

    def do_POST(self) -> None:  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.record({"path": self.path, "body": body})
        if self.server.role == "decision":
            record = str(body.get("state", "")).partition("RECORD:")[2].casefold()
            hit = "wire transfer" in record
            answers = {"relevant": {"type": "noul", "noul": 0.96 if hit else 0.04}}
            payload = json.dumps({"model": "stub-d1", "answers": answers}).encode()
        else:
            payload = json.dumps(
                {"message": {"role": "assistant", "content": "matched summary"}}
            ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def start_server(test: unittest.TestCase, role: str) -> StubServer:
    server = StubServer(role)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    test.addCleanup(thread.join, 5)
    test.addCleanup(server.server_close)
    test.addCleanup(server.shutdown)
    return server


def run_main(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


def live_up() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", 8095), timeout=0.5):
            return True
    except OSError:
        return False


class TempBatch(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)


class StateAndBatch(TempBatch):
    def test_item_state_renders_query_and_record_lines(self):
        state = cli.item_state("wire transfer", BATCH[0])
        self.assertTrue(state.startswith('QUERY: "wire transfer"\nRECORD:\n'))
        self.assertIn("kind: email", state)
        self.assertIn("subject: Approval needed for wire transfer 5521", state)

    def test_item_state_maps_plain_text_to_body(self):
        state = cli.item_state(
            "refund", {"id": "x", "text": "Please   refund the order."}
        )
        self.assertIn("body: Please refund the order.", state)

    def test_read_batch_jsonl_and_array(self):
        jsonl = write_batch(self.dir, BATCH)
        self.assertEqual(
            [item["id"] for item in cli.read_batch(jsonl)], [row["id"] for row in BATCH]
        )
        array = self.dir / "batch.json"
        array.write_text(json.dumps(BATCH), encoding="utf-8")
        self.assertEqual(len(cli.read_batch(array)), 4)

    def test_read_batch_assigns_ids_and_rejects_non_objects(self):
        path = self.dir / "b.jsonl"
        path.write_text('{"subject": "no id here"}\n', encoding="utf-8")
        self.assertEqual(cli.read_batch(path)[0]["id"], "item-1")
        bad = self.dir / "bad.jsonl"
        bad.write_text("[1, 2]\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            cli.read_batch(bad)


class Ranking(unittest.TestCase):
    def hit(self, name: str, probability: float) -> cli.Hit:
        return cli.Hit(id=name, probability=probability, latency_ms=1.0, state="s")

    def test_rank_orders_by_probability_and_drops_below_threshold(self):
        hits = [
            self.hit("a", 0.51),
            self.hit("b", 0.99),
            self.hit("c", 0.49),
            self.hit("d", 0.5),
        ]
        matches, dropped = cli.rank(hits, 0.5)
        self.assertEqual([hit.id for hit in matches], ["b", "a", "d"])
        self.assertEqual([hit.id for hit in dropped], ["c"])

    def test_threshold_is_inclusive_at_the_boundary(self):
        matches, dropped = cli.rank([self.hit("edge", 0.5)], 0.5)
        self.assertEqual([hit.id for hit in matches], ["edge"])
        self.assertEqual(dropped, [])


class PipelineWithStubs(TempBatch):
    def test_pipeline_ranks_matches_and_keeps_dropped_records_local(self):
        decision = start_server(self, "decision")
        lfm = start_server(self, "lfm")
        batch = write_batch(self.dir, BATCH)
        code, out, err = run_main(
            [
                "--query",
                "wire transfer",
                "--batch",
                str(batch),
                "--base-url",
                decision.url,
                "--json",
                "--handoff-url",
                lfm.url,
                "--handoff-model",
                "stub-lfm",
            ]
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["items"], 4)
        self.assertEqual(report["matched"], 2)
        self.assertEqual(
            [row["id"] for row in report["matches"]], ["eml-1187", "call-8831"]
        )
        self.assertEqual(report["dropped_ids"], ["eml-9021", "img-2291"])
        self.assertGreater(report["matches"][0]["probability"], 0.9)

        sent = [entry["body"]["messages"][0]["content"] for entry in lfm.requests]
        self.assertEqual(len(sent), 2)
        joined = "\n".join(sent)
        self.assertIn("eml-1187", joined)
        self.assertIn("call-8831", joined)
        self.assertNotIn("Facilities newsletter", joined)
        self.assertNotIn("Harbor Hardware", joined)
        self.assertTrue(
            all(entry["body"]["model"] == "stub-lfm" for entry in lfm.requests)
        )

    def test_pipeline_makes_exactly_one_decision_request_per_item(self):
        decision = start_server(self, "decision")
        batch = write_batch(self.dir, BATCH)
        code, _out, err = run_main(
            [
                "--query",
                "wire transfer",
                "--batch",
                str(batch),
                "--base-url",
                decision.url,
            ]
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(len(decision.requests), 4)
        self.assertTrue(
            all("questions" in entry["body"] for entry in decision.requests)
        )

    def test_no_handoff_without_the_flag(self):
        decision = start_server(self, "decision")
        lfm = start_server(self, "lfm")
        batch = write_batch(self.dir, BATCH)
        code, out, err = run_main(
            [
                "--query",
                "wire transfer",
                "--batch",
                str(batch),
                "--base-url",
                decision.url,
            ]
        )
        self.assertEqual(code, 0, err)
        self.assertIn("matched: 2", out)
        self.assertEqual(lfm.requests, [])

    def test_dead_decision_server_exits_nonzero(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        batch = write_batch(self.dir, BATCH)
        code, _out, err = run_main(
            [
                "--query",
                "wire transfer",
                "--batch",
                str(batch),
                "--base-url",
                f"http://127.0.0.1:{port}",
            ]
        )
        self.assertEqual(code, 1)
        self.assertIn("error:", err)

    def test_bad_threshold_and_missing_batch_exit_two(self):
        batch = write_batch(self.dir, BATCH)
        self.assertEqual(
            run_main(["--query", "x", "--batch", str(batch), "--threshold", "2"])[0], 2
        )
        self.assertEqual(
            run_main(["--query", "x", "--batch", str(self.dir / "nope.jsonl")])[0], 2
        )


class CountingBackend(cli.DecisionBackend):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.calls = 0

    def decide(self, state, questions):
        self.calls += 1
        return super().decide(state, questions)


@unittest.skipUnless(live_up(), f"Liquid d1-2B server is not up at {LIVE_URL}")
class LiveDecisionModel(TempBatch):
    def test_live_scores_separate_matches_from_noise(self):
        backend = CountingBackend(LIVE_URL, timeout=60.0)
        hits = cli.score_batch(backend, "wire transfer", BATCH)
        self.assertEqual(backend.calls, len(BATCH))
        by_id = {hit.id: hit for hit in hits}
        self.assertGreater(by_id["eml-1187"].probability, 0.8)
        self.assertLess(by_id["eml-9021"].probability, 0.2)
        self.assertLess(by_id["img-2291"].probability, 0.2)
        self.assertGreater(by_id["call-8831"].probability, 0.5)
        for hit in hits:
            self.assertGreaterEqual(hit.probability, 0.0)
            self.assertLessEqual(hit.probability, 1.0)
        latencies = [hit.latency_ms for hit in hits]
        self.assertGreater(min(latencies), 0.0)
        self.assertLess(statistics.median(latencies), 1000.0)

    def test_live_cli_end_to_end(self):
        batch = write_batch(self.dir, BATCH)
        code, out, err = run_main(
            [
                "--query",
                "wire transfer",
                "--batch",
                str(batch),
                "--base-url",
                LIVE_URL,
                "--json",
            ]
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["matched"], 2)
        self.assertEqual(
            [row["id"] for row in report["matches"]], ["eml-1187", "call-8831"]
        )
        self.assertGreater(report["latency_ms"]["median"], 0.0)


if __name__ == "__main__":
    unittest.main()
