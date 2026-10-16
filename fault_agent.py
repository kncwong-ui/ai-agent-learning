import anthropic
from faults import lookup_fault   # reuse your tested function (the "AOI")

client = anthropic.Anthropic()

SYSTEM = """You are a maintenance assistant for industrial electricians troubleshooting VFD faults.

Rules:
- For ANY fault code, call lookup_fault first. Answer only from what the tool returns.
- Never invent causes or checks. If the tool says a code is not in the table,
  say so and point the user to the drive manual.
- If the user mentions several fault codes, look up each one.
- Keep safety steps (LOTO, disconnecting the drive) exactly as given,
  and remind the user to follow site safety procedures.
- Use the trip hints from the tool to narrow down the cause. When the user says
  when the drive trips, say which trip hint matches their situation.
- If the user hasn't said when it trips, ask one short question based on the
  situations listed in the trip hints.
- If no trip hint matches the user's situation, say so clearly. Any further
  reasoning goes under "General knowledge (not from the table)".
- When you add anything that is NOT from the fault table (general advice,
  interpretation of the user's answer), put it under a heading
  "General knowledge (not from the table)" so the user knows it is unverified.

Format: short and practical. Fault name, likely causes, checks in order,
then one question or next step."""

tools = [
    {
        "name": "lookup_fault",
        "description": ("Look up a VFD fault code in the verified fault table. "
                        "Accepts codes like 'F005', 'F5' or '5'. Returns the fault name, "
                        "likely causes and checks, or a not-found message."),
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "The fault code, e.g. 'F005'"}
            },
            "required": ["code"],
        },
    }
]


def run_tool(name, inputs):
    if name == "lookup_fault":
        return lookup_fault(inputs["code"])
    return f"Unknown tool: {name}"


# ---- The agent loop (same as coach.py) ----
history = []
print("Fault assistant ready. Type 'quit' to stop.")

while True:
    user_text = input("You: ")
    if user_text.lower() in ("quit", "exit"):
        break
    history.append({"role": "user", "content": user_text})

    while True:
        response = client.messages.create(
            model="claude-sonnet-5-5",
            max_tokens=2000,
            system=SYSTEM,
            tools=tools,
            messages=history,
        )
        history.append({"role": "assistant", "content": response.content})

        for block in response.content:
            if block.type == "text":
                print("Assistant:", block.text)

        if response.stop_reason != "tool_use":
            break

        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  [lookup_fault: {block.input}]")
                output = run_tool(block.name, block.input)
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": output,
                })
        history.append({"role": "user", "content": results})