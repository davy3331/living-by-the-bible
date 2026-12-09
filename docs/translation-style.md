# Project translation style

Translate the original text group stored in the corpus. Read the surrounding passage to resolve pronouns, speech and sentence boundaries. Preserve who acts, receives an action, or speaks. Preserve commands, questions, alternatives, conditions and the scope of negatives. If the original permits more than one reading, record the uncertainty in a note.

Use simple, direct English with short sentences where the original permits. Prefer familiar words and explicit subjects when the source supports them. Avoid contractions and avoid adding idioms, metaphors, or slang. Keep metaphors, comparisons and other images from the original, including the original objects in the image. A separate `original image` note labeled **AI INFERENCE** may explain a possible plain meaning.

## Terms and names

Use the [term glossary](../data/curated/translation/glossary.json) consistently. Use an allowed alternative only where its condition applies. Write a `term exception` note that records the reason for departing from a default. Verify draft entries before use in a reviewed record. Choose one English spelling per person or place and record it in the pilot's name list. Distinguish separate people with the same name in a note when necessary. Keep titles distinct from names and use a consistent spelling across books.

| Original | Project form |
| --- | --- |
| YHWH with TAHOT Strong H3068 | the LORD |
| YHWH with Elohim pointing and no Adonai (TAHOT Strong H3069) | GOD |
| Adonai and YHWH with Elohim pointing (TAHOT Strong H0136 and H3069, in either order) | the Lord GOD |
| Adonai referring to God | the Lord |
| Elohim referring to the God of Israel | God |
| Greek kyrios as a divine title | Lord, or the Lord where English syntax requires the article |
| Greek theos referring to God | God |

The pinned TAHOT has 301 instances of H3069 immediately after Adonai and five immediately before it. The standalone form in the table records the English convention. The pinned file has no standalone example of H3069.

Use ordinary lower-case words for human masters or other gods when the context indicates them. Capitalize the first word of a sentence as usual. Keep the Hebrew divine-name convention and the Greek title distinct, including when Greek quotes a Hebrew passage. A reference edition cannot override these rules.

Generic people (owner decision, round 7): use the literal wording. Keep the grammatical form of the original, such as “brothers” or “man”, also where the original refers to people regardless of sex. Do not replace it with inclusive wording such as “brothers and sisters” or “person”. Add a `generic person` note wherever the original refers to all people, so that a reader or a later translation into another language knows the scope. Keep the original distinction when the text identifies a particular sex or relationship. When the original itself uses a word for a human being without sex, such as Greek ἄνθρωπος in a contrast between humanity and God, the glossary conditions for that word apply.

## Grammar, punctuation and quantities

- Put an English word or phrase in square brackets when it is supplied for grammar and has no explicit equivalent in the original. This makes supplied wording visible in plain text and JSON. Translate information encoded by an inflection, such as a verb's explicit person and number, without brackets. Use a note for explanatory material. The original field preserves source editorial marks.
- Use periods, commas and question marks according to modern English syntax. Preserve direct speech with double quotation marks and a quotation inside speech with single quotation marks. Use an apostrophe for possession. Do not insert quotation marks when the source leaves direct speech uncertain. Record uncertainty in a note.
- Spell out simple numbers zero through nine in prose and use digits for 10 and above. Use digits with measurements and money. Preserve exact totals, fractions, comparisons and uncertain numbers. Write simple fractions in words. Use digits in book, chapter and verse labels.
- Keep historical units and currency names, such as denarius, talent and Roman mile. Give approximate modern context only in a `unit or name` note, with its basis and any uncertainty. Preserve money amounts and the relation between them. Keep modern currency symbols out of the verse.

## Draft and review

1. Draft from the original text before opening a reference edition. TAHOT word glosses may be used.
2. Compare the draft with two gated references wherever both cover the original group. Use WEB Catholic and BSB for TAHOT and SBLGNT, and WEB Catholic and Brenton for Swete. Check the text and boundaries for that group. If only one comparison is possible, record which edition was unavailable or did not align in a `reference coverage` note. Record the same information if neither comparison is possible.
3. Change the draft only when the original supports the change. The original determines the reading in every conflict.
4. If a reference decided a hard reading, write a `hard reading` note. Name the compared edition and explain what in the original supports the decision.
5. Before marking a pilot verse as `reviewed`, add a glossary entry for each key term in that verse that lacks an entry. Mark each new entry `draft` until it is reviewed. The S13 review checks glossary coverage for the pilot verses.
6. Run `livingbible check-data`. The copy check flags text identical to a reference verse after normalization when the verse has more than eight words. Review each match with the original. Keep the independent translation and retain the reasons for decisions in the notes.

The English record carries the label **AI INFERENCE** and the kind **project translation**. Notes are also **AI INFERENCE**. **SCRIPTURE** identifies the original-language text. Reserve the name “World English Bible” for the eBible.org edition. The project translation is [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) with attribution to TAHOT, SBLGNT and Swete as listed in [NOTICE.md](../NOTICE.md).

## Display

The reading labels the project translation and its notes `AI INFERENCE`. It shows the license and each review status present in the block. Each verse label follows the source numbering used in the reading. The primary passage, counter-passage, and surrounding verses each require a matching record for every displayed source group. A missing record or a different original content hash hides the translation for that block.
