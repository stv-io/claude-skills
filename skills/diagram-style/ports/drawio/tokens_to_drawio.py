#!/usr/bin/env python3
"""diagram-style tokens.json -> draw.io style strings, addendum and shape library.

Every draw.io style string the house style needs is built here from tokens.json
and nowhere else, so a token change is one re-run away from every output:

    python3 tokens_to_drawio.py                      # writes house-style-drawio.md + house-style.xml
    python3 tokens_to_drawio.py --tokens PATH --out-dir DIR

Importable: `from tokens_to_drawio import load_tokens, styles` gives a dict of
named style strings (drawio_house.py builds diagrams from it).
Standard library only.
"""
import argparse
import base64
import json
import pathlib
import urllib.parse
import zlib
from xml.sax.saxutils import escape, quoteattr

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_TOKENS = HERE.parents[1] / "tokens.json"   # ports/drawio -> diagram-style/tokens.json

# Things tokens.json does not hold, because they are draw.io mechanics. Each has a reason.
DASH = {  # fixDash=1 keeps the pattern in px regardless of strokeWidth
    "solid": "dashed=0;",
    "dashed": "dashed=1;dashPattern=8 6;fixDash=1;",
    "dotted": "dashed=1;dashPattern=2 4;fixDash=1;",
}
AWS_GROUP_ICON = {  # house zone kind -> official draw.io AWS4 group icon (grIcon)
    "cloud": "mxgraph.aws4.group_aws_cloud",
    "region": "mxgraph.aws4.group_region",
    "vpc": "mxgraph.aws4.group_vpc2",
    "public_subnet": "mxgraph.aws4.group_security_group",    # the padlock, as in draw.io's own subnet templates
    "private_subnet": "mxgraph.aws4.group_security_group",
    "asg": "mxgraph.aws4.group_auto_scaling_group",
    "account": "mxgraph.aws4.group_account",
    "security_group": "mxgraph.aws4.group_security_group",
}
# VPC and subnets keep AWS's own colours (tokens.json provider.aws): AWS readers know them, and provider
# conventions win over house roles for the provider's own boundaries (STYLE.md, Provider boundaries).
AWS_NATIVE_KEYS = {"aws_vpc": "vpc", "aws_public": "public_subnet", "aws_private": "private_subnet"}


def aws_native(T):
    return {k: T["provider"]["aws"][v] for k, v in AWS_NATIVE_KEYS.items()}


# Default house role, dash and fill weight per AWS group (Section "AWS groups" of the addendum).
AWS_GROUP_DEFAULT = {
    "cloud": ("neutral", "solid", "band"),
    "region": ("managed", "dashed", "white"),
    "vpc": ("aws_vpc", "solid", "white"),
    "public_subnet": ("aws_public", "solid", "role"),
    "private_subnet": ("aws_private", "solid", "role"),
    "az": ("outside", "dashed", "none"),       # AZ has no AWS group icon; plain dashed box
    "asg": ("outside", "dashed", "none"),      # a grouping, not a boundary
    "account": ("external", "solid", "white"),
    "security_group": ("risk", "solid", "none"),
}
# Official AWS icon colours (from the AWS skill's fix_icon_colors.py, which re-applies them anyway).
AWS_ICON_FILL = {
    "networking": "#8C4FFF", "compute": "#ED7100", "database": "#C925D1", "storage": "#3F8624",
    "security": "#DD344C", "management": "#E7157B", "integration": "#E7157B", "ai_ml": "#01A88D",
    "general": "#232F3E",
}


def load_tokens(path=None):
    return json.loads(pathlib.Path(path or DEFAULT_TOKENS).read_text())


