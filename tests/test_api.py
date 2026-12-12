import json
import threading
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from docsorter.api import Api
from docsorter.devserver import make_server
from tests.test_reader import PASSPORT, FakeOcr, make_pdf

TODAY = date(2026, 12, 11)


def api_for(tmp_path) -> Api:
    return Api(ocr_factory=lambda: FakeOcr({100: PASSPORT}), today=lambda: TODAY, root=tmp_path / "out")


def wait_until(cond, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return
        time.sleep(0.05)
    raise AssertionError("timed out")


def started(tmp_path) -> Api:
    api = api_for(tmp_path)
    api.start(str(make_pdf(tmp_path / "scan.pdf", [100, 150])))
    wait_until(lambda: api.state()["finished"])
    return api


def test_categories_list():
    cats = Api().categories()
    assert len(cats) == 20 and cats[5] == {"n": 6, "label": "Father NID"}


def test_start_bad_input_returns_error(tmp_path):
    (tmp_path / "x.pdf").write_bytes(b"nope")
    assert "x.pdf" in api_for(tmp_path).start(str(tmp_path / "x.pdf"))["error"]


def test_reading_finishes_and_blocks_save(tmp_path):
    api = started(tmp_path)
    s = api.state()
    assert s["done"] == s["total"] == 2 and s["error"] is None
    assert s["pages"][0]["category"] == 1 and s["pages"][1]["category"] is None
    assert s["pages"][0]["thumb"].startswith("data:image/jpeg;base64,")
    assert s["student_name"] == "RINA KHAN" and s["blockers"] == ["1 pages not sorted"]


def test_save_after_others(tmp_path):
    api = started(tmp_path)
    api.put_remaining_in_others()
    folder = Path(api.save("RINA KHAN")["folder"])
    assert folder.name == "RINA KHAN 2026-12-11" and (folder / "20 OTHERS.pdf").exists()


def test_save_without_name_refused(tmp_path):
    api = started(tmp_path)
    api.put_remaining_in_others()
    assert "name" in api.save(" ")["error"]


def test_set_category_and_move(tmp_path):
    api = started(tmp_path)
    s = api.set_category(1, 1, False)
    assert s["pages"][1]["category"] == 1 and s["blockers"] == []
    s = api.move_within_file(1, 0)
    assert s["pages"][1]["order"] < s["pages"][0]["order"]


def test_page_image(tmp_path):
    assert started(tmp_path).page_image(0).startswith("data:image/jpeg;base64,")


def test_devserver_binds_localhost_and_calls_api(tmp_path):
    server = make_server(api_for(tmp_path), port=0)
    assert server.server_address[0] == "127.0.0.1"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/categories", data=b"[]", method="POST")
        assert len(json.loads(urllib.request.urlopen(req).read())) == 20
        bad = urllib.request.Request(f"http://127.0.0.1:{port}/api/__init__", data=b"[]", method="POST")
        try:
            urllib.request.urlopen(bad)
            raise AssertionError("private method was callable")
        except urllib.error.HTTPError as e:
            assert e.code == 404
    finally:
        server.shutdown()
