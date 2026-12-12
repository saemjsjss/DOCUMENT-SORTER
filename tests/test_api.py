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


class SlowOcr(FakeOcr):
    def __call__(self, rgb, y_offset=0):
        time.sleep(0.3)
        return super().__call__(rgb, y_offset)


def test_second_start_refused_while_reading(tmp_path):
    api = Api(ocr_factory=lambda: SlowOcr({}), today=lambda: TODAY, root=tmp_path / "out")
    pdf = str(make_pdf(tmp_path / "scan.pdf", [100, 150, 160]))
    assert "total" in api.start(pdf)
    assert "error" in api.start(pdf)
    wait_until(lambda: api.state()["finished"])
    assert api.state()["total"] == 3 and len(api.state()["pages"]) == 3


def test_save_error_returned_not_raised(tmp_path):
    api = started(tmp_path)
    api.put_remaining_in_others()
    (tmp_path / "scan.pdf").unlink()  # source moved away between reading and saving
    r = api.save("RINA KHAN")
    assert "error" in r and not list((tmp_path / "out").glob("RINA*"))


def test_start_unexpected_error_returned(tmp_path, monkeypatch):
    import docsorter.api as mod

    def boom(path):
        raise PermissionError("denied")

    monkeypatch.setattr(mod, "list_inputs", boom)
    assert "denied" in api_for(tmp_path).start(str(tmp_path))["error"]


def test_about_reports_version():
    import docsorter

    assert Api().about()["version"] == "0.2.1" == getattr(docsorter, "__version__", None)


def test_save_root_defaults_to_documents():
    from docsorter.writer import default_root

    assert Api().save_root() == str(default_root())


def test_set_save_root_persists_and_is_used(tmp_path):
    sf = tmp_path / "s.json"
    shared = tmp_path / "shared"
    api = Api(ocr_factory=lambda: FakeOcr({100: PASSPORT}), today=lambda: TODAY, settings_file=sf)
    assert api.set_save_root(str(shared)) == {"save_root": str(shared)}
    assert Api(settings_file=sf).save_root() == str(shared)
    api.start(str(make_pdf(tmp_path / "scan.pdf", [100, 150])))
    wait_until(lambda: api.state()["finished"])
    api.put_remaining_in_others()
    folder = Path(api.save("RINA KHAN")["folder"])
    assert folder.parent == shared


def test_set_save_root_rejects_a_file(tmp_path):
    f = tmp_path / "afile"
    f.write_text("x")
    api = Api(settings_file=tmp_path / "s.json")
    before = api.save_root()
    assert "error" in api.set_save_root(str(f))
    assert "error" in api.set_save_root("  ")
    assert api.save_root() == before


def test_save_to_unusable_folder_returns_error(tmp_path):
    from docsorter.settings import save_settings

    (tmp_path / "afile").write_text("x")
    sf = tmp_path / "s.json"
    save_settings(sf, {"save_root": str(tmp_path / "afile" / "sub")})
    api = Api(ocr_factory=lambda: FakeOcr({100: PASSPORT}), today=lambda: TODAY, settings_file=sf)
    api.start(str(make_pdf(tmp_path / "scan.pdf", [100, 150])))
    wait_until(lambda: api.state()["finished"])
    api.put_remaining_in_others()
    assert "error" in api.save("RINA KHAN")
    assert not list(tmp_path.rglob("*.partial-*"))


class GatedOcr(FakeOcr):
    """Answers the first call at once, then waits for `gate` before each later call."""

    def __init__(self):
        super().__init__({100: PASSPORT})
        self.gate = threading.Event()

    def __call__(self, rgb, y_offset=0):
        if self.calls:
            self.gate.wait(10)
        return super().__call__(rgb, y_offset)


def test_cancel_stops_reading(tmp_path):
    ocr = GatedOcr()
    api = Api(ocr_factory=lambda: ocr, today=lambda: TODAY, root=tmp_path / "out")
    api.start(str(make_pdf(tmp_path / "scan.pdf", [100, 150, 160])))
    wait_until(lambda: api.state()["done"] == 1)
    assert api.cancel() == {"cancelled": True}
    ocr.gate.set()
    wait_until(lambda: api.state()["total"] == 0)
    s = api.state()
    assert s["pages"] == [] and not api.has_unsaved()
    assert len(ocr.calls) <= 2  # stopped after the page being read, not all 3
    assert "total" in api.start(str(make_pdf(tmp_path / "again.pdf", [100])))


def test_cancel_when_idle_is_harmless(tmp_path):
    api = api_for(tmp_path)
    assert api.cancel() == {"cancelled": False}
    assert api.cancel() == {"cancelled": False}
    assert api.state()["total"] == 0


def test_has_unsaved_lifecycle(tmp_path):
    api = api_for(tmp_path)
    assert not api.has_unsaved()
    api.start(str(make_pdf(tmp_path / "scan.pdf", [100, 150])))
    assert api.has_unsaved()
    wait_until(lambda: api.state()["finished"])
    assert api.has_unsaved()
    api.put_remaining_in_others()
    assert "folder" in api.save("RINA KHAN")
    assert not api.has_unsaved()


