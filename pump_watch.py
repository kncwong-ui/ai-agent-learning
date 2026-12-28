"""Live watch for PUMP-101 (READ ONLY): ML + rules every 5 s while the pump runs.

Run:     python3 pump_watch.py                 (until Ctrl+C)
         python3 pump_watch.py 180 drift_test  (stop after 180 min, note in the file name)
Replay:  python3 pump_watch.py --replay pump_logs/2026-12-27_0644_PUMP-101_drift_SP9.csv
         (feeds a recorded file through the same watcher - a demo in seconds)

Layers (same as the transfer project):
  Layer 0  PLC fault bits      protection, unchanged
  Layer 1  ML                  "unusual"            - look soon
  Layer 2  Rules A and B       "what and how bad"   - plan the check
The watcher only reads. It never writes to the OPC-UA server or the PLC.
"""
import asyncio
import csv
import os
import sys
from collections import deque
from datetime import datetime

from asyncua import Client

import pump_race as pr
from pump_live import ENDPOINT
from pump_logger import (COLUMNS, DRIFT_COLUMNS, LOG_DIR, RECONNECT_SECONDS,
                         SAMPLE_SECONDS, _connect, log_filename, make_row)

PUMP = "101"
SETTLE_SAMPLES = 12          # skip 60 s after a start, Auto, or setpoint change
SP_RANGE = (8.0, 11.0)       # setpoints the model was trained on


class Watcher:
    """Feed one sample at a time; returns the messages to show for that sample."""

    def __init__(self, model):
        self.model = model
        self.line = model[0]
        self.buf = deque(maxlen=pr.WINDOW)
        self.settle = SETTLE_SAMPLES
        self.last_sp = None
        self.runs = {"ml": 0, "a": 0, "b": 0}
        self.active = {"ml": False, "a": False, "b": False, "plc": False}
        self.paused_reason = None
        self.score = None

    def _pause(self, reason):
        self.buf.clear()
        self.settle = SETTLE_SAMPLES
        self.runs = {k: 0 for k in self.runs}
        msgs = []
        if reason != self.paused_reason:
            msgs.append(f"watch paused: {reason}")
        self.paused_reason = reason
        return msgs

    def _edge(self, key, now_on, on_msg, off_msg):
        if now_on and not self.active[key]:
            self.active[key] = True
            return [on_msg]
        if not now_on and self.active[key]:
            self.active[key] = False
            return [off_msg]
        return []

    def step(self, r):
        """r: dict with flow, flow_sp, speed, pid, fault, running, auto."""
        msgs = self._edge("plc", bool(r["fault"] & (1 << 14)),
                          "LAYER 0  PLC fault bit 14 (PID at min, flow high)", "PLC bit 14 cleared")
        self.score = None
        if not (r["running"] and r["auto"]):
            return msgs + self._pause("pump not running in Auto")
        if not SP_RANGE[0] <= r["flow_sp"] <= SP_RANGE[1]:
            return msgs + self._pause(f"setpoint {r['flow_sp']:.1f} outside trained range {SP_RANGE}")
        if self.last_sp is not None and abs(r["flow_sp"] - self.last_sp) > 1e-6:
            msgs += self._pause("setpoint changed, settling")
        self.last_sp = r["flow_sp"]
        if self.settle > 0:
            self.settle -= 1
            return msgs
        if self.paused_reason:
            msgs.append("watch running")
            self.paused_reason = None

        self.buf.append(r)
        gap = pr.speed_gap(r, self.line)
        self.runs["a"] = self.runs["a"] + 1 if gap < -pr.RULE_A_RPM else 0
        self.runs["b"] = self.runs["b"] + 1 if r["pid"] < pr.RULE_B_PID else 0
        if len(self.buf) == pr.WINDOW:
            line, mu, var, eps = self.model
            x = pr.window_features(list(self.buf), line)[-1:]
            self.score = float(pr.log_p(x, mu, var)[0])
            self.runs["ml"] = self.runs["ml"] + 1 if self.score < eps else 0

        msgs += self._edge("ml", self.runs["ml"] >= pr.ML_PERSIST,
                           f"LAYER 1  ML: pump unusual (score {self.score:.0f}) - look soon" if self.score is not None else "",
                           "ML back to normal")
        msgs += self._edge("a", self.runs["a"] >= pr.RULE_PERSIST,
                           f"LAYER 2  Rule A: speed {-gap:.0f} rpm below normal for SP {r['flow_sp']:.1f} "
                           f"- check the flow transmitter against a second reading", "Rule A cleared")
        msgs += self._edge("b", self.runs["b"] >= pr.RULE_PERSIST,
                           f"LAYER 2  Rule B: PID output {r['pid']:.1f} % - pump near minimum speed", "Rule B cleared")
        return msgs


