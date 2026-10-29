from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib,json,re
import joblib,numpy as np,pandas as pd
from statsmodels.stats.proportion import proportion_confint

PROJECT=Path('/Users/namomac/esd-redcap-metadata-watcher/projects/caregiver-cluster-analysis')
RUN=PROJECT/'Caregiver Outputs/report_refresh_2026-10-28_20261028T141415608974Z'
RESTRICTED=PROJECT/'Caregiver Outputs/restricted/report_refresh_2026-10-28_20261028T141415608974Z'
OUT=PROJECT/'Caregiver Outputs/final_report_2026-10-28';OUT.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
expected='7bdd9a0a3ba58073102a0b9c475a938d32c93db1604446c5bf9e0be1ec7c6042'
assert sha(RESTRICTED/'analysis_inputs.joblib')==expected,'Trusted input bundle checksum mismatch'
prov=json.loads((RUN/'provenance.json').read_text());snapshot=PROJECT/'Caregiver Outputs/restricted/cache'/prov['source_snapshot']
for filename,details in prov['source_files'].items():
 assert Path(filename).name==filename and sha(snapshot/filename)==details['sha256'],filename
assert sha(snapshot/'6277_record.json')==prov['verification_manifest']['sha256']
inputs=joblib.load(RESTRICTED/'analysis_inputs.joblib');raw=inputs['raw'];assert len(raw)==664 and raw.index.is_unique
num=lambda f:pd.to_numeric(raw[f],errors='coerce')
fields=['fif_num_autistic','tfa_free_screen','tfa_future','tfa_overall_help','tfa_regret','tfa_regret_pos']
limits={'fif_num_autistic':(0,4),'tfa_free_screen':(0,4),'tfa_future':(1,5),'tfa_overall_help':(1,4),'tfa_regret':(1,7),'tfa_regret_pos':(1,7)}
for f,(lo,hi) in limits.items():
 x=num(f);assert x.notna().all() and x.between(lo,hi).all() and x.eq(x.round()).all(),f
# Validate the raw slider anchors and the actual preceding scenarios in every study.
clean=lambda s:re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',s)).strip()
for pid in [4797,4581,5749,4931]:
 meta={r['field_name']:r for r in json.loads((snapshot/f'{pid}_metadata.json').read_text())}
 for f in ['tfa_regret','tfa_regret_pos']:
  assert (meta[f]['text_validation_min'],meta[f]['text_validation_max'])==('1','7')
  assert meta[f]['select_choices_or_calculations']=='yes, a lot | maybe | no, not at all'
 assert 'no signs of autism' in clean(meta['table1_p09']['field_label']).lower()
 assert 'showing definite signs of autism' in clean(meta['table1_p13']['field_label']).lower()

def record(row,n,d):
 lo,hi=proportion_confint(int(n),int(d),method='wilson')
 return {**row,'Count':int(n),'Observed denominator':int(d),'Percent':100*n/d,
         'Wilson 95% low':100*lo,'Wilson 95% high':100*hi,
         'Source snapshot':prov['source_snapshot'],'Cohort':'All 664 final-valid survey responses; no profile restriction'}

# Tables include original response categories plus clearly marked combined summaries.
labels={4:'Definitely yes',3:'Probably',2:"I am not sure",1:'Probably not',0:'Definitely no'}
rows=[];child=num('fif_num_autistic');intent=num('tfa_free_screen')
for has_child,title,rule in [(False,'No autistic child','fif_num_autistic == 0'),(True,'Has an autistic child','fif_num_autistic in {1,2,3,4}; code 4 means more than 3')]:
 mask=child.gt(0).eq(has_child);y=intent[mask];d=len(y)
 for code,label in labels.items():
  rows.append(record({'Family experience':title,'Family rule':rule,'Response':label,
    'Response rule':f'tfa_free_screen == {code}','Row type':'Original response category',
    'Variables':'fif_num_autistic; tfa_free_screen'},int(y.eq(code).sum()),d))
 rows.append(record({'Family experience':title,'Family rule':rule,'Response':'Definitely yes or Probably',
   'Response rule':'tfa_free_screen in {3,4}','Row type':'Combined summary; overlaps original categories',
   'Variables':'fif_num_autistic; tfa_free_screen'},int(y.ge(3).sum()),d))
a=pd.DataFrame(rows);assert a.loc[a['Row type'].eq('Original response category'),'Count'].sum()==664

