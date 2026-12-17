# Commencement source review

On 17 December 2026 we checked selected comparisons from the 13 December Lex export against published texts. The sample targets suspected context errors and unusual dates. It cannot estimate the accuracy of all findings.

## Comparisons against the wrong instrument

The [annex to Decision 2007/477/EC](https://www.legislation.gov.uk/eudn/2007/477/annex) reproduces Austrian legislation. Section 11 gives 1 August 2001 as the start of that Act. Comparing it with the Commission decision of 25 June 2007 produced a false alarm.

The annexes to [Decision 2010/724/EU](https://eur-lex.europa.eu/eli/dec/2010/724/oj/eng) and [Decision 2011/793/EU](https://eur-lex.europa.eu/legal-content/EN/ALL/?uri=CELEX%3A32011D0793) contain proposed Joint Committee decisions. The dates 1 January 2011 and 1 December 2011 passed the previous check against the parent decisions. Both comparisons were inappropriate for the same reason. The scanner now classifies all three clauses as embedded legislation.

## Different dates in the published text

In these four PDFs the first provision gives a different start year from the commencement line at the top. All four remain flagged. The comparison in Stone uses the catalogue making date. The dates below are a separate manual check of the printed text.

| Instrument | Printed commencement line | Article or regulation 1 |
| --- | --- | --- |
| [SSI 2024/321](https://www.legislation.gov.uk/ssi/2024/321/pdfs/ssi_20240321_en.pdf) | 10 November 2024 | 10 November 2023 |
| [SI 2013/752](https://www.legislation.gov.uk/uksi/2013/752/pdfs/uksi_20130752_en.pdf) | 6 March 2013 | 6 March 2012 |
| [SI 2013/845](https://www.legislation.gov.uk/uksi/2013/845/pdfs/uksi_20130845_en.pdf) | 17 March 2013 | 17 March 2012 |
| [SI 1975/2054](https://www.legislation.gov.uk/uksi/1975/2054/pdfs/uksi_19752054_en.pdf) | 6 January 1976 | 6 January 1975 |

The published XML also contains the earlier years extracted for [WSI 2016/417](https://www.legislation.gov.uk/wsi/2016/417/article/1/made/data.xml), [NISR 2011/234](https://www.legislation.gov.uk/nisr/2011/234/article/1/made/data.xml), [NISR 2015/419](https://www.legislation.gov.uk/nisr/2015/419/regulation/1/made/data.xml) and [SI 2007/1175](https://www.legislation.gov.uk/uksi/2007/1175/regulation/1/made/data.xml). This verifies the extracted wording only. Retrospective effect may be intentional.

The scanned year in [SI 1986/822](https://www.legislation.gov.uk/uksi/1986/822/pdfs/uksi_19860822_en.pdf) is unclear. Treat the extracted 1936 date as unverified. None of these observations determines legal effect or accounts for later corrections.

## Initial commencement scan at `4517bde`

Of 89,108 candidate clauses, the classifier assigned 87,824 to the parent, 421 to embedded legislation, 4 to amendment instructions and 859 to uncertain context. These counts precede date validation and deduplication.

Compared with revision `38ae279`, the scan dropped 481 passing comparisons and 30 failing comparisons and added one passing schedule comparison. The number of commencement flags fell from 48 to 18. Exclusion signals insufficient evidence for a parent comparison. It does not establish that every excluded flag was a false positive.

## Extending the review to other checks

In [SI 1997/2863, regulation 8](https://www.legislation.gov.uk/uksi/1997/2863/made/data.xml), replacement wording for regulation 75 of the Jobseeker’s Allowance Regulations describes different programmes with upper age limits of 25 and 26. The previous check compared the two bands as if they were competing categories in the amending instrument. The export starts a fresh heading after the substitution instruction. Carrying that instruction into the replacement provision excludes both inputs from the parent comparison.

Of the original 1,073 order periods, the catalogue title for SSI 2017/185 repeats a truncated phrase. Its identity remains uncertain. The title for SSI 2011/398 differs in the spacing of “40 mph”, which the scanner now normalizes. Both previously flagged reversed order periods remain in the report.

Relative to the initial commencement scan, the report has 857 fewer missing-reference rows, 14 fewer definition rows and three fewer age-overlap rows. Definition rows can overlap reference rows. The number of Stone queries fell from 84,184 to 83,422, including both passing and failing checks. The 1,860 remaining rows are review candidates. Excluded rows have not all been individually verified.

## Website review of the 1,860 flags

On 17 December 2026 the review identified nine discrepancies in the published text. The two reversed periods in the [scan results](README.md) and four printed date differences above account for six. Three more are visible in the following documents.

- [SI 2007/1175](https://www.legislation.gov.uk/uksi/2007/1175/pdfs/uksi_20071175_en.pdf) gives 6 April 2007 in the heading and 6 April 2006 in regulation 1.
- [WSI 2016/417](https://www.legislation.gov.uk/wsi/2016/417/pdfs/wsi_20160417_mi.pdf) gives 16 March 2016 in the heading and 16 March 2015 in English article 1(2).
- [NISR 2021/3](https://www.legislation.gov.uk/nisr/2021/3/pdfs/nisr_20210003_en.pdf) replaces regulation 4DA(2) in regulation 7 and omits it in regulation 8. Regulation 1(2) sets one start time for the instrument.

The Unverified view contains 560 possible context errors and 85 unresolved cases. All flags also includes 1,161 explained alerts, 43 duplicate definition lookups and two earlier starts where the printed dates agree. The review used the Lex export, the [LawCodex rendering](https://github.com/LawCodex/gb/tree/af30e9b9ac0ac80f320f24829da8ef5a3c7a9d9c) and targeted manual checks of official sources. Only the nine confirmed discrepancies were required to have direct evidence in published documents. These counts cannot establish a legal error rate.
