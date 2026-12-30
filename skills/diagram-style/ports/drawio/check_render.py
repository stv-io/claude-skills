#!/usr/bin/env python3
"""Check an exported SVG against its .drawio: is everything drawn, and do the arrows stay off the cards?

    check_render.py figure.drawio [figure.svg]

draw.io exports a broken file without an error, and it works out most arrow routes only when it
renders, so the .drawio alone can't show these problems. The SVG can: draw.io writes each cell's id into it.

    E-DUP-ID        two cells share an id (draw.io drops the second, and every arrow with it)
    E-NO-END        an arrow's source or target is not in the file
    E-NOT-DRAWN     a cell is in the .drawio but not in the SVG
    E-EMPTY-ICON    an icon name draw.io doesn't know: it draws the box without the icon
    E-STALE         the SVG is older than the .drawio, so the export failed or wasn't run
    W-THROUGH-CARD  an arrow runs through a card it doesn't connect to
    W-KINK          an arrow has a small sideways step where it should be straight

Exits 1 on any E-, 2 if a file can't be read, else 0. Arrows are checked against cards (the group +
rect that Diagram.card draws), not against text or other shapes. First page only, like the export.
Standard library only.
"""
import argparse
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

SVG = "{http://www.w3.org/2000/svg}"
DRAWN = {SVG + t for t in ("path", "rect", "ellipse", "circle", "polygon", "polyline", "line", "image")}
KINK = 12     # px: a shorter sideways step than this is misalignment, not a route
MARGIN = 3    # px: how far into a card an arrow must go to count
NUMBERS = {"M": 2, "L": 2, "Q": 4, "C": 6, "A": 7}   # per path command; the last two are the end point


def load_cells(root):
    """First page's cells as [(id, mxCell)], with UserObject/object wrappers folded in. None = compressed."""
    page = root.find("diagram") if root.tag == "mxfile" else root
    model = page if page is None or page.tag == "mxGraphModel" else page.find("mxGraphModel")
    if model is None or model.find("root") is None:
        return None
    out = []
    for el in model.find("root"):
        cell = el if el.tag == "mxCell" else el.find("mxCell")
        if cell is not None:
            out.append((el.get("id"), cell))
    return out


def style_of(cell):
    return dict(p.partition("=")[::2] for p in (cell.get("style") or "").split(";") if p)


def own(g):
    """Elements drawn for this cell itself, not for cells nested in it."""
    for c in g:
        if c.get("data-cell-id") is None:
            yield c
            yield from own(c)


def path_points(d):
    pts, nums, cmd = [], [], None
    for tok in re.findall(r"[A-Za-z]|-?[\d.]+(?:e-?\d+)?", d or ""):
        if tok.isalpha():
            cmd, nums = tok, []
            continue
        nums.append(float(tok))
        if len(nums) == NUMBERS.get(cmd):
            pts.append((nums[-2], nums[-1]))
            nums = []
    return pts


def crosses(a, b, box):
    """Does segment ab enter box, shrunk by MARGIN? (Liang-Barsky clipping, so diagonals work too.)"""
    x, y, w, h = box
    t0, t1 = 0.0, 1.0
    for p, d, lo, hi in ((a[0], b[0] - a[0], x + MARGIN, x + w - MARGIN),
                         (a[1], b[1] - a[1], y + MARGIN, y + h - MARGIN)):
        if d == 0:
            if not lo < p < hi:
                return False
            continue
        near, far = sorted(((lo - p) / d, (hi - p) / d))
        t0, t1 = max(t0, near), min(t1, far)
    return t0 < t1


def kinks(pts):
    """Short middle segments with a right-angle turn at both ends. The first and last segments are
    skipped: arrowheads shorten those."""
    for a, b, c, d in zip(pts, pts[1:], pts[2:], pts[3:]):
        for i, j in ((0, 1), (1, 0)):
            step = abs(c[i] - b[i])
            if (0.5 < step < KINK and abs(c[j] - b[j]) < 0.5
                    and abs(b[i] - a[i]) < 0.5 and abs(d[i] - c[i]) < 0.5):
                yield b, step


def empty_icon(style, g):
    """The unknown icon's name, or None. A known icon draws a glyph as well as its box."""
    shape = style.get("shape", "")
    if not shape.startswith("mxgraph."):
        return None
    drawn = [e for e in own(g) if e.tag in DRAWN]
    inner = style.get("resIcon") or style.get("grIcon")
    if inner:
        return inner if len(drawn) < 2 else None
    if "group" in shape or shape.endswith("resourceIcon"):
        return None
    if len(drawn) == 1 and drawn[0].tag == SVG + "rect" and drawn[0].get("fill") != "none":
        return shape
    return None


