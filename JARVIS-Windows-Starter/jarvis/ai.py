import json
import urllib.request
import urllib.error

def ask_ollama(prompt, model):
    """Optional local Ollama chat. No tools or Windows actions are exposed to the model."""
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are JARVIS, a concise and helpful Windows desktop assistant. "
                    "You cannot control the computer or execute actions. "
                    "Never claim you opened, changed, deleted, or searched for anything."
                )
            },
            {"role": "user", "content": prompt}
        ],
        "stream": False
    }
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            result = json.loads(response.read().decode("utf-8"))
        return result.get("message", {}).get("content", "I didn't receive a response.")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return (
            "I couldn't reach Ollama. If you installed it, make sure it is running "
            "and that you downloaded the configured model. "
            f"Technical detail: {exc}"
        )
