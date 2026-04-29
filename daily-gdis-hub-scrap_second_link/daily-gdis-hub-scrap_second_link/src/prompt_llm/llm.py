from __future__ import annotations
from openai import AzureOpenAI
from azure.identity import AzureCliCredential, get_bearer_token_provider
from functools import cached_property


class LlmAzureOpenAI:
    def __init__(self, api_version: str = "2024-12-01-preview"):
        self.api_version = api_version
        self.azure_endpoint: str = "https://aimd-expl-ai-production.openai.azure.com"

    @cached_property
    def token_provider(self):
        return get_bearer_token_provider(
            AzureCliCredential(), "https://cognitiveservices.azure.com/.default"
        )

    @cached_property
    def client(self):
        return AzureOpenAI(
            azure_ad_token_provider=self.token_provider,
            api_version=self.api_version,
            azure_endpoint=self.azure_endpoint,
        )

    def get_response(
        self,
        message_prompt: str,
        document_content: str,
        deployment_name: str = "gpt-5-mini-ptu-2025-08-07",
    ):
        messages = [
            {"role": "system", "content": message_prompt},
            {"role": "user", "content": document_content},
        ]
        response = self.client.chat.completions.create(
            model=deployment_name, messages=messages, temperature=1
        )
        return response
