import json
import socket
import threading

import pytest

from algorithm.dispatcher import InsertionDispatcher
from contract.validator import CONTRACT_DIR
from esp32.protocol import DeviceServer
from generator.request_generator import RequestGenerator
from simulator.links import LoopbackLink, TcpLink
from simulator.remote_dispatcher import RemoteDispatcher
from simulator.simulator import Simulator
from tester.report import markdown
from tester.runner import run_experiment


@pytest.fixture
def config():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        return json.load(f)


# --- device protocol ---------------------------------------------------------------------------

def test_protocol_messages(config):
    s = DeviceServer()
    assert json.loads(s.handle_line(json.dumps({"type": "start", "config": config})))["type"] == "ok"
    reply = json.loads(s.handle_line('{"type":"request","request_id":"R1","time_s":0,"src":0,"dst":15}'))
    assert reply["type"] == "response" and reply["request_id"] == "R1" and reply["elevator_id"] == "E1"
    assert reply["compute_us"] >= 0
    state = '{"type":"state","elevator_id":"E1","time_s":6.1,"floor":0,"queue":[15],"persons":1}'
    assert json.loads(s.handle_line(state))["type"] == "ok"
    assert json.loads(s.handle_line('{"type":"echo","pad":"abc"}'))["pad"] == "abc"


def test_protocol_reports_errors_instead_of_crashing():
    s = DeviceServer()
    assert json.loads(s.handle_line("not json"))["type"] == "error"
    assert json.loads(s.handle_line('{"type":"dance"}'))["type"] == "error"
    assert json.loads(s.handle_line('{"type":"request","request_id":"R1"}'))["type"] == "error"


# --- remote dispatcher: same decisions as the local algorithm ---------------------------------

def test_remote_over_loopback_gives_identical_output(config):
    reqs = RequestGenerator(config).generate(900, 10, "lunch")
    local = Simulator(config, reqs, InsertionDispatcher()).run().rows
    link = LoopbackLink()
    link.open()
    remote = RemoteDispatcher(link)
    assert Simulator(config, reqs, remote).run().rows == local
    kinds = {x["type"] for x in remote.exchanges}
    assert kinds == {"start", "request", "state"}


def test_device_error_is_raised(config):
    link = LoopbackLink()
    link.open()
    with pytest.raises(RuntimeError, match="device error"):
        RemoteDispatcher(link).on_request({"request_id": "R1", "time_s": 0, "src": 0, "dst": 15})  # no start


# --- a real TCP connection to a fake device on localhost ---------------------------------------

@pytest.fixture
def fake_device():
    """A TCP server that behaves like the ESP32 firmware (main.py + WifiLink)."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)

    def serve():
        conn, _ = server.accept()
        handler, f = DeviceServer(), conn.makefile("rb")
        for line in f:
            if line.strip():
                conn.sendall((handler.handle_line(line.decode().strip()) + "\n").encode())
        conn.close()

    threading.Thread(target=serve, daemon=True).start()
    yield server.getsockname()[1]
    server.close()


def test_experiment_over_tcp(config, fake_device):
    reqs = RequestGenerator(config).generate(300, 10, "up_peak")
    summary, exchanges = run_experiment(TcpLink("127.0.0.1", fake_device), config, reqs, runs=2)
    assert summary["link"] == "wifi"
    assert summary["identical_runs"] == 2 and summary["errors"] == []
    assert set(summary["echo_rtt_ms"]) == {"16", "64", "256", "1024"}
    assert summary["rtt_ms"]["mean"] >= summary["compute_ms"]["mean"]
    assert "| wifi | 2/2 |" in markdown([summary])


def test_info_and_conditions_are_recorded(config, fake_device):
    reqs = RequestGenerator(config).generate(120, 10, "up_peak")
    summary, _ = run_experiment(TcpLink("127.0.0.1", fake_device), config, reqs, runs=1, note="1 m")
    assert summary["device"]["implementation"] == "cpython"     # the fake device runs on CPython
    assert summary["device"]["single_precision_float"] is False
    assert summary["environment"]["note"] == "1 m" and summary["environment"]["git_commit"]
    assert "Conditions:" in markdown([summary])
