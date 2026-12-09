"""Build the translation pilot list from the pinned full corpus."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3

from livingbible.deliberation import Context, retrieve_passage
from livingbible.translation import RECORD_KEY_FIELDS, SourceGroups


def build_pilot_list(root):
    database = root / "data/corpus.sqlite"
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("SELECT mode FROM corpus").fetchone()[0] != "full":
            raise ValueError("The pilot list requires the full corpus.")
        ctx = Context(db, root)
        source_groups = SourceGroups(db, root)
        entries = {}
        for topic in ctx.topics.values():
            for role in ("primary", "counter"):
                for reference in topic[f"{role}_passages"]:
                    passage = retrieve_passage(ctx, reference, role, topic["id"])
                    citations = [citation for witness in passage.get("witnesses", [])
                                 for citation in witness["citations"]]
                    citations.extend(row["citation"] for row in passage.get("context", []))
                    for citation in citations:
                        key = source_groups.key(citation)
                        if key is None:
                            raise ValueError(f"Could not resolve a source group for {reference}.")
                        entries[key] = {**dict(zip(RECORD_KEY_FIELDS, key, strict=True)),
                                        "content_hash": citation["content_hash"]}
    return [entries[key] for key in sorted(entries)]


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    entries = build_pilot_list(root)
    path = root / "data/curated/translation/pilot.json"
    path.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(entries)} source groups to {path.relative_to(root)}.")
