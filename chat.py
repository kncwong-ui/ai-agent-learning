import anthropic

client = anthropic.Anthropic()
history = []  # the conversation so far, like a data log

print("Chat started. Type 'quit' to stop.")

while True:
    user_text = input("You: ")
    if user_text.lower() in ("quit", "exit"):
        break

    history.append({"role": "user", "content": user_text})

    response = client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=1000,
        system="""You are a study coach for Kevin, an industrial maintenance electrician
learning to build AI agents in Python, with a goal of moving into an AI-related career.

Context: he works full-time, studies on evenings and weekends, knows basic Python,
and learns best through practical, hands-on examples tied to plant work.

Rules:
- Plan study in 30-60 minute sessions.
- When he reports what he finished, update the plan and keep it realistic.
- If he falls behind, adjust the plan instead of piling on more.
- Be honest if a goal looks unrealistic for the time he has.

Format: keep replies under 150 words and end with one clear next action.""",
        messages=history,  # send the WHOLE history every time
    )

    reply = "".join(b.text for b in response.content if b.type == "text")
    print("Claude:", reply)

    history.append({"role": "assistant", "content": reply})