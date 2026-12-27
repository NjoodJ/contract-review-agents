import re
from typing import Any, Dict, List

from config import FIXED_CHUNK_CHARS, MAX_SECTION_CHARS, MIN_SECTION_CHARS
from constants import HEADING_PATTERN


HEADING_RE = re.compile(HEADING_PATTERN, re.VERBOSE)


def _heading_offsets(text: str) -> List[int]:
    offsets = [0]
    position = 0

    for line in text.splitlines(keepends=True):
        if position and HEADING_RE.match(line):
            offsets.append(position)
        position += len(line)

    return sorted(set(offsets))


def _merge_small_blocks(blocks: List[List[int]], max_chars: int, min_chars: int) -> List[List[int]]:
    merged: List[List[int]] = []

    for start, end in blocks:
        if merged:
            last_start, last_end = merged[-1]
            fits = end - last_start <= max_chars
            too_small = (end - start < min_chars) or (last_end - last_start < min_chars)

            if fits and too_small:
                merged[-1][1] = end
                continue

        merged.append([start, end])

    return merged


def _cap_long_blocks(text: str, blocks: List[List[int]], max_chars: int) -> List[List[int]]:
    capped: List[List[int]] = []

    for start, end in blocks:
        if end - start <= max_chars:
            capped.append([start, end])
            continue

        cursor = start
        while cursor < end:
            limit = min(cursor + max_chars, end)
            cut = text.rfind("\n\n", cursor, limit) if limit < end else end

            if cut <= cursor:
                cut = limit

            capped.append([cursor, cut])
            cursor = cut

    return capped


def split_sections(
    text: str,
    max_chars: int = MAX_SECTION_CHARS,
    min_chars: int = MIN_SECTION_CHARS,
) -> List[Dict[str, Any]]:
    text = text or ""
    bounds = _heading_offsets(text) + [len(text)]
    blocks = [[bounds[i], bounds[i + 1]] for i in range(len(bounds) - 1)]

    blocks = _merge_small_blocks(blocks, max_chars, min_chars)
    blocks = _cap_long_blocks(text, blocks, max_chars)

    sections = []
    for start, end in blocks:
        if not text[start:end].strip():
            continue

        sections.append({
            "section_id": len(sections),
            "start":      start,
            "end":        end,
            "text":       text[start:end],
        })

    return sections


def split_fixed(text: str, size: int = FIXED_CHUNK_CHARS) -> List[Dict[str, Any]]:
    text = text or ""
    sections = []

    for index, start in enumerate(range(0, len(text), size)):
        sections.append({
            "section_id": index,
            "start":      start,
            "end":        min(start + size, len(text)),
            "text":       text[start : start + size],
        })

    return sections


def span_intact(sections: List[Dict[str, Any]], start: int, length: int) -> bool:
    end = start + length
    return any(section["start"] <= start and end <= section["end"] for section in sections)
