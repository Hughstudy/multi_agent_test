"""LLM client for DeepSeek API."""

import json
from typing import List, Optional
from openai import AsyncOpenAI
from src.config import get_settings
from src.core.exceptions import LLMError


class LLMClient:
    """DeepSeek LLM client using OpenAI SDK."""

    def __init__(self):
        """Initialize LLM client with settings."""
        settings = get_settings()
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )
        self.model = settings.model_name
        self.default_temperature = settings.temperature
        self.default_max_tokens = settings.max_tokens

    async def chat_completion(
        self,
        messages: List[dict],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        Get chat completion from LLM.

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (uses default if None)
            max_tokens: Maximum tokens to generate (uses default if None)

        Returns:
            Generated text response

        Raises:
            LLMError: If API call fails
        """
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature or self.default_temperature,
                max_tokens=max_tokens or self.default_max_tokens,
            )
            return response.choices[0].message.content
        except Exception as e:
            raise LLMError(f"Failed to get LLM response: {str(e)}", agent="llm")

    async def structured_completion(
        self,
        messages: List[dict],
        response_schema: Optional[dict] = None,
        temperature: Optional[float] = None,
    ) -> dict:
        """
        Get structured JSON completion from LLM.

        Args:
            messages: List of message dicts with 'role' and 'content'
            response_schema: Expected JSON schema (optional, for future use)
            temperature: Sampling temperature (uses default if None)

        Returns:
            Parsed JSON response

        Raises:
            LLMError: If API call fails or response is invalid
        """
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature or self.default_temperature,
                max_tokens=self.default_max_tokens,
            )
            content = response.choices[0].message.content

            if content is None:
                raise LLMError(
                    "LLM returned empty response - this can occur with JSON mode. Please retry or adjust prompt.",
                    agent="llm",
                )

            return json.loads(content)
        except json.JSONDecodeError as e:
            raise LLMError(f"Failed to parse LLM JSON response: {str(e)}", agent="llm")
        except Exception as e:
            raise LLMError(f"Failed to get structured LLM response: {str(e)}", agent="llm")