def test_api_rotate_changes_thumb_and_view(tmp_path):
    import base64
    import io

    from PIL import Image

    api = started(tmp_path)
    before = api.state()["pages"][0]["thumb"]
    s = api.rotate(0)
    assert s["pages"][0]["rotation"] == 90 and s["pages"][0]["thumb"] != before
    data = api.page_image(0).split(",", 1)[1]
    w, h = Image.open(io.BytesIO(base64.b64decode(data))).size
    assert w > h


def test_cancel_during_sorting_does_not_install_review(tmp_path, monkeypatch):
    import docsorter.api as api_mod

    in_sort = threading.Event()
    release = threading.Event()
    real = api_mod.sort_case

    def slow_sort(case, today):
        in_sort.set()
        release.wait(10)
        return real(case, today)

    monkeypatch.setattr(api_mod, "sort_case", slow_sort)
    api = api_for(tmp_path)
    api.start(str(make_pdf(tmp_path / "scan.pdf", [100, 150])))
    assert in_sort.wait(10)
    assert api.cancel() == {"cancelled": True}
    release.set()
    wait_until(lambda: api.state()["finished"] or api.state()["total"] == 0)
    wait_until(lambda: api.state()["total"] == 0)
    assert not api.has_unsaved()


def test_cancel_after_review_ready_is_refused(tmp_path):
    api = started(tmp_path)
    assert api.cancel() == {"cancelled": False}
    assert api.state()["total"] == 2


def test_dropped_path_one_item_only():
    from docsorter.app import dropped_path

    one = {"dataTransfer": {"files": [{"name": "a.pdf", "pywebviewFullPath": "C:\\x\\a.pdf"}]}}
    two = {"dataTransfer": {"files": [{"name": "a.pdf", "pywebviewFullPath": "C:\\a.pdf"},
                                      {"name": "b.pdf", "pywebviewFullPath": "C:\\b.pdf"}]}}
    assert dropped_path(one) == ("C:\\x\\a.pdf", None)
    path, err = dropped_path(two)
    assert path is None and "2 files" in err
    assert dropped_path({"dataTransfer": {"files": []}}) == (None, None)


def failed(tmp_path, monkeypatch) -> Api:
    import docsorter.api as mod

    def broken(case, today):
        raise OSError("scan.pdf moved away")

    monkeypatch.setattr(mod, "sort_case", broken)
    api = api_for(tmp_path)
    api.start(str(make_pdf(tmp_path / "scan.pdf", [100, 150])))
    wait_until(lambda: api.state()["finished"])
    return api


def test_failed_read_is_not_unsaved_work(tmp_path, monkeypatch):
    api = failed(tmp_path, monkeypatch)
    s = api.state()
    assert "moved away" in s["error"]
    assert s["blockers"] == ["Reading failed - open the scan again"] and s["failed"] is True
    assert not api.has_unsaved()


def test_clear_goes_back_to_nothing_open(tmp_path, monkeypatch):
    api = failed(tmp_path, monkeypatch)
    assert api.clear() == {"cleared": True}
    s = api.state()
    assert s["total"] == 0 and s["pages"] == [] and s["error"] is None


def test_clear_refused_while_reading(tmp_path):
    api = api_for(tmp_path)
    api._running = True
    assert api.clear() == {"cleared": False}


def test_saved_student_is_cleared_for_the_next(tmp_path):
    api = started(tmp_path)
    api.put_remaining_in_others()
    api.save("RINA KHAN")
    api.clear()
    assert api.state()["total"] == 0  # a reload no longer brings the saved student back


def test_edit_after_save_is_unsaved_again(tmp_path):
    api = started(tmp_path)
    api.put_remaining_in_others()
    api.save("RINA KHAN")
    assert api.state("RINA KHAN")["unsaved"] is False
    s = api.rotate(0)
    assert s["unsaved"] is True and api.has_unsaved()


def test_new_name_after_save_is_unsaved(tmp_path):
    api = started(tmp_path)
    api.put_remaining_in_others()
    api.save("RINA KHAN")
    assert api.state("RINA KHAN")["unsaved"] is False
    assert api.state("RINA KHANOM")["unsaved"] is True


def test_save_again_replaces_the_saved_folder(tmp_path):
    api = started(tmp_path)
    api.put_remaining_in_others()
    first = Path(api.save("RINA KHAN")["folder"])
    api.rotate(0)
    second = Path(api.save("RINA KHAN")["folder"])
    assert second == first
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["RINA KHAN 2026-12-11"]


def test_save_again_with_new_name_moves_the_folder(tmp_path):
    api = started(tmp_path)
    api.put_remaining_in_others()
    api.save("RINA KHAN")
    second = Path(api.save("RINA KHANOM")["folder"])
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["RINA KHANOM 2026-12-11"]
    assert (second / "1 PASSPORT.pdf").exists()


def test_save_again_to_another_folder_keeps_the_first_copy(tmp_path):
    api = started(tmp_path)
    api.put_remaining_in_others()
    first = Path(api.save("RINA KHAN")["folder"])
    api.set_save_root(str(tmp_path / "shared"))
    second = Path(api.save("RINA KHAN")["folder"])
    assert first.is_dir() and second.parent == tmp_path / "shared"
