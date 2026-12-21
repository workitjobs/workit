"""An engine call through a plain Worker waits past the bridge's minute: a Workday step's fill can take longer."""

from types import SimpleNamespace

from apply.plain.page import ENGINE_WAIT, PortFrame


def test_an_engine_call_waits_longer_than_a_minute():
    calls = []
    worker = SimpleNamespace(call=lambda op, timeout=None, **params: calls.append((op, timeout)) or {"value": 1})
    frame = PortFrame(SimpleNamespace(worker=worker, tab=7))
    assert frame.engine_call("fill", []) == {"value": 1}
    assert calls == [("engine.call", ENGINE_WAIT)] and ENGINE_WAIT > 60