def styles(T):
    """Return {name: draw.io style string} for every house element."""
    F, INK, ROLE, EL, SP = T["font"], T["ink"], T["role"], T["element"], T["spacing"]
    SZ, SW = F["size"], EL["stroke_width"]
    fam = F["family_name"]
    radius = EL["roundness"]["value"]
    # absoluteArcSize=1 makes arcSize a px value; draw.io's corner radius is arcSize/2.
    rounded = f"rounded=1;absoluteArcSize=1;arcSize={radius * 2};"
    font = lambda size, color: f"fontFamily={fam};fontSize={size};fontColor={color};fontStyle=0;"
    base = "html=1;whiteSpace=wrap;sketch=0;glass=0;shadow=0;"
    S = {}

    # Text: one style per type-scale role. nowrap so a long title never wraps; spacing=0 so (x,y) is the glyph box.
    text_roles = {
        "title": ("title", INK["text"]), "subtitle": ("subtitle", INK["secondary"]),
        "body": ("body", INK["text"]), "takeaway": ("footer", INK["secondary"]),
        "provenance": ("provenance", INK["secondary"]), "legend": ("legend", INK["secondary"]),
        "arrow_label": ("arrow_label", INK["secondary"]),
    }
    for name, (size, color) in text_roles.items():
        S[f"text.{name}"] = ("text;html=1;whiteSpace=nowrap;align=left;verticalAlign=top;spacing=0;"
                             "strokeColor=none;fillColor=none;" + font(SZ[size], color))

    for role, r in ROLE.items():
        dash = DASH[r.get("dash", "solid")]
        # Zone: title is the zone's own label pinned top-left (draw.io does not centre it, unlike Excalidraw).
        zone_common = (f"{base}{rounded}{dash}container=1;pointerEvents=0;collapsible=0;recursiveResize=0;"
                       f"strokeColor={r['stroke']};strokeWidth={SW['zone']};"
                       f"align=left;verticalAlign=top;spacingLeft={SP['zone_padding']};"
                       f"spacingTop={SP['zone_padding'] - 6};" + font(SZ["zone_title"], r["stroke"]))
        S[f"zone.{role}"] = zone_common + f"fillColor={r['fill']};"
        S[f"zone.{role}.quiet"] = zone_common + f"fillColor={INK['white']};"
        # Grouping (not a boundary): dashed, stroke 1, no fill.
        S[f"grouping.{role}"] = (f"{base}{rounded}{DASH['dashed']}container=1;pointerEvents=0;collapsible=0;"
                                 f"recursiveResize=0;strokeColor={r['stroke']};strokeWidth={SW['card']};"
                                 f"fillColor=none;align=left;verticalAlign=top;spacingLeft={SP['zone_padding']};"
                                 f"spacingTop={SP['zone_padding'] - 6};" + font(SZ["zone_title"], r["stroke"]))
        # Card: rounded rect, HTML label top-left; title/body sizes live in the label HTML (see card_label()).
        card = (f"{base}{rounded}{dash}strokeColor={r['stroke']};fillColor={r['fill']};"
                f"strokeWidth={SW['card']};align=left;verticalAlign=top;overflow=hidden;"
                f"spacingLeft={SP['card_padding']};spacingTop={SP['card_padding'] - 2};spacingRight=8;"
                + font(SZ["body"], INK["text"]))
        S[f"card.{role}"] = card
        S[f"card.{role}.focus"] = card.replace(f"strokeWidth={SW['card']};", f"strokeWidth={SW['focus_card']};")
        # Chip: 30 high, centred 13 in ink.
        S[f"chip.{role}"] = (f"{base}{rounded}strokeColor={r['stroke']};fillColor={r['fill']};"
                             f"strokeWidth={SW['chip']};align=center;verticalAlign=middle;"
                             + font(SZ["chip"], INK["text"]))
        # Legend swatch: 28x20 rect in the role.
        S[f"swatch.{role}"] = (f"{base}{rounded}{dash}strokeColor={r['stroke']};fillColor={r['fill']};"
                               f"strokeWidth={SW['card']};")
        # Arrows: colour = source role; square corners; filled block head.
        for d in ("solid", "dashed", "dotted"):
            for w_name, w in (("", SW["arrow"]), (".secondary", SW["arrow_secondary"])):
                S[f"edge.{role}.{d}{w_name}"] = (
                    "edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;"
                    f"endArrow=block;endFill=1;endSize=8;startArrow=none;strokeColor={r['stroke']};"
                    f"strokeWidth={w};{DASH[d]}labelBackgroundColor=none;"
                    + font(SZ["arrow_label"], INK["secondary"]))

    # Neutral flows are ink, "later" links are muted dashed: aliases so callers don't have to remember.
    S["edge.ink.solid"] = S["edge.neutral.solid"]
    S["edge.later"] = S["edge.later.dashed"]
    S["edge.both_ends"] = "startArrow=block;startFill=1;"   # append for a genuinely two-way link
    S["edge_label"] = ("edgeLabel;html=1;resizable=0;points=[];labelBackgroundColor=none;align=left;"
                       "verticalAlign=middle;" + font(SZ["arrow_label"], INK["secondary"]))

    # Legend swatches for the AWS-native subnet colours.
    for k, r in aws_native(T).items():
        S[f"swatch.{k}"] = (f"{base}{rounded}{DASH['solid']}strokeColor={r['stroke']};fillColor={r['fill']};"
                            f"strokeWidth={SW['card']};")

    # AWS groups: official AWS4 group shape + icon, recoloured into the house role.
    for kind, (role, d, fill_mode) in AWS_GROUP_DEFAULT.items():
        S[f"aws.{kind}"] = aws_group_style(T, kind, role, d, fill_mode)

    # Icons (32 in cards, 26 zone, 18 inline). {res} / {fill} are filled by the caller.
    S["icon.service"] = ("sketch=0;outlineConnect=0;dashed=0;html=1;aspect=fixed;strokeColor=#ffffff;"
                         "fillColor={fill};shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{res};"
                         f"fontFamily={fam};")
    S["icon.resource"] = ("sketch=0;outlineConnect=0;dashed=0;html=1;aspect=fixed;pointerEvents=1;strokeColor=none;"
                          "gradientColor=none;fillColor={fill};shape=mxgraph.aws4.{res};"
                          f"fontFamily={fam};")
    S["card.group"] = "group;"   # parent that binds card rect + icon (see addendum: why not container=1)
    return S


