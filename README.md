# AI Agent Learning Project

My hands-on path from industrial maintenance electrician to building AI agents in Python,
using the Anthropic API.

## What's inside

| File | What it does |
|---|---|
| `hello_llm.py` | First API call to an LLM |
| `chat.py` | Chat program with conversation memory |
| `coach.py` | Study coach agent: plans my sessions, and checks real progress by reading the git log and README and running the tests (read-only tools) |
| `motor_faults.csv` | Verified VFD fault table: causes and checks |
| `faults.py` | Fault lookup function, tested on its own |
| `fault_agent.py` | Maintenance agent that looks up faults with a tool and labels unverified advice |
| `test_faults.py` | Automatic tests: code formats, unknown faults, CSV integrity, safety steps |
| `review.py` | Review queue: approve or reject the agent's suggested faults |
| `manual.py` | Reads, cleans and searches the PowerFlex 755T/755TS programming manual (RAG) |
| `test_manual.py` | Golden-set tests: verified questions must find the right manual pages |
| `test_coach.py` | Tests for the coach: drafts never touch README.md, and the draft tool can't choose a filename |
| `evals.md` | Eval questions: what each agent answer must and must not include |
| `run_evals.py` | Runs the eval questions against the real agent and prints PASS/FAIL |
| `pump_agent.py` | Pump diagnosis agent: combines live values, alarm history and verified pump tables to diagnose faults |
| `pump_live.py` | Pump agent tool: reads live values over OPC-UA (read-only) |
| `pump_history.py` | Pump agent tool: reads pump alarm events from the historian (read-only) |
| `pump_faults.csv` | Pump fault table: fault bits 0–14 with causes, checks and trip hints |
| `pump_symptoms.csv` | Pump symptoms table for problems with no fault bit |
| `pump_info.csv` | Verified pump facts per pump: ramp times, PID settings, start-up and Auto behavior |
| `pump_changes.csv` | Change log (MOC style): verified PLC, HMI and Pump Monitor changes with date and reason |
| `pump_changes.py` | Pump agent tool: reads the change log (read-only) to tell logic bugs from process problems |
| `pump_detector.py` | Alarm detector: runs the pump agent automatically when new alarms appear |
| `test_pump_detector.py` | Detector tests with a temporary historian and a fake agent (no API calls) |
| `pump_scenarios.py` | Fault-injection scenarios: fake live values and alarm history for evals |
| `pump_evals.md` | Pump agent eval questions with must / must-not checks |
| `run_pump_evals.py` | Runs the pump agent evals and prints PASS/FAIL |
| `test_pump_readonly.py` | Proves the pump agent can't write: no command nodes, no write calls, approved tools only |
| `transfer_sim.py` | Lift-and-transfer simulator: each stop from physics (slow speed, DH+ delay, stop ramp, brake creep), with 8 injectable causes |
| `transfer_stats.py` | Stop statistics: center, spread, one-sided tails, trend, steps, body style, real slow speed, creep, margin to limits |
| `transfer_causes.csv` / `.py` | Cause table: 8 stop-position fingerprints with checks and fix directions |
| `transfer_symptoms.csv` / `.py` | Symptom table from field clues: noise, rollback after stop, hesitation after PM |
| `transfer_agent.py` | Transfer diagnosis agent (read-only): statistics, cause and symptom tables, drive faults |
| `transfer_log.py` | Troubleshooting log: one file per day and station, real fix recorded at the end |
| `transfer_watch.py` | Drift detector: early warnings before the fault, with a replay mode that shows the lead time |
| `transfer_scenarios.py` | Seeded transfer scenarios for evals and replays |
| `transfer_evals.md` / `run_transfer_evals.py` | 14 transfer evals, with checks on the Diagnosis line |
| `test_transfer_*.py` | Tests for the simulator, statistics, tables, agent, log, evals, detector and ML (no API calls) |
| `transfer_features.py` | ML step 1: rolling features per stop (mean error, spread, largest error, creep, slow speed over the last 20 stops) |
| `transfer_anomaly.py` | ML step 2: Gaussian anomaly model (course 3), mu and sigma learned from healthy shifts only, scored with log p |
| `transfer_threshold.py` | ML step 3: epsilon chosen with F1 on a separate labeled validation set |
| `transfer_race.py` | ML step 4: races the ML model against the rule-based drift detector, with a fairness test |
| `pump_logging_design.md` | Week 3 design note: which tags to log, how the pump maps to the transfer project, test stages |
| `pump_logger.py` | Records one pump every 5 s from the OPC-UA server to CSV (read-only), reconnects after a dropped connection |
| `pump_race.py` | ML vs rules on real home-lab data: trains on healthy runs, races ML, two rules and the PLC on a transmitter drift |
| `pump_watch.py` | Live watch (read-only): ML and both rules every 5 s while the pump runs, in layers; `--replay` feeds a recorded run through the same logic |
| `test_pump_logger.py` / `test_pump_race.py` / `test_pump_watch.py` | Logger and race tests, including a dropped connection (no PLC needed) |
| `practice_case.py` / `practice_transfer.py` | Practice mode: run either agent on a made-up fault, logged as PRACTICE |

