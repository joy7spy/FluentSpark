import json
import re
from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


def _inline(s):
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", s)
    return s


@register.filter
def md(text):
    """Tiny, safe markdown: ## headings, - bullets, **bold**, *italic*. Input is escaped first."""
    out, in_list = [], False
    for raw in str(text or "").splitlines():
        line = escape(raw.strip())
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append(f"<li>{_inline(line[2:])}</li>")
            continue
        if in_list:
            out.append("</ul>"); in_list = False
        if line.startswith("## "):
            out.append(f"<h3>{_inline(line[3:])}</h3>")
        elif line:
            out.append(f"<p>{_inline(line)}</p>")
    if in_list:
        out.append("</ul>")
    return mark_safe("".join(out))


@register.filter
def paragraphs(text):
    return [p.strip() for p in str(text or "").split("\n\n") if p.strip()]


@register.filter
def jsonparse(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return {}


@register.filter
def get_item(d, key):
    return d.get(key) if hasattr(d, "get") else None


@register.filter
def initial(text):
    return (str(text)[:1] or "?").upper()