def aws_group_style(T, kind, role, dash="solid", fill_mode="role"):
    """AWS4 group shape in a house role. fill_mode: role | white | band | none."""
    INK, r, SZ, SW, SP = T["ink"], T["role"].get(role) or aws_native(T)[role], T["font"]["size"], T["element"]["stroke_width"], T["spacing"]
    fill = {"role": r["fill"], "white": INK["white"], "band": INK["band"], "none": "none"}[fill_mode]
    fam = T["font"]["family_name"]
    common = (f"html=1;whiteSpace=wrap;container=1;pointerEvents=0;collapsible=0;recursiveResize=0;"
              f"{DASH[dash]}strokeColor={r['stroke']};fillColor={fill};strokeWidth={SW['zone']};"
              f"align=left;verticalAlign=top;fontFamily={fam};fontSize={SZ['zone_title']};"
              f"fontColor={r['stroke']};fontStyle=0;")
    if kind not in AWS_GROUP_ICON:  # AZ: AWS's own convention is a plain dashed box with no icon
        rounded = f"rounded=1;absoluteArcSize=1;arcSize={T['element']['roundness']['value'] * 2};"
        return (common.replace(f"strokeWidth={SW['zone']}", f"strokeWidth={SW['card']}") + rounded
                + f"spacingLeft={SP['zone_padding']};spacingTop={SP['zone_padding'] - 6};")
    return ("points=[[0,0],[0.25,0],[0.5,0],[0.75,0],[1,0],[1,0.25],[1,0.5],[1,0.75],[1,1],[0.75,1],[0.5,1],"
            "[0.25,1],[0,1],[0,0.75],[0,0.5],[0,0.25]];outlineConnect=0;gradientColor=none;"
            f"shape=mxgraph.aws4.group;grIcon={AWS_GROUP_ICON[kind]};" + common
            + f"spacingLeft=34;spacingTop=1;")


def card_label(T, title, rows=(), icon=True, chip=False, inline_icon_rows=(), last_secondary=True):
    """HTML label for a card: title row (beside the 32px icon), optional chip gap, body rows.

    Geometry matches STYLE.md: icon 32 at (14,14), title 18 at x+56, body 15 on 24px rows.
    The card style already sets spacingLeft/Top = card_padding, so offsets here are relative to that.
    """
    F, INK, SP = T["font"], T["ink"], T["spacing"]
    SZ = F["size"]
    pad = SP["card_padding"]
    icon_box = SP["icon"]["card"]
    title_indent = (14 + icon_box + 10 - pad) if icon else 0      # = 40 -> title at x+56
    row_h = icon_box if icon else title_row(T)                     # no icon: title sits at the card padding
    h = (f'<div style="padding-left:{title_indent}px;height:{row_h}px;line-height:{row_h}px;'
         f'font-size:{SZ["card_title"]}px;color:{INK["text"]};white-space:nowrap;">{escape(title)}</div>')
    top_gap = 8 + (46 if chip else 0)
    out = [h]
    for i, row in enumerate(rows):
        secondary = last_secondary and len(rows) > 1 and i == len(rows) - 1
        color = INK["secondary"] if secondary else INK["text"]
        indent = (SP["icon"]["inline"] + 6) if i in inline_icon_rows else 0
        mt = top_gap if i == 0 else 0
        out.append(f'<div style="margin-top:{mt}px;padding-left:{indent}px;height:{SP["body_row"]}px;'
                   f'line-height:{SP["body_row"]}px;font-size:{SZ["body"]}px;color:{color};white-space:nowrap;">'
                   f'{escape(row)}</div>')
    return "".join(out)


