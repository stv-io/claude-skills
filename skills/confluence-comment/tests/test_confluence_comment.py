"""Offline tests for bin/confluence-comment: no network, no credentials."""
import importlib.machinery
import importlib.util
import pathlib
import types

import pytest

BIN = pathlib.Path(__file__).resolve().parents[1] / "bin" / "confluence-comment"
loader = importlib.machinery.SourceFileLoader("confluence_comment", str(BIN))
spec = importlib.util.spec_from_loader("confluence_comment", loader)
cc = importlib.util.module_from_spec(spec)
loader.exec_module(cc)

PAGE = "https://example.atlassian.net/wiki/spaces/DOC/pages/123456/Some+Title"


def test_inline_markup():
    assert cc.to_storage("a `x<y>` **b** *c* [d](https://e.f/?a=1&b=2)") == (
        '<p>a <code>x&lt;y&gt;</code> <strong>b</strong> <em>c</em> '
        '<a href="https://e.f/?a=1&amp;b=2">d</a></p>')


def test_code_span_is_not_formatted():
    assert cc.to_storage("`**not bold**`") == "<p><code>**not bold**</code></p>"


def test_blocks():
    md = "### Head\n\npara one\ncontinued\n\n- a\n- b\n  more b\n\n1. x\n2. y\n\n> q **b**\n\n```\n<raw> & co\n```"
    assert cc.to_storage(md) == (
        "<h3>Head</h3><p>para one continued</p><ul><li>a</li><li>b more b</li></ul>"
        "<ol><li>x</li><li>y</li></ol><blockquote><p>q <strong>b</strong></p></blockquote>"
        "<pre>&lt;raw&gt; &amp; co</pre>")


def test_parse_ref_page_url_and_bare_id():
    assert cc.parse_ref(PAGE, None, "page") == ("example.atlassian.net", "123456")
    assert cc.parse_ref("123456", "other.atlassian.net", "page") == ("other.atlassian.net", "123456")
    with pytest.raises(SystemExit):
        cc.parse_ref("123456", None, "page")


def test_parse_ref_parent_needs_focused_comment():
    assert cc.parse_ref(PAGE + "?focusedCommentId=987", None, "parent") == ("example.atlassian.net", "987")
    with pytest.raises(SystemExit):
        cc.parse_ref(PAGE, None, "parent")


def test_front_matter(tmp_path):
    f = tmp_path / "01.md"
    f.write_text('---\ntype: inline   # comment\nselection: "a: b"\n---\nBody\n')
    _, meta, body = cc.parse_file(str(f))
    assert meta == {"type": "inline", "selection": "a: b"}
    assert body == "Body"


def test_mark_posted_then_post_refuses(tmp_path):
    f = tmp_path / "01.md"
    f.write_text("---\ntype: footer\npage: " + PAGE + "\n---\nBody\n")
    text, _, _ = cc.parse_file(str(f))
    cc.mark_posted(str(f), text, "42", "https://example.atlassian.net/wiki/x")
    _, meta, body = cc.parse_file(str(f))
    assert meta["posted_id"] == "42" and meta["posted_url"].endswith("/x") and body == "Body"
    with pytest.raises(SystemExit, match="already posted"):
        cc.cmd_post({}, types.SimpleNamespace(file=str(f)))


def test_skipped_refuses(tmp_path):
    f = tmp_path / "02.md"
    f.write_text("---\ntype: footer\npage: " + PAGE + "\nskipped: not needed\n---\nBody\n")
    with pytest.raises(SystemExit, match="skipped"):
        cc.cmd_post({}, types.SimpleNamespace(file=str(f)))


def test_page_plain_joins_inline_marks_and_splits_blocks():
    storage = "<p>Edit <code>README.md</code> so it</p><p>next</p><ac:parameter ac:name='x'>hidden</ac:parameter>"
    text = cc.page_plain(storage)
    assert "Edit README.md so it" in text
    assert "it next" in text
    assert "hidden" not in text


def test_files_from_sorts_markdown(tmp_path):
    for n in ("02.md", "01.md", "notes.txt"):
        (tmp_path / n).write_text("x")
    assert [pathlib.Path(p).name for p in cc.files_from([str(tmp_path)])] == ["01.md", "02.md"]
