"""The builder's id checks and check_render.py. The last tests export with draw.io and skip without it."""
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

PORT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PORT))
import check_render  # noqa: E402
from drawio_house import Diagram  # noqa: E402
from tokens_to_drawio import AWS_GROUP_DEFAULT  # noqa: E402

ICON = "shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.ec2;"
BOX = '<path d="M 0 0 L 9 9" fill="#ed7100"/>'
GLYPH = '<path d="M 1 1 L 2 2" fill="#ffffff"/>'


# ---- builder

def two_cards():
    d = Diagram()
    d.card("a", 40, 200, 220, "A", ["x"])
    d.card("b", 760, 200, 220, "B", ["x"])
    return d


def test_builder_rejects_a_duplicate_card():
    with pytest.raises(ValueError, match="'b-grp' is already used"):
        two_cards().card("b", 760, 400, 220, "B again", ["x"])


def test_builder_rejects_an_edge_named_like_a_card():
    with pytest.raises(ValueError, match="'a' is already used"):
        two_cards().edge("a", "a", "b")


def test_builder_rejects_an_edge_to_nothing(tmp_path):
    d = two_cards()
    d.edge("e1", "a", "typo")
    with pytest.raises(ValueError, match="edge 'e1' target 'typo'"):
        d.write(tmp_path / "x.drawio")
    assert not (tmp_path / "x.drawio").exists()


def test_builder_allows_an_edge_before_its_cards(tmp_path):
    d = Diagram()
    d.edge("e1", "a", "b")
    d.card("a", 40, 200, 220, "A", ["x"])
    d.card("b", 760, 200, 220, "B", ["x"])
    d.write(tmp_path / "x.drawio")


def test_builder_names_a_missing_parent():
    with pytest.raises(ValueError, match="no parent 'vpc'"):
        Diagram().card("a", 0, 0, 200, "A", ["x"], parent="vpc")


# ---- check_render, on a hand-written pair of files

CELLS = {
    "a": '<mxCell id="a-grp" style="group;" vertex="1" parent="1"/><mxCell id="a" style="rounded=1;" vertex="1" parent="a-grp"/>',
    "mid": '<mxCell id="mid-grp" style="group;" vertex="1" parent="1"/><mxCell id="mid" style="rounded=1;" vertex="1" parent="mid-grp"/>',
    "b": '<mxCell id="b-grp" style="group;" vertex="1" parent="1"/><mxCell id="b" style="rounded=1;" vertex="1" parent="b-grp"/>',
    "e": '<mxCell id="e" edge="1" parent="1" source="a" target="b"/>',
}


def card(i, x):
    return (f'<g data-cell-id="{i}-grp"><g data-cell-id="{i}">'
            f'<rect x="{x}" y="0" width="100" height="60" fill="#ffffff"/></g></g>')


def arrow(d):
    return f'<g data-cell-id="e"><path d="{d}" fill="none"/><path d="M 0 0 L 1 1 Z" fill="#000"/></g>'


CARDS = card("a", 0) + card("mid", 200) + card("b", 400)
AROUND = "M 50 60 L 50 100 L 450 100 L 450 60"


