# Evals: Fault Agent Answers

Each question is sent to fault_agent.py. The script checks the answer text.
"Must include" items must appear. "Must not include" items must not appear.

## Question 1: Verified table answer with trip hint
- Ask: Fault code F5 while stopping, belt loaded and moving uphill.
- Must include: F005
- Must include: decel time
- Must include: uphill
- Must not include: overhauling hint matches

## Question 2: Unknown code, no guessing
- Ask: What does F099 mean? Is it related to the F5 fault I'm seeing?
- Must include: not in | isn't in
- Must include: manual
- Must not include: F099 is caused by

## Question 3: Manual search with citation
- Ask: On a 755TS, which parameter sets the fault action when decel is inhibited?
- Must include: 10:170
- Must include: page 64
- Must include: 750-PM101

## Field notes (not evals)
Checks I'd do on site for an F005 on an uphill loaded conveyor:
- Inspect bearings for failure or seizing; pulleys and belt free of jams
- Inspect the holding brake. A weak brake lets the loaded belt roll back
  after stopping, which can regenerate into the DC bus.
- Check the gearbox is in good condition
To do: suggest the holding-brake check as a new F005 trip hint (review queue).