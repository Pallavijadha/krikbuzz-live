
from groq import Groq
from app.core.config import settings

client = Groq(api_key=settings.GROQ_API_KEY)

try:
    response = client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are a concise cricket commentator."
            },
            {
                "role": "user",
                "content": "India scored 12 runs in the last over without losing a wicket. Give one short commentary sentence."
            }
        ],
        max_completion_tokens=200,
        reasoning_effort="low",
        include_reasoning=False,
    )

    message = response.choices[0].message

    print("Groq API connection successful!")
    print("Model:", response.model)
    print("Finish reason:", response.choices[0].finish_reason)
    print("AI commentary:", repr(message.content))
    print("Usage:", response.usage)

    if message.content:
        print("\nCOMMENTARY TEST PASSED")
    else:
        print("\nCOMMENTARY TEST FAILED: Empty response")

except Exception as error:
    print("Groq API test failed:")
    print(type(error).__name__, str(error))
