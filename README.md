# AIFR evidence package, version 1.0

Evidence package of the paper *Measuring the Forensic Readiness of Generative AI Platforms:
A Rubric and a Documentary Audit of 12 Platforms*.

Repository: https://github.com/swardiantara/AIFR

The package contains the data needed to check every score of the documentary audit against
its source, and the scripts that produced the derived results. Coding cut-off date: 26 November 2026.
All scores describe the public documentation in force on that date, i.e., **stated readiness**.
A score of 0 means "not documented in the archived documents after the recorded search",
not necessarily "not implemented".

## Contents

| Path | Content |
|---|---|
| `data/rubric.csv` | The AIFR-Rubric: 15 criteria, user or investigator side, source trace, and the level descriptions 0/1/2 used for coding (Appendix A of the paper) |
| `data/coding.csv` | 270 coding rows (18 tiers x 15 criteria): score, verbatim quote, document, location, rationale, search record, documented exclusions; 144 rows carry a quote |
| `data/coding_scanlon.csv` | Supplementary check against the minimum AI interaction record of Scanlon (2026) |
| `data/documents.csv` | 115 archived documents: URL, title, access date, SHA-256, Wayback URL, language |
| `data/collection_queue.csv` | The collection plan from which the documents were archived |
| `data/platform_selection.csv` | Screening of the ranked products against the inclusion criteria, with the IC2 quotes |
| `data/consistency/` | Blind consistency pass: input (quotes without scores), blind scores, and comparison |
| `data/literature_observations.csv` | 29 previously reported observations of provider-released data, each with source and page, and its relation to the stated score |
| `data/case_sources.csv` | Sources of the motivating cases, with SHA-256 |
| `data/scores.csv`, `criterion_summary.csv`, `scanlon_summary.csv`, `sensitivity.txt` | Derived results (index, subtotals, user and investigator sides, sensitivity analysis) |
| `scripts/` | Archiving, search, coding-check, scoring, figure, and table scripts, and this export script |
| `paper/figures/` | The figures of Section 6 |
| `SHA256SUMS.txt` | SHA-256 of every file in the package; check with `sha256sum -c SHA256SUMS.txt` |
| `LICENSE` | Apache License 2.0 |
| `.gitattributes` | Keeps git from changing line endings, so that the checksums hold after a clone |

## The archived documents are not redistributed

The copyright of the provider documents remains with the providers. Each document is
identified in `data/documents.csv` by its URL, access date, and Wayback Machine snapshot.
The SHA-256 is that of the file as saved on the access date. A Wayback copy is served with
archive markup, so its bytes differ, but its text can be used to check the quotes. Every
quote is verbatim and at most 40 words (80 characters for Chinese quotes); fragments of one
document are joined with `[...]`.
The files of the motivating cases are not redistributed either. Their URLs and hashes are in
`data/case_sources.csv`; 7 of the 9 sources have no Wayback snapshot
(case-01, case-04, case-05, case-06, case-07, case-08, case-09).

## Reproducing the results

Python 3.10 or later, standard library only:

    python -I scripts/score.py

regenerates `data/scores.csv`, `criterion_summary.csv`, `scanlon_summary.csv`,
`sensitivity.txt`, and the LaTeX tables in `paper/tables/`. The export script checked that the
first four are byte-identical to the versions reported in the paper. `scripts/figures.py`
needs matplotlib. The archiving and search scripts need the archived documents, which are not
included; they document how the collection and the keyword search were carried out.

## Use of an AI assistant

The coding rows and the scripts were drafted by an AI coding assistant (Claude Code, developed
by Anthropic), and every row was approved by the author. As Anthropic operates one of the
audited platforms, the measures taken to keep the audit neutral are described in the paper
(Sections 5.6 and 9). The quotes and the search records are released to allow anyone to
re-examine the coding.

## License and citation

The data and the scripts are released under the Apache License 2.0 (`LICENSE`). The quotes
in the coding sheets remain the text of the providers and are included as short verbatim
excerpts for verification only.

Citation: please cite the paper (arXiv identifier to be added after posting).
