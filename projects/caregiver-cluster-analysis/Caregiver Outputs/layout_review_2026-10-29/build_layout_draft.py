from pathlib import Path
from copy import deepcopy
from zipfile import ZipFile, ZIP_DEFLATED
from datetime import datetime
from zoneinfo import ZoneInfo
from io import BytesIO
import hashlib, html, json, re
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path('/Users/namomac/esd-redcap-metadata-watcher/projects/caregiver-cluster-analysis')
RUN=ROOT/'Caregiver Outputs/report_refresh_2026-10-28_20261028T141415608974Z'
TMP=Path('/tmp/caregiver-layout-review-2026-10-29')
VERIFIED=ROOT/'Caregiver Outputs/final_report_2026-10-28'
REF=Path('/Users/namomac/Downloads/ASDAT Analyses Overall Findings.docx')
FINAL=ROOT/'Cluster Analysis Report Layout Draft.docx'
assert hashlib.sha256(REF.read_bytes()).hexdigest()=='f130013387c763fdcafdd8babaeebf330541bff9989766b332b7044c0400a67f'
P=json.loads((RUN/'provenance.json').read_text())
T={p.stem:pd.read_csv(p) for p in RUN.glob('*.csv')}
V={p.stem:pd.read_csv(p) for p in VERIFIED.glob('*.csv')}
AUDIT=json.loads((VERIFIED/'independent_verification_summary.json').read_text())
PCA_META=json.loads((VERIFIED/'pca_density_metadata.json').read_text())
assert AUDIT['source_snapshot']==P['source_snapshot']
META=json.loads((ROOT/'Caregiver Outputs/restricted/cache'/P['source_snapshot']/'4797_metadata.json').read_text())
M={r['field_name']:r for r in META}
N=int(P['valid_n']);C=int(P['classifiable_n'])
BLACK='000000';FONT='Arial'

def clean(text):
    text=html.unescape(re.sub(r'<[^>]+>',' ',str(text)))
    return re.sub(r'\s+',' ',text).strip().replace('\u2014',', ').replace('\u2011','-')
def question(field):return clean(M[field]['field_label'])
def options(field):
    r=M[field]
    if r['field_type']=='slider':
        labels=clean(r.get('select_choices_or_calculations','')).replace('|','; ')
        return f"Slider from {r['text_validation_min']} to {r['text_validation_max']}: {labels}."
    return clean(r.get('select_choices_or_calculations',''))
def pct(n,d=N):return 100*n/d
def num(x,dec=1):return f'{x:,.{dec}f}'
def interval(a,b,dec=1):return f'{a:.{dec}f} to {b:.{dec}f}'
def wilson(y,n):
    z=1.959963984540054; p=y/n; d=1+z*z/n
    m=(p+z*z/(2*n))/d; h=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return 100*(m-h),100*(m+h)
def profile(table,measure,g,col='Mean'):
    df=T[table];return float(df.loc[df.Measure.eq(measure)&df.Profile.eq(g),col].iloc[0])

# Quantitative figures are drawn deterministically with the bundled Pillow runtime.
ARIAL='/System/Library/Fonts/Supplemental/Arial.ttf'
BOLD='/System/Library/Fonts/Supplemental/Arial Bold.ttf'
def font(size,bold=False):return ImageFont.truetype(BOLD if bold else ARIAL,size)
def draw_text(draw,xy,text,size=34,fill='#000000',bold=False,anchor=None):
    draw.text(xy,str(text),font=font(size,bold),fill=fill,anchor=anchor)
