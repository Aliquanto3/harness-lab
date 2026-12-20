"""Lot H (H3, I-04, I-05): the end-of-module quizzes and the « Que va-t-il se passer ? »
predictions, from `content/quiz.yaml` and its translations `content/i18n/{en,de}/quiz.yaml`,
served by `GET /api/quiz`. No model, no session state: the page marks the answers itself and
keeps them in its memory only (nothing is written to disk, nothing reaches the model).

`modules` maps a module key (`m1` to `m11`, its place in the programme) to its questions.
`predictions` names a scenario and the number (from 0) of one of its suggested prompts: the
question is asked when that prompt is sent. `brick_off` (optional) keeps the question for the
moments the brick is switched off; `requires` (optional) keeps it for a state its right answer
needs: `hook_on:<id>` (the hooks brick on with that hook ticked) or `trio_broken` (a side of the
« trio létal » removed). `answer` is the number (from 1) of the one right option."""

from __future__ import annotations

import re
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from harness_lab import config

MODULE_KEY = re.compile(r"m[1-9][0-9]*")


class QuizError(ValueError):
    """`quiz.yaml` does not have the expected shape."""


class Choice(BaseModel):
    """A question with its options, one of which is right (`answer`, from 1)."""

    model_config = ConfigDict(extra="forbid")

    question_text: str = Field(min_length=1)
    options_text: list[str] = Field(min_length=2, max_length=4)
    answer: int

    @model_validator(mode="after")
    def _one_right_answer(self) -> Choice:
        if not 1 <= self.answer <= len(self.options_text):
            raise ValueError("`answer` is the number (from 1) of one of the options")
        if len(set(self.options_text)) != len(self.options_text):
            raise ValueError("two options say the same thing")
        return self


class Question(Choice):
    explanation_text: str = Field(min_length=1)  # one sentence, shown once answered


class Prediction(Choice):
    scenario: str = Field(min_length=1)
    prompt: int = Field(ge=0)  # the number, from 0, of the scenario's suggested prompt
    brick_off: str | None = None  # asked only while this brick is switched off
    # Review H3: asked only in the state its right answer needs (`hook_on:h1`, `trio_broken`).
    requires: str | None = Field(default=None, pattern=r"^(hook_on:[a-z0-9_]+|trio_broken)$")
    happened_text: str = Field(min_length=1)  # what the demo recalls after the answer


class QuizContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    modules: dict[str, list[Question]]
    predictions: list[Prediction] = []

    @model_validator(mode="after")
    def _keys(self) -> QuizContent:
        for key, questions in self.modules.items():
            if not MODULE_KEY.fullmatch(key):
                raise ValueError(f"modules.{key}: a key like `m3` is expected")
            if not 2 <= len(questions) <= 3:
                raise ValueError(f"modules.{key}: two or three questions are expected")
        seen = [(p.scenario, p.prompt, p.brick_off, p.requires) for p in self.predictions]
        if len(set(seen)) != len(seen):
            raise ValueError("predictions: two of them ask the same moment")
        return self


def load_quiz(lang: str | None = None) -> QuizContent:
    """The quizzes and predictions in `lang` (the setting's language when `None`)."""
    path = config.content_file("quiz.yaml", lang)
    try:
        data: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
        return QuizContent.model_validate(data)
    except (yaml.YAMLError, ValueError) as exc:
        raise QuizError(f"{path.name} : {exc}") from exc


def payload(lang: str | None = None) -> dict[str, Any]:
    """`GET /api/quiz`: `{language, modules: {m1: [question]}, predictions: [prediction]}`; an
    invalid translation gives French, an invalid French file raises."""
    language = lang or config.current_language()
    try:
        content = load_quiz(language)
    except QuizError:
        if language == config.DEFAULT_LANGUAGE:
            raise
        language, content = config.DEFAULT_LANGUAGE, load_quiz(config.DEFAULT_LANGUAGE)
    return {"language": language, **content.model_dump()}
