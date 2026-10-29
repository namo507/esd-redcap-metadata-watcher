"""Verify the approved integration, then save the visually reviewed final DOCX."""
from pathlib import Path
from zipfile import ZipFile
from datetime import datetime
import hashlib, html, json, re, shutil
import pandas as pd
from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader

ROOT=Path('/Users/namomac/esd-redcap-metadata-watcher/projects/caregiver-cluster-analysis')
OUT=ROOT/'Caregiver Outputs/final_report_2026-10-29'
REVIEW=ROOT/'Caregiver Outputs/layout_review_2026-10-29'
TMP=Path('/tmp/caregiver-integrated-report-2026-10-29')
STAGED=TMP/'Cluster Analysis Report.docx'
FINAL=ROOT/'Cluster Analysis Report.docx'
DRAFT=ROOT/'Cluster Analysis Report Layout Draft.docx'
REF=Path('/Users/namomac/Downloads/ASDAT Analyses Overall Findings.docx')
OLD_SHA='50f07a6178f3e1876d8a408612f8ea403f9a4bab1548c1a8a0f50acedbd7eb60'
PDF=TMP/'final-pages/Cluster Analysis Report.pdf'
SNAPSHOT='20261028T141415608974Z'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def clean(s):
    return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',str(s)))).strip()
def rows(table): return [[c.text for c in r.cells] for r in table.rows]

assert sha(FINAL)==OLD_SHA, 'The prior final report changed before the integration was verified.'
old=Document(FINAL); doc=Document(STAGED); draft=Document(DRAFT)
assert len(doc.tables)==11 and len(doc.inline_shapes)==3
# All eight results tables are exactly preserved, including every count and interval.
table_correspondence={0:0,1:2,2:3,3:4,4:5,5:6,6:7,7:10}
for old_i,new_i in table_correspondence.items():
    assert rows(old.tables[old_i])==rows(doc.tables[new_i]),(old_i,new_i)
# The new mapping and synthetic example match the layout the team approved.
for draft_i,new_i in [(0,1),(2,8),(3,9)]:
    assert rows(draft.tables[draft_i])==rows(doc.tables[new_i]),(draft_i,new_i)
assert len(doc.tables[8].rows)==16
assert doc.tables[8].rows[0]._tr.trPr.find(qn('w:tblHeader')) is not None
assert all(r._tr.trPr.find(qn('w:cantSplit')) is not None for r in doc.tables[8].rows)

mapping=pd.read_csv(REVIEW/'attitude_15_item_to_6_score_mapping.csv').fillna('')
summary=pd.read_csv(REVIEW/'attitude_6_score_summary.csv')
logic=json.loads((REVIEW/'attitude_scoring_logic_and_examples.json').read_text())
assert len(mapping)==15 and mapping.field.nunique()==15 and len(summary)==6
assert summary.unique_items.tolist()==[2,2,2,6,1,2]
assert summary.minimum_observed_items.tolist()==[2,2,2,4,1,2]
metadata_checks=[]
for name,expected in logic['metadata_sha256_checked'].items():
    p=ROOT/'Caregiver Outputs/restricted/cache'/SNAPSHOT/name
    assert sha(p)==expected,name
    meta={r['field_name']:r for r in json.loads(p.read_text())}
    for _,r in mapping.iterrows():
        field=meta[r.field]
        assert clean(field['field_label'])==r.exact_question,(name,r.field)
        assert clean(field['select_choices_or_calculations'])==r.exact_options,(name,r.field)
    metadata_checks.append(name)
for (_,r),row in zip(mapping.iterrows(),doc.tables[8].rows[1:]):
    assert row.cells[0].text.startswith(str(int(r['index']))+' ')
    assert r.field in row.cells[1].text and r.exact_question in row.cells[1].text
    assert f'Minimum {int(r.min_observed_items)} of {int(r.items_in_score)}' in row.cells[0].text
    direction='Reverse after rescaling' if bool(r.reverse_flag) else 'Keep direction after rescaling'
    assert direction in row.cells[2].text
    assert 'Asks about:' in row.cells[1].text
    if r.field_type!='slider':
        assert re.sub(r'\s*\|\s*','; ',r.exact_options).rstrip('.') in row.cells[2].text

paras=[p.text for p in doc.paragraphs]
text='\n'.join(paras)
for lead in ['Research question.','Variables.','Analysis.','Results.','Interpretation/Finding.']:
    assert sum(p.startswith(lead) for p in paras)==7,lead
assert [p for p in paras if re.fullmatch(r'Table [A-D]?\d+',p)]==[
    'Table 1','Table 2','Table 3','Table 4','Table 5','Table 6','Table 7','Table 8','Table A1','Table B1','Table D1']