## Sample conversation

A real exchange with `fault_agent.py`:

> **Me:** Conveyor drive tripped on F5 while stopping, belt loaded and going uphill.
>
> *Tool call: `lookup_fault('F005')`*
>
> **Agent:** **F005 – OverVoltage**
>
> **Trip hint match:** You said it trips during stopping, so the "During decel: decel time too short for the load inertia" hint matches. The "decline conveyor or lowering load: overhauling load" hint doesn't match as given, because your belt is going uphill.
>
> **Checks, in order:** 1. Increase the decel time. 2. Check the bus regulator setting. 3. Consider dynamic braking.
>
> **General knowledge (not from the table):** A loaded belt going uphill can still roll back or coast down on stopping... This is unverified, so treat it as a possibility only.

What this shows:

- **Verified data first:** causes and checks come from the fault table, not the AI's memory
- **Reasoning from my field knowledge:** the trip hints, including the incline vs. decline correction, are mine
- **Guesses are labeled:** anything not from the table is marked as unverified

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key-here"
python coach.py
```

The API key is read from an environment variable and is never stored in this project.

## Running the tests

```bash
pytest -v
```

Currently 169 tests pass.

The tests check that every fault row is complete, unknown codes are never guessed,
and safety steps (LOTO) are never accidentally removed from the fault table.
The manual tests check that hand-verified questions find the right manual pages.
The coach tests check that the README draft tool leaves README.md unchanged and cannot choose its own filename.
The pump tests check that the pump agent's tools are read-only, that every pump table row is complete, and that the fault injection works.

## Running the evals

```bash
python run_evals.py      # all questions
python run_evals.py 1    # one question
```

The tests check the code. The evals check the agent's actual answers, using real
API calls, so they cost a little and are run separately. Full answers are saved
to eval_results.md for review.

## Pump agent evals (fault injection)

`pump_scenarios.py` fakes live values and alarm history, so the pump agent can be
tested without touching the PLC or the real historian. `run_pump_evals.py` runs
the 6 scenarios in `pump_evals.md` against the pump agent.

```bash
python run_pump_evals.py
```

## The alarm detector

`pump_detector.py` watches the alarm historian (read-only) and, when a new alarm comes
in, runs the pump agent once and saves its diagnosis to `diagnoses/`, so the analysis is
ready before anyone asks. Safety and cost rules:

- The agent it runs is the same read-only pump agent; the detector never writes to the historian
- Old alarms are never diagnosed: the first run starts from the latest event
- Alarms that come in together on one pump are one diagnosis (an overspeed is one cause, not three alarms)
- Cooldown of 5 minutes per pump, and at most 6 diagnoses per hour to cap API cost

```bash
python pump_detector.py     # Ctrl+C to stop
```

## Transfer stop project (body-shop lift-and-transfer)

A real maintenance problem, rebuilt in simulation: a PLC-5 reads the encoder count from the
drive over DH+, and a stop outside the narrow control window stops the line. The usual
workaround is widening the window, which hides the cause and risks a pin crash.

- **Simulator:** overshoot = slow speed x delay + slow speed x ramp / 2. Causes include
  thermal slip (the real slow speed rises as the gearbox warms), heavy bodies stretching the
  ramp, busy DH+, comms delay, a weak holding brake and encoder slip
- **Agent:** tells apart causes that look the same in the stop position (slow speed too high
  vs ramp too long) using the real slow speed and creep. It never offers widening the window
- **Evals:** 14 seeded scenarios, including two causes at once and the encoder-step-is-not-drift trap
- **Drift detector:** in a replay of thermal slip plus heavy bodies, it warned 81 minutes before
  the first fault. Random events (comms) can't be predicted, and the replays show that honestly

```bash
python transfer_sim.py thermal_slip heavy_body --seed 3   # make a shift
python transfer_agent.py                                  # ask about it
python transfer_watch.py --replay thermal_and_heavy       # early warning, free (no AI)
python run_transfer_evals.py                              # evals (uses API credits)
```

Everything runs on simulated data. Connecting to a real line needs controls, IT/OT and
company AI policy approval first; the stop statistics and early warning use no AI.

## ML vs rules: anomaly detection on the transfer stops

Does machine learning beat the plain rules of the drift detector? I tested it with the Gaussian
anomaly detection from the Machine Learning Specialization (course 3), on my own problem.

1. **Features:** rolling values over the last 20 stops (mean error, spread, largest error, creep,
   real slow speed). Single stops were too noisy; "largest error" was added because averages hid
   the random overshoots of comms delay.
2. **Model:** mu and sigma per feature learned from 10 healthy shifts only; scored with log p
   (sums of logs, because multiplying many small probabilities underflows to 0).
3. **Threshold:** epsilon chosen with F1 on a separate validation set (30 healthy, 24 faulty
   shifts). Every epsilon from -10.3 to -49.6 gave F1 = 1.0, so engineering judgement picked -20:
   about twice the worst healthy score, for margin, and earlier than a threshold near the faults.
4. **Race** (every fault scenario replayed stop by stop; false alarms on 20 new healthy shifts):

| Fault | Rules warned | ML warned | First fault |
|---|---|---|---|
| Slow speed high | 07:59 | 07:19 | none |
| Ramp longer | 09:20 | 07:19 | none |
| Thermal slip | 08:00 | 07:19 | none |
| Heavy body | never | 07:21 | none |
| DH+ busy | 07:59 | 07:19 | 07:22 |
| Comms delay | 09:07 | 07:19 | 07:03 |
| Weak brake | 07:59 | 07:19 | none |
| Encoder slip (starts mid-shift) | 10:46 | 10:40 | none |

False alarms: **rules 0/20, ML 0/20.**

**Fairness test:** ML judges after 20 stops, the rules after 60, so most of ML's lead comes from
when each may start. With the rules also forced to judge after 20 stops, they warned as early but
gave **6/20 false alarms** and often the wrong cause. The real advantage of ML: it compares with a
learned picture of normal, so it can judge reliably from few stops. It also caught heavy body,
where several features were each only a little off and no single rule tripped.

**Verdict: use both, in layers.** ML says *something is unusual*; the rules and the agent say
*what, how urgent, and what to check*. The PLC window and timer stay the protection layer.

```
Layer 0  PLC window + timer   protection, unchanged
Layer 1  ML, every stop       "ST04 unusual"              yellow: look at the next break
Layer 2  Rules, hourly        "DRIFT_UP, limit in 2 h"    orange: plan the fix (red if margin < 0)
Layer 3  Agent                cause + checks in order, LOTO kept, logged
Feedback real outcomes        labels to re-tune epsilon and the rules
```

Caveats: simulated data, and most faults are present from the start of the shift. On a real line,
trust is earned in a shadow period against real outcomes (see the commissioning plan in my work design).

```bash
python transfer_race.py      # about 30 s, no AI cost
```

## ML vs rules on real PLC data (home lab)

The transfer race used simulated data. This one uses my own CompactLogix running the pump
simulation, read over OPC-UA every 5 seconds.

1. **Fault:** a slow flow-transmitter drift, added to the flow simulation by a lab-only routine:
   +0.0167 L/min every minute, capped at 2.5. The transmitter reads high, so the PID trusts it and
   slowly lowers the speed. The HMI still shows the flow on setpoint; the real flow falls.
2. **Healthy data:** three 1-hour runs at flow setpoints 8, 9 and 11 L/min. The first run was
   perfectly flat (a simulation has no noise), so I added small transmitter noise (±0.05 L/min) in
   the PLC, the same way a real transmitter wobbles, and recorded again.
3. **Model:** the normal speed for each setpoint learned from healthy data (speed = 560 + 110 × SP),
   then a Gaussian model on 5-minute windows of flow error and speed gap.
4. **Race** on a 3-hour run (drift switched on after 12 healthy minutes):

| Who | First warning after drift ON | Real flow short by |
|---|---|---|
| ML (Gaussian, 5-minute window) | 2.8 min | 0.4 % |
| Rule: speed 20 rpm below normal for this setpoint | 14 min | 2.6 % |
| Rule: PID output below 5 % ("PID near limit") | 108 min | 19.9 % |
| PLC fault bit 14 | never | 22 % at the end |
| *(pump reaches its minimum speed)* | 120 min | 22 % |

No false alarms from ML or the rules on healthy data the model never saw.

**The PLC protection never fired.** Its rung needs the flow more than 0.5 L/min above setpoint for
10 s. At the end the reading sat right on that limit, and the noise kept resetting the timer, so the
real flow ran 22 % short for almost an hour with no alarm.

Caveats: this is the best case. A lab pump is steady apart from the noise I added; on a real line,
setpoint changes, temperature and wear widen "normal", so ML would warn later and need tuning. The
fair claim is the order: ML first, a well-chosen rule second, the usual "PID at limit" alarm near the
end, and the PLC protection not at all.

```bash
python pump_logger.py 101 60 healthy_SP9   # record (read-only), logs are not committed
python pump_race.py                          # race on the recorded files
python pump_watch.py                         # live watch while the pump runs
python pump_watch.py --replay pump_logs/<drift file>.csv   # same watch on a recorded run
```

## The drive manual

The manual search uses Rockwell's *PowerFlex Drives with TotalFORCE Control
Programming Manual* (publication 750-PM101). It is copyrighted, so it is not
included here. Download it free from the Rockwell Automation Literature Library
into this folder to use `search_manual`. Without it, the manual tests are skipped.

## What I've learned

- How LLMs work: next-token prediction, context windows, no built-in memory
- Calling an LLM from Python and handling its response
- Writing system prompts to control behavior
- Tool use and the agent loop: the LLM requests actions, my code runs them
- Grounding an agent in verified data so it doesn't invent answers
- Labeling unverified AI reasoning separately from verified data
- Automatic testing with pytest, including safety checks on the data
- Letting an agent write safely: it suggests into a review queue, and a human approves before anything becomes verified
- RAG: searching a real manual, citing page numbers, and refusing to answer from weak matches
- Measuring retrieval with a golden set of hand-verified questions
- Giving an agent read-only tools so it checks my real progress (git log, README, tests) instead of guessing
- Read-only by design: the pump agent's tools can't write, and no-write tests prove it
- Fault injection for evals: fake the live values and alarm history to test the agent without touching the PLC
- One source of truth: each fact and limit lives in one place
- Measuring with trend files instead of guessing
- A change log for the agent: past alarms are checked against PLC/HMI changes, and a real mistake became a regression eval
- Event-driven agents: a detector triggers the agent on new alarms, with cooldowns and a cost cap
- Statistics before AI: mean vs spread, one-sided tails, trend vs noise, steps vs drift
- Physics-based simulation from a real sequence, so the fingerprints are realistic
- Field knowledge as data: my own symptom clues became a table and regression evals
- Early warning by plain rules (no AI cost), with honest limits on what can be predicted
- The PLC stays the control and protection layer; the agent only advises
- Anomaly detection (Gaussian, course 3) on my own data: features, log p, epsilon with F1
- Testing my own result for fairness before believing it
- Combining ML (detects early) with rules and an agent (explain), in layers
- Real data has surprises: a flat baseline, dropped connections, and an alarm that noise never lets trip
- Recording ground truth (when the fault was on) in the same log, so results can be checked

## Next

1. Live watch on the HMI: show the watch's warning on the Ignition screen, and let the pump agent explain it
2. At work: a read-only shadow pilot on one station, once controls, IT/OT and company AI policy approve it

## Background

- Licensed industrial electrician (442A, 309A) and millwright (433A), 20+ years in automotive and automated manufacturing
- Allen-Bradley ControlLogix, PLC-5 and SLC 500, PowerFlex drives, Nachi and ABB robots, SCADA
- Preventive maintenance and troubleshooting on automotive body-shop welding and transfer lines
- Coursera: Machine Learning Specialization (DeepLearning.AI and Stanford) and Python for Everybody Specialization (University of Michigan)
