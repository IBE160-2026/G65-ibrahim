"""Score the quiz. Plain Python: takes a StudyPack and the radio values in quiz order."""

from models import StudyPack


def missing(answers: list[int | None]) -> list[int]:
    """The 1-based numbers of the unanswered questions."""
    return [i + 1 for i, answer in enumerate(answers) if answer is None]


def check(study_pack: StudyPack, answers: list[int | None]) -> list[bool]:
    """True per question where the answer is the correct option.

    Raises ValueError unless there is exactly one answer per question and all are answered.
    """
    quiz = study_pack.quiz
    if len(answers) != len(quiz):
        raise ValueError(f"expected {len(quiz)} answers, got {len(answers)}")
    if missing(answers):
        raise ValueError("every question must be answered before checking")
    return [answer == question.correct_index for question, answer in zip(quiz, answers)]


def score(results: list[bool]) -> int:
    """How many questions were answered correctly."""
    return sum(results)
