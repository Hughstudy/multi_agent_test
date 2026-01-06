"""LLM client for DeepSeek API with resilience features."""

import json
import logging
from typing import List, Optional

from openai import AsyncOpenAI

from src.config import get_settings
from src.core.exceptions import LLMError
from src.core.retry import RetryManager, RetryConfig, RetryStrategy

logger = logging.getLogger(__name__)


class LLMClient:
    """DeepSeek LLM client using OpenAI SDK with centralized retry management."""

    def __init__(
        self,
        max_retries: int = 3,
        enable_circuit_breaker: bool = True,
    ):
        """Initialize LLM client with settings.

        Args:
            max_retries: Maximum number of retry attempts for failed API calls
            enable_circuit_breaker: Whether to enable circuit breaker pattern
        """
        settings = get_settings()
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )
        self.model = settings.model_name
        self.default_temperature = settings.temperature
        self.default_max_tokens = settings.max_tokens
        self.max_retries = max_retries
        self.enable_circuit_breaker = enable_circuit_breaker

        # Configure retry settings for LLM calls
        self.retry_config = RetryConfig(
            max_retries=max_retries,
            initial_delay=1.0,
            max_delay=30.0,
            backoff_multiplier=2.0,
            jitter=True,
            strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
        )

    async def chat_completion(
        self,
        messages: List[dict],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        Get chat completion from LLM with circuit breaker protection.

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (uses default if None)
            max_tokens: Maximum tokens to generate (uses default if None)

        Returns:
            Generated text response

        Raises:
            LLMError: If API call fails after all retries or circuit is open
        """

        async def _do_completion():
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature or self.default_temperature,
                max_tokens=max_tokens or self.default_max_tokens,
            )
            content = response.choices[0].message.content

            if content is None:
                raise LLMError("LLM returned empty response", agent="llm")

            return content

        # Execute with retry and circuit breaker
        circuit_key = "llm:chat" if self.enable_circuit_breaker else None
        return await RetryManager.execute(
            _do_completion,
            config=self.retry_config,
            circuit_breaker_key=circuit_key,
        )

    async def structured_completion(
        self,
        messages: List[dict],
        response_schema: Optional[dict] = None,
        temperature: Optional[float] = None,
    ) -> dict:
        """
        Get structured JSON completion from LLM with validation.

        Args:
            messages: List of message dicts with 'role' and 'content'
            response_schema: Expected JSON schema (optional, for validation)
            temperature: Sampling temperature (uses default if None)

        Returns:
            Parsed JSON response

        Raises:
            LLMError: If API call fails, response is invalid, or JSON parsing fails
        """

        async def _do_completion():
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature or self.default_temperature,
                max_tokens=self.default_max_tokens,
            )
            content = response.choices[0].message.content

            if content is None:
                raise LLMError(
                    "LLM returned empty response. "
                    "Ensure your prompt explicitly asks for JSON output.",
                    agent="llm",
                )

            # Parse JSON with markdown code block extraction
            try:
                parsed = self._parse_json_response(content)
            except (json.JSONDecodeError, ValueError) as e:
                # Make JSON errors retryable by wrapping in LLMError
                raise LLMError(
                    f"Failed to parse JSON from LLM response: {str(e)}",
                    agent="llm",
                ) from e

            # Validate response type
            if not isinstance(parsed, dict):
                raise LLMError(
                    f"LLM returned non-dict JSON: {type(parsed).__name__}",
                    agent="llm",
                )

            # Validate required fields if schema provided
            if response_schema:
                required = response_schema.get("required", [])
                missing = [field for field in required if field not in parsed]
                if missing:
                    raise LLMError(
                        f"LLM response missing required fields: {missing}",
                        agent="llm",
                    )

            return parsed

        # Execute with retry and circuit breaker
        circuit_key = "llm:structured" if self.enable_circuit_breaker else None
        return await RetryManager.execute(
            _do_completion,
            config=self.retry_config,
            circuit_breaker_key=circuit_key,
        )

    def _parse_json_response(self, content: str) -> dict:
        """
        Parse JSON from LLM response with markdown code block extraction.

        Args:
            content: Raw content from LLM

        Returns:
            Parsed JSON as dict

        Raises:
            json.JSONDecodeError: If JSON parsing fails
        """
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown code blocks
            if "```json" in content:
                json_start = content.find("```json") + 7
                json_end = content.find("```", json_start)
                if json_end > json_start:
                    return json.loads(content[json_start:json_end].strip())
            elif "```" in content:
                json_start = content.find("```") + 3
                json_end = content.find("```", json_start)
                if json_end > json_start:
                    return json.loads(content[json_start:json_end].strip())
            raise

    def reset_circuit_breakers(self):
        """Reset all circuit breakers for this LLM client."""
        if self.enable_circuit_breaker:
            RetryManager.reset_circuit_breaker("llm:chat")
            RetryManager.reset_circuit_breaker("llm:structured")
            logger.info("LLM circuit breakers reset")

    def get_circuit_breaker_states(self) -> dict:
        """Get current states of LLM circuit breakers."""
        if not self.enable_circuit_breaker:
            return {"enabled": False}

        return {
            "enabled": True,
            "chat": RetryManager.get_circuit_breaker_state("llm:chat"),
            "structured": RetryManager.get_circuit_breaker_state("llm:structured"),
        }
