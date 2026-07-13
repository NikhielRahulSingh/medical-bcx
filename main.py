import os
import uuid

THREAD_ID = str(uuid.uuid4())

ROLE = input("Enter your role (admin/doctor/nurse): ").strip().lower()
USERNAME = input("Enter your username: ").strip()

os.environ["USER_ROLE"] = ROLE

from medical.agent import agent, AgentContext

context = AgentContext(
    username=USERNAME,
    role=ROLE,
)

print("Medical agent initialized and ready to assist with patient records.")
print(f"Current user: {context.username}")
print(f"Current role: {context.role}")
print("Type 'exit' to quit.\n")

while True:
    user_input = input("You: ").strip()

    if user_input.lower() in {"exit", "quit"}:
        print("Goodbye!")
        break

    try:
        response = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": user_input,
                    }
                ]
            },
            config={
                "configurable": {
                    "thread_id": THREAD_ID,
                    "user": context.model_dump(),
                }
            }
        )

        print(f"\nAssistant: {response['messages'][-1].content}\n")

    except Exception as e:
        print(f"\nError: {e}\n")