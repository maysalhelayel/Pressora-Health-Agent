"""Phase 15. Synthetic accounts, private research images and real local predictions."""
import asyncio
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import flet as ft
import pytest
from PIL import Image
from sqlalchemy import select

from pressora.ecg import uploads, worker
from pressora.ecg.images import validate, MAX_BYTES
from pressora.ecg.classifier import classifier, classify_score, interpreter
from pressora.ecg.verify import TEST
from pressora.ui.ecg import ECGScreen
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.health_reports import Request
from pressora.database.base import Base, utc_now
from pressora.services.measurements import MeasurementInput, MeasurementService
from pressora.services.reports import ReportService
from pressora.services.patterns import PatternService
from pressora.synthetic_performance import account
from test_companion import client, button, click


def sample(fmt="PNG",mode="RGB",size=(64,40)):
    buf = BytesIO()
    Image.new(mode,size).save(buf,fmt)
    return buf.getvalue()


@pytest.mark.parametrize("score,index",[(0,0),(.499999,0),(.5,0),(.500001,1),(1,1)])
def test_threshold(score,index):
    assert classify_score(score) == (index,("Normal","Abnormal")[index])


@pytest.mark.parametrize("score",[None,True,[],float("nan"),float("inf"),-.01,1.1,"0.9"])
def test_invalid_output(score):
    with pytest.raises(ValueError):
        classify_score(score)


@pytest.mark.parametrize("name,data",[
    ("empty.jpg",b""),("fake.png",b"not an image"),("wrong.png",sample("JPEG")),
    ("bad.jpg",sample("JPEG")[:-16]),("unsupported.gif",sample("GIF")),
    ("too-wide.png",sample(size=(8193,1))),("large.png",bytes(MAX_BYTES+1))],
    ids=["empty","corrupt","mismatch","truncated","gif","dimensions","bytes"])
def test_invalid_image(name,data):
    with pytest.raises(ValueError):
        validate(name,data)


@pytest.mark.parametrize("mode",["RGB","L","RGBA"])
def test_preview_preserves_bytes(mode):
    raw = sample(mode=mode)
    result = validate("research.png",raw)
    assert result.data == raw and result.preview and "research" in result.name


def test_asset_validation(tmp_path):
    worker.verify_assets()
    with pytest.raises(FileNotFoundError):
        worker.verify_assets(tmp_path)
    path = tmp_path/"model_metadata.json"
    path.write_text("{}")
    with pytest.raises(ValueError,match="metadata"):
        worker.verify_assets(tmp_path)
    path.write_bytes((worker.ROOT/path.name).read_bytes())
    with pytest.raises(FileNotFoundError):
        worker.verify_assets(tmp_path)
    (tmp_path/"final_ecg_model.keras").write_bytes(b"wrong")
    with pytest.raises(ValueError,match="model"):
        worker.verify_assets(tmp_path)


@pytest.mark.parametrize("inp,out",[((None,100,100,3),(None,1)),((None,224,224,3),(None,2))])
def test_invalid_signature(inp,out):
    with pytest.raises(ValueError):
        worker.signature(SimpleNamespace(input_shape=inp,output_shape=out))


def test_initialization_failure(tmp_path):
    from pressora.ecg.classifier import Classifier
    with patch("pressora.ecg.classifier.interpreter",return_value=tmp_path/"missing.exe"):
        with pytest.raises(OSError):
            Classifier().predict(validate("a.png",sample()))


@pytest.fixture
def screen(client):
    client.page.overlay = []
    client.show_profile()
    click(client._switcher.content,"ECG images")
    view = client._switcher.content
    assert isinstance(view,ECGScreen)
    tasks = []
    client.page.run_task = lambda fn,*args:tasks.append((fn,args))
    view.tasks = tasks
    yield view
    del client.page.run_task


def run(view):
    fn,args = view.tasks.pop(0)
    asyncio.run(fn(*args))


def test_select_cancel_replace_remove(screen,tmp_path):
    for name in ["a.png","b.png"]:
        file = tmp_path/name
        file.write_bytes(sample())
        screen.picked(SimpleNamespace(files=[SimpleNamespace(name=name,path=file,size=file.stat().st_size)]))
        assert screen.selected.name == name
        screen.picked(SimpleNamespace(files=None))
        assert screen.selected.name == name
    click(screen,"Remove image")
    assert not screen.selected and len(list(tmp_path.glob("*.png"))) == 2


def test_retry_duplicate_and_cancel(screen):
    screen.receive("bad.png",b"bad",0)
    assert screen.error and not screen.selected
    screen.receive("sample.png",sample(),0)
    screen.analyze()
    screen.analyze()
    assert screen.busy and len(screen.tasks)==1
    with patch.object(classifier,"predict",side_effect=RuntimeError):
        run(screen)
    assert screen.error and screen.selected and not screen.busy
    click(screen,"Analyze ECG")
    click(screen,"Cancel")
    with patch.object(classifier,"predict",return_value=object()):
        run(screen)
    assert not screen.result and not screen.selected


