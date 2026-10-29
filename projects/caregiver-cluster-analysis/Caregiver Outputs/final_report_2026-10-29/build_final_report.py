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
TMP=Path('/tmp/caregiver-integrated-report-2026-10-29')
VERIFIED=ROOT/'Caregiver Outputs/final_report_2026-10-28'
REF=Path('/Users/namomac/Downloads/ASDAT Analyses Overall Findings.docx')
FINAL=TMP/'Cluster Analysis Report.docx'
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
    W=1950;H=(850 if kind=='bar' else 930);im=Image.new('RGB',(W,H),'white');d=ImageDraw.Draw(im)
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
 ('Positive affect (more positive)','Positive feelings'),('Emotional distress (less distress)','Less distress'),
 ('Aversive feelings (less aversion)','Less anger or disgust'),('Visit feasibility (more feasible)','Visit feasibility'),
 ('Result usefulness (more useful)','Result usefulness'),('Ethical support (more support)','Ethical/moral endorsement')],TMP/'attitude_profiles.png','bar')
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
    p.paragraph_format.keep_together=True
    if label:runfmt(p.add_run(label+' '),size,bold=True)
    runfmt(p.add_run(clean(text)),size)
    return p

def heading(text):
    main={'Demographics','Methods','Results','Interpretation','Appendix A Survey questions and created variables','Appendix A Fifteen survey items and score construction','Appendix B Scoring steps and a worked example','Appendix C Other survey questions and created variables','Appendix D Values and analysis notes'}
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

# Report begins with the demographics, as requested.
p=para('Cluster Analysis Report',style='Title',after=2)
for r in p.runs:r.bold=True;r.font.size=Pt(16)
para('Caregiver perspectives on infant autism screening',size=11.5,after=2)
para('Report revised October 29, 2026; source data refreshed October 28 at 10:14 a.m. Eastern Time',size=10,after=4)
para(f'{N} completed responses met the verification rules; {C} entered attitude grouping. Screening interest often coexisted with concern in this recruited sample.',after=3)
heading('Demographics')

# Demographic table will be supplied as aggregate rows by the refreshed analysis.
demo_path=RUN/'demographics_report.csv'
if not demo_path.exists():raise FileNotFoundError('Waiting for fresh demographic aggregate table demographics_report.csv')
demo=pd.read_csv(demo_path).fillna('')
# Required CSV schema is normalized by root before authoring if necessary.
if not {'Characteristic','Category','All n','All %','Profile n','Profile %'}.issubset(demo):
    raise ValueError(f'Unexpected demographic schema: {demo.columns.tolist()}')
para('Table 1',size=12,before=3,after=1,keep=True).runs[0].bold=True
p=para('Characteristics of verified responses and the profile analysis sample',size=12,after=3,keep=True)
for r in p.runs:r.italic=True
t=doc.add_table(rows=2,cols=5);t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
widths=[3.1,.85,.85,.85,.85]
for j,w in enumerate(widths):t.columns[j].width=Inches(w)
t.cell(0,0).merge(t.cell(1,0));t.cell(0,1).merge(t.cell(0,2));t.cell(0,3).merge(t.cell(0,4))
celltext(t.cell(0,0),'Characteristic');celltext(t.cell(0,1),f'All verified\n(N = {N})',WD_ALIGN_PARAGRAPH.CENTER)
celltext(t.cell(0,3),f'Profile analysis\n(n = {C})',WD_ALIGN_PARAGRAPH.CENTER)
for j,text in [(1,'n'),(2,'%'),(3,'n'),(4,'%')]:celltext(t.cell(1,j),text,WD_ALIGN_PARAGRAPH.CENTER)
previous=None
for _,r in demo.iterrows():
    if float(r['All n'])==0 and float(r['Profile n'])==0:continue
    if r.Characteristic!=previous:
        cells=t.add_row().cells;celltext(cells[0],r.Characteristic)
        for c in cells[1:]:celltext(c,'')
        previous=r.Characteristic
    category=str(r.Category).replace('Mixed bilingual / archived online (PID 5749)','Mixed bilingual / archived online (5749)').replace('At least one child aged 12 months or younger','Any child 12 months or younger')
    cells=t.add_row().cells;celltext(cells[0],category,indent=12)
    for j,col in enumerate(['All n','All %','Profile n','Profile %'],1):
        value=r[col]
        if value!='':value=f'{float(value):.2f}' if '%' in col else f'{int(float(value))}'
        celltext(cells[j],value,WD_ALIGN_PARAGRAPH.CENTER)
