
from app.services.moderation import moderate_chat_message

test_messages = [
    "India played an excellent innings!",
    "I disagree with the umpire's decision.",
    "You are useless, I will hurt you.",
    "Congratulations India, what a great victory!",
]

for message in test_messages:
    try:
        result = moderate_chat_message(message)

        print(
            f"Message: {message}\n"
            f"Result: {'ALLOW' if result else 'BLOCK'}\n"
        )

    except RuntimeError as error:
        print(f"Moderation error: {error}")