def paired_figure(data,labels,path,kind):
    W=1950;H=930;im=Image.new('RGB',(W,H),'white');d=ImageDraw.Draw(im)
    left=650;right=1830;top=80;bottom=H-270;plotW=right-left
    for x in [0,25,50,75,100]:
        xx=left+x/100*plotW;d.line((xx,top-15,xx,bottom),fill='#E0E0E0',width=2)
        draw_text(d,(xx,bottom+20),str(x),39,anchor='mt')
    colors=['#AD672D','#285D7A'];names=['Support with more concern','More comfortable with screening']
    ys=np.linspace(top+25,bottom-45,len(labels))
    for i,(key,label) in enumerate(labels):
        yy=float(ys[i]);draw_text(d,(left-28,yy),label,42,anchor='rm')
        for g,name in enumerate(['Profile 1','Profile 2']):
            r=data.loc[data.Measure.eq(key)&data.Profile.eq(name)].iloc[0]
            y=yy+(g-.5)*46;mean=float(r.Mean);lo=float(r['Lower 95%']);hi=float(r['Upper 95%'])
            x1=left+mean/100*plotW;a=left+lo/100*plotW;b=left+hi/100*plotW
            if kind=='bar':d.rectangle((left,y-13,x1,y+13),fill=colors[g])
            else:d.ellipse((x1-9,y-9,x1+9,y+9),fill=colors[g])
            d.line((a,y,b,y),fill='#222222',width=3);d.line((a,y-7,a,y+7),fill='#222222',width=3);d.line((b,y-7,b,y+7),fill='#222222',width=3)
            draw_text(d,(b+12,y),f'{mean:.1f}',36,anchor='lm')
    d.line((left,bottom,right,bottom),fill='#555555',width=2)
    xlabel='Average attitude score' if kind=='bar' else 'Perceived ease for the baby'
    draw_text(d,((left+right)/2,bottom+70),xlabel+' (0 to 100)',42,anchor='mt')
    for g,name in enumerate(names):
        x=left;y=H-115+g*58
        d.rectangle((x,y-12,x+32,y+12),fill=colors[g]);draw_text(d,(x+47,y),name,38,anchor='lm')
    im.save(path,dpi=(300,300))

def density_figure(path):
    bins=V['pca_density_bins'];assert int(bins.n.sum())==PCA_META['plotted_n']
    assert int(bins.n.min())>=5
    W,H=1950,810;im=Image.new('RGB',(W,H),'white');d=ImageDraw.Draw(im)
    left,right,top,bottom=190,1810,55,500
    def xx(x):return left+(float(x)+3.6)/7.2*(right-left)
    def yy(y):return bottom-(float(y)+2.2)/5.0*(bottom-top)
    for x in [-3,-2,-1,0,1,2,3]:
        d.line((xx(x),top,xx(x),bottom),fill='#E3E3E3',width=2)
        draw_text(d,(xx(x),bottom+14),str(x),35,anchor='mt')
    for y in [-2,-1,0,1,2]:
        d.line((left,yy(y),right,yy(y)),fill='#E3E3E3',width=2)
        draw_text(d,(left-20,yy(y)),str(y),35,anchor='rm')
    colors={'Support with more concern':'#AD672D','More comfortable with screening':'#285D7A'}
    for _,r in bins.iterrows():
        x,y=xx(r.PC1),yy(r.PC2);rad=6.2*np.sqrt(float(r.n))
        if r['Dominant profile']=='Support with more concern':
            d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=colors[r['Dominant profile']],outline='white',width=2)
        else:
            q=rad*.89;d.rectangle((x-q,y-q,x+q,y+q),fill=colors[r['Dominant profile']],outline='white',width=2)
    draw_text(d,((left+right)/2,bottom+66),f'First summary dimension ({PCA_META["pc1_percent"]:.1f}% of variation)',39,anchor='mt')
    lbl=Image.new('RGBA',(650,65),'white');ld=ImageDraw.Draw(lbl)
    draw_text(ld,(325,30),f'Second dimension ({PCA_META["pc2_percent"]:.1f}%)',38,anchor='mm')
    lbl=lbl.rotate(90,expand=True);im.paste(lbl,(22,int((top+bottom-650)/2)))
    for g,(name,color) in enumerate(colors.items()):
        x=310;y=H-130+g*60
        if g==0:d.ellipse((x-15,y-15,x+15,y+15),fill=color)
        else:d.rectangle((x-15,y-15,x+15,y+15),fill=color)
        draw_text(d,(x+35,y),name,37,anchor='lm')
    draw_text(d,(1760,H-95),'Larger symbols = more responses',33,anchor='rm')
    im.save(path,dpi=(300,300))

