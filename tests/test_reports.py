"""Report contracts, evidence boundaries and output regression tests."""
from dataclasses import replace
from datetime import date, timedelta
from io import BytesIO
from types import SimpleNamespace

import pytest
from pypdf import PdfReader

from pressora.agent.health_reports import Consent, Kind, Request, build, period
from pressora.agent.report_text import intro
from pressora.agent.patient_memory import DynamicMemory
from pressora.services.report_pdf import render, save_new
from pressora.synthetic_patterns import BASE, synthetic
from pressora.synthetic_reports import ALL, DOCTOR, NOW, PROFILE, SHARE, example, scenarios


@pytest.fixture(scope="module")
def experiments():
    return scenarios()


@pytest.mark.parametrize("index", range(30))
def test_experiment(index, experiments):
    assert experiments[index]["passed"], experiments[index]


@pytest.mark.parametrize("start,stop", [(None, None), (date(2025,1,2), date(2025,1,1)),
                                        (BASE.date(), date(2025,1,12))])
def test_custom_dates(start, stop):
    with pytest.raises(ValueError):
        period(Request(period="Custom dates", first=start, last=stop), NOW, BASE)


@pytest.mark.parametrize("days", (7, 30, 90))
def test_local_day_window(days):
    first, stop, _ = period(Request(period=f"Last {days} days"), NOW, BASE)
    assert first == (NOW - timedelta(days=days-1, hours=3))
    assert stop > NOW and stop - NOW == timedelta(microseconds=1)


def test_stats_missing_and_single():
    data = build(PROFILE, synthetic("insufficient"), [], ALL, NOW).read(1)
    assert data["metrics"][0]["stats"] == dict(mean=107, median=107, minimum=107, maximum=107)
    assert "1 eligible reading " in intro(data)
    data = build(PROFILE, synthetic("missing"), [], ALL, NOW).read(1)
    assert data["metrics"][0]["stats"] == {} and data["metrics"][0]["points"] == []


def test_ambiguous_evidence():
    memory = synthetic("irregular")
    with pytest.raises(ValueError):
        build(PROFILE, replace(memory, measurements=memory.measurements*2), [], ALL, NOW)
    data = build(PROFILE, replace(memory, measurement_evaluations=memory.measurement_evaluations*2),
                 [], ALL, NOW).read(1)
    assert not data["metrics"][0]["comparisons"]
    points = data["metrics"][0]["points"]
    assert [p[1] for p in points] == [100, 101, 104, 114]
    assert [p[0] for p in points] == [r.measured_at.isoformat() for r in memory.measurements]


def test_changed_row_rejects_old_comparison():
    memory = synthetic("insufficient")
    row = replace(memory.measurements[0], systolic=115)
    data = build(PROFILE, replace(memory, measurements=(row,)), [], ALL, NOW).read(1)
    assert data["metrics"][0]["comparisons"] == 0


def test_snapshot_scope_and_integrity():
    report = build(PROFILE, synthetic("constant"), [], DOCTOR, NOW)
    with pytest.raises(PermissionError):
        render(report, 2)
    with pytest.raises(ValueError):
        replace(report, content=report.content+" ").read(1)
    copy = report.read(1)
    copy["eligible"] = 11
    assert report.read(1)["eligible"] == 7
    with pytest.raises(PermissionError):
        build(PROFILE, synthetic("constant"), [], DOCTOR, NOW, {"patient": 2})


def test_answer_consent_and_timing():
    memory = synthetic("increasing")
    row = memory.measurements[0]
    def answer(at):
        from pressora.agent.question_bank import BANK
        return SimpleNamespace(question="rest", version=BANK["rest"].version, source="self_report",
                               timestamp=at.isoformat(), kind="answered", option="yes")
    session = SimpleNamespace(context=SimpleNamespace(patient=1, measurement=1,
                              evidence={"measurement": [row.systolic, row.diastolic, row.heart_rate]}),
                              answers=[answer(row.measured_at), answer(NOW+timedelta(days=1))])
    memory = replace(memory, dialogues=(session,))
    shared = replace(DOCTOR, consent=Consent(answers=True))
    assert len(build(PROFILE, memory, [], shared, NOW).read(1)["answers"]) == 1
    assert not build(PROFILE, memory, [], DOCTOR, NOW).read(1)["answers"]


@pytest.mark.parametrize("kind", list(Kind))
def test_pdf(kind):
    snapshot = example(kind)
    pdf = PdfReader(BytesIO(render(snapshot, 1)))
    text = [p.extract_text() for p in pdf.pages]
    assert len(text) >= 2
    for i, page in enumerate(pdf.pages, 1):
        assert abs(float(page.mediabox.width)-595.28) < 0.1
        assert abs(float(page.mediabox.height)-841.89) < 0.1
        assert f"Page {i}" in text[i-1] and "Generated" in text[i-1]
    assert "disabled pending clinical review" in text[0]
    assert (SHARE.name in " ".join(text)) == (kind == Kind.DOCTOR)
    if kind == Kind.DOCTOR:
        assert sum("Local date and time" in page for page in text) >= 2


def test_file_does_not_overwrite(tmp_path):
    path = save_new(tmp_path/"example", b"original")
    with pytest.raises(FileExistsError):
        save_new(path, b"replacement")
    assert path.read_bytes() == b"original"


def test_private_pdf_omits_identity():
    snapshot = build(PROFILE, synthetic("constant"), [], DOCTOR, NOW)
    pdf = PdfReader(BytesIO(render(snapshot, 1)))
    text = " ".join(p.extract_text() for p in pdf.pages)
    assert all(v not in text for v in (SHARE.name, "Age 42", "Example condition", "Example medication"))

