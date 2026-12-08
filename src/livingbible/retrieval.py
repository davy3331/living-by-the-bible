"""Read verses, context, and text search results from the local corpus."""

from collections import defaultdict
from functools import lru_cache
import json
import sqlite3

from .crosswalk import same_label_source
from .refs import label_key, location_key, parse_reference


# Whole title groups checked against the pinned Swete Psalter. Text hashes
# distinguish headings from verses with the same label in full and fixture imports.
_SWETE_PSALM_HEADINGS = frozenset("""
00a579cb3c372df108670e96f4a27cb0809fcdaf26c7ba177b1837fa489fa1f0
00c3483d0f0d3bff9764151341b5188919027ec7af20419847895ecce8245993
07f7f250e79aba8c8b4496d973235336862cf8bd6d99ba322176b36e5662458b
08fd9beb56e35c5da4885898d01b4dd7a6eab7a08ca5d60464a8d8f8d78ffcd2
0afd75708f7ac14f54550e6dd35aeca42b29410d5d612689f16519941f3a0edd
0bb3aaef7ec368e606cd2a777c0ee3b523b6f00612b5102fd21d7f20733a9b48
124f340c08810e357550e2b3e2c7a9b7fcbddf4983dece05fc28edabe0ef1f63
148d55b233e1833e542020a15aad1e44f07babb0853be1be4c20af2d95451834
15b4ec716b0acc3f8378e38edec0e1d46f3f42b97ab5d56b93905a71cf2501e0
1f727da0acbf796b0941ea05ed03ef4d8fd9d3b863b962c4715e6694edfd77f6
1fc52bea36c997168cf361ee621f511bc83791ecdf7171d4df552bb3df43c032
20f513289e60a965efe3990c754143ddeeb2a048a6f818b83e6b61801098786e
22b770f35c9a1596a444ad5ba027cbe3f1bd4374be1b7e68919672b916271ba6
23b052aaec0eabe7a216a67cd240b8900a0317ae6e351413ac3cedf4ebc120cd
254c13903803fa4d25d9e2c66a108fb68102b25a4017c520fc9427d72068805c
26b625794092fabcae2b596c2333c7643b70e1c3966785dc21f89a84991b5c3c
26b9fdaaf1508b5e39efb10b9d8861c2b3ddfd12b9e30850dc06ae4ebe77fd6b
26bcf3f7e7c1aa3e4e5bb62808e844d26b5f2584a59f3e17aa409dbb92b6b962
2760629c6db9976af84d503cc9381545711f18cd5b4780b40e5f7e3550ee814b
29f0feb9ec8026fa5989d09379cde082c2c342ce53acd001a5aac92c2a58cf66
2a580abd263d2b9141edaf0c1362e7e33bdfcf593fe7642b66b9b21a63ca1a5d
2b148e2eb7373dd338d00af569732b4c12595e01929699b46becff207a395cca
2b186d8282cf8483a3c0ba8a24b6cdbb2b2a1d0b844acae9c17dfffad85eee50
2cbf42f14cb087ba54a087c4c9dcb3929d1fddd934fe69aca94c336a8bae3165
3181e9db11252d97de7130fecc9515ebbc8222a6b4499db8e376383b4d61076c
378645c7de1cec081cc09a5cb8ec880107ed77be4e2cdde2de68d19317dc0617
393ee4a3700cb175597091ffb70066ad76593374bc85476b4c1a9254f150ccc5
3c5e2f49c62a5eaf7466e5dda4f4bb0defce589921217c225584645c62ebb705
3e7ab679a6ecf2ca267694297cba736715bdc7e4fa41875f05435333b384c0a5
40e0ede746278a40dfee4b81ff3f03ea129721383688739e0cfb831326fda58f
423daef8f04c9e117b113e4c3d7f9d540b54f9baea65c8aac108658733293978
43bec786a29afa08c7b8c2d63e76e851b812ed9ad211f4faf21d8ae51928746b
4ddc61d053acbf19b091d9125f47c22ea195f8bc013a12ed55218e4fcebc0a8e
56335e58a914cea0d31df6d51550e4e6a739a21c5ea7b6a90da957d1543f8b8b
5c6620ef0c0d585fbe2d998cd314604c5465ce951027d4b6d57dfeead3b5b831
5ccf32a054b0dcd3228eb629c49a8b5525e95dec432efd25578d0dc47ac62990
5e1adc92f55d2d72453de3ce582a6cd9277b85a2a31af61ab876104d1d97f84c
5f503d60f328dfe3b5e8bfee5f1907c4388663b694178151a6a3d8deaea4fc2a
617562ae0cc49bdcecb4c667ed0da196818d001fe97704168385c1c7b686289f
61caf0cde6574e8da412eec640b191be2bcbca3ce2ff4d7884ba805d410c76b6
63e093da834780f1251ac946dd56087e0e1afeded911cae8d7936d8183303e22
6b47094c836ee4ccaecb80e30337759d83e314acea08dbbb886064b9fb1cd701
6b952e5ebc5b04578fb1eb62163a786187613142f53fa01abe5ce8af0fdd2657
6d3d49b925656e509ffaa8ac3144881ffb8e547d90f023e658988d2c60618349
6f7ad4dd6bf1b86aa730cf87b96e67d6e1a056431704bf74904a35256b7470fb
70619fb3b752c2e6b1c930bcec6bba469f97f0c9daa27b2291858cbc7e2e71d2
74131d9b168279d5192675a47cfc3a442b4a0eb9c0c442da00f0897a24fd06ac
74a958dc51ecc237f7dcfca3c76b84fac8bc9ae64dde9b19c4ecf01ab378152b
74f004ab6bffcbeb680cd5da80219b77298534fad58a9b4c2928a7b19f97eebf
7605096c00813eedce42ac28108626c1b24ab447dce545e368a16ac8bd30f204
7b7a1767db7ca8fbbf274bac434c8a7d45f4231e11629b3dac7a90167b7bb5cb
7be8f722eba881732f97609250a162e0cb15237a0f12e39a9c16e2c4ba70a1f8
7d9e4b7157b24a347f2c099898208eefa8cc6ba35f9a6edf2a8367ec8c80c03c
7eaa282405342e46104fe1798f00af9c4c39ff97cda242d9e816f95e039b5d9c
7f0ba1076f53d1267da6a9076657970f629cf0c910599989dc1faaba4d692c98
7fd728b6a4c98244b22446e39a175d4821275e34b5f2f955b1c2db62f62ef2d6
83ffd7d1460e63c2201d3a8d6275f1f6f0733faff8522fded1134cfdc22fe48a
891d2561aa44b5ba21c65dffc4a581dbdf1cd7ff0e865bb90c48bb521ad355a8
8cc1a1b622851cde85f2f0a421324fc055b56899f2261a575f8740c99d1e9312
8f1c95221a55cfbda96e056cf26fbff91c777ae17b9d52f607107098f531e007
8f35503eeec80c80589bf72e56d73f504459562b88f15ec05786fcf46ade680a
96ccd911c5247bcd184e8cc264725e22c195da594890bb677910e054c062dc24
98859a24fe4ab9ef48c22adcf95fb29304cdaea7933a7761302bacdf69fa2fbc
9a5622a8d27a792d7d28e28bf17eb9041801dd063fc9c42016ead749c1b17b19
9b19cd981f302d2d93b04c758c75285b8e7ef9f8578fbe55ff955aad9824f9a5
9deae12b1397fafd09fa65711b0cf3ed24b40cbd18ce7d71dc6fe8de1df6fdd4
a0946a5790c2ea43e684852542c94acef7c9d9187bcf379f76a81d572d3c628e
a212dd5b641873ddb6b947e018879c26ea31d537c51a01ac92b67415d0c64b73
a79314d78943bfcc04e7b60a2b7f0220cbfd4f3ad64f72098b2fc3f37b6ecb93
aa4f0dc7b2b6710673cb66d454b8443a2b3a8d35f8cbf84b86ac5819dffbba12
ab70fe75e180c77ed2c053c320e83457564a91db64852a6fb0ac3133a779463b
acc972f5095c86ad061084415577c927d8b67baf74b59f5dee6266056cc9b624
af21e39e3fcc442ffa3278c615188fa81177f38390ba35e90ec80dcb9069e5a3
b3744288c282f0806ae01da4dea80f5fa0b1b8c493f8d58f6c57e7b2ba984bb4
b3e3b1ae5804150cefee3347087ca9253e2cfdbf0f27c7c58438398e48b5ea1f
b47325d144379608f6231a33a67794f9c9ce54b415ebe23193fa33d77bffbea8
b4f333fe28ab9704421937ac80ba61ba9b5f037bac12e994e5f4b07c48417c87
b78fbaecd93e8682bd4e47341443bd239436f484bd4be2f5bb926146d524707f
b84ead723c9b341cc2682656823d14753fbed2154af44cf21cf1be8d785a58e6
ba2c0894dfb13c5e4ca81342e1f6c8794c78e945dee74d7a2fc80c02b6195248
be07aa193ececdf1ad3103ddf81b6592afe470e1da2d86ed4cecbcae2cb8a6ff
bfecb60245e05172396f235eda1529e6455b6028b6e3efa0fa4efce85d748d24
c09c4658fad93a90f93e2ff34b93ce9521a704c285bf4c26fb6da2922ad184f2
c1820c53088270a0f7010117a7076756b0e6a2b9b63dcb4f0e1cd12c60da52c4
c9fab853ccde9b5151d8444a27c93f9cfab54c72023061cc8bc08f31009fec2a
ca5e648ee43dc5b7b6bed0d3897cb23b2fd2832a0845cc500d2be01724efaf96
d054fdd7f5daccf27ed9a12cf173b8aa00d2d0976570e1083b3c31dc0ec3e1cf
d38baf31f2b2c6ba904f442e47b6ba446cc675a2297c8cb38cb40252720c8ad6
d70d7566329aab312bd4e907f7a08eb70eb08958a938d8ab8f3e4fafe81cc100
db1ab5c9cef66dcab48ee6bc4ee486953505fa4e345d4e723888841303848eb2
dcc56038b82e7bb7e8cd298ffa9168873745d893acc5089e81a24e46d465f7ec
e189f9e72caf6bde692316c101e63158421693398a8277e2917721e869a6af6d
e35c1ffd4af3e591d870f63a721dabab925a45e72689bb0797692171ee3a53f1
ead2b153153eb3523689fac8ebd87deb6778f2c632301d8f476f99ae36d56d20
eb9bd316f2b2a2274cedcdc1a5f67adbc973fd689510d6a96086618fdb2fc542
ec18a6a989a2e94e2e952f196df517d816412e8e1e4ae1271f1c7071b66d7fe1
ed0e4dd2a0fcbc90bbb920912cb5df29103b1726cca2b1537efc0d3463b7f05d
f18a3061530ce09f4329ae3ccb062f06a306ac1bb9d18c40aa7dd5ce0def0d71
f49fb3dfb9e7da4cd8cec9e19dc4237620bc5f23255f98e636569394ad211308
f619a65a36bb114149a4705cfcbfc8d6987f49f18641ca6361703d3be40bd75a
f7325fb1f8e567ba401b558ba0982b6b9c0819386c64326403fe5a41cb0e7876
f8941988ffee66c063a8123733e24c71b5dda06b47f6ff96c21190b20aa11098
fb61ea9c06c5a0f3bf2c4752ece3e7ee95118e5356cf2e5b9d0cbc60a39154c5
""".split())


