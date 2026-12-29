"""Per-interaction presentation policy. Never infer patient emotions or clinical states."""
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Literal

from pressora.agent.data_models import EvaluationStatus, MeasurementEvaluationResult, MeasurementMetric
from pressora.agent.pattern_models import PatternRecognitionResult, Status
from pressora.agent.reasoning import Action, ReasoningResult


class Expression(StrEnum):
    IDLE = "IDLE"
    GREETING = "GREETING"
    ASKING = "ASKING"
    LISTENING = "LISTENING"
    THINKING = "THINKING"
    HAPPY = "HAPPY"
    ENCOURAGING = "ENCOURAGING"
    CONCERNED = "CONCERNED"
    SERIOUS = "SERIOUS"
    INFORMATIVE = "INFORMATIVE"
    LEARNING = "LEARNING"


class Interaction(StrEnum):
    LOGIN = "login"
    QUESTION = "question"
    WAITING = "waiting"
    ANSWER = "answer"
    FOLLOW_UP = "follow_up"
    CLARIFY = "clarify"
    CORRECT = "correct"
    SKIP = "skip"
    COMPLETE = "complete"
    PROCESS = "process"
    ERROR = "error"
    HISTORY = "history"


@dataclass(frozen=True)
class Pose:
    state: Expression
    eyes: Literal["open", "curved", "curious", "focused", "thoughtful", "concerned"]
    openness: float
    gaze: float
    brow: float
    smile: int  # Width of the smile. Zero selects the neutral mouth.
    tilt: float
    lift: float
    arms: tuple[float, float]
    light: str
    dark: str
    intensity: float
    gesture: Literal["wave", "float", "invite", "nod", "pulse", "rise", "still", "explain", "breathe"]
    duration: int
    description: str
    transition: int = 240
    reduced: bool = False

    def color(self, dark: bool) -> str:
        return self.dark if dark else self.light

    def motion(self, reduced: bool):
        if not reduced:
            return self
        return replace(self, reduced=True, gesture="still", duration=0, transition=0,
                       lift=0, arms=(.44, -.44))


E = Expression
POSES = {p.state: p for p in (
    Pose(E.GREETING, "curved", 1, 0, 0, 31, -.065, -.015, (.44, -1.5),
         "#BCEEE5", "#236E71", .92, "wave", 720, "Welcoming you"),
    Pose(E.IDLE, "open", .72, 0, 0, 17, 0, 0, (.38, -.38),
         "#CDEBE8", "#24525B", .76, "float", 2000, "Waiting for you"),
    Pose(E.ASKING, "curious", 1, .1, .08, 19, .105, 0, (.45, -.95),
         "#CBE9FA", "#285F85", .9, "invite", 620, "Asking for a reading"),
    Pose(E.LISTENING, "focused", .91, 0, 0, 14, -.02, .005, (.48, -.48),
         "#B8DCF5", "#25587B", .9, "nod", 600, "Waiting for your selection"),
    Pose(E.THINKING, "thoughtful", .74, .45, -.09, 0, -.09, 0, (.38, .58),
         "#DCCDF8", "#584B80", .94, "pulse", 1800, "Processing your request"),
    Pose(E.HAPPY, "curved", 1, 0, 0, 40, .035, -.024, (.85, -.85),
         "#B8EBD4", "#246453", .97, "rise", 560, "Recording completed"),
    Pose(E.ENCOURAGING, "open", .87, 0, 0, 33, -.05, -.008, (1.05, -1.05),
         "#BCEEE5", "#246C69", .85, "nod", 680, "Ready for the next step"),
    Pose(E.CONCERNED, "concerned", .84, 0, -.32, 13, .075, 0, (.35, -.35),
         "#F7DDA8", "#805F34", .95, "still", 0, "Please check your entry"),
    Pose(E.SERIOUS, "focused", .66, 0, 0, 0, 0, 0, (.28, -.28),
         "#A9C0D2", "#394F67", .84, "still", 0, "An application issue needs attention"),
    Pose(E.INFORMATIVE, "open", .94, 0, 0, 21, -.035, 0, (1.18, -.38),
         "#C0E9ED", "#236775", .92, "explain", 750, "Presenting recorded information"),
    Pose(E.LEARNING, "curious", .93, -.18, .12, 24, -.105, .004, (.52, -.57),
         "#E2D7FA", "#574E80", .94, "breathe", 2100, "More historical readings are needed"),
)}

