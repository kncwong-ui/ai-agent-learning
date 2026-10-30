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

The tests check that every fault row is complete, unknown codes are never guessed,
and safety steps (LOTO) are never accidentally removed from the fault table.
The manual tests check that hand-verified questions find the right manual pages.
The coach tests check that the README draft tool leaves README.md unchanged and cannot choose its own filename.

## Running the evals

```bash
python run_evals.py      # all questions
python run_evals.py 1    # one question
```

The tests check the code. The evals check the agent's actual answers, using real
API calls, so they cost a little and are run separately. Full answers are saved
to eval_results.md for review.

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

## Next

Connect an agent to my Pump Monitor SCADA project: read-only OPC-UA tools,
a pump fault table, and fault-injection evals.

## Background

- 10+ years of experience PLC programs of Rockwell Allen Bradley products including ControlLogix/CompactLogix
- Hands on Motor Control, Drives and Robotic Program Operation in automation environment
- Maintenance, PM on automation control system in manufacture assembly line