def _is_swete_heading(row):
    return (row["source_id"] == "swete" and row["source_path"] == "data/27.Psalmi.txt"
            and row["content_hash"] in _SWETE_PSALM_HEADINGS)


def is_verse(row):
    """Require a text group whose source content is eligible as verse evidence."""
    return (not _is_swete_heading(row)
            and all(a["kind"] != "heading" for a in row["alignments"])
            and any(a["kind"] == "text" for a in row["alignments"]))


def _rows(db, sql, parameters=()):
    cursor = db.cursor()
    cursor.row_factory = sqlite3.Row
    return [dict(row) for row in cursor.execute(sql, parameters)]


def _variant_ids(row):
    if (row["source_id"], row["source_book"]) == ("sblgnt", "Jn"):
        location = int(row["source_chapter"]), int(row["source_verse"])
        if (7, 53) <= location <= (8, 11):
            return ["john-7-53-8-11"]
    return []


def _evidence(db, rows):
    """Attach all crosswalk rows, including unchecked mappings and canon status."""
    if not rows:
        return rows
    mappings = defaultdict(list)
    ids = json.dumps([row["id"] for row in rows])
    for mapping in _rows(db, """
        SELECT verse_id, book_id, catholic_chapter, catholic_verse, status, canon_status,
               addition_id, kind, alignment_note, alignment_evidence_url
        FROM crosswalk WHERE verse_id IN (SELECT value FROM json_each(?))
        ORDER BY verse_id, alignment_order
    """, (ids,)):
        mappings[mapping.pop("verse_id")].append(mapping)
    for row in rows:
        row["alignments"] = mappings[row["id"]]
        if _is_swete_heading(row):
            for mapping in row["alignments"]:
                mapping["kind"] = "heading"
        row["variant_ids"] = _variant_ids(row)
        row["word_provenance"] = json.loads(row["word_provenance"])
    return rows