EVENTS = {
    Interaction.LOGIN: E.GREETING, Interaction.QUESTION: E.ASKING,
    Interaction.WAITING: E.IDLE, Interaction.ANSWER: E.LISTENING,
    Interaction.FOLLOW_UP: E.ENCOURAGING, Interaction.CLARIFY: E.CONCERNED,
    Interaction.CORRECT: E.CONCERNED, Interaction.SKIP: E.IDLE,
    Interaction.COMPLETE: E.HAPPY, Interaction.PROCESS: E.THINKING,
    Interaction.ERROR: E.SERIOUS, Interaction.HISTORY: E.INFORMATIVE,
}


class ExpressionController:
    """Select one stable pose with safety precedence."""

    @staticmethod
    def choose(event: Interaction | None = None, result: ReasoningResult | None = None,
               evaluation: MeasurementEvaluationResult | None = None, safety=None) -> Pose:
        if safety and safety.lead:
            if result and safety.scope != result.scope:
                raise PermissionError("Wrong safety scope.")
            if safety.urgent:
                return POSES[E.SERIOUS]
            if event == Interaction.ANSWER:
                return POSES[E.LISTENING]
            if event == Interaction.CLARIFY:
                return POSES[E.CONCERNED]
            return POSES[E.INFORMATIVE]
        if event in (Interaction.ERROR, Interaction.CORRECT):
            return POSES[EVENTS[event]]
        action = result.decision.primary if result else None
        if event == Interaction.CLARIFY or action in (Action.CORRECT, Action.VERIFY):
            return POSES[E.CONCERNED]
        if event == Interaction.PROCESS:
            return POSES[E.THINKING]
        if result is None:
            return POSES[EVENTS.get(event, E.IDLE)]
        if not isinstance(action, Action):
            return POSES[E.IDLE]
        findings = {step.conclusion.key for step in result.trace}
        if findings & {"blocked", "stale", "unavailable", "mismatch", "no_comparison", "no_model"}:
            return POSES[E.IDLE]
        if action == Action.LIMITED:
            return POSES[E.LEARNING] if "limited" in findings else POSES[E.IDLE]
        if action == Action.RECORD and not result.decision.secondary:
            return POSES[E.HAPPY]
        if action == Action.REVIEW and result.decision.selected_rule == "fallback":
            return POSES[E.IDLE]
        info = POSES[E.INFORMATIVE]
        if "review_run" in findings:
            # This is a review prompt, not a clinical severity classification.
            return replace(info, eyes="concerned", openness=.83, brow=-.32, smile=0,
                           tilt=.07, light="#F7DDA8", dark="#805F34",
                           description="Review repeated target differences")
        if action == Action.COMPARE and evaluation and "deviation" in findings and "flag" not in findings:
            directions = {evaluation.evaluation_for(m).status for m in MeasurementMetric}
            above = EvaluationStatus.ABOVE_TARGET in directions
            below = EvaluationStatus.BELOW_TARGET in directions
            if above != below:
                tone = POSES[E.CONCERNED if above else E.LISTENING]
                return replace(info, light=tone.light, dark=tone.dark)
        return info

    @staticmethod
    def trends(report: PatternRecognitionResult) -> Pose:
        if report.anomaly and report.anomaly.status == Status.INSUFFICIENT_DATA:
            return POSES[E.LEARNING]
        return POSES[E.INFORMATIVE if report.status == Status.AVAILABLE else E.IDLE]



def saved_notice(result: ReasoningResult) -> str:
    """Short feedback only. My Reading retains the full decision and secondary findings."""
    rule = result.decision.selected_rule
    findings = {step.conclusion.key for step in result.trace}
    if result.decision.primary in (Action.VERIFY, Action.CORRECT):
        return "Saved. Please check your entry."
    if "flag" in findings:
        if "within" in findings:
            return "Saved. Within targets, but unusual for you."
        if "deviation" in findings:
            return "Saved. Outside target and unusual for you."
        return "Saved. This reading differs from your previous readings."
    return {
        "A03": "Saved. More history needed.",
        "A04": "Saved. Comparison unavailable.",
        "A02": "Saved. No statistical flag.",
        "T01": "Saved. Some targets are missing.",
        "T02": "Saved. Within your targets.",
        "T03": "Saved. Outside your target.",
        "T04": "Saved. Only one limit set.",
        "C03": "Saved. Outside your target.",
        "C01": "Saved. Repeated target differences.",
        "C05": "Saved. Review your target differences.",
        "S01": "Reading saved.",
    }.get(rule, "Saved. Review your reading.")
