from pathlib import Path

from utils.sections import span_intact, split_fixed, split_sections


SAMPLE = (Path(__file__).parent.parent / "examples" / "sample_contract.txt").read_text()


def test_sections_cover_whole_document():
    sections = split_sections(SAMPLE, min_chars=1)

    assert sections[0]["start"] == 0
    assert sections[-1]["end"] == len(SAMPLE)

    for current, following in zip(sections, sections[1:]):
        assert current["end"] == following["start"]


def test_numbered_headings_start_new_sections():
    sections = split_sections(SAMPLE, min_chars=1)
    starts = [section["text"].lstrip()[:2] for section in sections]

    assert "4." in starts


def test_structure_aware_keeps_clause_that_fixed_split_cuts():
    clause = "Provider's liability for breach of its data protection obligations shall be unlimited"
    start = SAMPLE.index(clause)

    assert span_intact(split_sections(SAMPLE), start, len(clause))
    assert not span_intact(split_fixed(SAMPLE, size=start + 20), start, len(clause))


def test_long_block_is_capped():
    text = "\n\n".join(["word " * 100] * 30)
    sections = split_sections(text, max_chars=1500)

    assert all(len(section["text"]) <= 1500 for section in sections)