def _chapters(reference):
    start, end = reference.start[0], reference.end[0]
    if start == end:
        return [start]
    return [str(chapter) for chapter in range(int(start), int(end) + 1)]


def _source_candidates(db, condition, parameters):
    return _rows(db, f"""
        SELECT v.id, v.source_id, v.source_path, v.source_book, v.source_block, v.source_order,
               v.content_hash, v.source_chapter AS chapter, v.source_verse AS verse,
               EXISTS (SELECT 1 FROM crosswalk WHERE verse_id = v.id AND kind = 'text')
                   AND NOT EXISTS (SELECT 1 FROM crosswalk WHERE verse_id = v.id AND kind = 'heading')
                   AS is_text
        FROM verse_text v WHERE {condition}
    """, parameters)


def _reference_matches(db, reference, chapters):
    placeholders = ",".join("?" for _ in chapters)
    if reference.source_id:
        parameters = (reference.source_id, reference.book, *chapters)
        if reference.start == reference.end:
            verse_filter = "AND v.source_verse = ?"
            parameters += (reference.start[1],)
        else:
            verse_filter = """
                AND (v.source_chapter <> ? OR CAST(v.source_verse AS INTEGER) >= ?)
                AND (v.source_chapter <> ? OR CAST(v.source_verse AS INTEGER) <= ?)
            """
            parameters += (reference.start[0], label_key(reference.start[1])[0],
                           reference.end[0], label_key(reference.end[1])[0])
        return _source_candidates(db, f"""
            v.source_id = ? AND v.source_book = ?
                AND v.source_chapter IN ({placeholders}) {verse_filter}
        """, parameters)
    return _rows(db, f"""
        SELECT v.id, v.source_id, v.source_path, v.content_hash,
               x.catholic_chapter AS chapter, x.catholic_verse AS verse, 1 AS is_text
        FROM crosswalk x JOIN verse_text v ON v.id = x.verse_id
        WHERE x.book_id = ? AND x.catholic_chapter IN ({placeholders})
            AND x.catholic_verse IS NOT NULL AND x.kind = 'text'
            AND NOT EXISTS (SELECT 1 FROM crosswalk WHERE verse_id = v.id AND kind = 'heading')
    """, (reference.book, *chapters))


