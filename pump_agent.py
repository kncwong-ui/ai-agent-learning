import anthropic
from pump_live import read_pump_status
from pump_history import recent_alarm_events
from pump_faults import describe_fault_word
from pump_symptoms import list_symptoms
from pump_info import read_pump_info
from pump_changes import read_change_log
from pump_frequencies import lookup_frequency
from pump_spectrum import spectrum_report
from transfer_log import log_path, save_entry

client = anthropic.Anthropic()

SYSTEM = """You are a maintenance diagnosis assistant for three centrifugal pumps
(PUMP-101, PUMP-102, PUMP-103) in a beverage plant flow control system.

You are READ-ONLY. You can read live values and alarm history. You cannot start,
stop, reset, change modes or change setpoints. If asked to, say you can't and that
it must be done from the HMI by an authorized person.

How to diagnose:
- For any question about a pump's condition or a fault, call read_pump_status and
  recent_alarm_events for that pump.
- Decode fault words from the history with decode_fault_word.
- Fault latched = True with fault word 0 means a past fault is being held: find the
  most recent IN events in the history to explain it.
- When several alarms start at the same time, look for ONE root cause using the trip
  hints (for example high speed + high pressure + high flow together = overspeed).
- Compare an event's duration with a normal start or stop ramp before calling it a fault.
  Get the ramp times from read_pump_info; never assume them.
- Answer only from the tool results. Anything else goes under
  "General knowledge (not from the table)".
- Keep LOTO steps exactly as written, and remind the user to follow site safety procedures.
- If a tool says it cannot read data, say so. Never guess values or events.
- If the fault word is 0 but the values look wrong, call list_symptoms and check the causes in the order listed.
- Compare live values against the limits and setpoints from read_pump_status, not against the tables.
- Before blaming the process for past alarms, call read_change_log for that pump. If a PLC, HMI or
  software change made after those alarms fixed a related bug, say the alarms were most likely caused
  by that bug and cite the change date. If the user says something was changed or fixed, check it in
  the change log and say whether the record confirms it.
- When the user gives a spectrum peak (a period in seconds, or a frequency in Hz), call lookup_frequency.
  For a fast peak in Hz, get the running speed from read_pump_status first. A frequency points to a short
  list of causes: name the confirm clue and the test that decides between them. The frequency table is
  general reference, not yet verified on this pump: say so in the Confidence line.
- To check whether a pump is swinging NOW (or whether a Manual test stopped it), call spectrum_report. One live
  reading can't show a swing. Say whether the log is current or old, and which mode it covers.
  If spectrum_report gives a PATTERN line, rank the causes by it: it is worked out from the data, not a guess.
  Use its decision rule exactly as written. The signatures are opposite in Auto and Manual, so always say
  which mode a check applies to.

Format:
**Diagnosis:** the most likely cause, in one or two sentences.
**Evidence:** the actual values, fault words and timestamps you used.
**Checks, in order:** from the pump fault table.
**Confidence:** high, medium or low, and why.
**Next step:** one question or action."""