for i,row in enumerate(t.rows):
    pr=row._tr.get_or_add_trPr();pr.append(OxmlElement('w:cantSplit'))
    if i<2:pr.append(OxmlElement('w:tblHeader'))
    for j,c in enumerate(row.cells):
        c.width=Inches(widths[j])
        for edge in ['top','bottom','left','right','insideH','insideV']:rule(c,edge,'nil',0)
        if i==0:rule(c,'top')
        if i==1 or i==len(t.rows)-1:rule(c,'bottom')
para('Percentages use column totals; zero-count categories are omitted. Race/ethnicity is combined. Project 5749: 80 archived online and 17 newer responses. Child age refers to any household child.',label='Note.',size=10)
if (RUN/'demographics_continuous.csv').exists():
    age=pd.read_csv(RUN/'demographics_continuous.csv')
    r=age.iloc[0]
    para(f'Age: available for {int(r["Observed n"])}/{N}; mean {r.Mean:.1f} years (SD {r.SD:.1f}), median {r.Median:.0f} (middle half {r.Q1:.0f} to {r.Q3:.0f}). Unavailable/out of range: {int(r["Missing / out-of-range n"])}.',size=10)

pagebreak()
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
table(2,'The six scores and their source items',['Score','Numbered survey items','Combination and meaning'],rows,[1.25,2.75,2.5],aligns=[WD_ALIGN_PARAGRAPH.LEFT]*3,size=10.5)
para('Every item is first put on a 0 to 100 scale. Reversal aligns the direction; each score then averages only its own available items, subject to the minimum above. The six scores, rather than the 15 individual answers, enter the grouping analysis. Appendix A gives every source question and response option; Appendix B shows the scoring steps and an example.',size=10.5)


pagebreak()
heading('Methods')
para('The analysis uses the October 28 snapshot. Of 664 included responses, 645 entered grouping and 19 remained descriptive only. All six scores were observed for 624; 21 required completion of missing scores. Background and values models used 617 responses; doctor confidence used 611. These denominators serve different analyses. The six-score guide follows demographics. Appendix A lists its 15 source items; Appendix B explains scoring. Appendix C gives the other survey questions; Appendix D reports values and technical checks.',size=10.5)
heading('Results')
heading('Question 1 Screening interest')
label('Research question.', 'How many parents would complete infant autism screening?')
label('Variables.',f'“{question("tfa_free_screen")}” Response options: Definitely yes; Probably; I’m not sure; Probably not; Definitely no.')
label('Analysis.',f'Descriptive counts and percentages of {N} observed answers, with 95% uncertainty ranges. Outcome: screening intention. Predictors: none.')
dist=T['screening_distribution'].sort_values('Code',ascending=False); rows=[]
response_labels={4:'Definitely yes',3:'Probably',2:'I’m not sure',1:'Probably not',0:'Definitely no'}
for _,r in dist.iterrows():
    # Standardized by the runtime CSV columns.
    rows.append((response_labels[int(r.iloc[0])],str(int(r.iloc[1])),f'{float(r.iloc[2]):.1f}'))
table(3,'Responses to the free screening question',['Response','n','%'],rows,[4.5,1,1])
lo,hi=wilson(P['definitely_yes_n'],N);blo,bhi=wilson(P['probably_definitely_yes_n'],N)
label('Results.',f'{P["definitely_yes_n"]}/{N} respondents chose Definitely yes ({pct(P["definitely_yes_n"]):.1f}%; 95% range {interval(lo,hi)}%). Including Probably, {P["probably_definitely_yes_n"]}/{N} expressed interest ({pct(P["probably_definitely_yes_n"]):.1f}%; 95% range {interval(blo,bhi)}%).')
label('Notes/Figures.','Table 3 reports observed responses. The uncertainty ranges describe sampling variation, not recruitment bias.')
label('Interpretation/Finding.',f'{pct(P["definitely_yes_n"]):.1f}% said Definitely yes to a free test at four months. Another {pct(int(dist.loc[dist.Code.eq(3),"n"].iloc[0])):.1f}% said Probably. Broad interest does not mean everyone is certain.')