future_labels={1:'Very sure; want to know exactly how much help',2:'Somewhat sure; a rough idea is okay',3:'Not very sure; amount of help does not matter',4:'Do not want to know how much help',5:'Would not do this kind of test at all'}
help_labels={1:'Very helpful; only need to know if baby is autistic',2:'Somewhat helpful',3:'Not helpful at all; also need to know how much help',4:'Do not want to know if baby is autistic'}
rows=[];future=num('tfa_future');helpful=num('tfa_overall_help')
for code,title in future_labels.items():
 mask=future.eq(code);y=helpful[mask];d=len(y)
 for hc,label in help_labels.items():
  rows.append(record({'Forecast preference':title,'Forecast rule':f'tfa_future == {code}',
    'Detection-only helpfulness':label,'Helpfulness rule':f'tfa_overall_help == {hc}',
    'Row type':'Original response category','Variables':'tfa_future; tfa_overall_help'},int(y.eq(hc).sum()),d))
 rows.append(record({'Forecast preference':title,'Forecast rule':f'tfa_future == {code}',
    'Detection-only helpfulness':'Very or somewhat helpful','Helpfulness rule':'tfa_overall_help in {1,2}',
    'Row type':'Combined summary; overlaps original categories','Variables':'tfa_future; tfa_overall_help'},int(y.isin([1,2]).sum()),d))
rows.append(record({'Forecast preference':'All forecast preferences','Forecast rule':'tfa_future in {1,2,3,4,5}',
 'Detection-only helpfulness':'Very or somewhat helpful','Helpfulness rule':'tfa_overall_help in {1,2}',
 'Row type':'Overall summary; overlaps all strata','Variables':'tfa_future; tfa_overall_help'},int(helpful.isin([1,2]).sum()),len(helpful)))
b=pd.DataFrame(rows);assert b.loc[b['Row type'].eq('Original response category'),'Count'].sum()==664

fp=num('tfa_regret');fn=num('tfa_regret_pos');rows=[]
for label,mask,rule in [
 ('Same regret rating in both scenarios',fp.eq(fn),'tfa_regret == tfa_regret_pos'),
 ('More regret after initially negative result followed by autism signs',fn.lt(fp),'tfa_regret_pos < tfa_regret'),
 ('More regret after initially positive result followed by no autism signs',fp.lt(fn),'tfa_regret < tfa_regret_pos')]:
 rows.append(record({'Paired comparison':label,'Response rule':rule,'Variables':'tfa_regret; tfa_regret_pos',
  'Scale direction':'Both raw sliders: 1 = yes, a lot of regret; 7 = no, not at all; lower means more regret',
  'Scenario mapping':'tfa_regret: initially positive (98% chance), later no autism signs; tfa_regret_pos: initially negative (<2% chance), later autism signs; five-year hypothetical follow-up'},int(mask.sum()),len(fp)))
c=pd.DataFrame(rows);assert c.Count.sum()==664
exports={'autistic_child_by_screening_intention.csv':a,'forecast_preference_by_detection_only_helpfulness.csv':b,'paired_regret_comparisons.csv':c}
for name,data in exports.items():data.to_csv(OUT/name,index=False)
receipt={'created_at':datetime.now(ZoneInfo('America/New_York')).isoformat(),
 'source_run':str(RUN.relative_to(PROJECT)),'source_snapshot':prov['source_snapshot'],
 'source_extracted_at_utc':prov['source_extracted_at_utc'],'unit':prov['unit'],
 'cohort_n':len(raw),'eligibility_rule':prov['eligibility_rule'],'imputation_or_weighting':'None; direct observed complete responses for these items',
 'input_bundle_sha256':expected,'source_record_and_metadata_hashes_checked':prov['source_files'],
 'verification_record_sha256_checked':prov['verification_manifest']['sha256'],
 'script_sha256':sha(__file__),'source_run_provenance_sha256':sha(RUN/'provenance.json'),
 'exports':{name:{'rows':len(data),'sha256':sha(OUT/name)} for name,data in exports.items()},
 'checks':['664 unique response keys','All six analyzed fields complete and valid integer codes','All source input checksums match the fresh run','Both regret scales and preceding scenario text match in all four dictionaries','Original cross-tab cells and paired-regret categories each sum to 664'],
 'notes':['Combined summary rows overlap original categories and must not be added to them','Wilson intervals summarize binomial sampling uncertainty; they do not remove convenience-sample bias','Family experience and interest are unadjusted descriptive comparisons; adjusted profile association answers a different question','Utility is stated helpfulness under a hypothetical test that identifies autism but does not forecast support needs','Paired regret comparisons use only ordinal direction, not arithmetic effect magnitude or a significance test','These new tables add no respondents and make no causal or population claims']}
(OUT/'hidden_pattern_cross_tabs_provenance.json').write_text(json.dumps(receipt,indent=2))
for name,data in exports.items(): print(name,len(data),'aggregate rows')
print('All checksum, coding, denominator and reconciliation checks passed.')
