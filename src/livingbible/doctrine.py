"""Load checked Catholic teaching summaries and textual-variant records."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import urldefrag, urlsplit
from urllib.request import urlopen


def _load_records(root, name, key):
    path = root / "data" / "curated" / name
    records = {}
    for record in json.loads(path.read_text(encoding="utf-8")):
        identity = key(record)
        if identity in records:
            raise ValueError(f"Duplicate record {identity!r} in {path.name}.")
        records[identity] = record
    return records


def load_doctrine(root):
    """Index the reference-only catalog by document ID and paragraph."""
    return _load_records(root, "doctrine.json", lambda row: (row["document_id"], row["paragraph"]))


def load_variants(root):
    """Index textual-variant evidence by its stable identifier."""
    return _load_records(root, "variants.json", lambda row: row["id"])


class PageParagraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paragraphs = []
        self.parts = None

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.handle_endtag("p")
            self.parts = []
        elif tag == "br" and self.parts is not None:
            self.parts.append(" ")

    def handle_data(self, data):
        if self.parts is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "p" and self.parts is not None:
            self.paragraphs.append(" ".join("".join(self.parts).split()))
            self.parts = None


def paragraph_numbers(html, document_id):
    """Find numbered paragraphs in the official English document formats."""
    if document_id == "CCC":
        marker = re.compile(r"^([1-9][0-9]{3})\s+\S")
    elif document_id == "DV":
        marker = re.compile(r"^([1-9][0-9]?)\.\s+\S")
    else:
        raise ValueError(f"Unknown document {document_id!r}.")

    page = PageParagraphs()
    page.feed(html)
    page.close()
    page.handle_endtag("p")
    found = set()
    for paragraph in page.paragraphs:
        if document_id == "DV" and paragraph == "NOTES":
            break
        match = marker.match(paragraph)
        if match:
            number = int(match[1])
            found.add(number)
            # The Vatican English index page places CCC 2436 in the same HTML paragraph as 2435.
            if document_id == "CCC" and number == 2435 and re.search(r"\. 2436\s+\S", paragraph):
                found.add(2436)
    return found


def _require_official_url(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "www.vatican.va":
        raise ValueError("Expected an official Vatican HTTPS page.")


def _audit_page(page):
    document_id, url = page
    retrieved_on = datetime.now(UTC).date().isoformat()
    digest = None
    try:
        _require_official_url(url)
        with urlopen(url, timeout=20) as response:
            _require_official_url(response.geturl())
            data = response.read()
            digest = sha256(data).hexdigest()
            html = data.decode(response.headers.get_content_charset() or "utf-8")
        return retrieved_on, digest, paragraph_numbers(html, document_id), None
    except (OSError, ValueError, LookupError) as error:
        return retrieved_on, digest, set(), str(error)


def _audit_identity(entry):
    return (entry["document_id"], entry["paragraph"], entry["url"],
            entry["page_sha256"], entry["summary_sha256"])


def _paragraph_identity(entry):
    return entry["document_id"], entry["paragraph"]


def _write_audit(output, records):
    staged = NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False)
    path = Path(staged.name)
    try:
        with staged:
            json.dump(records, staged, indent=2)
            staged.write("\n")
        path.replace(output)
    finally:
        path.unlink(missing_ok=True)


def audit_doctrine(root):
    """Refresh paragraph locations through the fetch command."""
    catalog = list(load_doctrine(root).values())
    output = root / "data" / "curated" / "doctrine-audit.json"
    previous = _load_records(root, output.name, _paragraph_identity) if output.is_file() else {}
    previous = {key: row for key, row in previous.items() if row["paragraph_located"]}
    pages = [(entry["document_id"], urldefrag(entry["url"]).url) for entry in catalog]
    unique_pages = list(dict.fromkeys(pages))
    with ThreadPoolExecutor(max_workers=4) as workers:
        results = dict(zip(unique_pages, workers.map(_audit_page, unique_pages), strict=True))

    successful = {}
    for entry, page in zip(catalog, pages, strict=True):
        retrieved_on, digest, numbers, error = results[page]
        located = entry["paragraph"] in numbers
        record = {
            "document_id": entry["document_id"],
            "paragraph": entry["paragraph"],
            "url": entry["url"],
            "retrieved_on": retrieved_on,
            "page_sha256": digest,
            "paragraph_located": located,
            "summary_sha256": sha256(entry["summary"].encode("utf-8")).hexdigest(),
        }
        if located:
            identity = _paragraph_identity(record)
            earlier = previous.get(identity)
            if earlier and _audit_identity(earlier) == _audit_identity(record) and "summary_comparison" in earlier:
                record["summary_comparison"] = earlier["summary_comparison"]
            successful[identity] = record
        status = "located" if located else "missing"
        print(f"{entry['document_id']} {entry['paragraph']} {status} {entry['url']}")
        if error:
            print(f"  Page error: {error}")

    complete = len(successful) == len(catalog)
    merged = successful if complete else previous.copy()
    if not complete:
        for identity, record in successful.items():
            earlier = previous.get(identity, {})
            # Keep checked evidence if a partial refresh would lose its comparison.
            if "summary_comparison" not in earlier or "summary_comparison" in record:
                merged[identity] = record
    print(f"Located {len(successful)} of {len(catalog)} paragraphs across {len(unique_pages)} pages.")
    compared = sum(record.get("summary_comparison", {}).get("result") == "pass" for record in merged.values())
    print(f"Retained {compared} manual summary comparisons for the same pages and summaries.")
    if successful:
        _write_audit(output, list(merged.values()))
        print("Wrote data/curated/doctrine-audit.json.")
    return int(not complete)

