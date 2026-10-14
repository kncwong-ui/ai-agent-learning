import anthropic

client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY automatically

response = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=500,
    system="You are a patient tutor for an industrial electrician learning AI.",
    messages=[
        {"role": "user", "content": "Explain what a token is in two sentences."}
    ],
)

for block in response.content:
    if block.type == "text":
        print(block.text)