def title_row(T):
    return round(T["font"]["size"]["card_title"] * T["font"]["line_height"])


def card_height(T, n_rows, chip=False, icon=True):
    SP = T["spacing"]
    head = SP["icon"]["card"] if icon else title_row(T)
    return SP["card_padding"] - 2 + head + 8 + (46 if chip else 0) + n_rows * SP["body_row"] + SP["card_padding"]


# ---------------------------------------------------------------- outputs

def compress(xml):
    """draw.io library/diagram compression: urlencode -> raw deflate -> base64."""
    data = urllib.parse.quote(xml, safe="~()*!.'")
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    return base64.b64encode(co.compress(data.encode()) + co.flush()).decode()


def _model(cells):
    return "<mxGraphModel><root><mxCell id=\"0\"/><mxCell id=\"1\" parent=\"0\"/>" + "".join(cells) + "</root></mxGraphModel>"


def _v(id_, style, w, h, value="", parent="1", x=0, y=0, extra=""):
    return (f'<mxCell id="{id_}" value={quoteattr(value)} style={quoteattr(style)} vertex="1" parent="{parent}"{extra}>'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')


def _e(id_, style, w, value=""):
    return (f'<mxCell id="{id_}" value={quoteattr(value)} style={quoteattr(style)} edge="1" parent="1">'
            f'<mxGeometry relative="1" as="geometry"><mxPoint x="0" y="0" as="sourcePoint"/>'
            f'<mxPoint x="{w}" y="0" as="targetPoint"/></mxGeometry></mxCell>')


def library(T, S, roles_for_library):
    """draw.io custom library (File > Open Library). One swatch per element type and role."""
    entries = []

    def add(title, cells, w, h):
        entries.append({"xml": compress(_model(cells)), "w": w, "h": h, "title": title, "aspect": "fixed"})

    for name, sample in [("title", "Title states the conclusion"), ("subtitle", "Subtitle: scope and context"),
                         ("takeaway", "Takeaway: the thing the shapes can't say."),
                         ("provenance", "Verified YYYY-MM-DD: how"), ("legend", "legend label"),
                         ("arrow_label", "arrow label")]:
        add(f"text: {name}", [_v("t", S[f"text.{name}"], 360, 40, sample)], 360, 40)
    ch = card_height(T, 2, icon=False)
    for role in roles_for_library:
        add(f"zone: {role}", [_v("z", S[f"zone.{role}"], 400, 240, f"{role} zone")], 400, 240)
        add(f"card: {role}", [_v("c", S[f"card.{role}"], 260, ch,
                                  card_label(T, "Card title", ["body line", "qualifying line"], icon=False))], 260, ch)
        add(f"chip: {role}", [_v("p", S[f"chip.{role}"], 228, 30, role)], 228, 30)
        for d in ("solid", "dashed", "dotted"):
            add(f"arrow: {role} {d}", [_e("e", S[f"edge.{role}.{d}"], 120)], 120, 1)
    add("grouping (not a boundary)", [_v("g", S["grouping.outside"], 400, 240, "Grouping")], 400, 240)
    # Icon card with an AWS icon, bound by a draw.io group (the house card idiom).
    ch = card_height(T, 2)
    cells = [_v("g", S["card.group"], 260, ch, extra=' connectable="0"'),
             _v("c", S["card.neutral"], 260, ch, card_label(T, "Amazon EC2", ["App instances", "qualifying line"]), "g"),
             _v("i", S["icon.service"].format(res="ec2", fill=AWS_ICON_FILL["compute"]), 32, 32, "", "g", 14, 14)]
    add("card + AWS icon (EC2 example)", cells, 260, ch)
    for kind in AWS_GROUP_DEFAULT:
        add(f"AWS group: {kind}", [_v("a", S[f"aws.{kind}"], 400, 240, kind.replace("_", " "))], 400, 240)
    return "<mxlibrary>" + json.dumps(entries) + "</mxlibrary>"


ADDENDUM_HEAD = """# House style for draw.io

<!-- GENERATED by tokens_to_drawio.py from diagram-style/tokens.json. Do not edit by hand: change the tokens and re-run. -->

How `diagram-style` maps onto draw.io. The `drawio-diagrams` skill uses it on its own; it also works
beside AWS's `aws-architecture-diagram` skill (awslabs/agent-plugins), where these rules win on conflict
and everything not mentioned follows that skill. The table says which of its rules change.

## What changes compared with AWS's `aws-architecture-diagram` skill

| AWS skill rule | House rule (wins) |
|---|---|
| Title 30 bold + orange separator; title names the architecture | Title 28, regular, ink, at (40,40), states the conclusion. Subtitle 16 secondary. No separator line |
| Teal numbered step badges + right-sidebar step legend (7+ services) | **No badges, no sidebar.** One legend row under the subtitle: only the roles and line styles used. Label arrows sparingly, 14 secondary, beside the line |
| 48x48 icon inside a 120x120 category-tint box, caption under the icon | **Card**: rounded rect, 32px icon top-left, title 18 beside it, body rows 15, last row secondary. Card is white (`neutral`) unless its role is the point |
| Category tint colours on containers (compute orange, DB purple, ...) | **Colour by role** (`managed`, `owned`, `focus`, `hub`, `external`, `automation`, `risk`, `outside`, `later`); 3-4 roles per figure. Vendor identity comes from the icon only |
| Group colours: VPC purple, public subnet green, private subnet blue, region teal | AWS group **shapes and icons kept**. **VPC and subnets keep AWS's own colours** (VPC `#8C4FFF` purple, public subnet `#7AA116` green, private subnet `#00A4A6` teal-blue), so anyone used to AWS diagrams reads them right; the other groups are recoloured to house roles (table below). Legend: `("swatch", "aws_public", ...)`, `("swatch", "aws_private", ...)` |
| Font hierarchy 30/16/14/12/10/11 | 28/18/16/15/14/13; **nothing below 13**; no bold anywhere |
| `light-dark()` fills, no background (dark mode) | Fixed open-color values on white (`tokens.export.background`); the figure is for documents, not the draw.io dark theme. The AWS validator's "no background attribute" rule is still met: the white comes from the export |
| Edge colour `#545B64`, dashed = async/optional | Edge colour = **source role**; solid = now, dashed = later/optional/legacy, dotted = weak or supporting link; width 2 main flows, 1 secondary |
| Auxiliary services (CloudWatch, ...) get no edges | Draw the edge if the figure's point needs it; dotted secondary |
| Users in a `#f5f5f5` container with empty icon label | Users are an `outside`-role card (grey) with the `users` icon, like any other card |

## What it keeps from the AWS skill

- `mxgraph.aws4.*` icons only, names from the skill's shape lists; `resourceIcon;resIcon=` for services,
  plain resource shapes (`nat_gateway`, `internet_gateway`, `application_load_balancer`) for sub-resources.
  The skill's fixer sets the official icon fill colours; leave them.
- AWS group nesting: Cloud > Region > VPC > AZ > subnet, Region `container=0` (decoration only), VPC and
  subnets `container=1`, AZ as a dashed plain box, ASG as a dashed group spanning the AZs.
- Uncompressed `<mxfile><diagram><mxGraphModel>` XML, cells `0` and `1`, descriptive ids, `orthogonalEdgeStyle`,
  explicit `exitX/entryX` and waypoints, edges to the box not the icon.
- If that skill is installed, its PostToolUse validation hook (`validate-drawio.sh`) must report `VALIDATION PASSED`.
  Its post-processor may rewrite the file; re-run the generator rather than hand-fixing a rewritten file.

## The card idiom (why a `group`, not `container=1`)

A card is three cells: a draw.io **group** (`style="group;"`, `connectable="0"`), the card rect (the edge
target) and a 32px icon at (14,14), both children of the group. The AWS fixer `fix_icon_colors.py`
recolours the *parent* of any `resIcon` cell that has a `strokeColor` into the AWS category tint, so an
icon that is a direct child of the card rect would turn the card orange/purple. A `group` parent has no
stroke, so the fixer leaves the card alone, and in the GUI the group still moves card and icon together.
The title, body rows and secondary line are one HTML label on the rect (see `card_label()`), with
`spacingLeft/Top` = card padding and a 40px indent on the title to clear the icon.

An 18px inline icon (e.g. "AWS WAF attached" inside the CloudFront card) is a fourth cell in the group;
the matching body row gets a 24px left indent.

## Zones

draw.io pins a label to the top-left when `align=left;verticalAlign=top`, so the zone title **is** the
zone's own label (Excalidraw needed a separate text element because it centres bound labels). For AWS
groups the official group icon sits in the corner (AWS convention, square corners) and the title
follows it at `spacingLeft=34`. Plain zones get the house 10px radius and a 24px inset title.

## Text sizes and the font

`fontFamily=Helvetica` everywhere. draw.io desktop on macOS renders real Helvetica. The Linux Docker
exporter (`rlespinasse/drawio-desktop-headless`) has no Helvetica; fontconfig substitutes
**Liberation Sans** (metric-compatible, so widths and wrapping match).
"""


def addendum(T, S, path_tokens):
    roles = list(T["role"])
    lines = [ADDENDUM_HEAD, f"\nGenerated from `{path_tokens}`.\n"]
    lines.append("\n## Role table (from tokens.json)\n\n| Role | Stroke | Fill | Dash | Means |\n|---|---|---|---|---|")
    for role, r in T["role"].items():
        lines.append(f"| `{role}` | `{r['stroke']}` | `{r['fill']}` | {r.get('dash', 'solid')} | {r['means']} |")
    lines.append("\n## AWS groups in house roles\n\n| Group | grIcon | Default role | Line | Fill |\n|---|---|---|---|---|")
    for kind, (role, d, fill) in AWS_GROUP_DEFAULT.items():
        lines.append(f"| {kind} | `{AWS_GROUP_ICON.get(kind, '(none: plain box)')}` | `{role}` | {d} | {fill} |")
    lines.append("\nOverride a group's role with `aws_group_style(T, kind, role, dash, fill_mode)` "
                 "when the figure's point needs it (e.g. the VPC as `focus`).\n")
    lines.append("\n## Style strings (paste into `style=\"...\"`)\n")
    sections = [
        ("Text", "text."), ("Zones (plain)", "zone."), ("Groupings (dashed, not a boundary)", "grouping."),
        ("AWS groups", "aws."), ("Cards", "card."), ("Chips", "chip."), ("Legend swatches", "swatch."),
        ("Arrows", "edge."), ("Edge labels", "edge_label"), ("Icons", "icon."),
    ]
    for head, prefix in sections:
        lines.append(f"\n### {head}\n\n| Name | Style |\n|---|---|")
        for k, v in S.items():
            if k.startswith(prefix):
                lines.append(f"| `{k}` | `{v}` |")
    lines.append(f"""
### Card label template

Card height = `{card_height(T, 0)} + 24 x rows (+46 with a chip; {card_height(T, 0) - card_height(T, 0, icon=False)} less without an icon)`. Label (HTML, escaped into `value=`):

```html
{card_label(T, "Amazon EC2", ["App instances", "qualifying line"])}
```

### Card XML template

```xml
<mxCell id="ec2-a-grp" style="group;" vertex="1" connectable="0" parent="subnet-app-a">
  <mxGeometry x="..." y="..." width="260" height="{card_height(T, 2)}" as="geometry"/>
</mxCell>
<mxCell id="ec2-a" value="(card label HTML)" style="{S['card.neutral']}" vertex="1" parent="ec2-a-grp">
  <mxGeometry width="260" height="{card_height(T, 2)}" as="geometry"/>
</mxCell>
<mxCell id="ec2-a-icon" value="" style="{S['icon.service'].format(res='ec2', fill=AWS_ICON_FILL['compute'])}" vertex="1" parent="ec2-a-grp">
  <mxGeometry x="14" y="14" width="32" height="32" as="geometry"/>
</mxCell>
```
""")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tokens", default=str(DEFAULT_TOKENS))
    ap.add_argument("--out-dir", default=str(HERE))
    a = ap.parse_args()
    T = load_tokens(a.tokens)
    S = styles(T)
    out = pathlib.Path(a.out_dir)
    (out / "house-style-drawio.md").write_text(addendum(T, S, a.tokens.replace(str(pathlib.Path.home()), "~")))
    (out / "house-style.xml").write_text(library(T, S, [r for r in T["role"]]))
    print(f"wrote {out/'house-style-drawio.md'} and {out/'house-style.xml'} ({len(S)} styles)")


if __name__ == "__main__":
    main()
