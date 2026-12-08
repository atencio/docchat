from app.services.chunker import build_chunks, normalize_text, split_text
from app.services.dto import PageText
from app.repositories.chunk_repository import build_or_tsquery


def test_short_text_is_single_chunk() -> None:
    assert split_text("hello world", 100, 20) == ["hello world"]


def test_chunks_respect_size_and_overlap() -> None:
    text = " ".join(f"word{i}" for i in range(400))
    chunks = split_text(text, 200, 40)
    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)
    # consecutive chunks share some trailing/leading words (overlap)
    for left, right in zip(chunks, chunks[1:]):
        assert set(left.split()[-3:]) & set(right.split()[:8])
    # nothing is lost: every word appears in at least one chunk
    assert {w for c in chunks for w in c.split()} == set(text.split())


def test_never_starts_mid_word() -> None:
    text = " ".join(["supercalifragilistic"] * 60)
    for chunk in split_text(text, 150, 30):
        assert all(word == "supercalifragilistic" for word in chunk.split())


def test_build_chunks_keeps_page_numbers_and_global_index() -> None:
    pages = [PageText(1, "A" * 10), PageText(3, "B " * 400)]
    chunks = build_chunks(pages, 200, 40)
    assert chunks[0].page_number == 1 and chunks[0].chunk_index == 0
    assert all(c.page_number == 3 for c in chunks[1:])
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_normalize_joins_hyphenated_line_breaks() -> None:
    assert normalize_text("inter-\nnational   text") == "international text"


def test_tsquery_builder_is_safe_and_or_joined() -> None:
    assert build_or_tsquery("What is pgvector; DROP TABLE x?") == "what | pgvector | drop | table"
    assert build_or_tsquery("a b c") is None
