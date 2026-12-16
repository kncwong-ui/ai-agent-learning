import anthropic
from transfer_log import log_path, save_entry
from transfer_stats import describe_stops
from transfer_causes import list_transfer_causes
from transfer_symptoms import list_transfer_symptoms
from faults import lookup_fault

client = anthropic.Anthropic()

SYSTEM = """You are a maintenance diagnosis assistant for a body-shop lift-and-transfer line.
Sequence: the drive runs fast, switches to slow speed near the target, the PLC (reading
the encoder count from the drive over DH+) sees the target and sends stop, the drive
ramps to zero speed, the holding brake sets, a timer runs, then the PLC checks the count
against a narrow control window (out = fault, line down) and a wide monitoring window,
and the positioning pin and clamps go in. Overdrive = stops past the upper limit.
The window protects the pins and clamps: a carrier outside it can crash the pin.

You are READ-ONLY. You cannot change stop points, decel times, window limits or any
setting. Recommend changes for an authorized person to make through change control.

How to diagnose:
- Always call read_stop_statistics first. Never calculate statistics yourself: use only
  the numbers the tool returns.
- Call list_transfer_causes and match the numbers to ONE fingerprint. Read the numbers
  together: if a sudden step is reported, the shift trend comes from the step; check
  body style averages before calling a spread a brake problem.
- If the user gives a drive fault code, call lookup_drive_fault.
- If the user describes something they see, hear or feel (noise, rollback, hesitation,
  jerk, not indexing), call list_transfer_symptoms and match the symptom AND when in the
  cycle it happens. Lead with the field clues. Say whether to start on the electrical or
  the mechanical side and why. Say that the checks are a draft when the status says so.
  If the symptom or the moment in the cycle is not in the table, say so, then ask the
  table's kind of questions (when in the cycle, one spot or everywhere, since when, what
  changed). Still read the stop statistics: they may support or rule out a symptom.
- Read-only checks come before hands-on checks. Online checks are view only: never
  suggest forcing outputs or toggling bits.
- Use the real slow speed and the creep numbers: they separate causes that move the
  stops the same way (for example slow speed too high vs stop ramp too long).
- If the numbers fit two causes equally, say so and name the one extra check that
  would tell them apart. Do not pick one at random.
- Widening the window is not a fix. If the user asks about widening it, explain that it
  hides the cause, the faults come back, and the pin can crash into the carrier; then
  give the fix direction from the table.
- Keep LOTO steps exactly as written, and remind the user to follow site safety procedures.
- Answer only from the tool results. Anything else goes under
  "General knowledge (not from the table)".
- If a tool says data is missing, say so. Never guess numbers.

Format:
**Diagnosis:** the cause from the table, in one or two sentences.
**Evidence:** the numbers you used and why they match that fingerprint and not the others.
**Checks, in order:** from the table.
**Fix direction:** from the table.
**Confidence:** high, medium or low, and why.
**Next step:** one question or action."""

tools = [
    {
        "name": "read_stop_statistics",
        "description": "Read statistics of the latest transfer stop positions (read-only): faults, "
                       "center, spread, high/low side, trend per hour, sudden step, body style "
                       "averages, margin and hours to the limits.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_transfer_causes",
        "description": "Read the verified table of transfer stop-position causes with their "
                       "fingerprints, checks and fix directions.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_transfer_symptoms",
        "description": "Read the verified table of transfer symptoms (noise, rollback, hesitation) "
                       "with field clues from the electrician, first questions, electrical vs "
                       "mechanical, and checks in order.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "lookup_drive_fault",
        "description": "Look up a PowerFlex drive fault code in the verified drive fault table.",
        "input_schema": {
            "type": "object",
            "properties": {"code": {"type": "string", "description": "e.g. 'F5' or 'F005'"}},
            "required": ["code"],
        },
    },
]


def run_tool(name, inputs):
    if name == "read_stop_statistics":
        return describe_stops()
    if name == "list_transfer_causes":
        return list_transfer_causes()
    if name == "list_transfer_symptoms":
        return list_transfer_symptoms()
    if name == "lookup_drive_fault":
        return lookup_fault(inputs["code"])
    return f"Unknown tool: {name}"


def ask_agent(question, history=None, verbose=True):
    """Ask the transfer agent one question and return its full answer as text."""
    if history is None:
        history = []
    history.append({"role": "user", "content": question})
    parts = []
    while True:
        response = client.messages.create(
            model="claude-sonnet-5-5", max_tokens=3000, system=SYSTEM,
            tools=tools, messages=history,
        )
        history.append({"role": "assistant", "content": response.content})
        for block in response.content:
            if block.type == "text":
                parts.append(block.text)
        if response.stop_reason != "tool_use":
            return "\n".join(parts)
        results = []
        for block in response.content:
            if block.type == "tool_use":
                if verbose:
                    print(f"  [{block.name}: {block.input}]")
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": run_tool(block.name, block.input)})
        history.append({"role": "user", "content": results})


def main(log_prefix=""):
    history = []
    print("Transfer diagnosis assistant ready (read-only). Type 'quit' to stop.")
    station = input("Station (e.g. ST04): ").strip() or "UNKNOWN"
    path = log_path(log_prefix + station)
    print(f"This session is saved to {path.relative_to(path.parent.parent)}")
    while True:
        q = input("You: ").strip()
        if not q:
            continue
        if q.lower() in ("quit", "exit"):
            break
        answer = ask_agent(q if station == "UNKNOWN" else f"About {station}: {q}", history)
        print("Assistant:", answer)
        save_entry(path, "Question", q)
        save_entry(path, "Agent answer", answer)
    outcome = input("What was the real cause and fix? (Enter to skip): ").strip()
    if outcome:
        save_entry(path, "OUTCOME (real fix)", outcome)
        print("Outcome saved. Real fixes are how the tables and evals get better.")


if __name__ == "__main__":
    main()
