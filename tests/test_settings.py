from docsorter.settings import load_settings, save_settings


def test_roundtrip(tmp_path):
    f = tmp_path / "d" / "settings.json"
    save_settings(f, {"save_root": "D:\\Students"})
    assert load_settings(f) == {"save_root": "D:\\Students"}


def test_missing_file_is_empty(tmp_path):
    assert load_settings(tmp_path / "nope.json") == {}


def test_broken_json_is_empty(tmp_path):
    f = tmp_path / "s.json"
    f.write_text("{not json", encoding="utf-8")
    assert load_settings(f) == {}


def test_non_dict_json_is_empty(tmp_path):
    f = tmp_path / "s.json"
    f.write_text("[1, 2]", encoding="utf-8")
    assert load_settings(f) == {}
