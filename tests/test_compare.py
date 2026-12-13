from reportlab.pdfgen import canvas

from pdfreport.compare.run import compare


def _pdf(path, text, x=72, size=12):
    c = canvas.Canvas(str(path), pagesize=(612, 792))
    c.setFont("Helvetica", size)
    c.drawString(x, 700, text)
    c.line(72, 690, 300, 690)
    c.save()


def test_identical_files_pass(tmp_path):
    _pdf(tmp_path / "a.pdf", "Hello"), _pdf(tmp_path / "b.pdf", "Hello")
    assert compare(tmp_path / "a.pdf", tmp_path / "b.pdf", tmp_path / "out")
    assert (tmp_path / "out" / "page_01_diff.png").is_file() and (tmp_path / "out" / "page_01_side_by_side.png").is_file()


def test_a_text_change_fails(tmp_path):
    _pdf(tmp_path / "a.pdf", "Hello"), _pdf(tmp_path / "b.pdf", "Howdy")
    assert not compare(tmp_path / "a.pdf", tmp_path / "b.pdf", tmp_path / "out")


def test_a_two_point_shift_fails_the_span_check(tmp_path):
    _pdf(tmp_path / "a.pdf", "Hello", x=72), _pdf(tmp_path / "b.pdf", "Hello", x=75)
    assert not compare(tmp_path / "a.pdf", tmp_path / "b.pdf", tmp_path / "out")


def test_a_different_font_size_fails(tmp_path):
    _pdf(tmp_path / "a.pdf", "Hello", size=12), _pdf(tmp_path / "b.pdf", "Hello", size=13)
    assert not compare(tmp_path / "a.pdf", tmp_path / "b.pdf", tmp_path / "out")


def test_compare_reports_a_missing_file_instead_of_crashing(tmp_path, capsys):
    from pdfreport.compare.run import compare
    assert compare(tmp_path / "a.pdf", tmp_path / "b.pdf", tmp_path) is False
    assert "not found" in capsys.readouterr().out