def _scan_numbering_differences(db):
    blocked = defaultdict(set)
    rows = _rows(db, """
        WITH repeated AS (
            SELECT source_id, source_book, source_chapter, source_verse
            FROM verse_text
            GROUP BY source_id, source_book, source_chapter, source_verse
            HAVING COUNT(*) > 1
        )
        SELECT DISTINCT x.book_id, v.source_chapter, v.hebrew_chapter, x.catholic_chapter
        FROM verse_text v JOIN crosswalk x ON x.verse_id = v.id
        LEFT JOIN repeated r USING (source_id, source_book, source_chapter, source_verse)
        WHERE x.canon_status = 'catholic' AND (
            r.source_id IS NOT NULL
            OR v.hebrew_chapter <> v.source_chapter OR v.hebrew_verse <> v.source_verse
            OR v.source_verse GLOB '*[^0-9]*' OR v.source_chapter GLOB '*[^0-9]*'
            OR x.status IN ('chapter_only', 'boundary_differs')
            OR x.catholic_chapter <> v.source_chapter OR x.catholic_verse <> v.source_verse
        )
    """)
    for row in rows:
        book = row.pop("book_id")
        blocked[book].update(chapter for chapter in row.values() if chapter is not None)
    return {book: frozenset(chapters) for book, chapters in blocked.items()}


