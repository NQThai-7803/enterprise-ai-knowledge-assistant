"""How much of each chunk the embedding model never sees (Việc 1c). Measures only.

Chunks are sized in tiktoken tokens; multilingual-e5-small counts its own and cuts at 512,
"passage: " and the two special tokens included. Extraction and chunking are the pipeline's own;
only the tokenizer file is read, so no model is loaded and nothing is downloaded.

    python scripts/diagnostics/embedding_truncation.py --tokenizer <snapshot>/tokenizer.json \
        eval-data/corpus-v3/*.pdf
"""

from __future__ import annotations

import argparse
import asyncio
import glob
import statistics
import sys
from pathlib import Path
from types import SimpleNamespace

from tokenizers import Tokenizer

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.config import get_settings  # noqa: E402
from app.document_processing.chunking.factory import create_document_chunker  # noqa: E402
from app.document_processing.extraction_router import create_extraction_router  # noqa: E402

LIMIT = 512  # sentence_bert_config.json, max_seq_length


def in_no_vector(tail: str, following: str) -> str:
    """The part of a cut tail that the next chunk's overlap does not repeat."""
    if tail.strip() in following:
        return ""
    for size in range(min(len(tail), len(following)), 0, -1):
        if tail.endswith(following[:size]):
            return tail[:-size]
    return tail


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("pdfs", nargs="+")
    args = parser.parse_args()
    settings = get_settings()
    prefix = settings.embedding_passage_prefix
    tokenizer = Tokenizer.from_file(args.tokenizer)
    tokenizer.no_truncation()
    tokenizer.no_padding()
    router, chunker = create_extraction_router(settings), create_document_chunker(settings)

    print(
        f"target {settings.chunk_target_tokens}, max {settings.chunk_max_tokens}, "
        f"overlap {settings.chunk_overlap_tokens} tiktoken; limit {LIMIT} e5; prefix {prefix!r}"
    )
    print("| Document | Chunks | Median | Max | Over 512 | Tokens cut | In no vector |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    rows: list[tuple[int, int, int]] = []  # (e5 tokens, tiktoken tokens, tokens in no vector)
    for path in sorted(p for pattern in args.pdfs for p in glob.glob(pattern)):
        data = Path(path).read_bytes()
        metadata = SimpleNamespace(mime_type="application/pdf", document_id=None)
        chunks = chunker.chunk(await router.extract_document(metadata, data)).chunks
        mine = []
        for index, chunk in enumerate(chunks):
            encoded = tokenizer.encode(prefix + chunk.text)
            total = len(encoded.ids)
            unseen = 0
            if total > LIMIT:
                # Kept: <s>, the first LIMIT - 2 tokens, </s>.
                cut_at = encoded.offsets[LIMIT - 1][0] - len(prefix)
                following = chunks[index + 1].text if index + 1 < len(chunks) else ""
                tail = in_no_vector(chunk.text[cut_at:], following)
                unseen = len(tokenizer.encode(tail, add_special_tokens=False).ids) if tail else 0
            mine.append((total, chunk.token_count, unseen))
        print(line(Path(path).stem.split("_")[0] + " " + Path(path).stem.rsplit("_", 1)[1], mine))
        rows += mine
    print(line("**All**", rows))
    everything = sum(total for total, _, _ in rows)
    cut = sum(max(0, total - LIMIT) for total, _, _ in rows)
    print(
        f"cut {cut}/{everything} = {cut / everything:.1%}; in no vector {sum(r[2] for r in rows)}"
    )
    ratios = [total / tiktoken for total, tiktoken, _ in rows]
    print(f"e5 per tiktoken: median {statistics.median(ratios):.2f}, max {max(ratios):.2f}")
    print(
        f"tiktoken per chunk: median {statistics.median(r[1] for r in rows)}, "
        f"max {max(r[1] for r in rows)}"
    )


def line(name: str, rows: list[tuple[int, int, int]]) -> str:
    totals = [total for total, _, _ in rows]
    return (
        f"| {name} | {len(rows)} | {statistics.median(totals):.0f} | {max(totals)} "
        f"| {sum(t > LIMIT for t in totals)} | {sum(max(0, t - LIMIT) for t in totals)} "
        f"| {sum(unseen for _, _, unseen in rows)} |"
    )


if __name__ == "__main__":
    asyncio.run(main())
