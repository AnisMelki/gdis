from __future__ import annotations
from prompt_llm.validation import ClassificationOutput, Taxonomy
from prompt_llm.prompt import PromptBuilder
from prompt_llm.llm import LlmAzureOpenAI
from functools import cached_property
import logging
from pydantic import ValidationError
import json
from markitdown import MarkItDown

logger = logging.getLogger(__name__)


class Analyse_article:
    def __init__(self, url: str, prompt: PromptBuilder):
        self.url = url
        self.prompt = prompt

    @classmethod
    def load(cls, *, url: str):
        prompt_loaded = PromptBuilder.load()
        return cls(url=url, prompt=prompt_loaded)

    @cached_property
    def markdown_doc(self):
        mk = MarkItDown()
        result = mk.convert(self.url)
        return result.text_content

    def group_subject_name(self):
        return self.prompt.get_taxonomy_groups_subjects()

    def Call_LLM(self, max_try: int = 3) -> ClassificationOutput:
        llm = LlmAzureOpenAI()
        markdown = self.markdown_doc
        groups, subject = self.group_subject_name()
        T = Taxonomy()
        T.groups = groups
        T.subject = subject
        msg_prompt = self.prompt.render_prompt()
        logger.info("Call LLM First Attempt")
        for attempt in range(1, max_try + 1):
            try:
                response = llm.get_response(
                    message_prompt=msg_prompt, document_content=markdown
                )

                out = ClassificationOutput.validate_llm_json(
                    raw=response.choices[0].message.content, taxonomy=T
                )
            except (ValidationError, json.JSONDecodeError,ValueError) as e:
                if attempt == 1:
                    logger.debug("Failed first attempt", exc_info={"erreur": e})
                    logger.info("Begin second attempt")
                    msg_prompt = self.prompt.render_prompt_second(
                        base_prompt=msg_prompt,
                        previous_output=response.choices[0].message.content,
                        pydantic_error=e,
                    )
                elif attempt == 2:
                    logger.info("Fallback Attemps")
                    msg_prompt = self.prompt.fallback_prompt()
                else:
                    return ClassificationOutput(
                        classification="FILTRED", title="", groups=[], subject=[]
                    )
        logger.info("LLM give a Valid response")
        return out
