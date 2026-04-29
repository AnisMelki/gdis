from __future__ import annotations
from historic.taxonomy import taxonomy, References
from jinja2 import Environment, FileSystemLoader
from functools import cached_property
from prompt_llm.validation import ClassificationOutput
import logging
import json
from pathlib import Path

logger = logging.getLogger(__name__)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = PROJECT_ROOT / "templates"


class PromptBuilderError(Exception):
    """Base exception for prompt building errors."""


class TemplateNotFoundError(PromptBuilderError):
    pass


class TaxonomyLoadingError(Exception):
    pass


class PromptRenderingFailed(Exception):
    pass


class PromptBuilder:
    def __init__(self, taxonomy: taxonomy, few_shot: str):
        self.my_taxonomy = taxonomy
        self.few_shot = few_shot

    @classmethod
    def load(cls):
        logger.info(" Loading PromptBuilder resources (taxonomy and references)")
        try:
            example = References.load_references()
            taxo = taxonomy.load()
        except Exception as exc:
            logger.exception("Failed to load Taxonomy or References")
            raise PromptBuilderError("Failed to Load prompt dependency") from exc
            logger.debug(
                "PromptBuilder Loaded",
                extra={
                    "nb_groups": len(taxo.get_groups()),
                    "nb_subject": len(taxo.get_subject()),
                },
            )
        return cls(taxonomy=taxo, few_shot=example)

    @cached_property
    def _jinja_env(self, path_template: str = str(TEMPLATE_DIR)) -> Environment:
        logger.debug("Initialisation Jinja envirement")
        return Environment(loader=FileSystemLoader(path_template))

    def render_prompt(self, *, name_template: str = "gdis.jinja"):
        logger.info("Rendering Prompt", extra={"template": name_template})
        try:
            template = self._jinja_env.get_template(name_template)
        except Exception as exc:
            logger.error(" Failed to load Template")
            raise TemplateNotFoundError(f"template:{name_template} not found") from exc
        try:
            groups = self.my_taxonomy.get_groups()
            subject = self.my_taxonomy.get_subject()
            schema = json.dumps(ClassificationOutput.model_json_schema(), indent=2)
        except Exception as exc:
            logger.exception("Failed to load groups and subject")
            raise TaxonomyLoadingError(
                "Loading groups and Subject Erro Failed"
            ) from exc
        try:
            rendered = template.render(
                taxonomy_group=groups,
                taxonomy_subject=subject,
                examples=self.few_shot,
                json_schema_output=schema,
            )
        except Exception as exc:
            logger.exception("Prompt Rendering Failed")
            raise PromptRenderingFailed("Fialed to render Prompt") from exc
        logger.info("Prompt Rendered Succefully")
        return rendered

    def render_prompt_second(
        self,
        *,
        name_template: str = "prompt_2.jinja",
        base_prompt: str,
        previous_output: any,
        pydantic_error: any,
    ):
        logger.info(
            "Rendering Prompt second attempt ", extra={"template": name_template}
        )
        try:
            template = self._jinja_env.get_template(name_template)
        except Exception as exc:
            logger.error(" Failed to load Temoplate")
            raise TemplateNotFoundError(f"template:{name_template} not found") from exc

        try:
            rendered = template.render(
                base_prompt=base_prompt,
                previous_output=previous_output,
                pydantic_error=pydantic_error,
            )
        except Exception as exc:
            logger.exception("Prompt Rendering second attempt Failed")
            raise PromptRenderingFailed("Fialed to render Prompt") from exc
        logger.info("Prompt second attempt Rendered Succefully")
        return rendered

    def fallback_prompt():
        prompt_fallback = """
        You Must return Only this JSON and Nothing else:
        {{
        "classification":"FITRED"
        "tilte"=""
        "groups"=[]
        "subject"=[]
        }} 
        """
        return prompt_fallback

    def get_taxonomy_groups_subjects(self):
        l_group = []
        l_subject = []
        for item in self.my_taxonomy.get_groups():
            l_group.append(item["Name"])
        for item in self.my_taxonomy.get_subject():
            l_subject.append(item["Name"])
        return l_group, l_subject
