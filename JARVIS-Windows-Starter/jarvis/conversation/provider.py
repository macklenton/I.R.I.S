
import os
import logging
import time

import httpx

logger = logging.getLogger("iris.conversation.provider")


class OpenRouterError(RuntimeError):
    """Raised when OpenRouter cannot provide a valid response."""


class OpenRouterProvider:
    def __init__(self):
        self.api_key = os.getenv(
            "OPENROUTER_API_KEY", ""
        ).strip()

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
            "max_tokens": 300,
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
                    error_message = (
                        "OpenRouter returned an HTTP error."
                    )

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
                answer = data["choices"][0]["message"]["content"]

            except (
                ValueError,
                KeyError,
                IndexError,
                TypeError,
            ):
                raise OpenRouterError(
                    "OpenRouter returned an unexpected response format."
                )

            if not isinstance(answer, str) or not answer.strip():
                raise OpenRouterError(
                    "OpenRouter returned an empty response."
                )

            return answer.strip()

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