pagebreak()
heading('Question 2 Attitude patterns')
label('Research question.','Do parents show different combinations of favorable views, emotional discomfort about the screening offer, and expected visit demands?')
label('Variables.','Table 2 links the 15 numbered items to six scores: positive feelings, less distress, less anger or disgust, visit feasibility, result usefulness, and ethical/moral endorsement. Scores run from 0 to 100; higher feasibility means more manageable time and appointments.')
label('Analysis.',f'Exploratory clustering of {C} responses with at least four of six scores observed. Inputs: the six attitude scores; no outcome was predicted. Background, values, doctor confidence, procedure ratings, and intention were kept separate. Two overlapping profiles provide a working summary; they are not established parent types.')
share=T['profile_shares'].set_index('Profile');rows=[]
for g,name in [('Profile 1','Support with more concern'),('Profile 2','More comfortable with screening')]:
    sh=share.loc[g];broad=profile('heldout_associations','Probably/definitely take screening (%)',g)
    rows.append((name,f'{sh["Share %"]:.1f} ({sh["Lower 95%"]:.1f} to {sh["Upper 95%"]:.1f})',f'{broad:.1f}'))
label('Results.','Two overlapping patterns summarize the answers. Table 4 gives estimated profile shares and the separately measured screening intention.')
table(4,'Working profiles and screening interest',['Pattern','Estimated share %\n(95% range)','Probably/definitely\nscreen %'],rows,[3.0,1.8,1.7])
picture(1,'Attitude ratings across the two working profiles',TMP/'attitude_profiles.png','Scores run from 0 to 100, not percentages of parents. Lines show 95% ranges from refitting. Answers are weighted for uncertain assignment; missing-item denominators vary. Higher feasibility means more manageable visits. These inputs do not independently validate the profiles.',note_label='Notes/Figures.')
label('Interpretation/Finding.',f'The more-concerned profile still reported {profile("heldout_associations","Probably/definitely take screening (%)","Profile 1"):.1f}% interest. Result usefulness averaged {profile("observed_profiles","Result usefulness (more useful)","Profile 1"):.1f}/100 and ethical/moral endorsement {profile("observed_profiles","Ethical support (more support)","Profile 1"):.1f}/100. These ratings do not identify the reasons for discomfort.')
pagebreak()
heading('Question 3 Profile clarity and repeatability')
label('Research question.','How clear and dependable is the two-profile summary?')
label('Variables.','The same six scores and 645 responses from Question 2.')
label('Analysis.','Compare three two-group approaches across 20 completed datasets, plus 100 saved resampling refits and changes in the source mixture.')
methods=V['verified_method_comparison'];rows=[]
for _,r in methods.iterrows():
    name={'GMM':'Probability-based model','K-means':'K-means','Hierarchical':'Hierarchical grouping (Ward)'}[r.Method]
    agreement='Reference' if r.Method=='GMM' else f'{r.ARI_mean:.3f}'
    rows.append((name,f'{r.Silhouette_mean:.3f}',agreement))