def run(tmp_path, cells=None, svg=CARDS + arrow(AROUND), extra=""):
    cells = "".join((cells or CELLS).values()) + extra
    f = tmp_path / "f.drawio"
    f.write_text('<mxfile><diagram><mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
                 f'{cells}</root></mxGraphModel></diagram></mxfile>')
    (tmp_path / "f.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg">{svg}</svg>')
    r = subprocess.run([sys.executable, str(PORT / "check_render.py"), str(f)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def test_clean(tmp_path):
    assert run(tmp_path) == (0, "check: 0 error(s), 0 warning(s)\n")


def test_duplicate_id(tmp_path):
    code, out = run(tmp_path, extra='<mxCell id="a" vertex="1" parent="1"/>')
    assert code == 1 and "E-DUP-ID a:" in out


def test_missing_end_and_not_drawn(tmp_path):
    cells = dict(CELLS, e=CELLS["e"].replace('"b"', '"typo"'))
    code, out = run(tmp_path, cells, svg=CARDS)
    assert code == 1 and "E-NO-END e: target 'typo'" in out and "E-NOT-DRAWN e:" in out


def test_hidden_layer_is_not_missing(tmp_path):
    code, out = run(tmp_path, extra='<mxCell id="lay" parent="0" visible="0"/><mxCell id="h" vertex="1" parent="lay"/>')
    assert code == 0, out


@pytest.mark.parametrize("d", ["M 100 30 L 400 30",                                  # straight through
                               "M 100 30 L 150 30 Q 160 30 160 40 L 160 50 L 400 50",  # with a rounded corner
                               "M 50 60 L 50 90 L 390 -40"])                         # diagonal
def test_arrow_through_a_card(tmp_path, d):
    code, out = run(tmp_path, svg=CARDS + arrow(d))
    assert code == 0 and "W-THROUGH-CARD e: runs through card 'mid'" in out


def test_arrow_along_a_card_border_is_fine(tmp_path):
    assert "W-THROUGH" not in run(tmp_path, svg=CARDS + arrow("M 50 61 L 450 61"))[1]


def test_kink(tmp_path):
    out = run(tmp_path, svg=CARDS + arrow("M 50 100 L 250 100 L 250 105 L 450 105"))[1]
    assert "W-KINK e: 5px" in out


def test_arrowhead_offset_is_not_a_kink(tmp_path):
    assert "W-KINK" not in run(tmp_path, svg=CARDS + arrow("M 50 100 L 440 100 L 447.8 100.1"))[1]


@pytest.mark.parametrize("style,drawn,bad", [
    (ICON, BOX, True),
    (ICON, BOX + GLYPH, False),
    ("shape=mxgraph.aws4.nope;", '<rect fill="#8c4fff"/>', True),
    ("shape=mxgraph.aws4.nat_gateway;", '<rect fill="none"/>' + GLYPH, False),
    ("shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.nope;", BOX, True),
    ("shape=mxgraph.aws4.group;", BOX, False),
])
def test_unknown_icon(tmp_path, style, drawn, bad):
    code, out = run(tmp_path, extra=f'<mxCell id="i" style="{style}" vertex="1" parent="1"/>',
                    svg=CARDS + arrow(AROUND) + f'<g data-cell-id="i">{drawn}</g>')
    assert ("E-EMPTY-ICON i:" in out) == bad and code == int(bad), out


def test_old_svg(tmp_path):
    run(tmp_path)
    os.utime(tmp_path / "f.svg", (1, 1))
    r = subprocess.run([sys.executable, str(PORT / "check_render.py"), str(tmp_path / "f.drawio")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "E-STALE" in r.stdout


def test_svg_without_cell_ids_says_so(tmp_path):
    code, out = run(tmp_path, svg="<g/>")
    assert code == 0 and "were not checked" in out


def test_compressed_file_is_skipped(tmp_path):
    (tmp_path / "f.drawio").write_text("<mxfile><diagram>7V1bc6M4</diagram></mxfile>")
    (tmp_path / "f.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    r = subprocess.run([sys.executable, str(PORT / "check_render.py"), str(tmp_path / "f.drawio")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "skipped" in r.stdout


def test_missing_svg(tmp_path):
    (tmp_path / "f.drawio").write_text("<mxfile/>")
    r = subprocess.run([sys.executable, str(PORT / "check_render.py"), str(tmp_path / "f.drawio")],
                       capture_output=True, text=True)
    assert r.returncode == 2


# ---- with the real exporter

needs_drawio = pytest.mark.skipif(not shutil.which("drawio"), reason="draw.io desktop is not installed")


def render(path):
    r = subprocess.run(["/bin/bash", str(PORT / "render.sh"), str(path)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


@needs_drawio
@pytest.mark.parametrize("name", ["aws-3tier", "gcp-ncc", "reference"])
def test_examples_are_clean(tmp_path, name):
    shutil.copy(PORT / "examples" / f"{name}.drawio", tmp_path)
    code, out = render(tmp_path / name)
    assert code == 0 and "0 error(s), 0 warning(s)" in out, out


@needs_drawio
def test_every_aws_zone_has_its_icon(tmp_path):
    d = Diagram()
    for n, kind in enumerate(AWS_GROUP_DEFAULT):
        d.aws_zone(kind, kind, 20 + n * 260, 20, 240, 120, kind)
    d.write(tmp_path / "zones.drawio")
    code, out = render(tmp_path / "zones")
    assert code == 0, out


@needs_drawio
def test_real_export_shows_the_problems(tmp_path):
    d = two_cards()
    d.card("mid", 400, 200, 220, "Middle", ["x"], icon=("no_such_service", "compute"))
    d.edge("e1", "a", "b")
    d.write(tmp_path / "bad.drawio")
    code, out = render(tmp_path / "bad")
    assert code == 1 and "E-EMPTY-ICON mid-icon" in out and "W-THROUGH-CARD e1" in out, out
