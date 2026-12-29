"""Synthetic UI contracts with no real accounts or device dependencies."""
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace

import flet as ft
import pytest

from pressora.agent.data_models import MeasurementMetric
from pressora.agent.pattern_recognition import analyze
from pressora.synthetic_anomalies import CONTEXT, START, fixture
from pressora.ui.pattern_screen import build_pattern_screen, filtered_rows, plot
from pressora.ui.reading import Marker, gauge_positions, reading_screen
from pressora.ui.theme import palette
from pressora.ui.visual import Preferences, Routes, target_text


def walk(root):
    yield root
    for child in getattr(root, "controls", []):
        yield from walk(child)
    if isinstance(getattr(root, "content", None), ft.Control):
        yield from walk(root.content)


def texts(root):
    return [c.value for c in walk(root) if isinstance(c, ft.Text)]


def report(n=8):
    ctx = replace(CONTEXT, end=START+timedelta(days=n, hours=3))
    return analyze(ctx, fixture(count=n, contaminated=True))


@pytest.mark.parametrize("width", [320, 360, 390, 430, 810, 1200])
def test_fixed_controls_outside_scroller(width):
    prefs = Preferences(SimpleNamespace(width=width, height=650, update=lambda: None))
    prefs.large = True
    calls = []
    routes = Routes(*(lambda n=n: calls.append(n) for n in range(5)))
    view = build_pattern_screen(report(1), lambda: None, prefs, routes)
    assert isinstance(view.content, ft.SafeArea)
    assert view.height == 650
    header, companion, body, footer = view.frame.controls
    assert view.robot in list(walk(companion))
    assert view.robot not in list(walk(body))
    assert body.scroll == ft.ScrollMode.AUTO and body.expand
    for c in footer.content.controls:
        c.on_click(None)
    assert calls == list(range(5))
    assert "View analysis details" not in [c.title.value for c in walk(body) if isinstance(c, ft.ExpansionTile)]
    assert all(c.initially_expanded is not True for c in walk(body) if isinstance(c, ft.ExpansionTile))


@pytest.mark.parametrize("value", [1, 100, 110, 120, 999999999])
def test_gauge_domain_includes_actual_value(value):
    point, low, high = gauge_positions(value, 100, 120)
    assert 0 < point < 1 and 0 < low < high < 1
    assert (point-low)/(high-low) == pytest.approx((value-100)/20)


def test_no_invented_boundaries():
    assert gauge_positions(110, None, None) is None
    assert gauge_positions(110, None, 120)[1] is None
    assert gauge_positions(110, 100, None)[2] is None
    assert target_text(None, None, "bpm") == "No target set"
    assert target_text(None, 80, "bpm") == "At most 80 bpm"
    assert target_text(80, None, "bpm") == "At least 80 bpm"


def test_local_calendar_cutoff_and_exclusions():
    result = report(32)
    metric = MeasurementMetric.SYSTOLIC
    assert [len(filtered_rows(result, metric, d)) for d in (7, 30, None)] == [7, 30, 33]
    boundary = START + timedelta(days=25, hours=21)
    rows = [dict(result.history[0], at=(boundary+timedelta(seconds=s)).isoformat()) for s in (-1, 0)]
    assert len(filtered_rows(replace(result, history=rows), metric, 7)) == 1


def test_metric_switch_and_period_do_not_mutate_evidence():
    r = report()
    original = r.payload()
    view = build_pattern_screen(r, lambda: None, targets=SimpleNamespace(heart_rate_min=58))
    for label in ("Heart rate", "7 days"):
        next(c for c in walk(view) if getattr(c, "tooltip", None) == label).on_click(None)
    chart, = [c for c in walk(view) if isinstance(c, ft.LineChart) and c.visible]
    assert len(chart.data_series[-1].data_points) == 7
    assert "bpm" in chart.data_series[-1].data_points[-1].tooltip
    assert any("Current target only" in t and "At least 58" in t for t in texts(view))
    assert r.payload() == original