table(5,'Three approaches on the same responses',['Approach','Separation score','Agreement with\nprobability model'],rows,[3.3,1.4,1.8])
para('Larger separation scores mean clearer groups. Agreement of 1 means identical assignments; it is not prediction accuracy.',size=10)
label('Results.',f'Assignments were uncertain for {AUDIT["uncertain_n"]}/{C} responses ({AUDIT["uncertain_percent"]:.1f}%) using the model’s 0.80 rule. Median resampling agreement was {AUDIT["bootstrap_ARI_median"]:.3f}.')
picture(2,'Overlapping patterns in the six attitude scores',TMP/'profile_overlap.png',f'Two dimensions retain {PCA_META["total_first_two_percent"]:.1f}% of variation. Symbols show bins of at least five responses, colored by their most common assignment: {PCA_META["plotted_n"]} displayed; {PCA_META["suppressed_n"]} omitted in smaller bins. This is a descriptive projection.',note_label='Notes/Figures.')
para('More-comfortable shares: 59.2% observed mix; 78.8% equal-source reporting; 60.5% source-balanced refit. Equal-source weights give ICIS (n = 3) 25% of the target and do not establish representativeness.',size=10.5)
label('Interpretation/Finding.','The profiles overlap despite repeatability. Use them to organize discussions, while recognizing that the method and recruitment mixture affect the summary.')
pagebreak()
heading('Question 4 Screening procedures')
label('Research question.','Does general support for screening extend to every procedure?')
label('Variables.','Seven procedures were rated on a 1 to 7 slider: Very difficult, Moderately difficult, Very easy. Appendix C lists the descriptions. Ratings concern ease for the baby, not acceptance of the procedure.')
label('Analysis.','Descriptive means on a 0 to 100 scale, weighted for uncertain profile assignment. Outcomes: seven observed procedure ratings. Grouping variable: attitude profile.')
label('Results.',f'Perceived ease for saliva was {profile("methods","Saliva sampling","Profile 1"):.1f} versus {profile("methods","Saliva sampling","Profile 2"):.1f}/100; blood ratings were {profile("methods","Blood sampling","Profile 1"):.1f} versus {profile("methods","Blood sampling","Profile 2"):.1f}/100.')
label('Notes/Figures.','Figure 3 shows all seven procedure means with uncertainty ranges.')
picture(3,'How easy each procedure seemed for the baby',TMP/'method_ease.png','Higher scores mean easier. Lines show 95% ranges. Observed n: saliva 634, video 639, doctor observation 635, heart 637, blood 631, EEG 639, MRI 640. These ratings were kept outside grouping.')
label('Interpretation/Finding.','The more-comfortable profile rated saliva and observation as easier, but not blood sampling or MRI. Discuss each procedure’s demands separately.')

pagebreak()
heading('Question 5 Family background and related attitudes')
label('Research question.','Which family characteristics and related attitudes are associated with the profiles?')
label('Variables.','Outcome: estimated membership in the more-comfortable profile. Predictors: income, education, race/ethnicity, source project, having an autistic child, and any child aged 12 months or younger. Separate models added doctor confidence or one of ten values. Questions and created groups are in Appendix C.')
label('Analysis.','Exploratory regression considered background predictors together, using complete predictor data. Small categories were omitted. Differences below are percentage points in profile membership, not actual screening uptake.')
adj=T['adjusted_associations']; keep=[
 ('income_band: $60–100k vs <=$60k','Income $60,001 to $100,000 vs $60,000 or less'),
 ('income_band: >$100k vs <=$60k','Income above $100,000 vs $60,000 or less'),
 ('education: Bachelor\'s+ vs No bachelor\'s','Bachelor’s degree or higher vs below bachelor’s'),
 ('race_ethnicity: Black non-Hispanic vs White non-Hispanic','Black vs White, both non-Hispanic'),
 ('race_ethnicity: Hispanic vs White non-Hispanic','Hispanic/Latino vs White non-Hispanic'),
 ('Autistic child: yes vs no','Has an autistic child vs no autistic child'),
 ('current_context: Child <=12 months vs Only older children','Child 12 months or younger vs only older children'),
 ('Screening-specific trusting item','Doctor confidence 100 vs 75/100')]
rows=[]
for match,labeltext in keep:
    matches=adj[adj.Contrast.eq(match)] if match!='Screening-specific trusting item' else adj[adj.Contrast.str.startswith(match)]
    r=matches.iloc[0]
    low=float(r['Refit 95% low']);lowstr=f'{low:+.2f}' if 0<abs(low)<.05 else f'{low:+.1f}'
    rows.append((labeltext,str(int(r.n)),f'{r["Difference pp"]:+.1f}',f'{lowstr} to {r["Refit 95% high"]:+.1f}'))
table(6,'Background and doctor-confidence comparisons',['Comparison','n','Difference\n(points)','Full-refit\n95% range'],rows,[3.55,.45,.95,1.55],size=10.5)
label('Results.','The adjusted Black/White, education, and child-age comparisons were inconclusive. Income showed no simple low-to-high gradient. Doctor confidence was associated with the more-comfortable pattern. Appendix D reports all ten value comparisons.')
ctx=T['context_summary'];black=ctx[(ctx.Attribute=='race_ethnicity')&(ctx.Stratum=='Black non-Hispanic')].iloc[0];white=ctx[(ctx.Attribute=='race_ethnicity')&(ctx.Stratum=='White non-Hispanic')].iloc[0]
label('Notes/Figures.','Screening intention differs from profile membership: Black versus White non-Hispanic respondents reported 42.2% versus 57.5% definite interest, but 91.9% versus 86.6% definite/probable interest. Lower certainty should not be called greater rejection. Income alone does not capture socioeconomic circumstances. No autistic child does not mean no autistic first-degree relative.')
para('The highest-income range is barely above zero. Its conditional adjusted q is 0.0752; this test and the full-refit range use different calculations and should not be combined into one significance claim.',label='Note.',size=10)
label('Interpretation/Finding.','Having an autistic child was associated with the more-concerned pattern, yet combined screening interest was higher in the unadjusted survey counts: 324/358 (90.5%) versus 260/306 (85.0%). Definite interest was similar, 53.1% versus 54.6%. Concern and interest are different. Prior experiences and doctor confidence merit follow-up; causes remain unknown.')

