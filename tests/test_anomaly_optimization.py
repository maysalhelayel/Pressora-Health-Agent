"""Regression checks for the offline experiment and its production boundary."""
from dataclasses import replace

import numpy as np
import pytest

from pressora import synthetic_anomaly_optimization as study
from pressora.agent.adaptive_interaction import Context, select
from pressora.agent.anomaly_detection import build_dataset, detect
from pressora.agent.pattern_models import VERSION, Status
from pressora.synthetic_anomalies import CONTEXT, fixture
from pressora.synthetic_integration import run
from pressora.synthetic_reports import Kind, example


def test_original_matrix_and_decisions():
    h = study.original()
    assert h["confusion_matrix"] == [[5,15],[0,20]]
    assert h["trials"] == study.read("baseline")["trials"]


@pytest.mark.parametrize("n", study.SIZES)
def test_independent_streams(n):
    x, q, group, meta = study.dataset("validation", 0, n)
    other, probes, _, test = study.dataset("heldout", 0, n)
    assert meta["profile"] != test["profile"]
    assert not np.array_equal(x, other) and not np.array_equal(q, probes)
    assert np.array_equal(x, study.dataset("validation", 0, 1000)[0][:n])
    assert len(x) == n and study.labels(group).sum() == 84
    assert all(np.all(a[:,0] > a[:,1]) for a in (x,q,other,probes))


def test_training_transform_is_independent():
    x,q,_,_ = study.dataset("validation", 1, 30)
    assert np.array_equal(study.transform(x,q,True)[0],study.transform(x,q*50,True)[0])


def test_offset_and_replay():
    x,q,_,_ = study.dataset("validation", 2, 50)
    scores, flags, model, _ = study.run_model(x,q,study.Config(contamination=.05),42)
    assert -model.offset_ == pytest.approx(-np.percentile(model.score_samples(x),5))
    assert np.array_equal(flags,model.predict(q)==-1)
    again, calibrated, _, _ = study.run_model(x,q,study.selected(),42)
    assert np.array_equal(scores,again)
    assert np.array_equal(calibrated, scores > .59)


def test_choice_is_frozen_and_guarded(tmp_path, monkeypatch):
    win = min(study.read("hyperparameter_results")["search"],key=lambda item:item["loss"])
    assert win["config"] == study.read("selected_configuration")["config"]
    assert study.selected().cutoff == .59
    monkeypatch.setattr(study,"ROOT",tmp_path)
    study.save("heldout_evaluation",{})
    with pytest.raises(FileExistsError):
        study.develop()
    study.save("selected_configuration",{"protocol":"wrong"})
    (tmp_path/"experiment_protocol.md").write_text("changed")
    with pytest.raises(ValueError):
        study.selected()


def test_experiment_never_changes_production_or_archives(tmp_path, monkeypatch):
    memory = fixture(contaminated=True)
    before = detect(CONTEXT,memory)
    monkeypatch.setattr(study,"ROOT",tmp_path)
    study.save("selected_configuration",{"cutoff":0})
    after = detect(CONTEXT,memory)
    assert before == after and after.algorithm_version == VERSION == "6.0"
    assert after.training_ids == list(range(1,65)) and after.candidate_id == 65
    assert after.decision == .5-after.score
    with pytest.raises(PermissionError):
        build_dataset(replace(CONTEXT,patient_id=2),memory)


@pytest.mark.parametrize("kwargs",[{"count":29},{"constant":True}])
def test_no_score_for_unusable_data(kwargs):
    m = fixture(**kwargs)
    assert detect(CONTEXT,m).status == Status.INSUFFICIENT_DATA
    with pytest.raises(ValueError,match="INSUFFICIENT_DATA"):
        study.run_model(np.array(build_dataset(CONTEXT,m).features),np.ones((1,3)),study.BASE,42)


def test_metrics_and_missing_denominator():
    m = study.metrics([0,0,1,1],[0,1,1,1],[.1,.2,.3,.4])
    assert m["accuracy"] == .75 and m["f1"] == .8 and m["roc_auc"] == 1
    assert m["balanced"] == .75 and m["precision"] == 2/3
    assert study.metrics([0],[0])["recall"] is None


def test_reasoning_pose_and_question_limits():
    r = run(41)
    assert r["passed"] and r["expression"] == "INFORMATIVE"
    assert {"flag","within_flagged"} <= set(r["derived_facts"])
    ctx = Context(1,65,"2025-04-01",r["selected_action"],tuple(r["derived_facts"]))
    assert select(ctx,[])[0].id == "rest"
    assert select(replace(ctx,declined=True),[])[0] is None
    assert "rest" not in select(replace(ctx,previous=("rest",)),[])[1]["eligible"]


@pytest.mark.parametrize("kind",[Kind.PATIENT,Kind.DOCTOR])
def test_scoped_report_flag(kind):
    snap = example(kind)
    assert snap.read(1)["anomaly"]["prediction"] == -1
    with pytest.raises(PermissionError):
        snap.read(2)