def test_reference_band_and_time_spacing():
    values = [(START+timedelta(hours=h), 112) for h in (0, 1, 9)]
    for bounds in ((100, 125), (None, 125), (None, None)):
        chart = plot(Preferences(), values, "mmHg", bounds, True)
        assert len(chart.data_series) == (2 if None not in bounds else 1)
        assert [v.x for v in chart.data_series[-1].data_points] == [0, 1, 9]
        assert chart.data_series[-1].curved is False


def test_empty_and_model_specific_progress():
    memory = replace(fixture(), measurements=())
    r = analyze(CONTEXT, memory)
    view = build_pattern_screen(r, lambda: None)
    assert not any(isinstance(c, ft.LineChart) for c in walk(view))
    assert "No eligible readings for this period." in texts(view)
    assert "No closed measurement opportunities yet." in texts(view)
    r = report(5)
    view = build_pattern_screen(r, lambda: None)
    assert "5 of 30 earlier eligible readings." in texts(view)
    assert any(isinstance(c, ft.ProgressBar) and c.value == 5/30 for c in walk(view))


def test_preferences_persist_without_patient_data():
    data = {}
    page = SimpleNamespace(client_storage=SimpleNamespace(set=data.__setitem__, get=data.get),
                           update=lambda: None)
    view = build_pattern_screen(report(2), lambda: None, Preferences(page))
    for key in ("large", "dark", "reduced"):
        view.toggle(key)
    prefs = Preferences(page)
    assert prefs.scale > 1 and prefs.dark and prefs.reduced
    assert page.theme_mode == ft.ThemeMode.DARK
    assert palette(True).color_scheme.surface != palette(False).color_scheme.surface
    assert view.robot.reduced and view.robot.task is None
    assert Marker(.5, 120, "green", prefs.reduced).animate_rotation is None
    assert len(data) == 3 and not Preferences().dark


def test_refuse_mismatched_trace():
    result = SimpleNamespace(patient_id=1, measurement_id=4)
    for other in [(2, 4), (1, 5)]:
        trace = SimpleNamespace(scope=SimpleNamespace(patient_id=other[0], measurement_id=other[1]))
        with pytest.raises(PermissionError):
            reading_screen(result, lambda: None, trace)



@pytest.mark.parametrize("dark", [False, True])
def test_text_contrast_against_review_surfaces(dark):
    def luminance(hex_color):
        channels = [int(hex_color[i:i+2], 16)/255 for i in (1, 3, 5)]
        return sum(w*(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4)
                   for w, v in zip((.2126, .7152, .0722), channels))

    def ratio(a, b):
        low, high = sorted((luminance(a), luminance(b)))
        return (high+.05)/(low+.05)

    colors = palette(dark).color_scheme
    for ink in (colors.primary, colors.on_surface, colors.on_surface_variant,
                colors.secondary, colors.tertiary):
        for surface in (colors.surface, colors.secondary_container):
            assert ratio(ink, surface) >= 4.5
    assert ratio(colors.on_primary, colors.primary) >= 4.5


def test_changed_targets_keep_current_reference_separate_from_history():
    r = report()
    for i, row in enumerate(r.history):
        row["evaluations"]["systolic"] = {"minimum": 90, "maximum": 115 if i < 4 else 125}
    before = r.payload()
    targets = SimpleNamespace(systolic_min=100, systolic_max=130)
    view = build_pattern_screen(r, lambda: None, targets=targets)
    assert any("Current target only" in t and "130" in t for t in texts(view))
    graph, = [c for c in walk(view) if isinstance(c, ft.LineChart) and c.visible]
    assert graph.data_series[0].below_line_cutoff_y == 100
    assert graph.data_series[0].data_points[0].y == 130
    assert r.payload() == before


def test_cached_report_can_be_filtered_from_today():
    r = report()
    assert not filtered_rows(r, MeasurementMetric.HEART_RATE, 7, anchor=START+timedelta(days=20))
    assert len(filtered_rows(r, MeasurementMetric.HEART_RATE, None)) == 9


def test_scientific_details_stay_out_of_trends():
    assert "Statistical anomaly check" not in texts(build_pattern_screen(report(), lambda: None))
    view = build_pattern_screen(report(), lambda: None)
    assert not any(t.lstrip().startswith(("{", "[")) for t in texts(view))