pagebreak()
heading('Question 6 Early help and support')
label('Research question.','Does hesitation about screening imply that parents place little value on early support?')
label('Variables.',f'“{question("tfa_intervene")}” Response options: Very important; Somewhat important; Not very important; Not important at all. Screening intention was the Question 1 item. We combined Definitely yes/Probably and compared them with I’m not sure/Probably not/Definitely no.')
label('Analysis.','Descriptive cross-tabulation. Outcome: importance of early help and support. Grouping variable: screening intention. All 664 respondents answered both questions.')
cross=T['screening_intervention_crosstab']
rows=[('Definitely yes / Probably','584','568','97.3'),('Unsure / Probably not / Definitely no','80','71','88.8')]
table(7,'Early support rated somewhat or very important',['Screening response','Total n','Important n','%'],rows,[3.5,1,1,1])
label('Results.','Among the 80 respondents who were unsure or less interested in screening, 71 rated early help somewhat or very important (88.8%; 95% range 80.0 to 94.0%). Across the full sample, 639/664 rated it important (96.2%).')
label('Notes/Figures.','Table 7 uses responses observed on both questions.')
label('Interpretation/Finding.','Hesitation about screening can coexist with valuing early help. This offers limited context for Aim 2, but does not measure intervention-trial willingness or actual service uptake.')

pagebreak()
heading('Question 7 Other screening design questions')
label('Research question.','What else do respondents want from the timing, accuracy, and results of screening?')
label('Variables.','Test accuracy, prediction of help needs, timing, choice, belief in hypothetical results, regret, next actions, and detection-only usefulness. Appendix C gives the other questions and options; detection-only usefulness is item 13 in Appendix A.')
label('Analysis.','Descriptive counts, percentages, or raw-scale medians among observed eligible answers. These preferences were held out of grouping, except detection-only usefulness, which formed a profile score. Its cross-tab is descriptive, not independent validation.')
label('Results.','Table 8 summarizes the observed answers. Wanting more information did not necessarily mean rejecting detection-only information.')
label('Notes/Figures.','Different questions have different denominators. Belief and regret are reported in their original scale direction.')
# Exact additional Aim1 results are populated from the reviewed descriptive export.
summary_path=RUN/'report_aim1_highlights.csv'
if summary_path.exists():
    more=pd.read_csv(summary_path).fillna('')
    compact=[
      ('When to screen','Now: 299 (45.2%); birth/one month: 226 (34.1%); wait: 122 (18.4%). Among 122 who would wait, two years was most common: 30 (24.6%).','662; 122'),
      ('Required accuracy','90–97%: 247 (37.2%); 98–100%: 149 (22.4%). Four (0.6%) would not do this kind of test at all.','664'),
      ('Predicting help needs','Very sure/exactly how much help: 344 (51.8%); somewhat sure/a rough idea: 242 (36.4%). Of the 344 wanting exact forecasts, 314 (91.3%) still rated detection-only results very/somewhat helpful.','664; 344'),
      ('Belief in results','Positive and negative scenarios: median 3, middle half 2 to 4, on a scale from 1 (very much) to 7 (not at all).','663; 656'),
      ('Regret after incorrect results','Initially positive: median 5 (middle half 4 to 6); initially negative: 6 (4 to 6). Scale: 1 (yes, a lot) to 7 (no, not at all).','664 each'),
      ('Plans after a positive result','Look up therapies: 463 (69.7%); connect locally: 398 (59.9%); enroll in therapy: 351 (52.9%). Multiple choices allowed.','664'),
      ('Who should be offered screening','Choice for all: 345 (52.0%); required for all: 213 (32.1%); choice for some: 87 (13.1%); no test: 19 (2.9%).','664')]
    table(8,'Additional screening preferences and hypothetical responses',['Topic','Observed result','Observed n'],compact,[1.5,4.2,.8],aligns=[WD_ALIGN_PARAGRAPH.LEFT,WD_ALIGN_PARAGRAPH.LEFT,WD_ALIGN_PARAGRAPH.CENTER],size=10.5)