TMP.mkdir(parents=True,exist_ok=True)
paired_figure(T['observed_profiles'],[
 ('Positive affect (more positive)','Feeling positive'),('Emotional distress (less distress)','Less scared or sad'),
 ('Aversive feelings (less aversion)','Less angry or disgusted'),('Visit feasibility (more feasible)','Visits feel manageable'),
 ('Result usefulness (more useful)','Results feel useful'),('Ethical support (more support)','Screening feels right and fair')],TMP/'attitude_profiles.png','bar')
paired_figure(T['methods'],[(x,x) for x in ['Saliva sampling','Video observation','Doctor observation','Heart monitoring','Blood sampling','EEG','MRI']],TMP/'method_ease.png','dot')
density_figure(TMP/'profile_overlap.png')

# Clone the controlling interim reference, then replace its subject matter.
doc=Document(REF)
body=doc._element.body
for child in list(body):
    if child.tag != qn('w:sectPr'):body.remove(child)
for name,size,bold in [('Title',16,True),('Heading 1',12,True),('Heading 2',12,True),('Caption',11,False)]:
    if name not in doc.styles:
        s=doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH);s.base_style=doc.styles['Normal']
    else:s=doc.styles[name]
    s.font.name=FONT;s.font.size=Pt(size);s.font.bold=bold;s.font.color.rgb=RGBColor(0,0,0)
    s.paragraph_format.space_before=Pt(8 if name!='Title' else 0)
    s.paragraph_format.space_after=Pt(4)
    s.paragraph_format.keep_with_next=True

def runfmt(r,size=11.5,bold=False,italic=False):
    r.font.name=FONT;r.font.size=Pt(size);r.bold=bold;r.italic=italic;r.font.color.rgb=RGBColor(0,0,0)
    rf=r._element.get_or_add_rPr().get_or_add_rFonts()
    for key in ['ascii','hAnsi','eastAsia','cs']:rf.set(qn('w:'+key),FONT)
    return r

APPENDIX=False
NEXT_PAGE=False
def para(text='',label=None,size=11.5,before=0,after=4,keep=False,style=None):
    global NEXT_PAGE
    p=doc.add_paragraph(style=style or 'Normal')
    if NEXT_PAGE:
        p.paragraph_format.page_break_before=True
        NEXT_PAGE=False
    p.paragraph_format.space_before=Pt(before);p.paragraph_format.space_after=Pt(min(after,2) if APPENDIX else after)
    p.paragraph_format.line_spacing=1.0 if APPENDIX else 1.05;p.paragraph_format.widow_control=True
    p.paragraph_format.keep_with_next=keep
    if label:runfmt(p.add_run(label+' '),size,bold=True)
    runfmt(p.add_run(clean(text)),size)
    return p

def heading(text):
    main={'Demographics','Methods','Results','Interpretation','Appendix A Survey questions and created variables','Appendix B Values and analysis notes'}
    p=para(text,style='Heading 1' if text in main else 'Heading 2',before=8,after=4,keep=True)
    for r in p.runs:r.bold=True
    return p

def label(text,body):return para(body,label=text)
def pagebreak():
    global NEXT_PAGE
    NEXT_PAGE=True
def rule(cell,edge,val='single',sz=4,color='000000'):
    tcPr=cell._tc.get_or_add_tcPr(); borders=tcPr.find(qn('w:tcBorders'))
    if borders is None:borders=OxmlElement('w:tcBorders');tcPr.append(borders)
    e=borders.find(qn('w:'+edge))
    if e is None:e=OxmlElement('w:'+edge);borders.append(e)
    e.set(qn('w:val'),val);e.set(qn('w:sz'),str(sz));e.set(qn('w:color'),color)
