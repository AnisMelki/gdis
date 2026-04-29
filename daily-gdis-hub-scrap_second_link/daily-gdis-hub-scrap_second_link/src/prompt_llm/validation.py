from __future__ import annotations
from pydantic import BaseModel, Field, field_validator, ValidationError, model_validator
from pydantic_core.core_schema import ValidationInfo
import json
import re
import unicodedata
from typing import Any, Optional


class LLMOutputError(RuntimeError):
    """error LLM output parse/validation"""


class LLMOutputJsonError(LLMOutputError):
    """JSON invalide"""


class LLMOutputValidationError(LLMOutputError):
    """Validation Pandantic est invalide"""


class Taxonomy(BaseModel):
    groups: list[str] = Field(default_factory=list)
    subject: list[str] = Field(default_factory=list)


class LabelDecision(BaseModel):
    label: str = Field(
        ..., min_length=3, description="the name of group or the subject"
    )
    rationale: str = Field(
        ...,
        min_length=10,
        max_length=1000,
        description=" the reason why this label is relevant",
    )


class ClassificationOutput(BaseModel):
    classification: str = Field(
        ..., min_length=5, description="VALID if find allowed grousp else FILTRED"
    )
    title: str = Field(..., min_length=10, description="the title of the document")

    groups: Optional[list[LabelDecision]] = Field(
        default=None, description="list of groups chosen"
    )
    subject: Optional[list[LabelDecision]] = Field(
        default=None, description="list of subject chosen"
    )

    @staticmethod
    def normalize(s: str) -> str:
        s = unicodedata.normalize("NFKC", s)
        s = s.replace("&", "AND")
        s = "".join(c for c in s if not unicodedata.combining(c))
        s = s.casefold().strip()
        s = re.sub(r"\s+", " ", s)
        return s

    @staticmethod
    def _to_list(data: Any) -> list:
        if data is None:
            return []
        if isinstance(data, list):
            return data
        if isinstance(data, (dict, str)):
            return [data]
        raise ValueError(f"Expected type Dict/list/str got {type(data)}")

    @field_validator("groups", mode="before")
    @classmethod
    def normalize_groups(cls, data: list) -> list[LabelDecision] | None:
        if data is None:
            return None
        data = cls._to_list(data)
        out: list(LabelDecision) = []
        for item in data:
            if isinstance(item, LabelDecision):
                out.append(item)
            elif isinstance(item, dict):
                out.append(LabelDecision.model_validate(item))
            elif isinstance(item, str):
                s = item.strip()
                if not s:
                    continue
                out.append(LabelDecision(label=s, rationale=""))
            else:
                raise ValueError(f" Invalid item in groups :{type(item)}")
        return out

    @field_validator("groups", mode="after")
    @classmethod
    def validate_grous_label(cls, labels: list[LabelDecision], info: ValidationInfo):
        if labels is None:
            return None
        taxo = info.context.get("taxonomy")
        allowed_group = {cls.normalize(group) for group in taxo.groups}
        group_v = {cls.normalize(group.label) for group in labels}
        invalid = group_v - allowed_group
        if invalid:
            raise ValueError(f"invalid group label{sorted(invalid)}")
        label_g = [group.label for group in labels]
        if len(label_g) != len(group_v):
            unique = []
            seen = set()
            for group in labels:
                if group.label not in seen:
                    unique.append(group)
                    seen.add(group.label)
            return unique
            
        return labels

    @field_validator("subject", mode="before")
    @classmethod
    def normalize_subjects(cls, data: Any) -> list[LabelDecision] | None:
        if data is None:
            return None
        else:
            data = cls._to_list(data)
            out: list(LabelDecision) = []
            for item in data:
                if isinstance(item, LabelDecision):
                    out.append(item)
                elif isinstance(item, dict):
                    out.append(LabelDecision.model_validate(item))
                elif isinstance(item, str):
                    s = item.strip()
                    if not s:
                        continue
                    out.append(LabelDecision(label=s, rationale=""))
                else:
                    raise ValueError(f" Invalid type item in subject :{type(item)}")
            return out

    @field_validator("subject", mode="after")
    @classmethod
    def validate_subject_label(cls, labels: list[LabelDecision], info: ValidationInfo):
        if labels is None:
            return None
        taxonomy = info.context["taxonomy"]
        allowed_subject = {cls.normalize(subject) for subject in taxonomy.subject}
        label_subject = {cls.normalize(subject.label) for subject in labels}
        invalid = label_subject - allowed_subject
        if invalid:
            raise ValueError(f"invalid subject label{sorted(invalid)}")

        label_subject_ls = [subject.label for subject in labels]

        if len(label_subject_ls) != len(label_subject):
            unique = []
            seen = set()
            for subject in labels:
                if subject.label not in seen:
                    unique.append(subject)
                    seen.add(subject.label)
            return unique
        return labels

    @field_validator("classification", mode="before")
    @classmethod
    def validate_classification(cls, classification: str):
        response = cls.normalize(classification)
        if response == "filtred":
            return "FILTRED"
        if response == "valid":
            return "VALID"
        raise ValueError("Value Must Be FILTRED or VALID")

    @model_validator(mode="after")
    def verify_rules(self):
        if self.classification == "FILTRED":
            if self.groups or self.subject:
                raise ValueError(
                    " When classification is filtred then groups and subject must be emplty"
                )
        return self

    @classmethod
    def validate_llm_json(cls, raw: str, taxonomy: Taxonomy) -> ClassificationOutput:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            raise LLMOutputJsonError(" LLm output is not valid JSON") from e

        try:
            return cls.model_validate(data, context={"taxonomy": taxonomy})
        except ValidationError as e:
            raise LLMOutputValidationError(
                f"LLm output failed pandantic validation{e} "
            ) from e
