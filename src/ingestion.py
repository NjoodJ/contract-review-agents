"""
Ingestion: split a contract into reviewable sections.

This stage fails on parsing, not on reasoning, which is why it is plain
code and not an agent. Contracts are numbered documents: "12.", "12.3",
"Section 7", "ARTICLE IV". Splitting on that structure keeps each clause in
one piece. Splitting on character count cuts clauses in half, and a clause
cut in half is a clause the extraction agent cannot see whole.

The evaluation measures exactly that: how many gold clause spans survive
intact inside a single section, structure-aware versus fixed-size.
"""

import re
from dataclasses import dataclass

HEADING_RE = re.compile(
    r"""^\s*(
        (ARTICLE|Article)\s+[IVXLC\d]+      # ARTICLE IV, Article 3
      | (SECTION|Section)\s+\d+(\.\d+)*     # Section 7, Section 7.2
      | \d{1,2}(\.\d{1,2}){0,3}\.?\s+\S     # 12. / 12.3 / 1.2.3 Heading
      | [A-Z][A-Z \-&]{3,60}$               # ALL-CAPS HEADING LINE
    )""",
    re.VERBOSE,
)


@dataclass
class Section:
    section_id: int
    start: int
    end: int
    text: str


# ---------- structure aware ----------

def _heading_offsets(text: str) -> list[int]:
    offsets, pos = [0], 0
    for line in text.splitlines(keepends=True):
        if pos and HEADING_RE.match(line):
            offsets.append(pos)
        pos += len(line)
    return sorted(set(offsets))


def split_sections(text: str, max_chars: int = 6000, min_chars: int = 200) -> list[Section]:
    """
    Split on headings, then merge tiny fragments into their neighbour and
    cap section size so each one fits comfortably in a model's context.
    """
    bounds = _heading_offsets(text) + [len(text)]
    raw = [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]

    merged: list[list[int]] = []
    for start, end in raw:
        if merged and (end - merged[-1][0] <= max_chars) and (
            end - start < min_chars or merged[-1][1] - merged[-1][0] < min_chars
        ):
            merged[-1][1] = end
        else:
            merged.append([start, end])

    # A single heading block longer than max_chars is split on paragraph
    # breaks, never mid-paragraph.
    final: list[tuple[int, int]] = []
    for start, end in merged:
        if end - start <= max_chars:
            final.append((start, end))
            continue
        cursor = start
        while cursor < end:
            limit = min(cursor + max_chars, end)
            cut = text.rfind("\n\n", cursor, limit) if limit < end else end
            if cut <= cursor:
                cut = limit
            final.append((cursor, cut))
            cursor = cut

    return [
        Section(i, s, e, text[s:e])
        for i, (s, e) in enumerate(final)
        if text[s:e].strip()
    ]


# ---------- fixed size baseline ----------

def split_fixed(text: str, size: int = 2000) -> list[Section]:
    """Character-count split. Used only as the evaluation baseline."""
    return [
        Section(i, s, min(s + size, len(text)), text[s:s + size])
        for i, s in enumerate(range(0, len(text), size))
    ]


def span_intact(sections: list[Section], start: int, length: int) -> bool:
    """True if the span [start, start+length) sits entirely in one section."""
    end = start + length
    return any(sec.start <= start and end <= sec.end for sec in sections)
