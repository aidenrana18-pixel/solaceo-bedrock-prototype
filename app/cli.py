from .conversation import Conversation

print("Solaceo research prototype. Do not enter real personal or health information.")
print("Session context is held in memory only and is cleared when you exit.")
chat = Conversation()
while True:
    try:
        text = input("\nYou (or 'quit'): ").strip()
        if text.lower() in {"quit", "exit"}:
            break
        if text.lower() == "reset":
            chat.reset()
            print("Session reset.")
        elif text:
            print("\nSolaceo:", chat.reply(text))
    except KeyboardInterrupt:
        print("\nExiting.")
        break
    except Exception as exc:
        # Avoid printing prompts, provider payloads, or user content in error logs.
        print(
            f"\nPrototype unavailable ({type(exc).__name__}). Please try again later."
        )