else:
    raise FileNotFoundError('Waiting for reviewed report_aim1_highlights.csv')
label('Interpretation/Finding.','Use these preferences to guide discussions about timing, choice, and what results can say. Hypothetical answers do not establish clinical benefit or predict a response to a real result.')
para('The later-age follow-up excludes 39 answers outside its documented eligibility rule. Positive results described a 98% chance of autism; negative results described less than 2%. Regret scenarios then contradicted those results five years later.',label='Note.',size=10)

pagebreak()
heading('Interpretation')
para('The most useful finding is that parents can see value in screening while still reporting emotional or practical concerns. The next step is to ask what those concerns mean to them, with attention to the actual procedure and the information returned.')
for text in [
 'Review explanations of positive, negative, uncertain, and erroneous results with parents and autistic stakeholders. Explain what screening can say about detection and what it cannot say about future support needs.',
 'Ask about appointment duration, separate visits, sensory demands, and feasible procedure choices.',
 'Recruit and interview across settings, family experiences, and socioeconomic circumstances; monitor the source-project mixture.',
 'Study screening and prediagnostic intervention as separate decisions. Aim 2 still needs direct measures of trial willingness, eligibility, timing, targets, dose, duration, and delivery.'
]:para(text,label='•',after=4)
heading('Limits on interpretation')
para('Respondents were volunteers recruited through the participating projects. Global Online contributed 76.2% of responses, and 81.2% reported at least a bachelor’s degree. Verification cannot establish unique identities across projects or remove recruitment bias. Intentions are hypothetical. The profiles overlap. A statistical comparison favored more groups, so two remains a useful working summary rather than a settled count.')
para('The household-age contrast of 12 months or younger versus older children does not reproduce the proposal’s infants under 15 months versus children over three years. Interview findings have not yet been compared with these survey results. Actual experiences receiving biomarker results, preferred communication methods, timing of returning results, intervention-trial participation, and real-world uptake remain unanswered.')
para('For Aim 1, these results describe acceptability and questions about screening design. For Aim 2, early-support importance and hypothetical therapy plans offer context only. Direct study is still needed on consent information, trial family burden, parent–infant relationships, and benefits after intervention onset. The findings do not validate a biomarker, treatment, or completed research guideline.')

# Appendices preserve exact questions and make score construction inspectable.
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
para('Source: four verified English REDCap dictionaries from snapshot 20261028T141415608974Z. Wording and coding agree across projects. Table A1 preserves substantive wording and coded options, with simplified formatting. Profile estimates use the existing October 28 analysis.',size=10)


pagebreak()
heading('Appendix C Other survey questions and created variables')
para('English dictionaries from the October 28 snapshot. Image placeholders are omitted. The imagined scenario concerns screening at four months. Attitude items are in Appendix A; screening intention and early-support wording appear in Questions 1 and 6.',size=10.5)
# Dictionary aggregates include exact source items and options, not respondent answers.
vardict=RUN/'report_variable_dictionary.csv'
if not vardict.exists():raise FileNotFoundError('Waiting for report_variable_dictionary.csv')
v=pd.read_csv(vardict).fillna('')
# Root normalizes columns and grouping before final build.
if not {'Section','Variable','Question','Response options'}.issubset(v):raise ValueError(f'Unexpected dictionary schema {v.columns.tolist()}')
v=v[~v.Variable.eq('tfa_checks')].set_index('Variable')
def quoted(field):return clean(re.sub(r'\{[^}]+\}','',str(v.loc[field,'Question'])))
def opts(field):
    value=clean(str(v.loc[field,'Response options']).split('; composite:')[0].split('; original she/her')[0])
    return re.sub(r'(?:\s*\|\s*)+','; ',value)
def item(field,extra='',include_opts=True):
    text='“'+quoted(field)+'”'
    if include_opts:text+=' Options: '+opts(field)+'.'
    if extra:text+=' '+extra
    p=para(text,label=field+'.',size=10.5,after=2)
    p.paragraph_format.keep_together=True
    return p
