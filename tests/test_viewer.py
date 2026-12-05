from screen2process.viewer import build_viewer

from helpers import ROOT


def test_viewer_is_self_contained():
    html = build_viewer()
    assert "default-src 'none'" in html
    assert "<script src" not in html and "<link" not in html
    assert "data:font/woff2;base64," in html
    assert html.count("</script>") == 2
    assert "innerHTML" not in html


def test_committed_viewer_is_up_to_date():
    assert (ROOT / "web" / "index.html").read_text(encoding="utf-8") == build_viewer()