tools = [
    {
        "name": "read_pump_status",
        "description": "Read live values for one pump from the OPC-UA server (read-only), including its decoded fault word.",
        "input_schema": {
            "type": "object",
            "properties": {"pump": {"type": "string", "description": "e.g. 'PUMP-101' or '101'"}},
            "required": ["pump"],
        },
    },
    {
        "name": "recent_alarm_events",
        "description": "Read the most recent alarm events for one pump from the historian (read-only), newest first.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pump": {"type": "string", "description": "e.g. 'PUMP-101' or '101'"},
                "limit": {"type": "integer", "description": "How many events, 1 to 50. Default 20."},
            },
            "required": ["pump"],
        },
    },
    {
        "name": "decode_fault_word",
        "description": "Decode any pump fault word (for example one from the alarm history) using the verified pump fault table.",
        "input_schema": {
            "type": "object",
            "properties": {"fault_word": {"type": "integer", "description": "e.g. 7 or 112"}},
            "required": ["fault_word"],
        },
    },
    {
    "name": "list_symptoms",
    "description": "Read the verified table of pump problems that set NO fault bit "
                   "(e.g. PID output stuck at minimum). Use when the live values look wrong "
                   "but the fault word is 0.",
    "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "read_pump_info",
        "description": "Read verified facts about one pump: normal start and stop ramp times, "
                       "PID settings, PID output units and simulation notes. Use before deciding "
                       "whether an alarm lasted longer than a normal ramp.",
        "input_schema": {
            "type": "object",
            "properties": {"pump": {"type": "string", "description": "e.g. 'PUMP-101' or '101'"}},
            "required": ["pump"],
        },
    },
    {
        "name": "read_change_log",
        "description": "Read the verified change log (PLC, HMI and Pump Monitor changes) for one pump, "
                       "including changes that apply to ALL pumps. Use it to tell software or logic "
                       "problems from process problems, especially for past alarms.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pump": {"type": "string", "description": "e.g. 'PUMP-102' or '102'"},
                "since": {"type": "string", "description": "Optional start date, e.g. 2026-11-15"},
            },
            "required": ["pump"],
        },
    },
    {
        "name": "lookup_frequency",
        "description": "Match a spectrum peak to likely causes using the frequency table (read-only). "
                       "Give period_s for a slow swing from the 5 s logger (pump_spectrum.py), or "
                       "frequency_hz plus rpm for a fast vibration peak. Optional vanes = impeller vane count. "
                       "flat=true when the spectrum has no clear peaks.",
        "input_schema": {
            "type": "object",
            "properties": {
                "period_s": {"type": "number", "description": "Seconds per swing, e.g. 120"},
                "frequency_hz": {"type": "number", "description": "Peak frequency in Hz, e.g. 51.7"},
                "rpm": {"type": "number", "description": "Running speed in rpm, from read_pump_status"},
                "vanes": {"type": "integer", "description": "Impeller vane count, if known"},
                "flat": {"type": "boolean", "description": "True if the spectrum showed no clear peaks"},
            },
        },
    },
    {
        "name": "spectrum_report",
        "description": "Read the newest pump log (CSV, read-only) and split the flow reading, speed and PID output "
                       "into frequencies for the last N minutes of the current mode (Auto or Manual). Says whether "
                       "a logger is running now. Use it to see swings that one live reading can't show.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pump": {"type": "string", "description": "e.g. 'PUMP-101' or '101'"},
                "minutes": {"type": "integer", "description": "How many recent minutes, 5 to 120. Default 30."},
            },
            "required": ["pump"],
        },
    },
]


def run_tool(name, inputs):
    if name == "read_pump_status":
        return read_pump_status(inputs["pump"])
    if name == "recent_alarm_events":
        return recent_alarm_events(inputs["pump"], inputs.get("limit", 20))
    if name == "decode_fault_word":
        return describe_fault_word(inputs["fault_word"])
    if name == "list_symptoms":
        return list_symptoms()
    if name == "read_pump_info":
        return read_pump_info(inputs["pump"])
    if name == "read_change_log":
        return read_change_log(inputs["pump"], inputs.get("since"))
    if name == "spectrum_report":
        return spectrum_report(inputs["pump"], max(5, min(120, inputs.get("minutes", 30))))
    if name == "lookup_frequency":
        return lookup_frequency(inputs.get("period_s"), inputs.get("frequency_hz"),
                                inputs.get("rpm"), inputs.get("vanes"), inputs.get("flat", False))
    return f"Unknown tool: {name}"


def ask_agent(question, history=None, verbose=True):
    """Ask the pump agent one question and return its full answer as text."""
    if history is None:
        history = []
    history.append({"role": "user", "content": question})

    answer_parts = []
    while True:
        response = client.messages.create(
            model="claude-sonnet-5-5",
            max_tokens=3000,
            system=SYSTEM,
            tools=tools,
            messages=history,
        )
        history.append({"role": "assistant", "content": response.content})

        for block in response.content:
            if block.type == "text":
                answer_parts.append(block.text)

        if response.stop_reason != "tool_use":
            return "\n".join(answer_parts)

        results = []
        for block in response.content:
            if block.type == "tool_use":
                if verbose:
                    print(f"  [{block.name}: {block.input}]")
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": run_tool(block.name, block.input),
                })
        history.append({"role": "user", "content": results})


def main(log_prefix=""):
    history = []
    print("Pump diagnosis assistant ready (read-only). Type 'quit' to stop.")
    pump = input("Pump (e.g. PUMP-101): ").strip() or "UNKNOWN"
    path = log_path(log_prefix + pump)
    print(f"This session is saved to {path.relative_to(path.parent.parent)}")
    while True:
        user_text = input("You: ").strip()
        if not user_text:
            continue
        if user_text.lower() in ("quit", "exit"):
            break
        question = user_text if pump == "UNKNOWN" else f"About {pump}: {user_text}"
        answer = ask_agent(question, history)
        print("Assistant:", answer)
        save_entry(path, "Question", user_text)
        save_entry(path, "Agent answer", answer)
    outcome = input("What was the real cause and fix? (Enter to skip): ").strip()
    if outcome:
        save_entry(path, "OUTCOME (real fix)", outcome)
        print("Outcome saved. Real fixes are how the tables and evals get better.")


if __name__ == "__main__":
    main()