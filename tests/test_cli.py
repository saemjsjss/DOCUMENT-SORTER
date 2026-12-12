from PIL import Image

import docsorter.__main__ as cli
from tests.test_reader import FakeOcr, PASSPORT, make_pdf


def test_cli_sort_writes_folder(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "OcrEngine", lambda threads=4: FakeOcr({100: PASSPORT}))
    pdf = make_pdf(tmp_path / "scan.pdf", [100, 150])
    out = tmp_path / "out"
    assert cli.main(["sort", str(pdf), "--out", str(out)]) == 0
    folders = [p for p in out.iterdir() if p.is_dir()]
    assert len(folders) == 1 and (folders[0] / "1 PASSPORT.pdf").exists()
    assert (folders[0] / "CHECK - NOT SORTED.pdf").exists()


def test_cli_bench_prints_speed(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "OcrEngine", lambda threads=4: FakeOcr({}))
    pdf = make_pdf(tmp_path / "scan.pdf", [100, 150])
    assert cli.main(["bench", str(pdf)]) == 0
    out = capsys.readouterr().out
    assert "pages: 2" in out and "minutes for 30 pages" in out


def test_cli_bad_input_returns_error(tmp_path, capsys):
    (tmp_path / "x.pdf").write_bytes(b"nope")
    assert cli.main(["sort", str(tmp_path / "x.pdf"), "--out", str(tmp_path)]) == 2
    assert "x.pdf" in capsys.readouterr().err