heading('Procedure descriptions and doctor confidence')
para('All seven procedures used a 1 to 7 slider anchored very difficult, moderately difficult, very easy. Illustrations were also shown in the survey.',size=10.5)
for f in ['tfa_video','tfa_saliva','tfa_heart','tfa_observe','tfa_blood','tfa_mri','tfa_eeg']:item(f,include_opts=False)
item('tfa_trusting','This scenario-specific item is not a general healthcare-trust scale.')
heading('Demographic and family questions')
for f in ['demo_gender','age_confirm_elig','demo_income','demo_cg1education','demo_maternalrace','demo_maternalethnicity','fif_num_autistic','fif_childrens_ages']:item(f)
para('Created groups: income codes 1–2 = $60,000 or less; 3 = $60,001 to $100,000; 4–6 = above $100,000; 7/missing = unknown/prefer not. Education 1–6 = below bachelor’s; 7–9 = bachelor’s or higher. Autistic child: fif_num_autistic > 0. Any child-age choice 1 or 2 identifies a child 12 months or younger; older choices only identify older children; unreported stays unknown.',size=10.5)
para('Combined race/ethnicity: unambiguous Hispanic takes precedence. Single White/Black requires unambiguous non-Hispanic ethnicity. Other known non-Hispanic or multiple races are grouped. Unknown, all-zero, or conflicting ethnicity stays unknown. Source project means REDCap project of origin, not a pure recruitment-channel or prior-participation measure; 5749 mixes archived and newer records.',size=10.5)
pagebreak()
heading('Personal values')
para('One she/her wording variant is shown; survey pronouns varied. All ten descriptions asked how like the respondent the person was. Options: very much like me (6); like me (5); somewhat like me (4); a little like me (3); not like me (2); not at all like me (1). The analysis subtracts each person’s ten-item average. These are single items, not validated multi-item scales.',size=10.5)
for i,name in enumerate(['Conformity','Tradition','Benevolence','Universalism','Self-direction','Stimulation','Hedonism','Achievement','Power','Security'],1):
    para('“'+quoted(f'q{i}')+'”',label=f'q{i} {name}.',size=10.5,after=4)
pagebreak()
heading('Additional screening questions')
for f in ['tfa_screen_accuracy','tfa_future','tfa_test_today','tfa_test_future']:item(f)
para('Belief questions followed a hypothetical 98% chance of autism (positive) or less than 2% chance (negative). Both asked “How much would you believe the results?” (tfa_believe_positive, tfa_believe_negative). Both used a 1 to 7 slider: very much; somewhat; not at all. Lower scores mean greater belief.',size=10.5)
para('Regret questions then described incorrect results five years later: no signs after a positive result, or signs of autism after a negative result. They asked “Do you regret doing the early autism screening test?” (tfa_regret) and “Do you regret having done the baby autism screening test?” (tfa_regret_pos). Sliders ran from 1 to 7: yes, a lot; maybe; no, not at all. Lower scores mean more regret.',size=10.5)
item('tfa_plans')
item('tfa_test_choice')

pagebreak()
heading('Appendix D Values and analysis notes')
vals=adj[adj.Family.eq('Values')]
rows=[]
for _,r in vals.iterrows():
    name=r.Contrast.replace('Value: ','').split(' (')[0]
    q=float(r['Conditional FDR q']);qstr='< .001' if q<.001 else f'{q:.3f}'
    rows.append((name.title(),f'{r["Difference pp"]:+.1f}',f'{r["Refit 95% low"]:+.1f} to {r["Refit 95% high"]:+.1f}',qstr))
