# Interim caregiver report design contract

## Controlling references and explicit user change
The latest user request replaces the earlier Experiment Analysis template with an informal interim report following ASDAT's question-by-question structure and FTSS's demographics tables. Do not use the formal Experiment Analysis cover, control/treatment slots, or publication framing.

Primary retained reference: /Users/namomac/Downloads/ASDAT Analyses Overall Findings.docx
SHA256 f130013387c763fdcafdd8babaeebf330541bff9989766b332b7044c0400a67f
Reference render: /tmp/caregiver-word-report/asdat-reference-render, all six pages inspected.
Package inventory: /tmp/caregiver-word-report/asdat-package-inventory.json.
Secondary layout reference: /Users/namomac/Downloads/FTSS Report-final.pdf, demographic tables pp7-10 and13, inspected by aims_review using bundled Poppler.

## Page and typography system
One Letter portrait section; page8.5x11in;1in all margins;6.5in working width;header/footer distances0.5in. Preserve sectiongeometry. No separate cover. Source body and question labels are Aptos12; default line1.15. Use 12pt main prose and 11pt tables. Keep source theme/fonttable/numbering/headers/customXml intact. Source Normal style+direct Aptos12 run formatting is reused. Add semantic Title/Heading1/Heading2 styles based on Normal to reproduce black bold source question hierarchy and aid navigation. The title has no underline, border, or rule. Source underscore separators and repetitive blank paragraphs are intentionally omitted for this concise user-requested rewrite.

Question blocks: Research question, Variables, Analysis, Results, Notes or Figure, Interpretation/Finding. Bold labels, plain connected prose. Actual item wording/options appear in the block or in its explicitly referenced variable appendix for long derived scores. No claims of randomized experiments, causal effects, validated parent types, or completed Aim2 trial willingness.

## Tables
FTSS convention: white;black text;no vertical borders or shading;0.5pt horizontal rules at tabletop,headerbottom,tablebottom. Numeric cells centered;characteristic labels left;categoryoptions indented16.5pt. Demographics use two-tier header with Allverified and Profileanalysis groups, each n and%;rowcounts integers;percent2decimals without% in cells. All table headers repeat on continuation. Rows grow naturally and do not split;no fixedheights. Minimal internalpadding ~4pt horizontal,2.5pt vertical. SourceASDAT gridtables are replaced by FTSS table pattern under user's explicit direction.

## Slots and content sequence
Replace ASDAT body subject matter completely while preserving packageparts. New sequence: title/date/briefcohortnote;Table1demographics;Question1screeninginterest;Question2attitudepatterns;Question3proceduresandotherdesignpreferences;Question4background/values/doctorconfidence;Question5earlyhelp;briefnextsteps/limits;AppendixAsurveyitems/derivedscores;AppendixBadditionalAim1distributions/aimcoverageandmethods if needed. Main evidence is refreshedliveexports, not oldcachedvalues. Concision comes from short blocks, no repetitive technical walkthrough, and a separate wordings appendix. Include two compact figures and editable Word tables. Native Word OMML scoring/share equations only in appendix. Avoid emdashU+2014 throughout text and graphics.

## Package preservation and editable scope
Read ASDAT retainedDOCX and clone its ZIPparts. Editable: word/document.xml, word/styles.xml(new semantic styles only), word/_rels/document.xml.rels(newfigurelinks), [Content_Types].xml(newPNGmathtypesifneeded), word/settings.xml(updateFields), word/footer.xml(addpagenumber inexistingrightslot), docProps/core.xml(clearoriginalauthorandsetnewreporttitle/date). Preserve all other parts byte-for-byte, including customXml, numbering, fonts, theme, header, websettings. No contentcontrols or inheritedcommentsbody needfill. Coreauthor metadata belongs to ASDAT author, so clear it rather than falsely attribute the newreport.

## Verification
Originalreferencehashunchanged. Geometryunchanged. Existingstyleelementsretained;newstylesallowed. Every question hasVariables/Analysis/Results/Interpretation. Every estimate traceable to refreshedaggregates. Percent/n denominatorsreconcile. Tables/figureimagesfit6.5in. No placeholders,sourceASDATclinicalcontent,em dashes,PII,or tooltokens. Renderfinalwithpackagedrender_docx.py using bundledruntimePython3.12 and bundledLibreOffice at /Users/namomac/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice. Inspect everypagePNG,fixandrerenderuntilclean. DeliverDOCXonly;QAimages/PDFinternal.

## Final intentional refinements and QA
Arial replaces Aptos because Aptos is unavailable in the packaged rendering environment; this keeps the sans serif reference character and avoids a Times substitution. Main prose is 11.5pt, table and appendix text10.5pt, black headings12pt and title16pt. Body line1.05 and appendix1.00. Cell padding0.75pt vertically and3.25pt horizontally; category indent12pt. These compact settings keep demographics on the opening page. Zero-count demographic categories are omitted explicitly. Narrative results in Table6 are left-aligned.
Final sequence includes Question6 additional Aim1 findings; duplicated aim-coverage table removed in favor of brief implications and bounded coverage paragraphs. AppendixA gives shared scales once while preserving actual question wording and options, with image-placeholder tokens removed and pronoun variant disclosed. AppendixB contains all ten values and native editable scoring equation.
Final render /tmp/caregiver-word-report/final-render-6 contains12pages. Every final PNG was opened and inspected. No clipping, overlap, blank pages, stranded figures, broken glyphs or split table rows found. Each question fits one page; demographics first; implications page8; appendices pages9–12. Package and semantic checks passed. Reference SHA unchanged;22 untouched package parts preserved byte-for-byte. Numeric independent review passed against fresh-run aggregates; Power q is reported as <.001. No em dashes, unresolved survey placeholders, or source ASDAT subject matter. Final deliverable is DOCX only.
