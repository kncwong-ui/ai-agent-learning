import anthropic
from pump_live import read_pump_status
from pump_history import recent_alarm_events
from pump_faults import describe_fault_word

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
- Answer only from the tool results. Anything else goes under
  "General knowledge (not from the table)".
- Keep LOTO steps exactly as written, and remind the user to follow site safety procedures.
- If a tool says it cannot read data, say so. Never guess values or events.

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
]


def run_tool(name, inputs):
    if name == "read_pump_status":
        return read_pump_status(inputs["pump"])
    if name == "recent_alarm_events":
        return recent_alarm_events(inputs["pump"], inputs.get("limit", 20))
    if name == "decode_fault_word":
        return describe_fault_word(inputs["fault_word"])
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


def main():
    history = []
    print("Pump diagnosis assistant ready (read-only). Type 'quit' to stop.")
    while True:
        user_text = input("You: ")
        if user_text.lower() in ("quit", "exit"):
            break
        print("Assistant:", ask_agent(user_text, history))


if __name__ == "__main__":
    main()