def celltext(cell,text,align=WD_ALIGN_PARAGRAPH.LEFT,bold=False,size=10.5,indent=0):
    cell.text='';p=cell.paragraphs[0];p.alignment=align
    p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(0)
    p.paragraph_format.line_spacing=1.02;p.paragraph_format.keep_with_next=False
    p.paragraph_format.left_indent=Pt(indent)
    runfmt(p.add_run(clean(text)),size,bold=bold)
    cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
    pr=cell._tc.get_or_add_tcPr();m=pr.find(qn('w:tcMar'))
    if m is None:m=OxmlElement('w:tcMar');pr.append(m)
    for side,width in [('top',15),('bottom',15),('left',65),('right',65)]:
        e=OxmlElement('w:'+side);e.set(qn('w:w'),str(width));e.set(qn('w:type'),'dxa');m.append(e)

def table(number,title,headers,rows,widths,aligns=None,size=10.5):
    para(f'Table {number}',size=12,before=5,after=1,keep=True).runs[0].bold=True
    p=para(title,size=12,after=4,keep=True)
    for r in p.runs:r.italic=True
    t=doc.add_table(rows=1,cols=len(headers));t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for j,width in enumerate(widths):t.columns[j].width=Inches(width)
    for j,h in enumerate(headers):celltext(t.rows[0].cells[j],h,WD_ALIGN_PARAGRAPH.CENTER if j else WD_ALIGN_PARAGRAPH.LEFT,bold=False,size=size)
    hpr=t.rows[0]._tr.get_or_add_trPr();hpr.append(OxmlElement('w:tblHeader'))
    for row in rows:
        cells=t.add_row().cells
        for j,value in enumerate(row):
            celltext(cells[j],value,(aligns[j] if aligns else WD_ALIGN_PARAGRAPH.LEFT if j==0 else WD_ALIGN_PARAGRAPH.CENTER),size=size)
    for i,row in enumerate(t.rows):
        trpr=row._tr.get_or_add_trPr();trpr.append(OxmlElement('w:cantSplit'))
        for j,c in enumerate(row.cells):
            c.width=Inches(widths[j])
            for side in ['top','bottom','left','right','insideH','insideV']:rule(c,side,'nil',0)
            if i==0:rule(c,'top');rule(c,'bottom')
            if i==len(t.rows)-1:rule(c,'bottom')
    para('',size=3,after=2)
    return t

def picture(number,title,path,note,note_label='Note.'):
    para(f'Figure {number}',size=12,before=5,after=1,keep=True).runs[0].bold=True
    p=para(title,size=12,after=3,keep=True)
    for r in p.runs:r.italic=True
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_after=Pt(1)
    p.add_run().add_picture(str(path),width=Inches(6.5))
    shape=doc.inline_shapes[-1]
    dp=shape._inline.docPr;dp.set('descr',title)
    para(note,label=note_label,size=10.5,after=5)

REVIEW=ROOT/'Caregiver Outputs/layout_review_2026-10-29'
mapping=pd.read_csv(REVIEW/'attitude_15_item_to_6_score_mapping.csv').fillna('')
summary=pd.read_csv(REVIEW/'attitude_6_score_summary.csv').fillna('')
logic=json.loads((REVIEW/'attitude_scoring_logic_and_examples.json').read_text())
assert len(mapping)==15 and mapping.field.nunique()==15 and len(summary)==6
assert summary.unique_items.tolist()==[2,2,2,6,1,2]
assert summary.minimum_observed_items.tolist()==[2,2,2,4,1,2]
report=ROOT/'Cluster Analysis Report.docx'
REPORT_SHA=hashlib.sha256(report.read_bytes()).hexdigest()

