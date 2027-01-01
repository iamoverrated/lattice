"""Micron (.mu) to safe HTML parser for NomadNet pages."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Any

_HEX3_RE = re.compile(r"^[0-9a-fA-F]{3}$")
_HEX6_RE = re.compile(r"^[0-9a-fA-F]{6}$")
_FILE_EXT_RE = re.compile(
    r"\.(?:png|jpe?g|gif|webp|svg|mp3|ogg|opus|wav|flac|mp4|webm|pdf|zip|tar|gz|xz|bz2|7z|bin|iso|apk|deb|rpm)$",
    re.IGNORECASE,
)
_INLINE_FMT_RE = re.compile(
    r"`(?:[!*_fba]|FT[0-9a-fA-F]{6}|BT[0-9a-fA-F]{6}|F[0-9a-fA-F]{6}|B[0-9a-fA-F]{6}|F[0-9a-fA-F]{3}|B[0-9a-fA-F]{3}|`)"
)
_REFRESH_RE = re.compile(r"`\{([^}]*)\}")


@dataclass
class _InlineState:
    bold: bool = False
    italic: bool = False
    underline: bool = False
    literal: bool = False
    fg: str | None = None
    bg: str | None = None
    align: str | None = None

    def reset_styles(self) -> None:
        self.bold = False
        self.italic = False
        self.underline = False
        self.literal = False
        self.fg = None
        self.bg = None

    def css_style(self) -> str:
        parts: list[str] = []
        if self.fg:
            parts.append(f"color:{self.fg}")
        if self.bg:
            parts.append(f"background-color:{self.bg};padding:0 2px;border-radius:2px")
        return ";".join(parts)


def _expand_color(code: str) -> str | None:
    if _HEX3_RE.match(code):
        return f"#{code[0]*2}{code[1]*2}{code[2]*2}"
    if _HEX6_RE.match(code):
        return f"#{code}"
    return None


def _resolve_link_target(target: str, current_node: str | None) -> tuple[str, bool]:
    """Return (resolved_target, is_external_http)."""
    t = target.strip()
    if t.startswith(("http://", "https://")):
        return t, True
    if current_node:
        if t in ("", ":", ":/", "/"):
            return f"{current_node}/page/index.mu", False
        if t.startswith(":/"):
            return f"{current_node}{t[1:]}", False
        if t.startswith(":"):
            return f"{current_node}/page/{t[1:].lstrip('/')}", False
        if t.startswith("/"):
            return f"{current_node}{t}", False
        if ":" not in t and not t.startswith("#"):
            return f"{current_node}/page/{t.lstrip('/')}", False
    return t, False


_LINK_TARGET_SEP_RE = re.compile(r"`(?=(?::|/|https?://|lxmf://|[0-9a-fA-F]{32}))")


def _split_link_inner(inner: str) -> tuple[str, str, str]:
    """Split Micron link inner text into (label, target, fields) without stripping tags from target/fields."""
    m = _LINK_TARGET_SEP_RE.search(inner)
    if m is not None:
        raw_label = inner[: m.start()]
        rest = inner[m.end() :]
        label = _INLINE_FMT_RE.sub("", raw_label).strip()
        if "`" in rest:
            target, fields = rest.split("`", 1)
        else:
            target, fields = rest, ""
        return label, target, fields

    cleaned = _INLINE_FMT_RE.sub("", inner)
    parts = cleaned.split("`")
    if len(parts) == 1:
        label = parts[0].strip()
        return label, label, ""
    if len(parts) == 2:
        return parts[0].strip(), parts[1], ""
    return parts[0].strip(), parts[1], "`".join(parts[2:])


def _render_link(inner: str, current_node: str | None) -> str:
    label, target, fields = _split_link_inner(inner)

    label_text = html.escape(label.strip() or target.strip(), quote=True)
    resolved, is_external = _resolve_link_target(target, current_node)
    safe_target = html.escape(resolved, quote=True)

    if is_external:
        return (
            f'<a class="mu-link mu-link-ext" href="{safe_target}" '
            f'target="_blank" rel="noopener noreferrer">{label_text}</a>'
        )

    fields_attr = (
        f' data-mu-fields="{html.escape(fields.strip(), quote=True)}"'
        if fields.strip()
        else ""
    )
    is_file_link = (
        "/file/" in resolved
        or "/files/" in resolved
        or bool(_FILE_EXT_RE.search(resolved.split("?")[0]))
    )
    file_attr = ' data-mu-file="true"' if is_file_link else ""
    return (
        f'<a class="mu-link" href="#" data-mu-target="{safe_target}"'
        f'{fields_attr}{file_attr}>{label_text}</a>'
    )


def _render_field(inner: str) -> str:
    """Parse `<name|default> or `<name`default> or `<width|name|default>."""
    backtick_default: str | None = None
    if "`" in inner:
        inner, backtick_default = inner.split("`", 1)
    parts = inner.split("|")
    input_type = "text"
    width_attr = ""
    field_name = ""
    default_val = backtick_default if backtick_default is not None else ""

    if len(parts) == 1:
        field_name = parts[0].strip()
    elif len(parts) == 2:
        first, second = parts[0].strip(), parts[1]
        if first.isdigit():
            width_attr = f' style="max-width:{max(4, min(int(first), 80))}ch"'
            field_name = second.strip()
        elif first in ("!", "*"):
            input_type = "password"
            field_name = second.strip()
        else:
            field_name = first
            if backtick_default is None:
                default_val = second
    else:
        first, second = parts[0].strip(), parts[1].strip()
        rest = "|".join(parts[2:])
        if first in ("?", "^") and len(parts) >= 3:
            kind = "checkbox" if first == "?" else "radio"
            name_attr = html.escape(second, quote=True)
            val_attr = html.escape(parts[2].strip(), quote=True)
            lbl = html.escape(parts[3].strip() if len(parts) > 3 else parts[2].strip(), quote=True)
            checked_attr = " checked" if len(parts) > 4 and parts[4].strip() == "*" else ""
            return (
                f'<label class="mu-choice">'
                f'<input type="{kind}" class="mu-choice-input" name="{name_attr}" '
                f'data-mu-field="{name_attr}" value="{val_attr}"{checked_attr} /> {lbl}</label>'
            )
        if first in ("!", "*"):
            input_type = "password"
            field_name = second
            default_val = rest
        elif first.isdigit():
            width_attr = f' style="max-width:{max(4, min(int(first), 80))}ch"'
            field_name = second
            default_val = rest
        else:
            field_name = first
            default_val = f"{second}|{rest}"

    safe_name = html.escape(field_name, quote=True)
    safe_val = html.escape(default_val, quote=True)
    return (
        f'<input type="{input_type}" class="mu-input" name="{safe_name}" '
        f'data-mu-field="{safe_name}" value="{safe_val}" '
        f'placeholder="{safe_name}"{width_attr} />'
    )


def _render_inline(line: str, state: _InlineState, current_node: str | None) -> str:
    """Parse inline Micron tags on a single line into safe HTML."""
    out: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(line)

    def flush_buf() -> None:
        if not buf:
            return
        text = html.escape("".join(buf), quote=False)
        buf.clear()

        if state.bold:
            text = f"<strong>{text}</strong>"
        if state.italic:
            text = f"<em>{text}</em>"
        if state.underline:
            text = f"<u>{text}</u>"
        if state.literal:
            text = f'<code class="mu-inline-code">{text}</code>'
        css = state.css_style()
        if css:
            text = f'<span style="{css}">{text}</span>'
        out.append(text)

    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n and line[i + 1] in ("`", "[", "]"):
            buf.append(line[i + 1])
            i += 2
            continue

        if ch != "`":
            buf.append(ch)
            i += 1
            continue

        if i + 1 >= n:
            buf.append("`")
            i += 1
            continue

        nxt = line[i + 1]
        if nxt == "=":
            flush_buf()
            state.literal = not state.literal
            i += 2
        elif state.literal:
            buf.append(ch)
            i += 1
        elif nxt == "`":
            flush_buf()
            state.reset_styles()
            i += 2
        elif nxt == "!":
            flush_buf()
            state.bold = not state.bold
            i += 2
        elif nxt == "*":
            flush_buf()
            state.italic = not state.italic
            i += 2
        elif nxt == "_":
            flush_buf()
            state.underline = not state.underline
            i += 2
        elif nxt == "f":
            flush_buf()
            state.fg = None
            i += 2
        elif nxt == "b":
            flush_buf()
            state.bg = None
            i += 2
        elif nxt in ("F", "B"):
            color = None
            step = 0
            if i + 9 <= n and line[i + 2] == "T":
                color = _expand_color(line[i + 3 : i + 9])
                step = 9
            if color is None and i + 8 <= n:
                color = _expand_color(line[i + 2 : i + 8])
                step = 8
            if color is None and i + 5 <= n:
                color = _expand_color(line[i + 2 : i + 5])
                step = 5
            if color:
                flush_buf()
                if nxt == "F":
                    state.fg = color
                else:
                    state.bg = color
                i += step
            else:
                buf.append(ch)
                i += 1
        elif nxt in ("c", "r", "l", "a"):
            flush_buf()
            state.align = {"c": "center", "r": "right", "l": "left", "a": None}[nxt]
            i += 2
        elif nxt == "[":
            end = line.find("]", i + 2)
            if end != -1:
                flush_buf()
                out.append(_render_link(line[i + 2 : end], current_node))
                i = end + 1
            else:
                buf.append(ch)
                i += 1
        elif nxt == "<":
            end = line.find(">", i + 2)
            if end != -1:
                flush_buf()
                out.append(_render_field(line[i + 2 : end]))
                i = end + 1
            else:
                buf.append(ch)
                i += 1
        else:
            buf.append(ch)
            i += 1

    flush_buf()
    return "".join(out)


def parse_micron(source: str, current_node: str | None = None) -> str:
    """Convert Micron (.mu) markup into sanitized HTML."""
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    html_parts: list[str] = ['<div class="mu-doc">']
    state = _InlineState()
    in_literal = False
    literal_lines: list[str] = []
    section_depth = 0

    for raw_line in lines:
        stripped = raw_line.strip()

        if stripped == "`=":
            if in_literal:
                escaped = html.escape("\n".join(literal_lines), quote=False)
                html_parts.append(f'<pre class="mu-pre"><code>{escaped}</code></pre>')
                literal_lines.clear()
                in_literal = False
            else:
                in_literal = True
            continue

        if in_literal:
            literal_lines.append(raw_line)
            continue

        if raw_line.startswith("#"):
            continue

        if stripped == "<":
            section_depth = 0
            continue

        if raw_line.startswith(">>>"):
            section_depth = 3
            content = _render_inline(raw_line[3:].lstrip(), state, current_node)
            html_parts.append(f'<h3 class="mu-h3">{content}</h3>')
            continue
        if raw_line.startswith(">>"):
            section_depth = 2
            content = _render_inline(raw_line[2:].lstrip(), state, current_node)
            html_parts.append(f'<h2 class="mu-h2">{content}</h2>')
            continue
        if raw_line.startswith(">"):
            section_depth = 1
            content = _render_inline(raw_line[1:].lstrip(), state, current_node)
            html_parts.append(f'<h1 class="mu-h1">{content}</h1>')
            continue

        if stripped == "-" or (len(stripped) == 2 and stripped.startswith("-")):
            html_parts.append('<hr class="mu-hr" />')
            continue

        if stripped == "":
            html_parts.append('<div class="mu-spacer"></div>')
            continue

        refresh_match = _REFRESH_RE.search(raw_line)
        if refresh_match:
            spec = refresh_match.group(1)
            r_parts = spec.split("`")
            if len(r_parts) >= 2:
                r_target, _ = _resolve_link_target(r_parts[0], current_node)
                try:
                    r_sec = max(0.5, float(r_parts[1].strip()))
                except ValueError:
                    r_sec = 5.0
            else:
                r_target = f"{current_node}/page/index.mu" if current_node else ""
                try:
                    r_sec = max(0.5, float(r_parts[0].strip()))
                except ValueError:
                    r_sec = 5.0
            if r_target:
                html_parts.append(
                    f'<div class="mu-refresh" data-mu-refresh="{html.escape(r_target, quote=True)}" '
                    f'data-mu-interval="{r_sec}" hidden></div>'
                )
            raw_line = _REFRESH_RE.sub("", raw_line)
            if not raw_line.strip():
                continue

        rendered = _render_inline(raw_line, state, current_node)
        classes = ["mu-line"]
        if section_depth > 0:
            classes.append(f"mu-indent-{section_depth}")
        if state.align:
            classes.append(f"mu-align-{state.align}")
        html_parts.append(f'<p class="{" ".join(classes)}">{rendered}</p>')

    if in_literal and literal_lines:
        escaped = html.escape("\n".join(literal_lines), quote=False)
        html_parts.append(f'<pre class="mu-pre"><code>{escaped}</code></pre>')

    html_parts.append("</div>")
    return "\n".join(html_parts)


def _parse_link_run(inner: str, current_node: str | None) -> dict[str, Any]:
    label, target, fields = _split_link_inner(inner)

    resolved, is_external = _resolve_link_target(target, current_node)
    is_file = (
        not is_external
        and (
            "/file/" in resolved
            or "/files/" in resolved
            or bool(_FILE_EXT_RE.search(resolved.split("?")[0]))
        )
    )
    return {
        "kind": "link",
        "label": label.strip() or target.strip(),
        "target": resolved,
        "external": is_external,
        "is_file": is_file,
        "fields": fields.strip(),
    }


def _parse_field_run(inner: str) -> dict[str, Any]:
    backtick_default: str | None = None
    if "`" in inner:
        inner, backtick_default = inner.split("`", 1)
    parts = inner.split("|")
    field_type = "text"
    field_name = ""
    default_val = backtick_default if backtick_default is not None else ""
    label = ""
    checked = False

    if len(parts) == 1:
        field_name = parts[0].strip()
    elif len(parts) == 2:
        first, second = parts[0].strip(), parts[1]
        if first.isdigit():
            field_name = second.strip()
        elif first in ("!", "*"):
            field_type = "password"
            field_name = second.strip()
        else:
            field_name = first
            if backtick_default is None:
                default_val = second
    else:
        first, second = parts[0].strip(), parts[1].strip()
        rest = "|".join(parts[2:])
        if first in ("?", "^"):
            field_type = "checkbox" if first == "?" else "radio"
            field_name = second
            default_val = parts[2].strip()
            label = parts[3].strip() if len(parts) > 3 else default_val
            checked = len(parts) > 4 and parts[4].strip() == "*"
        elif first in ("!", "*"):
            field_type = "password"
            field_name = second
            default_val = rest
        elif first.isdigit():
            field_name = second
            default_val = rest
        else:
            field_name = first
            default_val = f"{second}|{rest}"

    return {
        "kind": "field",
        "field_type": field_type,
        "name": field_name,
        "value": default_val,
        "label": label,
        "checked": checked,
    }


def _parse_inline_runs(
    line: str,
    state: _InlineState,
    current_node: str | None,
) -> list[dict[str, Any]]:
    runs: list[dict[str, Any]] = []
    buf: list[str] = []
    i = 0
    n = len(line)

    def flush_buf() -> None:
        if not buf:
            return
        runs.append(
            {
                "kind": "text",
                "text": "".join(buf),
                "bold": state.bold,
                "italic": state.italic,
                "underline": state.underline,
                "literal": state.literal,
                "fg": state.fg,
                "bg": state.bg,
            }
        )
        buf.clear()

    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n and line[i + 1] in ("`", "[", "]"):
            buf.append(line[i + 1])
            i += 2
            continue
        if ch != "`":
            buf.append(ch)
            i += 1
            continue
        if i + 1 >= n:
            buf.append("`")
            i += 1
            continue

        nxt = line[i + 1]
        if nxt == "=":
            flush_buf()
            state.literal = not state.literal
            i += 2
        elif state.literal:
            buf.append(ch)
            i += 1
        elif nxt == "`":
            flush_buf()
            state.reset_styles()
            i += 2
        elif nxt == "!":
            flush_buf()
            state.bold = not state.bold
            i += 2
        elif nxt == "*":
            flush_buf()
            state.italic = not state.italic
            i += 2
        elif nxt == "_":
            flush_buf()
            state.underline = not state.underline
            i += 2
        elif nxt == "f":
            flush_buf()
            state.fg = None
            i += 2
        elif nxt == "b":
            flush_buf()
            state.bg = None
            i += 2
        elif nxt in ("F", "B"):
            color = None
            step = 0
            if i + 9 <= n and line[i + 2] == "T":
                color = _expand_color(line[i + 3 : i + 9])
                step = 9
            if color is None and i + 8 <= n:
                color = _expand_color(line[i + 2 : i + 8])
                step = 8
            if color is None and i + 5 <= n:
                color = _expand_color(line[i + 2 : i + 5])
                step = 5
            if color:
                flush_buf()
                if nxt == "F":
                    state.fg = color
                else:
                    state.bg = color
                i += step
            else:
                buf.append(ch)
                i += 1
        elif nxt in ("c", "r", "l", "a"):
            flush_buf()
            state.align = {"c": "center", "r": "right", "l": "left", "a": None}[nxt]
            i += 2
        elif nxt == "[":
            end = line.find("]", i + 2)
            if end != -1:
                flush_buf()
                runs.append(_parse_link_run(line[i + 2 : end], current_node))
                i = end + 1
            else:
                buf.append(ch)
                i += 1
        elif nxt == "<":
            end = line.find(">", i + 2)
            if end != -1:
                flush_buf()
                runs.append(_parse_field_run(line[i + 2 : end]))
                i = end + 1
            else:
                buf.append(ch)
                i += 1
        else:
            buf.append(ch)
            i += 1

    flush_buf()
    return runs


def parse_micron_ast(source: str, current_node: str | None = None) -> list[dict[str, Any]]:
    """Convert Micron (.mu) markup into a structured AST for native QML rendering."""
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: list[dict[str, Any]] = []
    state = _InlineState()
    in_literal = False
    literal_lines: list[str] = []
    section_depth = 0

    for raw_line in lines:
        stripped = raw_line.strip()

        if stripped == "`=":
            if in_literal:
                blocks.append({"type": "pre", "text": "\n".join(literal_lines)})
                literal_lines.clear()
                in_literal = False
            else:
                in_literal = True
            continue

        if in_literal:
            literal_lines.append(raw_line)
            continue

        if raw_line.startswith("#"):
            continue

        if stripped == "<":
            section_depth = 0
            continue

        if raw_line.startswith(">>>"):
            section_depth = 3
            blocks.append(
                {
                    "type": "heading",
                    "level": 3,
                    "runs": _parse_inline_runs(raw_line[3:].lstrip(), state, current_node),
                }
            )
            continue
        if raw_line.startswith(">>"):
            section_depth = 2
            blocks.append(
                {
                    "type": "heading",
                    "level": 2,
                    "runs": _parse_inline_runs(raw_line[2:].lstrip(), state, current_node),
                }
            )
            continue
        if raw_line.startswith(">"):
            section_depth = 1
            blocks.append(
                {
                    "type": "heading",
                    "level": 1,
                    "runs": _parse_inline_runs(raw_line[1:].lstrip(), state, current_node),
                }
            )
            continue

        if stripped == "-" or (len(stripped) == 2 and stripped.startswith("-")):
            blocks.append({"type": "hr"})
            continue

        if stripped == "":
            blocks.append({"type": "spacer"})
            continue

        refresh_match = _REFRESH_RE.search(raw_line)
        if refresh_match:
            spec = refresh_match.group(1)
            r_parts = spec.split("`")
            if len(r_parts) >= 2:
                r_target, _ = _resolve_link_target(r_parts[0], current_node)
                try:
                    r_sec = max(0.5, float(r_parts[1].strip()))
                except ValueError:
                    r_sec = 5.0
            else:
                r_target = f"{current_node}/page/index.mu" if current_node else ""
                try:
                    r_sec = max(0.5, float(r_parts[0].strip()))
                except ValueError:
                    r_sec = 5.0
            if r_target:
                blocks.append({"type": "refresh", "target": r_target, "interval": r_sec})
            raw_line = _REFRESH_RE.sub("", raw_line)
            if not raw_line.strip():
                continue

        runs = _parse_inline_runs(raw_line, state, current_node)
        blocks.append(
            {
                "type": "line",
                "indent": section_depth,
                "align": state.align or "left",
                "runs": runs,
            }
        )

    if in_literal and literal_lines:
        blocks.append({"type": "pre", "text": "\n".join(literal_lines)})

    return blocks
