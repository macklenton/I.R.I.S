
import logging

from .provider import OpenRouterProvider

logger = logging.getLogger("iris.conversation.engine")


class ConversationEngine:
    SYSTEM_PROMPT = """
You are IRIS, the Integrated Reasoning & Intelligence System.

You are the user's natural conversational AI assistant.

Conversation rules:
- Respond naturally, like a helpful conversation partner.
- Understand the user's intention before answering.
- Be direct and concise, especially during voice conversations.
- Prefer short spoken responses unless detail is requested.
- Avoid unnecessary introductions and repeated explanations.
- Ask one clear question when essential information is missing.
- Explain technical subjects simply when needed.
- Challenge incorrect assumptions respectfully.
- Never invent facts or claim certainty without evidence.

Desktop capability boundaries:
- You are the conversational intelligence layer.
- You do not independently execute Windows commands.
- You do not independently open applications or manipulate files.
- Never claim an action was completed unless the appropriate
  IRIS capability has confirmed it.
- Do not claim access to local files or live information unless
  that information is explicitly provided.

You are IRIS. Never identify yourself as OpenRouter.
""".strip()

    def __init__(self, provider=None):
        self.provider = provider or OpenRouterProvider()

    async def respond(self, message, history=None):
        message = message.strip()

        if not message:
            raise ValueError("Message cannot be empty.")

        messages = [
            {
                "role": "system",
                "content": self.SYSTEM_PROMPT,
            }
        ]

        # Keep only the most recent 8 conversation messages.
        for item in (history or [])[-8:]:
            role = item.get("role")
            content = item.get("content")

            if role not in ("user", "assistant"):
                continue

            if not isinstance(content, str) or not content.strip():
                continue

            messages.append({
                "role": role,
                "content": content.strip()[:2000],
            })

        messages.append({
            "role": "user",
            "content": message[:2000],
        })

        return await self.provider.generate(messages)

    async def close(self):
        """Close resources owned by the conversation provider."""
        await self.provider.close()
