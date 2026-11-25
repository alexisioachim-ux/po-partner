# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Render a document of docs/ as a condensed HTML page beside its Markdown.

The Markdown stays the master; the page is generated from it and never edited
by hand. The page shows what is true now: a section marked `<!-- not-in-html -->`
(retired numbers, the change log) is left out, and each item shows one line
with its detail folded under it.

Usage, from v2/:  python3 code/scripts/render_docs_html.py docs/BRD.md [docs/HLD.md ...]
Standard library only, so it runs on the Mac's system Python (3.9).

What the Markdown follows:
- an item is one bullet: `- **BRD-101 — Headline.** Detail. *Must · C1 · BRD-012 · proposed*`;
  the closing italic holds its tags: a MoSCoW priority, the brief's capabilities
  (C1 to C9), the IDs it traces to, « proposed » while it waits for a decision, and for a check
  its result (« ok », « in part », « pending », « failed »);
- `<!-- not-in-html -->` on the line before a heading leaves that section out;
- the first paragraph starting with « Version » gives the version, the date and the lead;
- a ```mermaid block becomes a diagram drawn in the reader's browser; any other ``` block shows as code;
- in the LLD every numbered `##` section is an item, `LLD-0nn` for section n;
- a line holding only tags in italics right under a heading gives that section's traces;
- a table with the columns « Capability » and « Block » becomes the brief's panel at the top,
  not repeated in its section; a capability no item names is reported as a warning.
