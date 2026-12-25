# Week 3 design note: real data from the home-lab pump PLC

Goal: log real values from my home-lab PLC (read-only), create a slow fault in my own lab
PLC, and see whether the drift detector and the ML model catch it before an alarm, the same
way they did on the simulated transfer stops.

## 1. Source and safety

- Same OPC-UA server as the pump agent: `opc.tcp://localhost:4840/pump_monitor/`.
- Same approved tag list (`READ_NODES` in `pump_live.py`). No new nodes; no command,
  push-button, reset or setpoint nodes. A test will check the logger has no write calls.
- Logs are saved to `pump_logs/` on my Mac only (in `.gitignore`).

## 2. Tags to log

| Logged every sample (5 s) | Why |
|---|---|
| Running, Auto mode | Only score data while running in Auto (see section 4) |
| Speed, Speed setpoint | How hard the pump works |
| Flow, Flow setpoint | The controlled value and its target |
| Pressure, Temperature | Process condition |
| PID output (%) | Controller effort: the key drift signal |
| Fault word | Marks when an alarm actually came in |

Read once at the start of a session (they do not change): speed, flow, pressure and
temperature limits.

Sample time 5 s: the start-up ramp takes about 9 s and the PID settles in tens of seconds,
so 5 s sees the behaviour without huge files (720 rows per pump per hour).

## 3. From pump tags to features (same idea as the transfer stops)

| Transfer stop feature | Pump feature | What drift looks like |
|---|---|---|
| Stop error (count - target) | Flow error = Flow - Flow setpoint | Flow can't hold setpoint |
| Rolling mean error | Rolling mean flow error (last 60 samples = 5 min) | Steady offset |
| Spread | Rolling spread of flow error | Unstable control, hunting |
| Largest error | Largest flow error in the window | Spikes |
| Real slow speed | Rolling mean PID output (%) | Pump needs more effort for the same flow |
| (new) | Speed per flow (rpm per L/min) | Wear or blockage: more speed for the same flow |
| (new) | Margin to pressure and flow limits | Time until an alarm |

The window is 60 samples (5 min) instead of 20 stops: pump values change smoothly, so a
longer window gives a steadier average.

## 4. When data counts as "normal"

Score only while Running and in Auto, and not in the first 60 s after a start (ramp and PID
settling), the same way break-in is left out of a baseline on a new line.

Baseline: 3 to 5 healthy sessions of 30-60 min, at more than one flow setpoint (for example
8, 9 and 11 L/min), so a setpoint change is not mistaken for a fault.

## 5. Slow faults to create in my own lab PLC

Only in my home-lab PLC; never on a plant system.

| Fault | How in the lab PLC | Expected signal |
|---|---|---|
| Clogging strainer | Flow simulation gain falls slowly (for example -0.5% per minute) | PID output and speed per flow rise; flow holds until the PID runs out of range |
| Transmitter drift | `P101_FlowOffset` rises slowly (for example +0.01 L/min per minute) | PID output falls; flow reads on setpoint while the real flow drops |
| Pressure creep | Pressure simulation offset rises slowly | Pressure margin shrinks toward the high limit |

Success = a warning before the PLC alarm (PID_AT_MIN, LOW_FLOW or HIGH_PRESSURE), with the
lead time in minutes, and no warnings during the healthy sessions.

## 6. Open questions

- [ ] Can the lab PLC's flow simulation take a slowly changing gain, or does it need a new rung?
- [ ] Is 5 s a good sample time for my PLC and OPC-UA server?
- [ ] How long can I run a session at home (the pumps, the PC)?

## Next

First logging script: read the tags above for one pump every 5 s and append them to
`pump_logs/<date>_PUMP-101.csv`.
