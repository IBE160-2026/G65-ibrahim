"""Shared types used by the app and the pipeline modules."""

from enum import Enum
from typing import NamedTuple

from pydantic import BaseModel, Field


class Source(str, Enum):
    """Where the course material comes from."""

    PDF = "pdf"
    TEXT = "text"


SOURCE_BY_TAB_LABEL = {"Upload PDF": Source.PDF, "Paste text": Source.TEXT}


class Length(str, Enum):
    """How long the summary should be."""

    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class Language(str, Enum):
    """The language the summary and quiz are written in."""

    EN = "en"
    NO = "no"


LENGTH_LABELS = {Length.SHORT: "Short", Length.MEDIUM: "Medium", Length.LONG: "Long"}
LANGUAGE_LABELS = {Language.EN: "English", Language.NO: "Norsk"}
LANGUAGE_PROMPT_NAMES = {Language.EN: "English", Language.NO: "Norwegian Bokmål"}

# Target summary word count per length, as (low, high). Short means "under 150".
WORD_RANGES = {
    Length.SHORT: (0, 150),
    Length.MEDIUM: (150, 400),
    Length.LONG: (400, 800),
}


class GeneratedWith(NamedTuple):
    """The settings a stored result was generated with."""

    length: Length
    language: Language


class Section(BaseModel):
    heading: str = Field(min_length=1)
    bullets: list[str] = Field(min_length=1)


class Summary(BaseModel):
    title: str = Field(min_length=1)
    sections: list[Section] = Field(min_length=1)


class QuizQuestion(BaseModel):
    question: str
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str


class StudyPack(BaseModel):
    """Everything one Gemini request returns: the summary and the quiz."""

    summary: Summary
    quiz: list[QuizQuestion] = Field(min_length=5, max_length=5)
