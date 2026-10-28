"""Append concise aggregate report inputs to the explicitly selected live run."""
from pathlib import Path
import json
import re
import sys

import joblib
import numpy as np
import pandas as pd

import caregiver_stakeholder_core as core
import refined_sources as sources


def build(output):
    project = Path(__file__).resolve().parent
    output = Path(output).resolve()
    restricted = project / "Caregiver Outputs" / "restricted" / output.name
    inputs = joblib.load(restricted / "analysis_inputs.joblib")
    raw, metadata = inputs["raw"], inputs["metadata"]
    scale_item, _, _ = core._score_functions(metadata, sources)
    covariates = core._covariates(raw, scale_item)
    posterior = pd.read_csv(restricted / "respondent_profile_probabilities.csv", index_col=0)
    classified = posterior[core.PROFILE_NAMES].notna().all(axis=1).reindex(raw.index)
    assert len(raw) == 664 and classified.sum() == 645
    all_n, class_n = len(raw), int(classified.sum())
    md = metadata[4797]
    rows = []

    def categories(label, series, ordered):
        series = series.astype("string").fillna("Unknown / not reported")
        assert set(series.unique()).issubset(set(ordered)), (label, set(series.unique())-set(ordered))
        for category in ordered:
            n = int(series.eq(category).sum())
            n_profile = int((series.eq(category) & classified).sum())
            rows.append({"Characteristic":label,"Category":category,"All n":n,
                         "All %":100*n/all_n,"Profile n":n_profile,"Profile %":100*n_profile/class_n})

    project_labels = {"CAN Registry":"CAN Registry (PID 4797)","Global Online":"Global Online (PID 4581)",
                      "Prisma List":"Mixed bilingual / archived online (PID 5749)","ICIS":"ICIS (PID 4931)"}
    categories("Source project",covariates.study.map(project_labels),list(project_labels.values()))
    gender_choices = sources.choice_map(md.loc["demo_gender"])
    gender = raw.demo_gender.astype("string").str.strip().map({k:core._plain(v) for k,v in gender_choices.items()})
    categories("Caregiver gender",gender,list(gender_choices.values())+["Unknown / not reported"])
    categories("Household income",covariates.income_band.replace({"<=$60k":"$60,000 or less","$60–100k":"$60,001–$100,000",
               ">$100k":"Over $100,000","Unknown":"Unknown / prefer not to answer"}),
               ["$60,000 or less","$60,001–$100,000","Over $100,000","Unknown / prefer not to answer"])
    categories("Caregiver education",covariates.education.replace({"No bachelor's":"Below bachelor's degree","Bachelor's+":"Bachelor's degree or higher",
               "Unknown":"Unknown / not reported"}),["Below bachelor's degree","Bachelor's degree or higher","Unknown / not reported"])
    categories("Race / ethnicity",covariates.race_ethnicity.replace({"Unknown":"Unknown / unreported / ambiguous"}),
               ["White non-Hispanic","Black non-Hispanic","Hispanic","Multiracial or another race","Unknown / unreported / ambiguous"])
    categories("Has an autistic child",covariates.autistic_child.map({0.:"No",1.:"Yes"}),["No","Yes","Unknown / not reported"])
    categories("Household child age context",covariates.current_context.replace({"Child <=12 months":"At least one child aged 12 months or younger",
               "Only older children":"Only children older than 12 months","Age not reported":"Unknown / not reported"}),
               ["At least one child aged 12 months or younger","Only children older than 12 months","Unknown / not reported"])
    demographics = pd.DataFrame(rows)
    assert demographics.groupby("Characteristic")["All n"].sum().eq(all_n).all()
    assert demographics.groupby("Characteristic")["Profile n"].sum().eq(class_n).all()
    assert np.allclose(demographics.groupby("Characteristic")["All %"].sum(),100)
    assert np.allclose(demographics.groupby("Characteristic")["Profile %"].sum(),100)

    age = pd.to_numeric(raw.age_confirm_elig,errors="coerce")
    valid_age = age.where(age.between(18,100))
    age_rows=[]
    for name,mask in [("All final-valid",pd.Series(True,index=raw.index)),("Classifiable",classified)]:
        values=valid_age.loc[mask].dropna()
        q1,median,q3=values.quantile([.25,.5,.75])
        age_rows.append({"Characteristic":"Caregiver age at survey response (years)","Cohort":name,
                        "Cohort N":int(mask.sum()),"Observed n":len(values),"Missing / out-of-range n":int(mask.sum())-len(values),
                        "Mean":values.mean(),"SD":values.std(ddof=1),"Median":median,"Q1":q1,"Q3":q3,
                        "Min":values.min(),"Max":values.max(),
                        "Summary":f"{values.mean():.1f} (SD {values.std(ddof=1):.1f}); median {median:g} (IQR {q1:g}–{q3:g})",
                        "Source field":"age_confirm_elig; original reported age, not recomputed current age"})
    dictionary=[]

    def add(section,q):
        if q not in md.index:
            dictionary.append({"Section":section,"Variable":q,"Question":"Not measured / field absent in current metadata","Response options":""})
            return
        entry=md.loc[q]
        label=str(entry.field_label)
        # Values use only automatic grammatical display fields; no personal text is inserted.
        def replace_token(match):
            token=match.group(1)
            if re.fullmatch(r"q[\d_]+",token) and token in raw:
                values=raw[token].astype("string").dropna().str.strip()
                values=values[values.ne("")]
                if len(values):
                    return values.iloc[0]
            return "(survey display text)"
        label=core._plain(re.sub(r"\[([^\]]+)\]",replace_token,label))
        options=core._plain(entry.select_choices_or_calculations)
        if entry.field_type=="slider":
            options=f"Raw scale {entry.text_validation_min}–{entry.text_validation_max}; anchors: {options}"
        elif not options:
            options="Numeric age in years at survey response" if q=="age_confirm_elig" else f"{entry.field_type} response"
        if entry.field_type=="checkbox":
            options+="; select all that apply"
        branch=core._plain(entry.branching_logic)
        if branch:
            options+=f"; displayed when {branch}"
        if q.startswith("q") and q[1:].isdigit():
            options+="; original she/her display wording; analysis centers each score around that respondent's ten-item mean"
        dictionary.append({"Section":section,"Variable":q,"Question":label,"Response options":options})

    for domain,(items,minimum) in core.SCORE_SPECS.items():
        for field,reverse in items.items():
            add("Attitude profile: "+domain,field)
            dictionary[-1]["Response options"]+=f"; composite: transform to 0–100{' and reverse' if reverse else ''}; average when at least {minimum}/{len(items)} items observed"
    for field,name in core.METHODS.items():add("Procedure rating: "+name,field)
    for q in ["tfa_free_screen","tfa_intervene","tfa_trusting"]:add("Screening / early support / doctor confidence",q)
    for q in ["demo_gender","age_confirm_elig","demo_income","demo_cg1education","demo_maternalrace","demo_maternalethnicity",
              "fif_num_autistic","fif_childrens_ages"]:add("Demographics / family context",q)
    for i in range(1,11):add("Personal values",f"q{i}")
    for q in ["tfa_screen_accuracy","tfa_future","tfa_test_today","tfa_test_future","tfa_believe_positive","tfa_believe_negative",
              "tfa_regret","tfa_regret_pos","tfa_plans","tfa_checks","tfa_test_choice"]:add("Additional Aim 1 questions",q)
    for variable,question,options in [
        ("source_project","Source REDCap project", "; ".join(project_labels.values())+"; PID 5749 contains 80 verified archived online responses and 17 newer bilingual-project responses"),
        ("income_band","Derived household income bands","Codes 1–2: $60,000 or less; code 3: $60,001–$100,000; codes 4–6: over $100,000; code 7/unanswered: unknown or prefer not"),
        ("education","Derived caregiver educational attainment","Codes 1–6: below bachelor's; codes 7–9: bachelor's or higher; missing: unknown"),
        ("race_ethnicity","Derived combined race and ethnicity summary","Unambiguous Hispanic takes precedence; single White/Black requires explicit unambiguous non-Hispanic ethnicity; other known non-Hispanic races/multiple races grouped; all-zero, unknown or conflicting ethnicity remains unknown"),
        ("current_context","Derived household age context, not an index-child screening eligibility measure","fif_childrens_ages choices 1 or 2 selected: child 12 months or younger; other age choices only: older children; all-zero/unreported: unknown"),
        ("autistic_child","Derived presence of an autistic child","fif_num_autistic greater than 0: yes; code 0: no; missing: unknown")]:
        dictionary.append({"Section":"Analysis definitions","Variable":variable,"Question":question,"Response options":options})
    dictionary_frame=pd.DataFrame(dictionary)
    assert not dictionary_frame.Question.str.contains(r"\[[^\]]+\]",regex=True).any()
    for name,table in [("demographics_report",demographics),("demographics_continuous",pd.DataFrame(age_rows)),
                       ("report_variable_dictionary",dictionary_frame)]:
        temporary=output/("."+name+".tmp")
        table.to_csv(temporary,index=False)
        temporary.replace(output/(name+".csv"))
    print(f"Saved {len(demographics)} categorical rows; {len(dictionary_frame)} dictionary rows; N={all_n}/{class_n}")
    print(pd.DataFrame(age_rows)[["Cohort","Observed n","Summary"]].to_string(index=False))


if __name__=="__main__":
    build(sys.argv[1])