@lru_cache(maxsize=16)
def _cached_numbering_differences(db, total_changes, data_version):
    return _scan_numbering_differences(db)


def _numbering_differences(db):
    # A transaction can expose changes that a later rollback removes.
    if db.in_transaction:
        return _scan_numbering_differences(db)
    cursor = db.cursor()
    cursor.row_factory = None
    data_version, = cursor.execute("PRAGMA data_version").fetchone()
    return _cached_numbering_differences(db, db.total_changes, data_version)


def _same_label_matches(db, canon, ref, chapters, mapped):
    source_location = same_label_source(canon, ref.book, chapters, include_blocked=True)
    if source_location is None:
        return [], None
    source, code, eligible = source_location
    imported_differences = _numbering_differences(db).get(ref.book, ()) if eligible else ()
    blocked = {chapter for chapter in chapters if chapter not in eligible or chapter in imported_differences}
    exclusion = (source, code, blocked) if blocked else None
    chapters = [chapter for chapter in eligible if chapter not in blocked]
    if not chapters:
        return [], exclusion
    rows = _rows(db, """
        SELECT v.id, v.source_chapter AS chapter, v.source_verse AS verse
        FROM verse_text v JOIN crosswalk x ON x.verse_id = v.id
        WHERE v.source_id = ? AND v.source_book = ?
            AND v.source_chapter IN (SELECT value FROM json_each(?))
            AND x.book_id = ? AND x.status = 'unverified' AND x.kind = 'text'
            AND x.canon_status = 'catholic' AND x.addition_id IS NULL
            AND NOT EXISTS (SELECT 1 FROM crosswalk WHERE verse_id = v.id AND kind = 'heading')
    """, (source, code, json.dumps(chapters), ref.book))
    mapped_labels = {(row["chapter"], row["verse"]) for row in mapped}
    start, end = location_key(ref.start), location_key(ref.end)
    return ([row for row in rows if (row["chapter"], row["verse"]) not in mapped_labels
             and start <= location_key((row["chapter"], row["verse"])) <= end], exclusion)


