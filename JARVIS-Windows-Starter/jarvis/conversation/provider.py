import os
import logging
import time

import httpx

logger = logging.getLogger("iris.conversation.provider")


class OpenRouterError(RuntimeError):
    """Raised when OpenRouter cannot provide a valid response."""


class OpenRouterProvider:
    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY", "").strip()

        self.base_url = os.getenv(
            "OPENROUTER_BASE_URL",
            "https://openrouter.ai/api/v1",
        ).strip().rstrip("/")

        self.model = os.getenv(
            "OPENROUTER_MODEL",
            "openrouter/auto",
        ).strip()

        self.timeout = httpx.Timeout(
            45.0,
            connect=10.0,
        )

        self.max_tokens = int(
            os.getenv("OPENROUTER_MAX_TOKENS", "1600")
        )

        # Reuse one connection pool for the lifetime of IRIS.
        self.client = httpx.AsyncClient(
            timeout=self.timeout,
            limits=httpx.Limits(
                max_connections=10,
                max_keepalive_connections=5,
                keepalive_expiry=30.0,
            ),
        )

    async def generate(self, messages):
        if not self.api_key:
            raise OpenRouterError(
                "OpenRouter API key is not configured."
            )

        if not self.model:
            raise OpenRouterError(
                "OPENROUTER_MODEL is missing."
            )

        url = f"{self.base_url}/chat/completions"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Title": "IRIS Desktop Assistant",
        }

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.5,
            "max_tokens": self.max_tokens,
            "reasoning": {"effort": "minimal",},
            "stream": False,
        }

        started = time.perf_counter()

        try:
            response = await self.client.post(
                url,
                headers=headers,
                json=payload,
            )

            elapsed = time.perf_counter() - started

            logger.info(
                "OpenRouter response received in %.2f seconds. Model=%s",
                elapsed,
                self.model,
            )

            if response.is_error:
                try:
                    error_data = response.json()
                    error_message = (
                        error_data.get("error", {}).get("message")
                        or "OpenRouter rejected the request."
                    )
                except (ValueError, AttributeError):
                    error_message = "OpenRouter returned an HTTP error."

                logger.error(
                    "OpenRouter HTTP error: %s",
                    response.status_code,
                )

                raise OpenRouterError(
                    f"OpenRouter error ({response.status_code}): "
                    f"{error_message[:500]}"
                )

            try:
                data = response.json()

            except ValueError:
                logger.error(
                    "OpenRouter returned invalid JSON. HTTP=%s",
                    response.status_code,
                )
                raise OpenRouterError(
                    "OpenRouter returned an invalid response."
                )

            if not isinstance(data, dict):
                raise OpenRouterError(
                    "OpenRouter returned an unexpected response structure."
                )

            # Some provider errors may be returned inside an HTTP 200 response.
            provider_error = data.get("error")

            if provider_error:
                if isinstance(provider_error, dict):
                    error_message = provider_error.get(
                        "message",
                        "Unknown provider error.",
                    )
                else:
                    error_message = str(provider_error)

                logger.error(
                    "OpenRouter provider error: %s",
                    str(error_message)[:500],
                )

                raise OpenRouterError(
                    f"OpenRouter provider error: {str(error_message)[:300]}"
                )

            choices = data.get("choices")

            if not isinstance(choices, list) or not choices:
                logger.error(
                    "OpenRouter returned no choices. Model=%s ResponseModel=%s",
                    self.model,
                    data.get("model"),
                )

                raise OpenRouterError(
                    "OpenRouter returned no completion choices. "
                    "The selected model may be unavailable."
                )

            choice = choices[0]

            if not isinstance(choice, dict):
                raise OpenRouterError(
                    "OpenRouter returned an invalid completion choice."
                )

            finish_reason = choice.get("finish_reason")
            message = choice.get("message")

            if not isinstance(message, dict):
                raise OpenRouterError(
                    "OpenRouter returned a completion without a valid message."
                )

            content = message.get("content")
            answer = ""

            # Standard text response.
            if isinstance(content, str):
                answer = content.strip()

            # Some compatible providers return content as text blocks.
            elif isinstance(content, list):
                text_parts = []

                for part in content:
                    if isinstance(part, str):
                        text_parts.append(part)

                    elif isinstance(part, dict):
                        if part.get("type") == "text":
                            text_value = part.get("text")

                            if isinstance(text_value, str):
                                text_parts.append(text_value)

                answer = "\n".join(text_parts).strip()

            # Record diagnostic metadata without logging the user's message.
            logger.info(
                "OpenRouter completion metadata: model=%s finish_reason=%s "
                "content_type=%s usage=%s",
                data.get("model"),
                finish_reason,
                type(content).__name__,
                data.get("usage"),
            )

            if finish_reason == "length":
                logger.warning(
                    "OpenRouter response was truncated. "
                    "Model=%s Usage=%s",
                    data.get("model"),
                    data.get("usage"),
                )

                raise OpenRouterError(
                    "IRIS received an incomplete response because the "
                    "model reached its output token limit. "
                    "Please retry with a shorter request."
                )

            if answer:
                return answer

            refusal = message.get("refusal")

            if isinstance(refusal, str) and refusal.strip():
                raise OpenRouterError(
                    f"OpenRouter refused the request: {refusal[:300]}"
                )

            logger.error(
                "Empty assistant completion. Model=%s FinishReason=%s "
                "MessageKeys=%s",
                data.get("model"),
                finish_reason,
                list(message.keys()),
            )



            raise OpenRouterError(
                "OpenRouter returned no assistant text. "
                f"Finish reason: {finish_reason or 'not provided'}. "
                "Check the backend logs for completion diagnostics."
            )

        except httpx.TimeoutException:
            logger.warning(
                "OpenRouter request timed out after %.2f seconds.",
                time.perf_counter() - started,
            )
            raise OpenRouterError(
                "OpenRouter took too long to respond. "
                "Check your internet connection."
            )

        except httpx.RequestError:
            logger.exception(
                "Could not connect to OpenRouter."
            )
            raise OpenRouterError(
                "Could not connect to OpenRouter. "
                "Check your internet connection."
            )

    async def close(self):
        """Release the persistent HTTP connection pool."""
        if not self.client.is_closed:
            await self.client.aclose()