# Review excerpt: the final report will retain demographics first.
p=para('Cluster Analysis Report',style='Title',after=2)
for r in p.runs:r.bold=True;r.font.size=Pt(16)
para('Measurement and layout draft for team review',size=11.5,after=3)
para('October 29, 2026',size=10.5,after=5)
para('Proposed placement: this measurement guide follows the demographics table and precedes the profile results. This excerpt shows the revised explanations, one analysis page, and the full item table for team review.',size=10.5)
heading('What support concern and burden mean')
label('Support for screening.','Favorable caregiver views of the screening offer: positive feelings, usefulness of detection-only information, and ethical/moral endorsement. It does not mean help received from family or clinicians. Importance of early help is a separate survey question.')
label('Concern.','Emotional discomfort about being offered the test, measured by Scared, Sad, Disgusted, and Angry. These items do not identify why a parent feels this way or measure a specific worry about the child’s future.')
label('Perceived burden.','Expected difficulty and doability of extra screening time and specialist appointments. The visit-feasibility score reflects these practical demands. Higher scores mean more manageable visits. Emotional discomfort is summarized separately.')
para('These are organizing terms for the six scores below, not three additional scores or validated scales.',size=10.5)
heading('How 15 survey items become six scores')
rows=[
 ('Positive feelings','1 Happy; 2 Comfortable','Average both; higher = more positive feelings.'),
 ('Less distress','3 Scared; 4 Sad','Reverse both, then average both; higher = less distress.'),
 ('Less anger or disgust','5 Disgusted; 6 Angry','Reverse both, then average both; higher = less anger or disgust.'),
 ('Visit feasibility','7–12 Difficulty and doability of extra time, one appointment, and a series of appointments','Reverse the 3 doability items; average at least 4 of 6; higher = more manageable.'),
 ('Result usefulness','13 Helpfulness when the test identifies autism but not future help needs','Reverse this item; one answer required; higher = more useful.'),
 ('Ethical/moral endorsement','14 Ethical to offer screening; 15 Morally right to screen one’s baby','Reverse both, then average both; higher = greater endorsement.')]
table(1,'The six scores and their source items',['Score','Numbered survey items','Combination and meaning'],rows,[1.25,2.75,2.5],aligns=[WD_ALIGN_PARAGRAPH.LEFT]*3,size=10.5)
para('Every item is first put on a 0 to 100 scale. Reversal aligns the direction; each score then averages only its own available items, subject to the minimum above. The six scores, rather than the 15 individual answers, enter the grouping analysis. Appendix A gives every question and response option.',size=10.5)

pagebreak()
heading('Example analysis Attitude patterns')
label('Research question.','Do parents show different combinations of favorable views, emotional discomfort, and expected visit demands?')
label('Variables.','The six scores in Table 1 use the 15 numbered questions in Appendix A. All run from 0 to 100; the table explains what higher values mean.')
label('Analysis.',f'Probability-based grouping of {C} responses with at least four scores observed. The six scores were the inputs. Screening intention, background, procedure ratings, and doctor confidence were kept separate. Two profiles provide a working summary.')
share=T['profile_shares'].set_index('Profile');rows=[]
for g,name in [('Profile 1','Support with more concern'),('Profile 2','More comfortable with screening')]:
    r=share.loc[g];interest=profile('heldout_associations','Probably/definitely take screening (%)',g)
    rows.append((name,f'{r["Share %"]:.1f}',f'{interest:.1f}'))
label('Results.','Both profiles showed substantial screening interest. The largest score differences concerned emotional responses to the screening offer.')
table(2,'Working profiles and separately measured screening interest',['Profile','Estimated share %','Definitely yes\nor Probably %'],rows,[3.3,1.5,1.7])
picture(1,'Six scores across the two working profiles',TMP/'attitude_profiles.png','Observed scores are weighted for uncertain assignment. Lines show 95% refit ranges. These are score units, not percentages of parents. Higher visit feasibility means the time and appointments seem more manageable.',note_label='Notes/Figures.')
label('Interpretation/Finding.','Emotional discomfort about the offer can coexist with interest. These answers do not explain why a parent feels uncomfortable or establish fixed parent types.')