def _withheld_references(db, book, exclusion, labels, start, end):
    if exclusion is None:
        return {}
    source, code, blocked = exclusion
    if code is None:
        # For a split source, exclude parts known to belong to a different Catholic chapter.
        location_filter = """EXISTS (
            SELECT 1 FROM crosswalk x WHERE x.verse_id = v.id AND x.book_id = ? AND x.kind = 'text'
                AND (x.catholic_chapter IS NULL OR x.catholic_chapter = v.source_chapter)
        )"""
        location = book
    else:
        location_filter = "v.source_book = ?"
        location = code
    rows = _source_candidates(db, f"""
        v.source_id = ? AND v.source_chapter IN (SELECT value FROM json_each(?)) AND {location_filter}
    """, (source, json.dumps(sorted(blocked)), location))
    withheld = {}
    for row in sorted(rows, key=lambda row: (location_key((row["chapter"], row["verse"])), row["source_book"])):
        chapter, verse = row["chapter"], row["verse"]
        if (row["is_text"] and not _is_swete_heading(row) and verse not in labels.get(chapter, ())
                and start <= location_key((chapter, verse)) <= end):
            withheld.setdefault(f"{chapter}:{verse}", f"{source}:{row['source_book']} {chapter}:{verse}")
    return withheld


def same_label_disclosure(source_id):
    source = "Swete" if source_id == "swete" else source_id.upper()
    return (f"Numbering not verified: this is the {source} verse with the same chapter and verse label. "
            "Verse boundaries were not checked.")


def _missing_labels(reference, chapters, labels, observed):
    missing = []
    for chapter in chapters:
        found = labels.get(chapter, set())
        available = observed.get(chapter, set())
        start = reference.start[1] if chapter == reference.start[0] else "1"
        if chapter == reference.end[0]:
            end = reference.end[1]
        elif available:
            end = max(available, key=label_key)
        else:
            missing.append(chapter if chapter != reference.start[0] else f"{chapter}:{start}")
            continue
        required = {start, end} | available
        required.update(str(number) for number in range(label_key(start)[0], label_key(end)[0] + 1)
                        if label_key(start) <= label_key(str(number)) <= label_key(end))
        missing.extend(f"{chapter}:{verse}" for verse in sorted(required - found, key=label_key))
    return missing


def _source_key(row):
    return row["source_id"], row["source_path"], row["source_book"], row["source_block"]


def _context(db, rows, radius):
    if not radius or not rows:
        return []
    # Merge overlapping windows for each source and fixture block.
    windows = defaultdict(list)
    for row in rows:
        order = row["source_order"]
        intervals = windows[_source_key(row)]
        if intervals and order - radius <= intervals[-1][1] + 1:
            intervals[-1][1] = order + radius
        else:
            intervals.append([order - radius, order + radius])
    matches = {row["id"] for row in rows}
    context = []
    for key, intervals in windows.items():
        for start, end in intervals:
            neighbors = _rows(db, """
                SELECT * FROM verses
                WHERE source_id = ? AND source_path = ? AND source_book = ? AND source_block = ?
                    AND source_order BETWEEN ? AND ?
                ORDER BY source_order
            """, (*key, start, end))
            context.extend(row for row in neighbors if row["id"] not in matches)
    return _evidence(db, context)


def _source_order(row):
    return row["source_path"], row["source_order"]