assert [p for p in paras if re.fullmatch(r'Figure \d+',p)]==['Figure 1','Figure 2','Figure 3']
for construct in ['Support for screening.','Concern.','Perceived burden.']:
    assert any(p.startswith(construct) for p in paras)
for important in ['324/358 (90.5%)','260/306 (85.0%)','155/664','ICIS (n = 3) 25%',
                  'except detection-only usefulness','Three feasibility answers','not three additional scores']:
    assert important in text,important

with ZipFile(STAGED) as z,ZipFile(REF) as ref:
    xml=z.read('word/document.xml').decode()
    assert '\u2014' not in xml and xml.count('<m:f>')==1
    assert not re.search(r'<w:(?:ins|del)(?: |>)',xml), 'Unresolved tracked changes.'
    editable={'word/document.xml','word/styles.xml','word/_rels/document.xml.rels',
              '[Content_Types].xml','word/settings.xml','word/footer.xml','docProps/core.xml'}
    untouched=[n for n in ref.namelist() if n not in editable]
    assert all(z.read(n)==ref.read(n) for n in untouched)

pdf=PdfReader(PDF)
assert len(pdf.pages)==17
page_text=[p.extract_text() for p in pdf.pages]
assert all(len(s.split())>=100 for s in page_text), 'Unexpected sparse overflow page.'
assert 'What support concern and burden mean' in page_text[1]
assert 'Question 2 Attitude patterns' in page_text[3]
assert 'Interpretation/Finding.' in page_text[3]
assert 'Appendix A Fifteen' in page_text[10] and '15 Ethical/moral' in page_text[11]
assert 'Appendix B Scoring' in page_text[12]
assert 'Appendix C Other' in page_text[13]
assert 'Appendix D Values' in page_text[16]
images=[TMP/f'final-pages/page-{i}.png' for i in range(1,18)]
assert all(p.exists() and p.stat().st_size>10000 for p in images)

# The root agent opened every final PNG at original resolution and passed visual QA.
# Save the exact rendered package; do not rebuild or alter it after this point.
shutil.copy2(FINAL,TMP/'previous_report.docx')
shutil.copy2(STAGED,FINAL)
assert sha(STAGED)==sha(FINAL)
qa={
    'completed_at':datetime.now().astimezone().isoformat(),
    'phase':'finalized after explicit team layout approval',
    'approval':{'answer':'Team approves; integrate and finalize',
                'date':'2026-10-29','source':'User response to the five-page layout review question'},
    'final_path':str(FINAL),'final_sha256':sha(FINAL),'previous_final_sha256':OLD_SHA,
    'source_snapshot':SNAPSHOT,'analysis_refitted':False,
    'results_tables_preserved_exactly':8,
    'approved_tables_preserved_exactly':['six-score summary','15-item table','worked example'],
    'source_metadata_checked':metadata_checks,
    'item_count':15,'score_count':6,'minimum_rules':[2,2,2,4,1,2],
    'seven_analysis_sections_with_required_labels':True,
    'construct_definitions':'support for screening; feelings about offer; practical time and appointments',
    'appendices':{'A':'15-item mapping','B':'scoring steps and worked example',
                  'C':'other question wording and created variables','D':'values and technical notes'},
    'native_equations':1,'editable_tables':11,'figures':3,
    'no_em_dashes':True,'no_unresolved_tracked_changes':True,
    'untouched_reference_package_parts_preserved':len(untouched),
    'rendered_pages':17,'main_report_pages':10,
    'render_directory':str(TMP/'final-pages'),
    'all_final_page_pngs_opened_at_original_resolution':True,
    'visual_review':'pass: no clipping, overlap, orphan paragraphs, split table rows, or broken captions',
    'page_png_sha256':{p.name:sha(p) for p in images},
    'requirement_evidence':{
        'team confirmation':'explicit user answer before full report integration',
        'clear construct definitions':'page 2',
        'in-text summary and six score links':'page 2 Table 2',
        'all 15 questions and meanings':'pages 11–12 Table A1',
        'combination and direction rules':'Table 2 and Appendix A; page 13 steps 1–4',
        'methodology and missingness':'page 13 steps 1–6 and page 17 details',
        'scoring example':'page 13 Table B1 and native equation',
        'visualizations and cluster analyses':'pages 4–7; Figures 1–3 and Tables 4–6',
        'useful findings retained':'eight original results tables exactly equal; all seven analysis blocks retained',
        'formatting':'every final rendered page visually reviewed; no em dashes in document XML'
    }
}
(OUT/'final_report_qa.json').write_text(json.dumps(qa,indent=2)+'\n')
print(json.dumps({k:qa[k] for k in ['final_path','final_sha256','rendered_pages','editable_tables','figures','results_tables_preserved_exactly']},indent=2))