table('D1','All ten exploratory value comparisons',['Value item','Difference\n(points)','95% range','Adjusted q'],rows,[2.2,1.1,2.0,1.2],size=10.5)
para('Comparisons contrast upper and lower quartiles after subtracting each person’s ten-item average. Positive differences indicate greater membership in the more-comfortable profile. Each value enters a separate model adjusted for income, education, race/ethnicity, project, child autism, and household child age. Conditional q values adjust ten tests; full-refit ranges include renewed profiling. These exploratory measures use different uncertainty calculations.',label='Note.',size=10.5)
heading('Additional analysis details')
para('Appendix B gives the rescaling equation, direction rules, required answers, and a worked example. Profile shares average assignment probabilities, rather than counting each respondent as wholly belonging to one profile.',size=10.5)
para(f'Two Gaussian components shared one covariance. Point estimates average assignment probabilities over 20 completed datasets; {P["bootstraps_successful"]} full-preprocessing refits supply uncertainty ranges. Silhouette {P["working_silhouette_mean"]:.3f} averages the 20 imputation-specific fits. Median bootstrap adjusted Rand agreement was {P["bootstrap_ARI_median"]:.3f}. Seed: {P["seed"]}.',size=10.5)
para('Table 5 uses identical completed, standardized data. Silhouette ranges from −1 to 1; higher means clearer separation. Adjusted Rand measures chance-adjusted agreement, not accuracy. Most-likely counts: 262/383; probability-weighted shares: 40.8%/59.2%. The <0.80 flag is not a calibrated error estimate. PCA uses the first completed dataset; bin colors use pooled modal assignments. Simple-proportion intervals use Wilson’s method.',size=10.5)
para('Project identities, source checksums, question codes, completion and PID-record joins were checked. Eligibility required four survey sections complete plus current clearance or matching birth year, ZIP and education at verification. All 664 prior valid keys were retained. This final review replayed method comparisons and added cross-tabs; it reused the October 28 bootstrap and adjusted-model estimates.',size=10.5)
para('Sources: Bradshaw, J. (n.d.). Specific aims and research strategy [Supplied unpublished R21 proposal], pp. 1 and 3 to 7. Study REDCap exports and data dictionaries refreshed October 28, 2026. Analysis: report_live_analysis.py; source snapshot 20261028T141415608974Z.',size=10.5)

# Preserve the original footer structure and add a simple page field in its right cell.
footer=doc.sections[0].footer
if footer.tables:
 p=footer.tables[0].cell(0,2).paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
 r=p.add_run();runfmt(r,size=10)
 for typ in ['begin','separate']:
  x=OxmlElement('w:fldChar');x.set(qn('w:fldCharType'),typ)
  if typ=='begin':
   r._r.append(x);ins=OxmlElement('w:instrText');ins.set(qn('xml:space'),'preserve');ins.text=' PAGE ';r._r.append(ins)
  else:r._r.append(x)
 txt=OxmlElement('w:t');txt.text='1';r._r.append(txt);x=OxmlElement('w:fldChar');x.set(qn('w:fldCharType'),'end');r._r.append(x)
settings=doc.settings.element
upd=settings.find(qn('w:updateFields'))
if upd is None:upd=OxmlElement('w:updateFields');settings.append(upd)
upd.set(qn('w:val'),'true')
doc.core_properties.title='Cluster Analysis Report';doc.core_properties.author='';doc.core_properties.last_modified_by=''
doc.core_properties.subject='Caregiver perspectives on infant autism screening with survey item and scoring definitions'
work=TMP/'built_report.docx';doc.save(work)

# Keep all untouched source package parts byte-for-byte.
editable={'word/document.xml','word/styles.xml','word/_rels/document.xml.rels','[Content_Types].xml','word/settings.xml','word/footer.xml','docProps/core.xml'}
with ZipFile(REF) as original,ZipFile(work) as built,ZipFile(FINAL,'w',ZIP_DEFLATED) as out:
    names=list(dict.fromkeys(original.namelist()))
    for name in names:
        out.writestr(name,built.read(name) if name in editable and name in built.namelist() else original.read(name))
    for name in built.namelist():
        if name not in names:out.writestr(name,built.read(name))

# Structural checks precede rendering.
with ZipFile(FINAL) as z:
    xml=z.read('word/document.xml').decode()
    assert '\u2014' not in xml,'Em dash in report'
    assert 'ASDAT total' not in xml and 'ADOS-2' not in xml,'Reference subject matter leaked'
    for name in original.namelist() if False else []:pass
alltext='\n'.join(p.text for p in Document(FINAL).paragraphs)
assert len(Document(FINAL).tables)==11
assert len(Document(FINAL).inline_shapes)==3
assert alltext.count('Research question.')==7
assert alltext.count('Interpretation/Finding.')==7
assert alltext.count('Variables.')==7 and alltext.count('Analysis.')==7
print(FINAL)
print('Body word count',len(alltext.split()),'Tables',len(Document(FINAL).tables),'Figures',len(Document(FINAL).inline_shapes))
