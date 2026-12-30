"""Tiny builder for house-style draw.io diagrams. Standard library only.

All coordinates you pass are ABSOLUTE page coordinates; the builder converts them to
draw.io's parent-relative geometry, so nesting a card in a subnet never changes the maths.

    from drawio_house import Diagram
    d = Diagram()                                  # reads diagram-style/tokens.json
    d.title("Conclusion"); d.subtitle("scope")
    d.legend(40, 130, [("swatch", "managed", "provider-managed"), ("line", "neutral", "solid", "now")])
    vpc = d.aws_zone("vpc", "vpc", 300, 200, 800, 500, "VPC 10.0.0.0/16")
    d.card("ec2", 340, 280, 260, "Amazon EC2", ["App instances"], icon=("ec2", "compute"), parent=vpc)
    d.edge("e1", "ec2", "rds", role="owned", label="SQL :5432")
    d.write("x.drawio")
"""
import base64
import os
import pathlib
import re
import xml.etree.ElementTree as ET

from tokens_to_drawio import AWS_ICON_FILL, aws_group_style, card_height, card_label, load_tokens, styles

# Official Google Cloud icons (~220 products) as fetched by github.com/stv-io/cloud-diagrams (`make icons`).
# draw.io's own GCP shapes are the 2019 "gcp2" set plus ~45 "gcp3" category icons, so they lack
# Cloud NAT, NCC, Artifact Registry and most newer products: embed the official SVGs instead.
# GCP_ICONS_DIR wins; otherwise the cloud-diagrams checkout behind the installed gcp-diagrams skill.
def _gcp_icons_dir():
    if os.environ.get("GCP_ICONS_DIR"):
        return pathlib.Path(os.environ["GCP_ICONS_DIR"])
    skill = pathlib.Path.home() / ".claude" / "skills" / "gcp-diagrams"
    return skill.resolve().parents[1] / "icons" / "gcp" if skill.exists() else skill / "icons" / "gcp"


GCP_ICONS = _gcp_icons_dir()


def gcp_icon_path(slug):
    for sub in ("svg", "hierarchy"):
        p = GCP_ICONS / sub / f"{slug}.svg"
        if p.exists():
            return p
    raise FileNotFoundError(f"no GCP icon '{slug}' under {GCP_ICONS} (set GCP_ICONS_DIR)")


RESOURCE_SHAPES = {"nat_gateway", "internet_gateway", "application_load_balancer", "users", "client",
                   "network_load_balancer", "endpoints", "vpc_endpoints"}