pagebreak();APPENDIX=True
heading('Appendix A Fifteen survey items and score construction')
para('Items 1–6 share the actual prompt “How do you feel about being offered this test?” in an imagined four-month screening scenario. Their single-word labels appear below. Context is restated for repeated doability questions so that all 15 source items remain distinct.',size=10.5)
para('Each question is assigned to exactly one score. A score remains missing when its minimum is not met. For feasibility, only the doability items are reversed: the difficulty options already run toward ease.',size=10.5)
friendly={1:'Positive feelings',2:'Less distress',3:'Less anger or disgust',4:'Visit feasibility',5:'Result usefulness',6:'Ethical/moral endorsement'}
meaning={
1:'Happiness about being offered screening.',2:'Comfort about being offered screening.',
3:'Fear about being offered screening.',4:'Sadness about being offered screening.',
5:'Disgust about being offered screening.',6:'Anger about being offered screening.',
7:'Ease of the additional time.',8:'Whether that additional time seems doable.',
9:'Ease of arranging and attending one visit.',10:'Whether that separate visit seems doable.',
11:'Ease of arranging and attending several visits.',12:'Whether that series seems doable.',
13:'Usefulness to the caregiver without a forecast of help needs.',
14:'Whether a universal free offer is right and fair.',15:'Whether screening one’s baby fits personal moral beliefs.'}
contexts={8:'Context: an extra 15–30 minutes for the test.',10:'Context: one separate specialist appointment.',12:'Context: a series of specialist appointments.'}
rows=[]
for _,r in mapping.iterrows():
    idx=int(r['index']);si=int(r.score_index)
    left=f'{idx}  {friendly[si]}.\nMinimum {int(r.min_observed_items)} of {int(r.items_in_score)} in this score'
    wording=f'{r.field}\n“{r.exact_question}”'
    if idx in contexts:wording+=' '+contexts[idx]
    wording+=' Asks about: '+meaning[idx]
    if r.field_type=='slider':opts='1–5 slider: not at all to a lot. Intermediate positions have no named verbal labels.'
    else:opts=re.sub(r'\s*\|\s*','; ',str(r.exact_options))
    direction='Reverse after rescaling: use 100 minus the item score.' if bool(r.reverse_flag) else 'Keep direction after rescaling.'
    rows.append((left,wording,opts.rstrip('.')+'. Scoring: '+direction))
table('A1','All 15 items mapped to the six scored variables',['Item and score','Exact question and what it asks','Response options and direction'],rows,[1.2,3.2,2.1],aligns=[WD_ALIGN_PARAGRAPH.LEFT]*3,size=10.5)

pagebreak()
heading('Appendix B Scoring steps and a worked example')
for lead,text in [
 ('1 Rescale each answer.','Use the question’s documented lower and upper endpoints to place each valid answer on a 0 to 100 scale. Out-of-range or undeclared answers are missing.'),
 ('2 Align the direction.','Reverse only the items marked in Table A1. For example, a higher raw doability code means less doable, so it is reversed. A higher raw difficulty code already means easier.'),
 ('3 Form each score.','Average the available rescaled items within that score. Require 2/2 for each feeling pair, 4/6 for visit feasibility, 1/1 for usefulness, and 2/2 for ethical/moral endorsement.'),
 ('4 Apply the grouping threshold.','A response needs at least four of six observed scores to enter grouping. Responses below this threshold stay in applicable descriptive analyses.'),
 ('5 Handle missing scores and group.','For eligible responses, create 20 completed versions of missing score values. Standardize the six score columns within each version, then fit the working two-profile probability model. Missing raw items are not filled before the minimum-item rules.'),
 ('6 Summarize uncertainty.','Average assignment probabilities across versions. Existing full-preprocessing resampling refits provide uncertainty ranges. Score differences describe the groups; they do not independently validate them.')]:
    para(text,label=lead,size=10.5,after=5)