def to_watch_row(values):
    return {"flow": float(values["flow"]), "flow_sp": float(values["flow_sp"]),
            "speed": float(values["speed"]), "pid": float(values["pid_out"]),
            "fault": int(float(values["fault_word"] or 0)),
            "running": values["running"] in (True, "True"), "auto": values["auto"] in (True, "True")}


def show(when, msgs):
    for m in msgs:
        if m:
            print(f"  {when:%H:%M:%S}  {m}")


def replay(path):
    w = Watcher(pr.train())
    t_on = None
    for r in csv.DictReader(open(path)):
        if r["flow"] == "":
            continue
        when = datetime.strptime(r["time"], "%Y-%m-%d %H:%M:%S")
        if r.get("drift_on") == "True" and t_on is None:
            t_on = when
            print(f"  {when:%H:%M:%S}  (log: drift switched ON)")
        msgs = w.step(to_watch_row(r))
        if t_on and msgs:
            msgs = [f"{m}   [+{(when - t_on).total_seconds() / 60:.1f} min]" for m in msgs if m]
        show(when, msgs)


async def watch(minutes=None, note="watch"):
    w = Watcher(pr.train())
    cols = {**COLUMNS, **DRIFT_COLUMNS}
    os.makedirs(LOG_DIR, exist_ok=True)
    path = log_filename(PUMP, datetime.now(), note)
    loop = asyncio.get_running_loop()
    stop_at = None if minutes is None else loop.time() + minutes * 60
    client, nodes, next_try = None, None, 0.0
    lost = False
    with open(path, "w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=["time", *cols, "ml_score", "ml", "rule_a", "rule_b"])
        out.writeheader()
        print(f"Watching PUMP-{PUMP} every {SAMPLE_SECONDS} s, logging to {path}  (Ctrl+C to stop)")
        try:
            while stop_at is None or loop.time() < stop_at:
                if client is None and loop.time() >= next_try:
                    try:
                        client, ns = await _connect(lambda: Client(url=ENDPOINT, timeout=5))
                        nodes = {k: client.get_node(f"ns={ns};s={v.format(n=PUMP)}") for k, v in cols.items()}
                        if lost:
                            print(f"  {datetime.now():%H:%M:%S}  reconnected")
                        lost = False
                    except Exception as err:
                        client, next_try = None, loop.time() + RECONNECT_SECONDS
                        print(f"  {datetime.now():%H:%M:%S}  cannot connect ({type(err).__name__}), retrying")
                values = {k: "" for k in cols}
                if client is not None:
                    try:
                        for k, node in nodes.items():
                            values[k] = await node.read_value()      # read only
                    except Exception as err:
                        values = {k: "" for k in cols}
                        print(f"  {datetime.now():%H:%M:%S}  connection lost ({type(err).__name__}), reconnecting")
                        try:
                            await client.disconnect()
                        except Exception:
                            pass
                        client, next_try, lost = None, 0.0, True
                now = datetime.now()
                row = make_row(now, values)
                if values["flow"] != "":
                    show(now, w.step(to_watch_row(values)))
                row.update(ml_score="" if w.score is None else round(w.score, 1),
                           ml=w.active["ml"], rule_a=w.active["a"], rule_b=w.active["b"])
                out.writerow(row)
                f.flush()
                await asyncio.sleep(SAMPLE_SECONDS)
        finally:
            if client is not None:
                try:
                    await client.disconnect()
                except Exception:
                    pass
    print(f"Stopped. Log: {path}")


def main(argv):
    if len(argv) > 2 and argv[1] == "--replay":
        replay(argv[2])
        return
    minutes = float(argv[1]) if len(argv) > 1 else None
    note = argv[2] if len(argv) > 2 else "watch"
    try:
        asyncio.run(watch(minutes, note))
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main(sys.argv)
