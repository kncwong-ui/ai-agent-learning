"""Record one pump's live values to a CSV every 5 seconds (READ ONLY).

Run:   python3 pump_logger.py               (PUMP-101, until Ctrl+C)
       python3 pump_logger.py 101 60        (stop by itself after 60 minutes)
       python3 pump_logger.py 101 60 healthy_SP9

Writes pump_logs/<date>_<time>_PUMP-101[_note].csv  (pump_logs/ is gitignored).
This script never writes to the OPC-UA server or the PLC.
"""
import asyncio
import csv
import logging
import os
import sys
from datetime import datetime

from asyncua import Client
from pump_live import ENDPOINT, NAMESPACE, normalize_pump

logging.getLogger("asyncua").setLevel(logging.ERROR)

SAMPLE_SECONDS = 5
LOG_DIR = "pump_logs"

# Column name -> OPC-UA node. READ ONLY: no command, button or setpoint writes.
COLUMNS = {
    "running":     "{n}_Running",
    "auto":        "{n}_AutoMode",
    "speed":       "{n}_Speed",
    "speed_sp":    "{n}_SpeedSP",
    "flow":        "{n}_Flow",
    "flow_sp":     "{n}_FlowSP",
    "pressure":    "{n}_Pressure",
    "temp":        "{n}_Temp",
    "pid_out":     "{n}_PIDOutput",
    "fault_word":  "{n}_Fault",
}
# Ground-truth labels for the drift test (PUMP-101 only).
DRIFT_COLUMNS = {
    "drift_on":    "101_DriftActive",
    "flow_offset": "101_FlowOffset",
    "hunt_noise":  "101_HuntNoise",      # LAB ONLY: the injected waves, to check the test itself
    "hunt_time":   "101_HuntTime",
}


def log_filename(pump, when, note=""):
    stamp = when.strftime("%Y-%m-%d_%H%M")
    tail = f"_{note}" if note else ""
    return os.path.join(LOG_DIR, f"{stamp}_PUMP-{pump}{tail}.csv")


def make_row(when, values):
    row = {"time": when.strftime("%Y-%m-%d %H:%M:%S")}
    for key, val in values.items():
        row[key] = round(val, 4) if isinstance(val, float) else val
    return row


RECONNECT_SECONDS = 10


async def _connect(client_factory):
    client = client_factory()
    await client.connect()
    ns = await client.get_namespace_index(NAMESPACE)
    return client, ns


async def record(pump, minutes=None, note="", client_factory=None, sample_seconds=SAMPLE_SECONDS):
    """Log every sample_seconds. If the OPC-UA connection drops, write blank
    rows (so the gap is visible) and reconnect every RECONNECT_SECONDS."""
    client_factory = client_factory or (lambda: Client(url=ENDPOINT, timeout=5))
    cols = dict(COLUMNS)
    if pump == "101":
        cols.update(DRIFT_COLUMNS)
    os.makedirs(LOG_DIR, exist_ok=True)
    path = log_filename(pump, datetime.now(), note)
    loop = asyncio.get_running_loop()
    stop_at = None if minutes is None else loop.time() + minutes * 60

    client, nodes, next_try = None, None, 0.0
    count = blank_rows = 0
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["time", *cols])
        writer.writeheader()
        print(f"Logging PUMP-{pump} every {sample_seconds} s to {path}  (Ctrl+C to stop)")
        try:
            while stop_at is None or loop.time() < stop_at:
                if client is None and loop.time() >= next_try:
                    try:
                        client, ns = await _connect(client_factory)
                        nodes = {k: client.get_node(f"ns={ns};s={v.format(n=pump)}") for k, v in cols.items()}
                        if count:
                            print(f"  {datetime.now():%H:%M:%S}  reconnected")
                    except Exception as err:
                        client = None
                        next_try = loop.time() + RECONNECT_SECONDS
                        print(f"  {datetime.now():%H:%M:%S}  cannot connect ({type(err).__name__}), retrying in {RECONNECT_SECONDS} s")

                values = {k: "" for k in cols}
                if client is not None:
                    try:
                        for key, node in nodes.items():
                            values[key] = await node.read_value()   # read only
                    except Exception as err:
                        values = {k: "" for k in cols}
                        print(f"  {datetime.now():%H:%M:%S}  connection lost ({type(err).__name__}), reconnecting")
                        try:
                            await client.disconnect()
                        except Exception:
                            pass
                        client, next_try = None, 0.0

                now = datetime.now()
                writer.writerow(make_row(now, values))
                f.flush()
                count += 1
                if values["flow"] == "":
                    blank_rows += 1
                if count % 12 == 0 and values["flow"] != "":
                    print(f"  {now:%H:%M:%S}  rows={count}  flow={values.get('flow')!s:.5}  "
                          f"speed={values.get('speed')!s:.6}  pid={values.get('pid_out')!s:.5}%")
                await asyncio.sleep(sample_seconds)
        finally:
            if client is not None:
                try:
                    await client.disconnect()
                except Exception:
                    pass
    print(f"Done: {count} rows ({blank_rows} blank while disconnected) in {path}")
    return count, blank_rows


def main(argv):
    pump = normalize_pump(argv[1]) if len(argv) > 1 else "101"
    minutes = float(argv[2]) if len(argv) > 2 else None
    note = argv[3] if len(argv) > 3 else ""
    try:
        asyncio.run(record(pump, minutes, note))
    except KeyboardInterrupt:
        print("\nStopped. The rows so far are saved.")


if __name__ == "__main__":
    main(sys.argv)
