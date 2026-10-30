import anthropic
from faults import lookup_fault, suggest_fault  # reuse your tested function (the "AOI")
from manual import search_manual_text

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
- Only call suggest_fault when the user explicitly asks you to add or suggest
  a fault entry. Never suggest one on your own.
- Before suggesting, call lookup_fault to confirm the code isn't already verified.
- Fill every field in the table's style: semicolons between items, and
  "LOTO and disconnect drive" before any megger step.
- After suggesting, tell the user it is PENDING and unverified until they
  review it. Never treat a pending entry as verified.
  "General knowledge (not from the table)" so the user knows it is unverified.
  - The fault table uses generic PowerFlex 525-style codes. The manual covers the
  PowerFlex 755T/755TS, whose fault numbering is different. Never mix the two.
- For 755T/755TS questions about parameters, settings or troubleshooting,
  call search_manual.
- Answer only from the page text the tool returns, and cite the page,
  e.g. "(750-PM101, page 64)".
- If the tool finds nothing, or the pages don't actually answer the question,
  say the manual doesn't seem to cover it. Do not stretch a weak match.
- When a trip hint clearly matches the user's situation, list the checks
  for that situation first, then the remaining checks.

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
    },

    {
        "name": "suggest_fault",
        "description": ("Add a PROPOSED fault entry to the review queue for the user to approve. "
                        "Does not change the verified table. Use only when the user asks."),
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Fault code, e.g. 'F064'"},
                "name": {"type": "string", "description": "Short fault name"},
                "likely_causes": {"type": "string", "description": "Causes separated by semicolons"},
                "checks": {"type": "string", "description": "Checks in order, separated by semicolons"},
                "trip_hints": {"type": "string", "description": "'Situation: meaning' hints separated by semicolons"},
            },
            "required": ["code", "name", "likely_causes", "checks", "trip_hints"],
        },
    },

    {
        "name": "search_manual",
        "description": ("Search the PowerFlex 755T/755TS programming manual (750-PM101) for "
                        "parameters, settings and troubleshooting. Returns page text with page "
                        "numbers, or a not-found message."),
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "What to look for, in a few keywords"}
            },
            "required": ["question"],
        },
    }
        ]

def run_tool(name, inputs):
    if name == "lookup_fault":
        return lookup_fault(inputs["code"])
    if name == "suggest_fault":
        return suggest_fault(**inputs)
    if name == "search_manual":
        return search_manual_text(inputs["question"])
    return f"Unknown tool: {name}"   
# ---- The agent loop ----
def ask_agent(question, history=None, verbose=True):
    """Ask the agent one question and return its full answer as text."""
    if history is None:
        history = []          # a fresh conversation, e.g. for each eval question
    history.append({"role": "user", "content": question})

    answer_parts = []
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
                answer_parts.append(block.text)

        if response.stop_reason != "tool_use":
            return "\n".join(answer_parts)

        results = []
        for block in response.content:
            if block.type == "tool_use":
                output = run_tool(block.name, block.input)
                if verbose:
                    print(f"  [{block.name}: {block.input}]")
                    for line in output.splitlines():
                        if line.startswith("--- Page") or line.startswith("No pages"):
                            print(f"    {line[:80]}")
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": output,
                })
        history.append({"role": "user", "content": results})


def main():
    history = []
    print("Fault assistant ready. Type 'quit' to stop.")
    while True:
        user_text = input("You: ")
        if user_text.lower() in ("quit", "exit"):
            break
        print("Assistant:", ask_agent(user_text, history))


if __name__ == "__main__":
    main()