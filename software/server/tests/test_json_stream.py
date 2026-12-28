"""Tests for lib/json_stream.py (sharing the CT6 JSON messages between programs)."""

import io
import json
import socket
import threading
from time import sleep, time

import pytest

from lib import json_stream
from lib.json_stream import JSONStreamServer, JSONStreamClient, LatestJSONReader


class FakeUIO:
    def __init__(self):
        self.warnings = []

    def info(self, _text):
        pass

    debug = info

    def warn(self, text):
        self.warnings.append(text)


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait(cond, secs=5):
    end = time() + secs
    while time() < end:
        if cond():
            return True
        sleep(0.01)
    return False


def _msg(name="HOUSE", n=0):
    return {"UNIT_NAME": name, "ASSY": f"ASY-{name}", "CT1": {"NAME": "Grid £", "PRMS": -n}, "RX_TIME_SECS": 1.5}


@pytest.fixture
def server():
    srv = JSONStreamServer(FakeUIO(), "127.0.0.1", _free_port())
    srv.start()
    assert _wait(lambda: srv._server_sock is not None)
    yield srv
    srv.stop()


def _client(srv):
    before = srv.client_count()
    c = JSONStreamClient("127.0.0.1", srv._port)
    c.connect()
    assert _wait(lambda: srv.client_count() == before + 1)
    return c


def test_messages_reach_every_client(server):
    clients = [_client(server), _client(server)]
    for n in range(3):
        server.hear(_msg(n=n))
    for c in clients:
        lines = c.lines()
        assert [json.loads(next(lines)) for _ in range(3)] == [_msg(n=n) for n in range(3)]
        c.close()


def test_a_stuck_client_never_blocks_and_loses_the_oldest(server):
    c = _client(server)                 # Never reads
    big = _msg()
    big["PAD"] = "x" * 200000           # Fills the socket buffers quickly
    start = time()
    for _ in range(300):
        server.hear(big)
    assert time() - start < 3
    q = list(server._clients.values())[0]
    assert q.qsize() <= JSONStreamServer.CLIENT_QUEUE_SIZE
    c.close()


def test_disconnected_client_is_removed(server):
    c = _client(server)
    c.close()

    def gone():
        server.hear(_msg())
        return server.client_count() == 0
    assert _wait(gone)


def test_too_many_clients_refused(server, monkeypatch):
    monkeypatch.setattr(JSONStreamServer, "MAX_CLIENTS", 1)
    keep = _client(server)
    extra = JSONStreamClient("127.0.0.1", server._port)
    extra.connect()
    assert list(extra.lines()) == []
    keep.close()


def test_port_in_use_warns_once_then_recovers(server, monkeypatch):
    monkeypatch.setattr(JSONStreamServer, "RETRY_SECS", 0.05)
    uio = FakeUIO()
    second = JSONStreamServer(uio, "127.0.0.1", server._port)
    second.start()
    sleep(0.3)
    assert len(uio.warnings) == 1
    server.stop()
    assert _wait(lambda: second._server_sock is not None)
    second.stop()


def test_disabled_port():
    srv = JSONStreamServer(FakeUIO(), "127.0.0.1", 0)
    srv.start()
    srv.hear(_msg())
    assert srv._server_sock is None
    msg, error = LatestJSONReader("127.0.0.1", 0).get("HOUSE", "")
    assert msg is None and "disabled" in error


@pytest.mark.parametrize("terminal", [False, True])
def test_print_json_stream(server, terminal):
    class Out(io.StringIO):
        flushes = 0

        def isatty(self):
            return terminal

        def flush(self):
            self.flushes += 1
            if self.flushes == 2:
                raise KeyboardInterrupt
    out = Out()

    def run():
        try:
            json_stream.print_json_stream("0.0.0.0", server._port, out)
        except KeyboardInterrupt:
            pass
    t = threading.Thread(target=run)
    t.start()
    assert _wait(lambda: server.client_count() == 1)
    server.hear(_msg(n=1))
    server.hear(_msg(n=2))
    t.join(5)
    if terminal:
        assert out.getvalue() == "".join(json.dumps(_msg(n=n), indent=4, ensure_ascii=False) + "\n" for n in (1, 2))
    else:
        assert [json.loads(x)["CT1"]["PRMS"] for x in out.getvalue().splitlines()] == [-1, -2]


def test_reader_matches_name_then_assy_and_disconnects_when_idle(server, monkeypatch):
    monkeypatch.setattr(LatestJSONReader, "IDLE_SECS", 0.5)
    reader = LatestJSONReader("127.0.0.1", server._port)
    assert reader.get("HOUSE", "") == (None, None)
    assert _wait(lambda: server.client_count() == 1)
    server.hear(_msg("HOUSE", 1))
    server.hear(_msg("GARAGE", 2))
    server.hear(_msg("HOUSE", 3))
    assert _wait(lambda: (reader.get("HOUSE", "")[0] or {}).get("CT1", {}).get("PRMS") == -3)
    assert reader.get("Other name", "ASY-GARAGE")[0]["UNIT_NAME"] == "GARAGE"
    assert reader.get("Other name", "") == (None, None)

    def idle():
        server.hear(_msg())
        return server.client_count() == 0
    assert _wait(idle)
    # It reconnects when asked again, without showing old messages.
    assert reader.get("HOUSE", "")[0] is None
    assert _wait(lambda: server.client_count() == 1)


def test_reader_reports_no_server():
    reader = LatestJSONReader("127.0.0.1", _free_port())
    assert _wait(lambda: reader.get("HOUSE", "")[1] is not None)
    assert "ct6_db_store" in reader.get("HOUSE", "")[1]