class Diagram:
    def __init__(self, tokens=None, name="Page-1", titles_layer=True):
        """titles_layer: zone titles go in a top layer ("Zone titles") on a patch of the zone's fill, so
        arrows pass under them instead of over the text. False = titles are the zones' own labels."""
        self.titles_layer = titles_layer
        self.titles = []
        self.fill = {"1": "#ffffff"}
        self.T = load_tokens(tokens)
        self.S = styles(self.T)
        self.name = name
        self.cells = []
        self.origin = {"1": (0, 0)}
        self.boxes = {}
        self.ids = {"0", "1", "titles"}   # draw.io's root and default layer, and our title layer
        self.ends = []

    # ---- primitives
    def _claim(self, id_):
        """draw.io drops the second cell with an id, and every edge with it, without an error."""
        if id_ in self.ids:
            raise ValueError(f"id '{id_}' is already used in this diagram")
        self.ids.add(id_)

    def _vertex(self, id_, value, style, x, y, w, h, parent="1", **attrs):
        self._claim(id_)
        if parent not in self.origin:
            raise ValueError(f"'{id_}': no parent '{parent}' (add the zone before what goes in it)")
        px, py = self.origin[parent]
        c = ET.Element("mxCell", id=id_, value=value, style=style, vertex="1", parent=parent, **attrs)
        ET.SubElement(c, "mxGeometry", x=f"{x - px:g}", y=f"{y - py:g}", width=f"{w:g}", height=f"{h:g}",
                      **{"as": "geometry"})
        self.cells.append(c)
        self.origin[id_] = (x, y)
        self.boxes[id_] = (x, y, w, h)
        return id_

    def text(self, id_, x, y, s, kind="body", w=None, parent="1", html=False):
        size = self.T["font"]["size"][{"takeaway": "footer"}.get(kind, kind)]
        w = w or max(len(l) for l in s.split("\n")) * size * 0.56 + 8
        h = len(s.split("\n")) * size * self.T["font"]["line_height"]
        return self._vertex(id_, s if html else s.replace("\n", "<br>"), self.S[f"text.{kind}"], x, y, w, h, parent)

    # ---- frame
    def title(self, s):
        m = self.T["spacing"]["margin"]
        self.text("title", m, m, s, "title")

    def subtitle(self, s):
        m = self.T["spacing"]["margin"]
        self.text("subtitle", m, m + 44, s, "subtitle")

    def footer(self, y, takeaway=None, provenance=None):
        m = self.T["spacing"]["margin"]
        if takeaway:
            self.text("takeaway", m, y, takeaway, "takeaway")
        if provenance:
            self.text("provenance", m, y + 30, provenance, "provenance")

    def legend(self, x, y, items, gap=28):
        """items: ("swatch", role, label) | ("line", role, dash, label) | ("zone", role, dash, label)."""
        for i, it in enumerate(items):
            lid = f"legend-{i}"
            if it[0] in ("swatch", "zone"):
                role = it[1]
                st = self.S[f"swatch.{role}"]
                if it[0] == "zone":
                    st = self.S[f"grouping.{role}"].replace("container=1;", "container=0;")
                self._vertex(lid, "", st, x, y, 28, 20)
                label = it[-1]
                self.text(lid + "-t", x + 38, y + 1, label, "legend")
                x += 38 + len(label) * 7.0 + gap
            else:
                _, role, dash, label = it
                self.free_edge(lid, (x, y + 10), (x + 56, y + 10), role, dash)
                self.text(lid + "-t", x + 68, y + 1, label, "legend")
                x += 68 + len(label) * 7.0 + gap
        return x

    # ---- zones
    def zone(self, id_, x, y, w, h, title, role="managed", quiet=False, grouping=False, parent="1", title_bg=None):
        key = f"grouping.{role}" if grouping else f"zone.{role}" + (".quiet" if quiet else "")
        st = self.S[key]
        if grouping and quiet:
            st = st.replace("fillColor=none;", f"fillColor={self.T['ink']['white']};")
        return self._zone(id_, title, st, x, y, w, h, parent, aws=False, title_bg=title_bg)

    def aws_zone(self, id_, kind, x, y, w, h, title, role=None, dash=None, fill=None, parent="1", title_bg=None):
        st = self.S[f"aws.{kind}"] if role is None else aws_group_style(self.T, kind, role, dash or "solid", fill or "role")
        if kind == "region":  # AWS skill rule: Region is decoration only
            st = st.replace("container=1;", "container=0;")
        return self._zone(id_, title, st, x, y, w, h, parent, aws="grIcon=" in st, title_bg=title_bg)

    def _zone(self, id_, title, st, x, y, w, h, parent, aws, title_bg=None, title_dx=None):
        fill = re.search(r"fillColor=([^;]+);", st).group(1)
        self.fill[id_] = title_bg or (self.fill.get(parent, "#ffffff") if fill == "none" else fill)
        if not self.titles_layer:
            return self._vertex(id_, title, st, x, y, w, h, parent)
        self._vertex(id_, "", st, x, y, w, h, parent)
        color = re.search(r"fontColor=([^;]+);", st).group(1)
        pad = self.T["spacing"]["zone_padding"]
        tx, ty = (x + 34, y + 4) if aws else (x + pad, y + pad - 4)
        if title_dx is not None:
            tx = x + title_dx
        size = self.T["font"]["size"]["zone_title"]
        tw = len(title) * size * 0.53 + 10
        style = (f"text;html=1;whiteSpace=nowrap;align=left;verticalAlign=middle;spacingLeft=4;spacingRight=4;"
                 f"spacingTop=0;spacingBottom=0;strokeColor=none;fillColor={self.fill[id_]};"
                 f"fontFamily={self.T['font']['family_name']};fontSize={size};fontColor={color};fontStyle=0;")
        self._claim(id_ + "-title")
        self.titles.append((id_ + "-title", title, style, tx - 4, ty, tw, size * self.T["font"]["line_height"]))
        return id_

    def gcp_zone(self, id_, kind, x, y, w, h, title, parent="1", title_bg=None):
        """Google Cloud boundary in the gcp-diagrams convention (tokens.json provider.gcp): cloud, org, folder, project,
        vpc, region, zone. Official icon top-left (if the kind has one), title beside it."""
        z = self.T["provider"]["gcp"][kind]   # tokens.json: same values as the gcp-diagrams Excalidraw skill
        stroke, fill, color, sw, icon = z["stroke"], z["fill"], z["title"], z["stroke_width"], z["icon"]
        dash = z["dash"] != "solid"
        st = re.sub(r"strokeColor=[^;]+;", f"strokeColor={stroke};", self.S["zone.neutral"])
        st = re.sub(r"fillColor=[^;]+;", f"fillColor={fill};", st)
        st = re.sub(r"fontColor=[^;]+;", f"fontColor={color};", st)
        st = re.sub(r"strokeWidth=[^;]+;", f"strokeWidth={sw};", st)
        st = re.sub(r"dashed=[^;]+;", "", st) + ("dashed=1;dashPattern=8 6;fixDash=1;" if dash else "dashed=0;")
        pad = self.T["spacing"]["zone_padding"]
        zid = self._zone(id_, title, st, x, y, w, h, parent, aws=False, title_bg=title_bg,
                         title_dx=pad + 34 if icon else None)
        if icon:
            self.icon(id_ + "-icon", x + pad - 2, y + pad - 6, icon, "gcp", 26, id_)
        return zid

    # ---- cards
    def card(self, id_, x, y, w, title, rows=(), role="neutral", icon=None, chip=None, inline_icon=None,
             h=None, focus=False, parent="1", last_secondary=True):
        """icon=(aws_name, category) | (gcp_slug, "gcp") | (svg_path, "svg"); chip=(label, role); inline_icon=(row_index, aws_name, category)."""
        T, S = self.T, self.S
        h = h or card_height(T, len(rows), bool(chip), bool(icon))
        grp = self._vertex(id_ + "-grp", "", S["card.group"], x, y, w, h, parent, connectable="0")
        rows_inline = (inline_icon[0],) if inline_icon else ()
        label = card_label(T, title, rows, icon=bool(icon), chip=bool(chip), inline_icon_rows=rows_inline,
                           last_secondary=last_secondary)
        self._vertex(id_, label, S[f"card.{role}" + (".focus" if focus else "")], x, y, w, h, grp)
        if icon:
            self.icon(id_ + "-icon", x + 14, y + 14, icon[0], icon[1], T["spacing"]["icon"]["card"], grp)
        pad = T["spacing"]["card_padding"]
        if chip:
            self._vertex(id_ + "-chip", chip[0], S[f"chip.{chip[1]}"], x + pad, y + pad + 34, w - 2 * pad, 30, grp)
        if inline_icon:
            i, name, cat = inline_icon
            ry = y + pad - 2 + T["spacing"]["icon"]["card"] + 8 + (46 if chip else 0) + i * T["spacing"]["body_row"]
            sz = T["spacing"]["icon"]["inline"]
            self.icon(id_ + "-icon2", x + pad, ry + 4 + (T["spacing"]["body_row"] - sz) / 2, name, cat, sz, grp)
        self.boxes[id_] = (x, y, w, h)
        return id_

    def icon(self, id_, x, y, name, category, size, parent="1"):
        """category: an AWS category (built-in mxgraph.aws4 shape), "svg" (name = path to an SVG file,
        embedded), or "gcp" (name = slug in the official GCP icon set, see gcp_icon_path)."""
        if category in ("svg", "gcp"):
            path = gcp_icon_path(name) if category == "gcp" else pathlib.Path(name)
            b64 = base64.b64encode(pathlib.Path(path).read_bytes()).decode()
            # draw.io's inline-image form: no ";base64" marker (";" separates style keys)
            st = f"shape=image;aspect=fixed;imageAspect=0;html=1;image=data:image/svg+xml,{b64};"
            return self._vertex(id_, "", st, x, y, size, size, parent)
        kind = "icon.resource" if name in RESOURCE_SHAPES else "icon.service"
        st = self.S[kind].format(res=name, fill=AWS_ICON_FILL[category])
        return self._vertex(id_, "", st, x, y, size, size, parent)

    # ---- edges
    def edge(self, id_, src, tgt, role="neutral", dash="solid", secondary=False, label=None,
             exit=None, entry=None, points=(), label_at=0.0, label_dx=8, label_dy=0, both=False):
        self._claim(id_)
        self.ends += [(id_, "source", src), (id_, "target", tgt)]
        st = self.S[f"edge.{role}.{dash}" + (".secondary" if secondary else "")]
        if both:
            st += self.S["edge.both_ends"]
        if exit:
            st += f"exitX={exit[0]};exitY={exit[1]};exitDx=0;exitDy=0;"
        if entry:
            st += f"entryX={entry[0]};entryY={entry[1]};entryDx=0;entryDy=0;"
        c = ET.Element("mxCell", id=id_, value="", style=st, edge="1", parent="1", source=src, target=tgt)
        g = ET.SubElement(c, "mxGeometry", relative="1", **{"as": "geometry"})
        if points:
            arr = ET.SubElement(g, "Array", **{"as": "points"})
            for px, py in points:
                ET.SubElement(arr, "mxPoint", x=f"{px:g}", y=f"{py:g}")
        self.cells.append(c)
        if label:
            self._claim(id_ + "-label")
            lc = ET.Element("mxCell", id=id_ + "-label", value=label, style=self.S["edge_label"],
                            vertex="1", connectable="0", parent=id_)
            lg = ET.SubElement(lc, "mxGeometry", x=f"{label_at:g}", relative="1", **{"as": "geometry"})
            ET.SubElement(lg, "mxPoint", x=f"{label_dx:g}", y=f"{label_dy:g}", **{"as": "offset"})
            self.cells.append(lc)
        return id_

    def free_edge(self, id_, p0, p1, role="neutral", dash="solid", secondary=False, points=(), both=False):
        self._claim(id_)
        st = self.S[f"edge.{role}.{dash}" + (".secondary" if secondary else "")]
        if both:
            st += self.S["edge.both_ends"]
        c = ET.Element("mxCell", id=id_, value="", style=st, edge="1", parent="1")
        g = ET.SubElement(c, "mxGeometry", relative="1", **{"as": "geometry"})
        ET.SubElement(g, "mxPoint", x=f"{p0[0]:g}", y=f"{p0[1]:g}", **{"as": "sourcePoint"})
        ET.SubElement(g, "mxPoint", x=f"{p1[0]:g}", y=f"{p1[1]:g}", **{"as": "targetPoint"})
        if points:
            arr = ET.SubElement(g, "Array", **{"as": "points"})
            for px, py in points:
                ET.SubElement(arr, "mxPoint", x=f"{px:g}", y=f"{py:g}")
        self.cells.append(c)
        return id_

    # ---- output
    def write(self, path):
        lost = [f"edge '{e}' {end} '{ref}'" for e, end, ref in self.ends if ref not in self.ids]
        if lost:   # checked here, not in edge(), so an edge may come before its cards
            raise ValueError("not in this diagram: " + ", ".join(lost))
        mx = ET.Element("mxfile", host="Electron", version="29.6.1")
        dg = ET.SubElement(mx, "diagram", name=self.name, id="diagram-1")
        m = ET.SubElement(dg, "mxGraphModel", dx="1200", dy="800", grid="0", gridSize="10", guides="1",
                          tooltips="1", connect="1", arrows="1", fold="1", page="0", pageScale="1",
                          pageWidth="1600", pageHeight="1200", math="0", shadow="0")
        root = ET.SubElement(m, "root")
        ET.SubElement(root, "mxCell", id="0")
        ET.SubElement(root, "mxCell", id="1", parent="0")
        root.extend(self.cells)
        if self.titles:
            ET.SubElement(root, "mxCell", id="titles", value="Zone titles", parent="0")
            for tid, val, st, x, y, w, h in self.titles:
                c = ET.SubElement(root, "mxCell", id=tid, value=val, style=st, vertex="1", parent="titles")
                ET.SubElement(c, "mxGeometry", x=f"{x:g}", y=f"{y:g}", width=f"{w:g}", height=f"{h:g}",
                              **{"as": "geometry"})
        ET.indent(mx, "  ")
        ET.ElementTree(mx).write(path, encoding="unicode")
        return path
