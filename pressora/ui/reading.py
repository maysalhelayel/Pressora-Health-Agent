"""Visual comparison of saved observations against their archived bounds."""
from math import pi

import flet as ft
import flet.canvas as cv

from pressora.agent.data_models import MeasurementMetric
from pressora.ui.expressions import ExpressionController, Interaction
from pressora.ui.theme import ACCENT, BORDER, DRAW, SURFACE, TEXT_PRIMARY, TEXT_SECONDARY
from pressora.ui.visual import Preferences, Review, Routes, button, card, column, target_text

NAMES = ("Top blood pressure", "Bottom blood pressure", "Heart rate")
TERMS = ("Systolic", "Diastolic", "Pulse")
ICONS = (ft.Icons.MONITOR_HEART, ft.Icons.WATER_DROP, ft.Icons.FAVORITE)
STATES = {
    "WITHIN_TARGET": ("Within your target", ACCENT, ft.Icons.CHECK_CIRCLE_OUTLINE),
    "WITHIN_SPECIFIED_BOUND": ("Meets your specified limit", ACCENT, ft.Icons.CHECK_CIRCLE_OUTLINE),
    "ABOVE_TARGET": ("Above your target", ft.Colors.SECONDARY, ft.Icons.NORTH_EAST),
    "BELOW_TARGET": ("Below your target", ft.Colors.TERTIARY, ft.Icons.SOUTH_EAST),
    "TARGET_NOT_SPECIFIED": ("No target set", TEXT_SECONDARY, ft.Icons.REMOVE_CIRCLE_OUTLINE),
}


def gauge_positions(value, low, high):
    bounds = [x for x in (low, high) if x is not None]
    if not bounds:
        return None
    values = bounds + [value]
    start, stop = min(values), max(values)
    margin = max(1, (stop-start) / 4)
    def fraction(x):
        return None if x is None else (x-start+margin)/(stop-start+2*margin)
    return fraction(value), fraction(low), fraction(high)


class Marker(ft.Container):
    def __init__(self, position, width, ink, reduced):
        self.angle = pi*position
        super().__init__(ft.Container(width=13, height=13, bgcolor=ink, border_radius=8,
                                      border=ft.border.all(2, SURFACE)),
                         alignment=ft.alignment.center_left, width=width, height=16,
                         left=0, top=width/2-8, rotate=self.angle if reduced else 0,
                         animate_rotation=None if reduced else ft.Animation(DRAW, ft.AnimationCurve.EASE_IN_OUT))

    def did_mount(self):
        if self.animate_rotation:
            self.rotate = self.angle
            self.update()


def gauge(p, item, unit, ink):
    width = 118 if p.width < 360 else 142
    value = str(item.value)
    positions = gauge_positions(item.value, item.target.minimum, item.target.maximum)
    layers = []
    if positions:
        point, low, high = positions
        def arc(start, end, color):
            return cv.Arc(6.5, 6.5, width-13, width-13, pi*(1+start), pi*(end-start), False,
                          ft.Paint(color=color, stroke_width=7, style=ft.PaintingStyle.STROKE,
                                   stroke_cap=ft.StrokeCap.ROUND))
        shapes = [arc(0, 1, "#435E70" if p.dark else "#CEDFE4")]
        # One limit is a tick. Only two real endpoints define a band.
        begin = low if low is not None else high
        end = high if high is not None else low
        shapes.append(arc(begin, max(begin+.0001, end), "#5ED6C4" if p.dark else "#0D9488"))
        layers += [cv.Canvas(shapes, width=width, height=width/2+8),
                   Marker(point, width, ink, p.reduced)]
    number = ft.Text(value, size=min(40*p.scale, (width-26)/(.62*len(value))),
                     color=TEXT_PRIMARY, weight=ft.FontWeight.BOLD)
    layers.append(ft.Container(ft.Column([number, p.text(unit, 13, TEXT_SECONDARY)],
                                         tight=True, spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                               alignment=ft.alignment.bottom_center, left=0, right=0, bottom=0))
    return ft.Stack(layers, width=width, height=width/2+(45 if p.large else 28), clip_behavior=ft.ClipBehavior.NONE)


def measurement_card(p, i, metric, item):
    label, ink, symbol = STATES[item.status.value]
    name = column([ft.Icon(ICONS[i], color=ACCENT, size=23),
                   p.text(NAMES[i], 17, bold=True), p.text(TERMS[i], 14, TEXT_SECONDARY)], 2)
    name.horizontal_alignment = ft.CrossAxisAlignment.START
    dial = gauge(p, item, metric.unit, ink)
    if p.double or (p.large and p.width < 430):
        top = ft.Column([name, dial], tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
    else:
        name.expand = True
        top = ft.Row([name, dial], spacing=6)
    target = item.target
    bottom = [ft.Row([ft.Icon(symbol, color=ink, size=20), p.text(label, 15, ink, True, expand=True)], spacing=6)]
    if target.is_specified:
        bottom.append(p.text("Target · " + target_text(target.minimum, target.maximum, metric.unit),
                             14, TEXT_SECONDARY))
    return card(top, *bottom, pad=12)


def reading_screen(result, on_done, reasoning=None, prefs=None, routes=None, robot=None, safety=None):
    p = prefs or Preferences()
    routes = routes or Routes(*([on_done]*5))
    if reasoning and (reasoning.scope.patient_id != result.patient_id or
                      reasoning.scope.measurement_id != result.measurement_id):
        raise PermissionError("Reading and reasoning scopes differ.")

    messages = safety.messages if safety else ()
    if safety and (safety.scope.patient_id, safety.scope.measurement_id) != (result.patient_id, result.measurement_id):
        raise PermissionError("Wrong safety scope.")

    def body():
        cards = []
        for i, metric in enumerate(MeasurementMetric):
            item = result.evaluation_for(metric)
            tile = measurement_card(p, i, metric, item)
            tile.col = 12 if p.double else {"xs": 12, "md": 6, "lg": 4}
            cards.append(tile)
        summary = []
        if reasoning:
            summary = [card(p.text("Reading summary", 14, TEXT_SECONDARY, True),
                            p.text(reasoning.decision.message.replace("Health patterns", "My Health Trends"), bold=True),
                            *[p.text(s.replace("Health patterns", "My Health Trends"), 15, TEXT_SECONDARY) for s in reasoning.decision.secondary])]
        guidance = [card(p.text(m.message, bold=True), p.text(m.explanation), p.text(m.citation, 14))
                    for m in messages]
        if not messages:
            guidance.append(p.text("No medical safety assessment. These are comparisons only.", 15, TEXT_SECONDARY))
        secondary = []
        if messages and not safety.lead:
            secondary, guidance = guidance, []
        return [*guidance, ft.ResponsiveRow(cards, spacing=10, run_spacing=10), *summary, *secondary,
                button(p, "View my trends", routes.trends, ft.Icons.INSIGHTS, True),
                *([] if messages else [p.text("Clinical safety assessment has not been implemented.", 14, TEXT_SECONDARY)]),
                button(p, "Back to home", on_done, ft.Icons.HOME_OUTLINED)]

    return Review(p, routes, "My Reading", safety.lead.message if safety and safety.lead else "Reading saved. Let’s review your numbers.",
                  body, "Home", ExpressionController.choose(Interaction.COMPLETE, reasoning, result, safety))

