# Project translation style

Translate the original text group stored in the corpus. Read the surrounding passage to resolve pronouns, speech and sentence boundaries. Preserve who acts, receives an action, or speaks. Preserve commands, questions, alternatives, conditions and the scope of negatives. If the original permits more than one reading, record the uncertainty in a note.

Use simple, direct English with short sentences where the original permits. Prefer familiar words and explicit subjects when the source supports them. Avoid contractions and avoid adding idioms, metaphors, or slang. Keep metaphors, comparisons and other images from the original, including the original objects in the image. A separate `original image` note labeled **AI INFERENCE** may explain a possible plain meaning. Keep the wording of fixed expressions such as “in the name of.” Put an interpretation in a note.

## Terms and names

Use the [term glossary](../data/curated/translation/glossary.json) consistently. Use an alternative only where its condition applies. Add the alternative and its condition to the entry if they are missing. Write a `term exception` note for each departure from a default unless the entry states the condition for that verse type. Verify draft entries before use in a reviewed record. Choose one English spelling per person, group, or place name. The [pilot name list](../data/curated/translation/names.json) is a JSON array that records each name's English spelling, original forms, and verses. Distinguish separate people with the same name in a note when necessary. Keep titles distinct from names and use a consistent spelling across books.

| Original | Project form |
| --- | --- |
| YHWH with TAHOT Strong H3068 | the LORD; O LORD in direct address (vocative), for example "O LORD, God of Israel" |
| YHWH with Elohim pointing and no Adonai (TAHOT Strong H3069) | GOD |
| Adonai and YHWH with Elohim pointing (TAHOT Strong H0136 and H3069, in either order) | the Lord GOD |
| Adonai referring to God | the Lord |
| Elohim referring to the God of Israel | God |
| Greek kyrios as a divine title | Lord, or the Lord where English syntax requires the article |
| Greek theos referring to God | God |

The pinned TAHOT has 301 instances of H3069 immediately after Adonai and five immediately before it. The standalone form in the table records the English convention. The pinned file has no standalone example of H3069.

Use ordinary lower-case words for human masters or other gods when the context indicates them. Capitalize the first word of a sentence as usual. Keep the Hebrew divine-name convention and the Greek title distinct, including when Greek quotes a Hebrew passage. A reference edition cannot override these rules.

Generic people (owner decision, round 7): use the literal wording. Keep the grammatical form of the original, such as “brothers” or “man”, also where the original refers to people regardless of sex. Do not replace it with inclusive wording such as “brothers and sisters” or “person”. Add a `generic person` note wherever a masculine form refers to people regardless of sex. This includes a hypothetical “he” and a masculine plural group that includes people of any sex. The note makes the scope clear to readers and later translators. Keep the original distinction when the text identifies a particular sex or relationship. When the original itself uses a word for a human being without sex, such as Greek ἄνθρωπος in a contrast between humanity and God, the glossary conditions for that word apply.

## Grammar, punctuation and quantities

- Translate connectors that the original states unless English syntax already shows the same relation. Keep the relation when you split a sentence. Examples include Greek γάρ (“for”), οὖν (“so” or “therefore”), contrastive δέ (“but”), and ἤ (“or”). In Hebrew, examples include כִּי and וְ when it marks contrast or sequence.
- Put every English word supplied for grammar or for a connection in square brackets when the original does not state it. Examples include “[or]” between quoted alternatives and a supplied verb such as “[to see].” Bracket an English noun added to translate an adjective or participle used as a noun. Translate information encoded by an inflection, such as a verb's explicit person and number, without brackets. Use “[is]” or “[are]” for a verbless clause unless the context marks time. Use a note for explanatory material. The original field preserves source editorial marks.
- Use periods, commas and question marks according to modern English syntax. Preserve direct speech with double quotation marks and a quotation inside speech with single quotation marks. Use an apostrophe for possession. Do not insert quotation marks when the source leaves direct speech uncertain. Record uncertainty in a note.
- Spell out simple numbers zero through nine in prose and use digits for 10 and above. Use digits with measurements and money. Preserve exact totals, fractions, comparisons and uncertain numbers. Write simple fractions in words. Use digits in book, chapter and verse labels.
- Keep explicit numerals, nouns in apposition, and recipients. Examples include “one debtor,” “a man, a king,” and “for him.” Keep explicit prepositional phrases such as “before your Father.”
- Keep historical units and currency names, such as denarius, talent and Roman mile. Give approximate modern context only in a `unit or name` note, with its basis and any uncertainty. Preserve money amounts and the relation between them. Keep modern currency symbols out of the verse.

## Draft and review

1. Draft from the original text before opening a reference edition. TAHOT word glosses may be used.
2. Compare the draft with two gated references wherever both cover the original group. Use WEB Catholic and BSB for TAHOT and SBLGNT, and WEB Catholic and Brenton for Swete. Check the text and boundaries for that group. If only one comparison is possible, record which edition was unavailable or did not align in a `reference coverage` note. Record the same information if neither comparison is possible.
3. Change the draft only when the original supports the change. Give the reason in the batch report. The original determines the reading in every conflict.
4. If a reference decided a hard reading, write a `hard reading` note. Name the compared edition and explain what in the original supports the decision.
5. Before marking a pilot verse as `reviewed`, add a glossary entry for each key term in that verse that lacks an entry. Mark each new entry `draft` until it is reviewed. The S13 review checks glossary coverage for the pilot verses.
6. Run `livingbible check-data`. The copy check flags text identical to a reference verse after normalization when the verse has more than eight words. Review each match with the original. Keep the independent translation and retain the reasons for decisions in the notes.

The English record carries the label **AI INFERENCE** and the kind **project translation**. Notes are also **AI INFERENCE**. **SCRIPTURE** identifies the original-language text. Reserve the name “World English Bible” for the eBible.org edition. The project translation is [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) with attribution to TAHOT, SBLGNT and Swete as listed in [NOTICE.md](../NOTICE.md).

## Display

The reading labels the project translation and its notes `AI INFERENCE`. It shows the license and each review status present in the block. Each verse label follows the source numbering used in the reading. The primary passage, counter-passage, and surrounding verses each require a matching record for every displayed source group. A missing record or a different original content hash hides the translation for that block.