"""

from __future__ import annotations

import html
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

TEMPLATE = Path(__file__).with_name("docs_page_template.html")
SKIP_NEXT_SECTION = "<!-- not-in-html -->"
DOCUMENT_OF_CODE = {
    "BRD": "BRD",
    "HLD": "HLD",
    "ARC": "ARCHITECTURE",
    "LLD": "LLD",
    "TST": "TEST_BOOK",
    "RMP": "ROADMAP",
}
CODE_OF_DOCUMENT = {document: code for code, document in DOCUMENT_OF_CODE.items()}
PRIORITIES = ("Must", "Should", "Could", "Won't")
PROPOSED = "proposed"
RESULTS = ("ok", "in part", "pending", "failed")
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)  # fmt: skip

HEADING = re.compile(r"^(?P<marks>#{1,3}) (?P<text>.+)$")
NUMBERED_TITLE = re.compile(r"^(?P<number>\d+(?:\.\d+)*)\.? (?P<title>.+)$")
VERSION_LINE = re.compile(
    r"^Version (?P<version>\S+), (?P<date>\d{4}-\d{2}-\d{2})\. ?(?P<lead>.*)$"
)
ITEM_LINE = re.compile(r"^- \*\*(?P<id>[A-Z]{3}-\d{3}) — (?P<headline>.+?)\*\*\s*(?P<rest>.*)$")
TRAILING_TAGS = re.compile(r"\s*\*(?P<tags>[^*]+)\*$")
ITEM_ID = re.compile(r"\b(?P<code>BRD|HLD|ARC|LLD|TST|RMP)-\d{3}\b")
SECTION_REFERENCE = re.compile(
    r"(?:\b(?P<document>BRD|HLD|LLD|ARCHITECTURE|TEST_BOOK|ROADMAP) )?§(?P<number>\d+(?:\.\d+)*)"
)
CAPABILITY = re.compile(r"^C\d$")
CAPABILITY_CELL = re.compile(r"^(?P<capability>C\d) — (?P<label>.+)$")
BULLET = re.compile(r"^- (?P<text>.+)$")
NUMBERED = re.compile(r"^\d+\. (?P<text>.+)$")
CODE_SPAN = re.compile(r"(`[^`]+`)")
TAG_LINE = re.compile(r"^\*(?P<tags>[^*]+)\*$")
# Documents where every numbered `##` section is an item (CLAUDE.md rule 9: `LLD-0nn` is section n).
SECTION_ITEM_DOCUMENTS = {"LLD"}
SECTION_HEADING = re.compile(r"^## (?P<number>\d+)\. (?P<title>.+)$")
# Mermaid draws the diagrams in the reader's browser; offline, the diagram's source shows instead.
MERMAID_SCRIPTS = (
    '<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>\n'
    "<script>if (window.mermaid) mermaid.initialize({ startOnLoad: true, securityLevel: 'strict', "
    "theme: matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'neutral' });</script>"
)


@dataclass
class Item:
    """One numbered item: its headline, its detail and its tags."""

    item_id: str
    headline: str
    detail: str
    priority: str = ""
    capabilities: list[str] = field(default_factory=list)
    traces: list[str] = field(default_factory=list)
    proposed: bool = False
    result: str = ""


@dataclass
class Block:
    """A run of lines of one kind inside a section: paragraph, bullets, numbered, table or items."""

    kind: str
    entries: list = field(default_factory=list)


@dataclass
class Section:
    """A numbered heading (## or ###) with its blocks and, for ##, its subsections."""

    level: int
    number: str
    title: str
    anchor: str
    item_id: str = ""
    traces: list[str] = field(default_factory=list)
    blocks: list[Block] = field(default_factory=list)
    children: list[Section] = field(default_factory=list)


@dataclass
class Document:
    """A document of docs/ as read from its Markdown."""

    source: Path
    code: str
    title: str = ""
    copyright: str = ""
    version: str = ""
    date: str = ""
    lead: str = ""
    sections: list[Section] = field(default_factory=list)

    def blocks(self, kind: str) -> list[Block]:
        """Every block of one kind, in reading order."""
        return [
            block
            for section in self.sections
            for part in [section, *section.children]
            for block in part.blocks
            if block.kind == kind
        ]

    def items(self) -> list[Item]:
        """Every item shown on the page, in reading order."""
        return [item for block in self.blocks("items") for item in block.entries]

    def section_items(self) -> list[Section]:
        """The sections that are items themselves (the LLD's), in reading order."""
        return [section for section in self.sections if section.item_id]

    def item_count(self) -> int:
        """How many items the page shows, bullet items and section items together."""
        return len(self.items()) + len(self.section_items())


# Reading the Markdown


def parse_document(source: Path) -> Document:
    """Read a Markdown document into sections and blocks, leaving out the marked sections."""
    document = Document(source=source, code=CODE_OF_DOCUMENT.get(source.stem, source.stem))
    current: Section | None = None
    paragraph: list[str] = []
    previous_kind = ""
    skip_marked = False
    skipped_level = 0

    def close_paragraph() -> None:
        nonlocal paragraph
        if paragraph and current is not None:
            current.blocks.append(Block("paragraph", [" ".join(paragraph)]))
        paragraph = []

    def add(kind: str, entry: object) -> None:
        nonlocal previous_kind
        close_paragraph()
        if current.blocks and current.blocks[-1].kind == kind and previous_kind == kind:
            current.blocks[-1].entries.append(entry)
        else:
            current.blocks.append(Block(kind, [entry]))
        previous_kind = kind

    fence: list[str] | None = None  # the lines of an open ``` block, its language first

    for raw_line in source.read_text(encoding="utf-8").splitlines():
        line = raw_line.rstrip()
        if fence is not None or line.startswith("```"):
            if fence is None:
                close_paragraph()
                fence = [line[3:].strip()]
            elif line.startswith("```"):
                if current is not None and not skipped_level:
                    current.blocks.append(Block("code", [(fence[0], "\n".join(fence[1:]))]))
                fence, previous_kind = None, ""
            else:
                fence.append(line)
            continue
        heading = HEADING.match(line)
        if heading:
            close_paragraph()
            previous_kind = ""
            level = len(heading["marks"])
            if level == 1:
                document.title = heading["text"]
                continue
            if skipped_level and level > skipped_level:
                continue
            skipped_level = 0
            if skip_marked:
                skip_marked, skipped_level = False, level
                continue
            current = new_section(level, heading["text"], document.code)
            if level == 2 or not document.sections:
                document.sections.append(current)
            else:
                document.sections[-1].children.append(current)
            continue
        if skipped_level:
            continue
        if line == SKIP_NEXT_SECTION:
            close_paragraph()
            skip_marked = True
        elif line.startswith("<!--"):
            continue
        elif not line.strip():
            close_paragraph()
            previous_kind = ""
        elif current is None:
            read_preamble(document, line)
        elif not current.blocks and not paragraph and (traces := section_traces(line)) is not None:
            current.traces = traces
        elif item := ITEM_LINE.match(line):
            add("items", parse_item(item))
        elif bullet := BULLET.match(line):
            add("bullets", bullet["text"])
        elif numbered := NUMBERED.match(line):
            add("numbered", numbered["text"])
        elif line.startswith("|"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if not all(set(cell) <= set("-: ") for cell in cells):
                add("table", cells)
        else:
            paragraph.append(line.strip())
            previous_kind = "paragraph"
    close_paragraph()
    return document


def read_preamble(document: Document, line: str) -> None:
    """Take the copyright line, the version, the date and the lead from above the first section."""
    if line.startswith("*Copyright"):
        document.copyright = line.strip("*")
    elif version := VERSION_LINE.match(line):
        document.version, document.date, document.lead = (
            version["version"],
            version["date"],
            version["lead"],
        )


def new_section(level: int, text: str, code: str) -> Section:
    """A section from its heading text; the anchor is its number, or a slug of an unnumbered title."""
    numbered = NUMBERED_TITLE.match(text)
    number, title = (numbered["number"], numbered["title"]) if numbered else ("", text)
    anchor = "s-" + (number.replace(".", "-") if number else slug(title))
    is_item = code in SECTION_ITEM_DOCUMENTS and level == 2 and number.isdigit()
    item_id = f"{code}-{int(number):03d}" if is_item else ""
    return Section(level=level, number=number, title=title, anchor=anchor, item_id=item_id)


def section_traces(line: str) -> list[str] | None:
    """The IDs of a line that holds only item IDs in italics, else None."""
    tags = TAG_LINE.match(line)
    if not tags:
        return None
    tokens = [token.strip() for token in tags["tags"].split("·")]
    return tokens if all(ITEM_ID.fullmatch(token) for token in tokens) else None


def parse_item(match: re.Match) -> Item:
    """An item from its bullet; the closing italic is read as tags only when every part is a tag."""
    item = Item(
        item_id=match["id"], headline=match["headline"].rstrip("."), detail=match["rest"].strip()
    )
    tags = TRAILING_TAGS.search(item.detail)
    if not tags:
        return item
    tokens = [token.strip() for token in tags["tags"].split("·")]
    if not all(is_tag(token) for token in tokens):
        return item
    item.detail = item.detail[: tags.start()].strip()
    for token in tokens:
        if token in PRIORITIES:
            item.priority = token
        elif token == PROPOSED:
            item.proposed = True
        elif token in RESULTS:
            item.result = token
        elif CAPABILITY.match(token):
            item.capabilities.append(token)
        else:
            item.traces.append(token)
    return item


def is_tag(token: str) -> bool:
    """Whether a word of the closing italic is a tag: priority, status, result, capability or item ID."""
    return bool(
        token in PRIORITIES
        or token == PROPOSED
        or token in RESULTS
        or CAPABILITY.match(token)
        or ITEM_ID.fullmatch(token)
    )


def slug(text: str) -> str:
    """Lowercase ASCII words joined by hyphens, for anchors."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def headline_index(folder: Path) -> dict[str, str]:
    """Every item's headline across the documents, for the tooltips of the links."""
    index = {}
    for source in folder.glob("*.md"):
        code = CODE_OF_DOCUMENT.get(source.stem, "")
        for line in source.read_text(encoding="utf-8").splitlines():
            item = ITEM_LINE.match(line)
            section = SECTION_HEADING.match(line) if code in SECTION_ITEM_DOCUMENTS else None
            if item:
                index[item["id"]] = re.sub(r"[*`]", "", item["headline"]).rstrip(".")
            elif section:
                index[f"{code}-{int(section['number']):03d}"] = re.sub(
                    r"[*`]", "", section["title"]
                )
    return index


# Writing the page


class InlineRenderer:
    """Turns a line of Markdown into HTML: emphasis, code, links to items and sections."""

    def __init__(self, document: Document, headlines: dict[str, str]) -> None:
        """Bind the renderer to the document it renders and the headlines of all documents."""
        self.document = document
        self.headlines = headlines
        self.rendered_ids = {item.item_id for item in document.items()}
        self.rendered_ids |= {section.item_id for section in document.section_items()}
        self.folder = document.source.parent

    def __call__(self, text: str) -> str:
        """The HTML of a line, its code spans left as written."""
        return "".join(
            f"<code>{html.escape(part[1:-1])}</code>"
            if CODE_SPAN.fullmatch(part)
            else self.text(part)
            for part in CODE_SPAN.split(text)
        )

    def text(self, text: str) -> str:
        """The HTML of plain text: emphasis, then links to sections and items."""
        text = html.escape(french_spacing(text), quote=False)
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"<em>\1</em>", text)
        text = SECTION_REFERENCE.sub(self.section_link, text)
        return ITEM_ID.sub(lambda match: self.item_link(match.group(0)), text)

    def item_link(self, item_id: str) -> str:
        """A link to an item, on this page or on a page already generated; plain text otherwise."""
        title = html.escape(self.headlines.get(item_id, ""), quote=True)
        code = item_id[:3]
        if code == self.document.code:
            href = f"#{item_id}" if item_id in self.rendered_ids else ""
        else:
            page = f"{DOCUMENT_OF_CODE[code]}.html"
            href = f"{page}#{item_id}" if (self.folder / page).exists() else ""
        if not href:
            return f'<span class="ref" title="{title}">{item_id}</span>'
        return f'<a class="ref" href="{href}" title="{title}">{item_id}</a>'

    def section_link(self, match: re.Match) -> str:
        """A link to a section, on this page or on a page already generated; plain text otherwise."""
        document, number = match["document"], match["number"]
        label = f"{document} §{number}" if document else f"§{number}"
        anchor = "s-" + number.replace(".", "-")
        if not document or CODE_OF_DOCUMENT.get(document) == self.document.code:
            return f'<a href="#{anchor}">{label}</a>'
        if (self.folder / f"{document}.html").exists():
            return f'<a href="{document}.html#{anchor}">{label}</a>'
        return label


def french_spacing(text: str) -> str:
    """No-break spaces inside the French labels the text quotes, so « » and « ? » never start a line."""
    text = re.sub(r" ([;!?])", " \\1", text)
    text = re.sub(r" ([:»])", " \\1", text)
    return text.replace("« ", "« ")


def render_page(document: Document, headlines: dict[str, str]) -> str:
    """The whole page: the template filled with the document's header, panels and sections."""
    inline = InlineRenderer(document, headlines)
    items = document.items()
    eyebrow, _, rest = document.title.partition(" — ")
    title = rest or eyebrow
    priorities = [
        priority for priority in PRIORITIES if any(item.priority == priority for item in items)
    ]
    replacements = {
        "{{PAGE_TITLE}}": html.escape(f"{document.code} · {title}"),
        "{{SOURCE}}": f"docs/{document.source.name}",
        "{{EYEBROW}}": html.escape(eyebrow),
        "{{CODE}}": document.code,
        "{{TITLE}}": html.escape(title),
        "{{META}}": render_meta(document, items),
        "{{LEAD}}": inline(document.lead),
        "{{BRIEF}}": render_brief(document, items),
        "{{FILTERS}}": render_filters(priorities, any(item.proposed for item in items)),
        "{{COUNT}}": f"{document.item_count()} items",
        "{{TOC}}": render_toc(document),
        "{{BODY}}": "\n".join(render_section(section, inline) for section in document.sections),
        "{{COPYRIGHT}}": html.escape(document.copyright),
        "{{SCRIPTS}}": MERMAID_SCRIPTS if has_diagram(document) else "",
    }
    page = TEMPLATE.read_text(encoding="utf-8")
    for placeholder, value in replacements.items():
        page = page.replace(placeholder, value)
    return page


def has_diagram(document: Document) -> bool:
    """Whether the document holds a Mermaid diagram, so the page loads the script that draws it."""
    return any(block.entries[0][0] == "mermaid" for block in document.blocks("code"))


def render_meta(document: Document, items: list[Item]) -> str:
    """The line under the title: version, date, and how many items, Musts and proposals."""
    parts = []
    if document.version:
        parts.append(f"<span>Version <b>{html.escape(document.version)}</b></span>")
    if document.date:
        year, month, day = (int(part) for part in document.date.split("-"))
        parts.append(f"<span>{day} {MONTHS[month - 1]} {year}</span>")
    parts.append(f"<span><b>{document.item_count()}</b> items</span>")
    musts = sum(item.priority == "Must" for item in items)
    if musts:
        parts.append(f"<span><b>{musts}</b> Must</span>")
    proposed = sum(item.proposed for item in items)
    if proposed:
        parts.append(
            f'<span class="meta-proposed"><b>{proposed}</b> proposed, awaiting a decision</span>'
        )
    return "\n".join(parts)


def is_brief_table(header: list[str]) -> bool:
    """Whether a table lists the brief's capabilities: it becomes the panel at the top of the page."""
    return "Capability" in header and "Block" in header


def uncovered_capabilities(document: Document) -> list[str]:
    """The brief's capabilities that no item names in its tags."""
    named = {capability for item in document.items() for capability in item.capabilities}
    listed = [
        cell["capability"]
        for table in (block.entries for block in document.blocks("table"))
        if is_brief_table(table[0])
        for row in table[1:]
        if (cell := CAPABILITY_CELL.match(row[table[0].index("Capability")]))
    ]
    return [capability for capability in listed if capability not in named]


def render_brief(document: Document, items: list[Item]) -> str:
    """The brief's capabilities by block, each one a filter, from the table that lists them."""
    for table in (block.entries for block in document.blocks("table")):
        header = table[0]
        if not is_brief_table(header):
            continue
        capability_column, block_column = header.index("Capability"), header.index("Block")
        blocks: dict[str, list[str]] = {}
        for row in table[1:]:
            cell = CAPABILITY_CELL.match(row[capability_column])
            if cell:
                blocks.setdefault(row[block_column], []).append(render_capability(cell, items))
        columns = "".join(
            f'<div class="brief-block"><h3>{html.escape(name)}</h3>{"".join(buttons)}</div>'
            for name, buttons in blocks.items()
        )
        total = sum(len(buttons) for buttons in blocks.values())
        return (
            '<section class="brief" aria-label="The brief"><div class="brief-head">'
            f"<h2>The brief: {total} capabilities</h2><span>Click one to see what answers it</span></div>"
            f'<div class="brief-grid">{columns}</div></section>'
        )
    return ""


def render_capability(cell: re.Match, items: list[Item]) -> str:
    """One capability of the brief as a filter button, with the number of items tagged with it."""
    capability = cell["capability"]
    label = html.escape(french_spacing(cell["label"]))
    count = sum(capability in item.capabilities for item in items)
    return (
        f'<button class="brief-capability" type="button" data-capability="{capability}" '
        f'aria-pressed="false"><span class="cap">{capability}</span>'
        f'<span>{label}</span><span class="count">{count}</span></button>'
    )


def render_filters(priorities: list[str], has_proposed: bool) -> str:
    """The toolbar's toggles: one per priority the document uses, and « Proposed » when any item waits."""
    labels = [(priority_key(priority), priority) for priority in priorities]
    if has_proposed:
        labels.append(("proposed", "Proposed"))
    return "\n".join(
        f'<button class="toggle" type="button" data-filter="{key}" aria-pressed="false">{label}</button>'
        for key, label in labels
    )


def render_toc(document: Document) -> str:
    """The contents: every numbered section and subsection, linked to its anchor."""
    links = []
    for section in document.sections:
        for part in [section, *section.children]:
            title = html.escape(french_spacing(part.title))
            links.append(
                f'<a class="toc-{part.level}" href="#{part.anchor}">'
                f'<span class="n">{part.number}</span><span>{title}</span></a>'
            )
    return "\n".join(links)


def render_section(section: Section, inline: InlineRenderer) -> str:
    """A section with its heading, its blocks and its subsections."""
    tag = "h2" if section.level == 2 else "h3"
    number = f'<span class="num">{section.number}</span>' if section.number else ""
    content = [render_block(block, inline) for block in section.blocks]
    content += [render_section(child, inline) for child in section.children]
    if section.traces:
        traces = ", ".join(inline.item_link(trace) for trace in section.traces)
        content.insert(0, f'<p class="section-traces">Traces to {traces}</p>')
    classes = f"sec sec-{section.level}" + (" item" if section.item_id else "")
    attributes = ' data-prio="" data-capabilities=""' if section.item_id else ""
    heading_id = f' id="{section.item_id}"' if section.item_id else ""
    return (
        f'<section class="{classes}"{attributes} id="{section.anchor}">'
        f"<{tag}{heading_id}>{number}<span>{inline(section.title)}</span></{tag}>\n"
        + "\n".join(content)
        + "</section>"
    )


def render_block(block: Block, inline: InlineRenderer) -> str:
    """A block as HTML; everything but items is prose, hidden while the reader filters."""
    if block.kind == "code":
        language, text = block.entries[0]
        if language == "mermaid":
            return (
                f'<div class="prose diagram"><pre class="mermaid">{html.escape(text)}</pre></div>'
            )
        return f'<pre class="prose code"><code>{html.escape(text)}</code></pre>'
    if block.kind == "items":
        rows = "\n".join(render_item(item, inline) for item in block.entries)
        return f'<div class="items">{rows}</div>'
    if block.kind in ("bullets", "numbered"):
        tag = "ul" if block.kind == "bullets" else "ol"
        entries = "".join(f"<li>{inline(entry)}</li>" for entry in block.entries)
        return f'<{tag} class="prose">{entries}</{tag}>'
    if block.kind == "table":
        header, *rows = block.entries
        if is_brief_table(header):
            return ""
        head = "".join(f"<th>{inline(cell)}</th>" for cell in header)
        body = "".join(
            "<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in row) + "</tr>" for row in rows
        )
        return (
            f'<div class="prose table-wrap"><table><thead><tr>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>"
        )
    return f'<p class="prose">{inline(block.entries[0])}</p>'


def render_item(item: Item, inline: InlineRenderer) -> str:
    """An item as one row; its detail and traces fold under it, and an item without either does not fold."""
    chips = []
    if item.priority:
        chips.append(
            f'<span class="prio prio-{priority_key(item.priority)}">{item.priority}</span>'
        )
    chips += [f'<span class="cap">{capability}</span>' for capability in item.capabilities]
    if item.proposed:
        chips.append(f'<span class="proposed">{PROPOSED}</span>')
    if item.result:
        chips.append(f'<span class="result result-{slug(item.result)}">{item.result}</span>')
    attributes = (
        f' id="{item.item_id}" data-prio="{priority_key(item.priority)}"'
        f' data-capabilities="{" ".join(item.capabilities)}"'
        + (" data-proposed" if item.proposed else "")
    )
    row = (
        f'<span class="item-id">{item.item_id}</span><span class="item-head">{inline(item.headline)}</span>'
        f'<span class="item-tags">{"".join(chips)}</span>'
    )
    detail = f"<p>{inline(item.detail)}</p>" if item.detail else ""
    if item.traces:
        traces = ", ".join(inline.item_link(trace) for trace in item.traces)
        detail += f'<p class="item-traces">Traces to {traces}</p>'
    if not detail:
        return f'<div class="item item-flat"{attributes}><div class="item-row">{row}</div></div>'
    return (
        f'<details class="item"{attributes}><summary class="item-row">{row}</summary>'
        f'<div class="item-detail">{detail}</div></details>'
    )


def priority_key(priority: str) -> str:
    """A priority as a lowercase key for classes and filters: « Won't » becomes « wont »."""
    return priority.lower().replace("'", "")


def main(arguments: list[str]) -> int:
    """Render each Markdown document named on the command line beside itself."""
    if not arguments:
        print(__doc__)
        return 2
    for name in arguments:
        source = Path(name)
        document = parse_document(source)
        page = render_page(document, headline_index(source.parent))
        target = source.with_suffix(".html")
        target.write_text(page, encoding="utf-8")
        print(f"{target}: {document.item_count()} items, {len(page) // 1024} KB")
        for capability in uncovered_capabilities(document):
            print(f"warning: {source.name}: no item answers {capability}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
