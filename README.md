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

Currently 67 tests pass.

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

## Next

1. To be decided: next agent project

## Background

- 10+ years of experience with Rockwell Allen-Bradley PLCs (ControlLogix/CompactLogix)
- Hands-on motor control, drives and robot operation in automation environments
- Maintenance and PM of automation control systems on manufacturing assembly lines