def _source_segments(db, ref, candidates, start, end):
    """Pair the latest pending start with the first eligible end in its stream."""
    anchors = [row for row in candidates if (row["chapter"], row["verse"]) in (ref.start, ref.end)]
    pairs, unpaired = [], []
    pending = {}
    for row in sorted(anchors, key=_source_order):
        stream = _source_key(row)
        if ref.start == ref.end:
            pairs.append((row, row))
        elif (row["chapter"], row["verse"]) == ref.start:
            if stream in pending:
                unpaired.append(pending[stream])
            pending[stream] = row
        elif stream in pending:
            pairs.append((pending.pop(stream), row))
        else:
            unpaired.append(row)
    unpaired.extend(pending.values())

    status = "exact" if len(pairs) == 1 and not unpaired else "ambiguous_label"
    intervals = pairs + [(row, row) for row in unpaired]
    segments = []
    for first, last in sorted(intervals, key=lambda pair: _source_order(pair[0])):
        first_order, last_order = first["source_order"], last["source_order"]
        interval = [first] if first_order == last_order else _source_candidates(db, """
            v.source_id = ? AND v.source_path = ? AND v.source_book = ? AND v.source_block = ?
                AND v.source_order BETWEEN ? AND ?
        """, (*_source_key(first), first_order, last_order))
        matches, interruptions = [], []
        for row in sorted(interval, key=_source_order):
            location = row["chapter"], row["verse"]
            if not start <= location_key(location) <= end:
                interruptions.append({"chapter": location[0], "verse": location[1],
                                      "source_order": row["source_order"]})
            elif row["is_text"] and not _is_swete_heading(row):
                matches.append(row)
        segments.append({"status": status, "matches": matches, "start_order": first_order,
                         "end_order": last_order, "interrupting_labels": interruptions})
    return segments


def _psalm_alignment_notice(db, ref, missing):
    if ref.source_id or ref.book != "Ps":
        return None
    for label in missing:
        chapter, _, verse = label.partition(":")
        chapter_rows = _rows(db, """
            SELECT DISTINCT v.source_book, v.source_chapter
            FROM crosswalk x JOIN verse_text v ON v.id = x.verse_id
            WHERE x.book_id = 'Ps' AND x.catholic_chapter = ? AND x.status = 'chapter_only'
                AND v.source_id = 'swete'
            ORDER BY v.source_chapter
        """, (chapter,))
        if not chapter_rows:
            continue
        suggestions = []
        if verse:
            labels = [("tahot", "Psa", chapter),
                      *(("swete", r["source_book"], r["source_chapter"]) for r in chapter_rows)]
            for source, book, source_chapter in labels:
                rows = _source_candidates(db, """
                    v.source_id = ? AND v.source_book = ? AND v.source_chapter = ? AND v.source_verse = ?
                """, (source, book, source_chapter, verse))
                if any(r["is_text"] and not _is_swete_heading(r) for r in rows):
                    suggestions.append(f"{source}:{book} {source_chapter}:{verse}")
        lookup_tip = f"Try these source references: {', '.join(suggestions)}." if suggestions else (
            "Use an explicit source reference from the edition you want to read.")
        return ("The verse alignment between Hebrew, Greek, and Catholic Psalm numbering is not verified for "
                f"this verse. {lookup_tip} The source verse labels indicate where to look in each edition. "
                "Their equivalence is unverified.")
    return None