def check(cell_list, svg_root):
    found = []

    def add(code, subject, message, fix):
        found.append((code, subject, message, fix))

    cells = {}
    for i, c in cell_list:
        if i in cells:
            add("E-DUP-ID", i, "id is used twice", "give each cell its own id")
        cells[i] = c
    for i, c in cells.items():
        for end in ("source", "target"):
            if c.get(end) and c.get(end) not in cells:
                add("E-NO-END", i, f"{end} '{c.get(end)}' is not in the file", "fix the id, or add the card")

    groups = {g.get("data-cell-id"): g for g in svg_root.iter(SVG + "g") if g.get("data-cell-id") is not None}
    if not groups:
        return found, False

    def hidden(i):
        seen = set()
        while i in cells and i not in seen:
            seen.add(i)
            if cells[i].get("visible") == "0":
                return True
            i = cells[i].get("parent")
            if i in cells and cells[i].get("collapsed") == "1":
                return True
        return False

    missing = [i for i, c in cells.items()
               if "1" in (c.get("vertex"), c.get("edge")) and i not in groups and not hidden(i)]
    if missing:
        more = f" and {len(missing) - 10} more" if len(missing) > 10 else ""
        add("E-NOT-DRAWN", ", ".join(missing[:10]) + more, "in the .drawio but not in the picture",
            "usually a duplicate id or a missing arrow end")

    cards, routes = {}, {}
    for i, c in cells.items():
        if i not in groups:
            continue
        if c.get("edge") == "1":
            line = next((e for e in own(groups[i]) if e.tag == SVG + "path" and e.get("fill") == "none"), None)
            if line is not None:
                routes[i] = path_points(line.get("d"))
            continue
        name = empty_icon(style_of(c), groups[i])
        if name:
            add("E-EMPTY-ICON", i, f"draw.io has no icon '{name}'", "look the name up with find_shape.py")
        parent = c.get("parent")
        if parent in cells and "group" in style_of(cells[parent]):
            for r in own(groups[i]):
                if r.tag == SVG + "rect" and r.get("fill") != "none":
                    box = tuple(float(r.get(k, 0)) for k in ("x", "y", "width", "height"))
                    if parent not in cards or box[2] * box[3] > cards[parent][1][2] * cards[parent][1][3]:
                        cards[parent] = (i, box)

    for e, pts in routes.items():
        ends = {cells[e].get("source"), cells[e].get("target")}
        ends |= {cells[x].get("parent") for x in ends if x in cells}
        for grp, (card, box) in cards.items():
            if grp not in ends and any(crosses(a, b, box) for a, b in zip(pts, pts[1:])):
                add("W-THROUGH-CARD", e, f"runs through card '{card}'", "route it round with points=, or move the card")
        for at, step in kinks(pts):
            add("W-KINK", e, f"{step:.0f}px sideways step near ({at[0]:.0f}, {at[1]:.0f}) in the SVG",
                "line up the two cards' centres, or set exit= and entry=")
    return found, True


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("drawio", type=pathlib.Path)
    ap.add_argument("svg", type=pathlib.Path, nargs="?")
    a = ap.parse_args()
    svg = a.svg or a.drawio.with_suffix(".svg")
    try:
        cell_list = load_cells(ET.parse(a.drawio).getroot())
        svg_root = ET.parse(svg).getroot()
        stale = svg.stat().st_mtime < a.drawio.stat().st_mtime
    except (OSError, ET.ParseError) as e:
        print(f"check: cannot read {a.drawio} and {svg}: {e}", file=sys.stderr)
        return 2
    if cell_list is None:
        print("check: skipped, the .drawio is compressed (File > Properties > Compressed in draw.io)")
        return 0
    found, rendered = check(cell_list, svg_root)
    if stale:
        found.insert(0, ("E-STALE", str(svg), "older than the .drawio", "export it again"))
    for code, subject, message, fix in found:
        print(f"{code} {subject}: {message} (fix: {fix})")
    errors = sum(f[0].startswith("E-") for f in found)
    note = "" if rendered else "; the SVG has no cell ids, so drawing, icons and routes were not checked"
    print(f"check: {errors} error(s), {len(found) - errors} warning(s){note}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
