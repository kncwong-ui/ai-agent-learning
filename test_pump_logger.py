from datetime import datetime
import pump_logger


def test_filename_has_date_pump_and_note():
    when = datetime(2026, 12, 26, 11, 50)
    assert pump_logger.log_filename("101", when, "healthy_SP9") == \
        "pump_logs/2026-12-26_1150_PUMP-101_healthy_SP9.csv"


def test_filename_without_note():
    when = datetime(2026, 12, 26, 9, 5)
    assert pump_logger.log_filename("102", when).endswith("2026-12-26_0905_PUMP-102.csv")


def test_row_rounds_floats_and_keeps_time():
    row = pump_logger.make_row(datetime(2026, 12, 26, 11, 50, 5), {"flow": 9.012345678, "running": True})
    assert row == {"time": "2026-12-26 11:50:05", "flow": 9.0123, "running": True}


def test_logger_never_lists_command_nodes():
    nodes = list(pump_logger.COLUMNS.values()) + list(pump_logger.DRIFT_COLUMNS.values())
    for bad in ("Cmd", "PB", "Reset", "DriftEnable", "Rate", "Max"):
        assert not any(bad in n for n in nodes), bad


class _Node:
    def __init__(self, box):
        self.box = box
    async def read_value(self):
        self.box["reads"] += 1
        if self.box["reads"] == 30:          # drop the connection once
            raise ConnectionError("client is disconnected")
        return 9.0


class _Client:
    connects = 0
    def __init__(self, box):
        self.box = box
    async def connect(self):
        _Client.connects += 1
    async def get_namespace_index(self, ns):
        return 2
    def get_node(self, nodeid):
        return _Node(self.box)
    async def disconnect(self):
        pass


def test_logger_reconnects_after_a_drop(tmp_path, monkeypatch):
    import asyncio
    monkeypatch.setattr(pump_logger, "LOG_DIR", str(tmp_path))
    box = {"reads": 0}
    _Client.connects = 0
    count, blanks = asyncio.run(pump_logger.record(
        "101", minutes=0.01, client_factory=lambda: _Client(box), sample_seconds=0.02))
    assert _Client.connects == 2          # connected, dropped, reconnected
    assert blanks == 1                    # only the dropped sample is blank
    assert count > 5