@pytest.mark.parametrize("route",["logout","profile","switch"])
def test_discard_late_result(screen,client,route):
    screen.receive("sample.png",sample(),0)
    screen.analyze()
    if route=="profile":
        client.show_profile()
    else:
        client.logout()
        if route=="switch":
            _,_,secret = account(client.database,"alternate")
            del client.page.run_task
            client._login("alternate",secret,ft.Text())
            client.show_ecg()
            assert client._switcher.content.selected is None
            client.page.run_task = lambda *args:None
    with patch.object(classifier,"predict",return_value=object()):
        run(screen)
    assert screen.closed and not screen.result and not screen.selected
    assert screen.picker not in client.page.overlay and not screen.scroll_body.controls


def test_browser_one_use_and_cleanup(screen,client):
    client.page.web = True
    client.page.url = "ws://127.0.0.1:8550/ws"
    with patch.object(screen.picker,"upload") as upload:
        event = SimpleNamespace(files=[SimpleNamespace(name="demo.png",id=1,size=200,path=None)])
        screen.picked(event)
        assert upload.call_args.args[0][0].upload_url.startswith("http://127.0.0.1:8550/image/")
        callback = uploads.take(screen.upload_key)
        assert uploads.take(screen.upload_key) is None
        callback(sample())
        assert screen.selected
        screen.picked(event)
        key = screen.upload_key
        client.logout()
        assert uploads.take(key) is None


def test_real_inference_and_agent_isolation(client):
    assert interpreter().is_file()
    uid = client.authenticated_session.current_user.user_id
    db = client.database
    from test_dialogue_compatibility import seed
    service = MeasurementService(db,uid)
    first = service.record_measurement(MeasurementInput(118,75,70))
    pid = first.patient_id
    seed(SimpleNamespace(db=db,pid=pid))
    service.record_measurement(MeasurementInput(123,78,74))
    PatternService(db,uid).review()
    robot = client._switcher.content.robot
    now = utc_now()

    def state():
        with db.session_scope() as tx:
            mem = PatientMemory(tx,uid)
            dynamic = mem.get_dynamic_memory(pid)
            assert dynamic.reasoning_results and dynamic.anomalies
            records = [tx.execute(select(table)).all() for table in Base.metadata.sorted_tables]
            static = mem.get_static_memory(pid)
        with patch("pressora.services.reports.utc_now",return_value=now):
            report = ReportService(db,uid).generate(Request(period="All history"))
        return static,dynamic,records,report.content,robot.state

    before = state()
    png = validate("demo.png",sample(mode="L"))
    first = classifier.predict(png)
    second = classifier.predict(png)
    assert first.score == second.score and second.load_ms == 0
    assert state()==before
    with pytest.raises(RuntimeError):
        classifier.predict(replace(png,data=b"broken"))
    assert state()==before


@pytest.mark.skipif(not TEST.is_dir(),reason="Private original test set unavailable")
def test_research_images_both_labels():
    paths = sorted(TEST.rglob("*.jpg"))
    for i,label,score in [(0,"Abnormal",.999708890914917),(50,"Normal",.005921739619225264),
                          (43,"Abnormal",.5160920023918152)]:
        result = classifier.predict(validate("test.jpg",paths[i].read_bytes()))
        assert result.label == label and abs(result.score-score) <= 1e-5



def test_worker_preprocessing_contract():
    import subprocess
    probe = """
from io import BytesIO
from PIL import Image
import numpy as np
from worker import preprocess
for mode,values in [('L',0),('RGB',(255,255,255)),('RGBA',(0,127,255,255))]:
    source = BytesIO()
    Image.new(mode,(71,36),values).save(source,format='PNG')
    batch = preprocess(source.getvalue()).numpy()
    assert batch.shape == (1,224,224,3) and batch.dtype == np.float32
    expected = np.array([0,0,0] if mode=='L' else values[:3],dtype=np.float32)/127.5-1
    np.testing.assert_allclose(batch,np.broadcast_to(expected,batch.shape),atol=1e-5)
"""
    subprocess.run([str(interpreter()),"-B","-c",probe],cwd=Path(worker.__file__).parent,
                   check=True,timeout=120)


def test_startup_is_lazy():
    import subprocess
    import sys
    subprocess.run([sys.executable,"-c","import sys,pressora.app; assert not any(k in sys.modules for k in ('tensorflow','keras','pressora.ecg.classifier'))"],check=True)


def test_local_upload_limits():
    from fastapi.testclient import TestClient
    from pressora.local_web import create_app
    target = TestClient(create_app(),base_url="http://127.0.0.1")
    received = []
    key = uploads.register(received.append)
    url = "/image/"+key
    assert target.put(url,content=b"test",headers={"Origin":"http://other.invalid"}).status_code==403
    assert target.put(url,content=b"test").status_code==200
    assert received == [b"test"]
    assert target.put(url,content=b"duplicate").status_code==404
    key = uploads.register(received.append)
    assert target.put("/image/"+key,content=bytes(MAX_BYTES+1)).status_code==413
    assert received[-1] == b""