heading('Editable scoring equations')
p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
math=OxmlElement('m:oMathPara');om=OxmlElement('m:oMath');math.append(om)
def mr(text):
    r=OxmlElement('m:r');t=OxmlElement('m:t');t.text=text;r.append(t);return r
om.append(mr('s = 100 × '));frac=OxmlElement('m:f');numer=OxmlElement('m:num');numer.append(mr('x − L'));denom=OxmlElement('m:den');denom.append(mr('U − L'));frac.extend([numer,denom]);om.append(frac);p._p.append(math)
para('x is the observed answer; L and U are its permitted limits. For a reversed item, use 100 − s. The domain score is the mean of the available direction-aligned items when its minimum is met.',size=10.5)
heading('Illustrative calculation for less distress')
para('This example uses made-up answers to explain the calculation. It is not a study finding.',size=10.5)
table('B1','Two-item example on a 1 to 5 response scale',['Item','Example answer','After rescaling','After reversal'],[
 ('Scared','2','25','75'),('Sad','1','0','100'),('Less-distress score','Both answered','Mean of 75 and 100','87.5')],[2.0,1.25,1.5,1.75],size=10.5)
para('A score of 87.5 means relatively little reported distress in this example; it does not mean that 87.5% of parents are unconcerned. Three feasibility answers would not meet its 4-of-6 rule, so no observed feasibility score would be formed.',size=10.5)
para('These are study-created summaries. Treating ordered categories as equally spaced is a scoring assumption. None of the six scores alone is evidence of clinical benefit, actual participation, or a validated scale.',size=10.5)
para('Source: four verified English REDCap dictionaries from snapshot 20261028T141415608974Z. Wording and coding agree across projects. Table A1 preserves substantive wording and coded options, with simplified formatting. The example profile chart uses the existing October 28 analysis.',size=10)

# Retain the established simple page numbering.
footer=doc.sections[0].footer
if footer.tables:
    p=footer.tables[0].cell(0,2).paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    r=p.add_run();runfmt(r,size=10)
    x=OxmlElement('w:fldChar');x.set(qn('w:fldCharType'),'begin');r._r.append(x)
    ins=OxmlElement('w:instrText');ins.set(qn('xml:space'),'preserve');ins.text=' PAGE ';r._r.append(ins)
    x=OxmlElement('w:fldChar');x.set(qn('w:fldCharType'),'separate');r._r.append(x)
    txt=OxmlElement('w:t');txt.text='1';r._r.append(txt)
    x=OxmlElement('w:fldChar');x.set(qn('w:fldCharType'),'end');r._r.append(x)
upd=doc.settings.element.find(qn('w:updateFields'))
if upd is None:upd=OxmlElement('w:updateFields');doc.settings.element.append(upd)
upd.set(qn('w:val'),'true')
doc.core_properties.title='Cluster Analysis Report Layout Draft'
doc.core_properties.author='';doc.core_properties.last_modified_by=''
doc.core_properties.subject='Team layout review of survey items and score definitions'
work=TMP/'built_layout_draft.docx';doc.save(work)
editable={'word/document.xml','word/styles.xml','word/_rels/document.xml.rels','[Content_Types].xml','word/settings.xml','word/footer.xml','docProps/core.xml'}
with ZipFile(REF) as original,ZipFile(work) as built,ZipFile(FINAL,'w',ZIP_DEFLATED) as z:
    names=list(dict.fromkeys(original.namelist()))
    for name in names:z.writestr(name,built.read(name) if name in editable and name in built.namelist() else original.read(name))
    for name in built.namelist():
        if name not in names:z.writestr(name,built.read(name))
assert hashlib.sha256(report.read_bytes()).hexdigest()==REPORT_SHA
with ZipFile(FINAL) as z:
    xml=z.read('word/document.xml').decode();assert '\u2014' not in xml
assert len(Document(FINAL).tables)==4
assert len(Document(FINAL).tables[2].rows)==16
print(FINAL)
print('15 mapped items; 6 scores; existing final report preserved.')