def lookup(db, canon, reference, *, context=2):
    """Return direct evidence in source segments, nearby groups, and unresolved labels."""
    if type(context) is not int or context < 0:
        raise ValueError("Context must be a nonnegative integer.")
    ref = parse_reference(canon, reference)
    chapters = _chapters(ref)
    start, end = location_key(ref.start), location_key(ref.end)
    candidates = [
        row for row in _reference_matches(db, ref, chapters)
        if row["is_text"] and not _is_swete_heading(row)
        and start <= location_key((row["chapter"], row["verse"])) <= end
    ]
    fallback_ids = set()
    exclusion = None
    if ref.source_id:
        segments = _source_segments(db, ref, candidates, start, end)
    else:
        fallback, exclusion = _same_label_matches(db, canon, ref, chapters, candidates)
        candidates.extend(fallback)
        fallback_ids = {row["id"] for row in fallback}
        segments = [{"status": "exact", "matches": candidates}] if candidates else []

    observed = defaultdict(set)
    for row in candidates:
        observed[row["chapter"]].add(row["verse"])
    labels = defaultdict(set)
    ids = set()
    for segment in segments:
        for row in segment["matches"]:
            labels[row["chapter"]].add(row["verse"])
            ids.add(row["id"])
    matches = _evidence(db, _rows(db, """
        SELECT * FROM verses WHERE id IN (SELECT value FROM json_each(?))
        ORDER BY source_id, source_path, source_order
    """, (json.dumps(sorted(ids)),)))
    for row in matches:
        if row["id"] in fallback_ids:
            row["fallback"] = "same_label"
    evidence_by_id = {row["id"]: row for row in matches}
    for segment in segments:
        if ref.source_id:
            segment["matches"] = [evidence_by_id[row["id"]] for row in segment["matches"]]
        else:
            segment["matches"] = matches
    nearby = _context(db, matches, context)
    missing = _missing_labels(ref, chapters, labels, observed)
    withheld = _withheld_references(db, ref.book, exclusion, labels, start, end)
    notice = _psalm_alignment_notice(db, ref, missing)
    if withheld:
        withheld_chapters = {label.partition(":")[0] for label in withheld}
        unresolved = {label for label in missing if label not in withheld_chapters} | withheld.keys()
        missing = sorted(unresolved, key=lambda label: tuple(map(label_key, label.split(":"))))
        withheld_labels = ", ".join(withheld)
        references = ", ".join(withheld.values())
        withholding_notice = (
            f"Numbering not verified. There is no fallback for these withheld verse labels: {withheld_labels}. "
            "Their chapters or book have a recorded numbering difference. "
            f"To read the source text, use {references}."
        )
        notice = f"{notice} {withholding_notice}" if notice else withholding_notice
    return {
        "matches": matches,
        "segments": segments,
        "context": nearby,
        "missing": missing,
        "withheld": withheld,
        "alignment_notice": notice,
        "variant_ids": sorted({item for row in matches + nearby for item in row["variant_ids"]}),
    }


def lookup_addition(db, canon, addition_id):
    """Return the verses of an addition with source labels for each Greek form."""
    if not any(entry["id"] == addition_id for entry in canon["additions"]):
        raise ValueError(f"Unknown addition {addition_id!r}.")
    rows = _evidence(db, _rows(db, """
        SELECT * FROM verses WHERE id IN (SELECT verse_id FROM crosswalk WHERE addition_id = ?)
        ORDER BY source_id, source_path, source_order
    """, (addition_id,)))
    return [row for row in rows if is_verse(row)]


def source_rows(db, source_id, source_path, source_book, source_chapter, source_verse):
    """Find exact source groups, including any repeated source labels."""
    return _evidence(db, _rows(db, """
        SELECT * FROM verses WHERE source_id = ? AND source_path = ? AND source_book = ?
            AND source_chapter = ? AND source_verse = ?
        ORDER BY source_order
    """, (source_id, source_path, source_book, source_chapter, source_verse)))


def search(db, query, *, limit=20):
    """Search original text and word glosses using literal FTS terms."""
    if type(limit) is not int or limit < 1:
        raise ValueError("The search limit must be a positive integer.")
    terms = [word.replace('"', '""') for word in query.split() if any(c.isalnum() for c in word)]
    if not terms:
        return []
    expression = " AND ".join(f'"{term}"' for term in terms)
    return _evidence(db, _rows(db, """
        SELECT v.* FROM verse_fts JOIN verses v ON v.id = verse_fts.rowid
        WHERE verse_fts MATCH ?
            AND EXISTS (SELECT 1 FROM crosswalk WHERE verse_id = v.id AND kind = 'text')
            AND NOT EXISTS (SELECT 1 FROM crosswalk WHERE verse_id = v.id AND kind = 'heading')
            AND NOT (v.source_id = 'swete' AND v.source_path = 'data/27.Psalmi.txt'
                AND v.content_hash IN (SELECT value FROM json_each(?)))
        ORDER BY rank, v.id LIMIT ?
    """, (expression, json.dumps(sorted(_SWETE_PSALM_HEADINGS)), limit)))
