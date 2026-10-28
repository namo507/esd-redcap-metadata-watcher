"""Fresh read-only REDCap refresh and reproducible caregiver report analysis.

Default execution retrieves the four studies and verification project live.
--snapshot reruns one explicitly selected, checksum-verified local extraction;
it is never an automatic fallback for a failed API request.
"""
from __future__ import annotations

import argparse
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import json
import os
import sys
import importlib.metadata
import warnings

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.cluster import KMeans
from sklearn.mixture import GaussianMixture
from threadpoolctl import threadpool_limits

import refined_sources as sources
import valid_data_clusters as validity
import caregiver_stakeholder_core as core


PROJECT = Path(__file__).resolve().parent


def private_csv(frame, path):
    path = Path(path)
    frame.to_csv(path)
    path.chmod(0o600)


def load_live_or_snapshot(snapshot_id=None):
    live_requested = snapshot_id is None
    if snapshot_id is None:
        print("Fetching four REDCap projects live; project identity checked before participant exports.", flush=True)
        src = sources.load_refined_sources(PROJECT, refresh=True)
        verification, verification_manifest = validity.load_verification(PROJECT, src.snapshot_dir, live=True)
    else:
        snapshot = PROJECT / "Caregiver Outputs" / "restricted" / "cache" / snapshot_id
        manifest = json.loads((snapshot / "manifest.json").read_text())
        registry = sources.load_study_registry(PROJECT)
        if set(manifest["pids"]) != set(registry):
            raise ValueError("Snapshot study IDs differ from configured projects.")
        if manifest["reference_sha256"] != sources._digest(PROJECT / sources.REFERENCE_FILE):
            raise ValueError("Study registry changed since this snapshot.")
        for filename, details in manifest["files"].items():
            if Path(filename).name != filename or sources._digest(snapshot / filename) != details["sha256"]:
                raise ValueError("Snapshot checksum mismatch.")
        payload = {pid: {content: json.loads((snapshot / f"{pid}_{content}.json").read_text())
                         for content in ("project", "record", "metadata", "instrument")}
                   for pid in registry}
        for pid, study in registry.items():
            sources.validate_project_identity(payload[pid]["project"], study)
        src = sources._prepare_sources(payload, registry, snapshot, manifest, refresh=False)
        verification, verification_manifest = validity.load_verification(PROJECT, snapshot, live=False)
    snapshot_id = src.snapshot_dir.name
    report_date = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    output = PROJECT / "Caregiver Outputs" / f"report_refresh_{report_date}_{snapshot_id}"
    output.mkdir(exist_ok=True)
    restricted = PROJECT / "Caregiver Outputs" / "restricted" / f"report_refresh_{report_date}_{snapshot_id}"
    restricted.mkdir(mode=0o700, exist_ok=True)
    restricted.chmod(0o700)
    print(f"Four-study snapshot: {snapshot_id}; verification export: {verification_manifest['fetched_at_utc']}", flush=True)
    responses, valid = validity.build_valid_data(src, verification)
    responses["study"] = responses["project_id"].map(core.STUDIES)
    valid = responses.loc[responses.valid].copy().set_index("response_key")
    valid["pid"] = valid["project_id"]
    valid["verification_route"] = np.where(valid["bot_screen"].eq("Pay Now"),
                                           "Initially cleared", "Cleared after verification")
    metadata = {pid: frame.set_index("field_name", drop=False) for pid, frame in src.metadata_by_pid.items()}
    counts = responses.groupby(["project_id", "study"], dropna=False).agg(
        raw_n=("valid", "size"), valid_n=("valid", "sum"), complete_n=("survey_finished", "sum"))
    routes = responses.groupby(["project_id", "route"]).size().rename("n").reset_index()
    counts.to_csv(output / "cohort_by_study.csv")
    routes.to_csv(output / "cohort_routes.csv", index=False)
    completion = ["family_information_form_complete", "values_complete", "tfa_complete", "demographics_complete"]
    assert valid.index.is_unique and all(pd.to_numeric(valid[q]).eq(2).all() for q in completion)
    previous = pd.read_excel(PROJECT / "Responses Analysis_Revised (3).xlsx", sheet_name="Simplified All Responses",
                             usecols=["Project Key", "Final Verification"], dtype=str)
    old_keys = set(previous.loc[previous["Final Verification"].str.strip().eq("Valid"), "Project Key"])
    current_keys = set(valid.index)
    summary = {"source_snapshot": snapshot_id, "source_extracted_at_utc": src.provenance.fetched_at_utc.iloc[0],
               "verification_manifest": verification_manifest, "raw_n": len(responses), "valid_n": len(valid),
               "initially_cleared_n": int(valid.bot_screen.eq("Pay Now").sum()),
               "cleared_after_verification_n": int(valid.bot_screen.ne("Pay Now").sum()),
               "verification_records_n": len(verification), "previous_final_workbook_n": len(old_keys),
               "retained_previous_n": len(current_keys & old_keys), "added_valid_n": len(current_keys-old_keys),
               "no_longer_valid_n": len(old_keys-current_keys),
               "eligibility_rule": "All four original survey sections complete AND (current Pay Now OR recomputed birth-year, ZIP and education verification all match)",
               "unit": "PID-record response; unique individuals not proven across studies",
               "source_mode": "Live REDCap API refresh" if live_requested else "Explicit selected snapshot rerun"}
    (output / "live_cohort_summary.json").write_text(json.dumps(summary, indent=2))
    private_csv(responses.set_index("response_key"), restricted / "response_validity.csv")
    inputs = {"raw": valid, "metadata": metadata, "manifest": json.loads((src.snapshot_dir / "manifest.json").read_text()),
              "summary": summary, "output": output, "restricted": restricted}
    joblib.dump(inputs, restricted / "analysis_inputs.joblib")
    (restricted / "analysis_inputs.joblib").chmod(0o600)
    print(json.dumps({k:summary[k] for k in ["raw_n", "valid_n", "initially_cleared_n", "cleared_after_verification_n",
                                          "retained_previous_n", "added_valid_n", "no_longer_valid_n"]}), flush=True)
    print(counts.to_string(), flush=True)
    print(f"Aggregate run directory: {output}", flush=True)
    return inputs


def wilson(yes, n):
    if not n:
        return np.nan, np.nan
    z = 1.959963984540054
    p = yes / n
    denom = 1 + z*z/n
    midpoint = (p + z*z/(2*n))/denom
    half = z*np.sqrt(p*(1-p)/n + z*z/(4*n*n))/denom
    return 100*(midpoint-half), 100*(midpoint+half)


def save_aim1_distributions(raw, metadata, output):
    """Retain actual raw choices, gates and observed denominators, without invented cutoffs."""
    requested = ["tfa_screen_accuracy", "tfa_future", "tfa_test_today", "tfa_test_future",
                 "tfa_believe_positive", "tfa_believe_negative", "tfa_regret", "tfa_regret_pos",
                 "tfa_plans", "tfa_checks", "tfa_test_choice", "tfa_intervene"]
    # Include exact actual field spellings for the requested concepts as dictionaries evolve.
    all_fields = set().union(*(set(m.index) for m in metadata.values()))
    requested += sorted(q for q in all_fields if q.startswith("tfa_") and
                        any(word in q for word in ["believe", "regret", "plans", "checks", "test_choice"]))
    rows, dictionary = [], []
    for q in dict.fromkeys(requested):
        available = [(pid, m.loc[q]) for pid, m in metadata.items() if q in m.index]
        if not available:
            dictionary.append({"Field": q, "Availability": "Not found in current dictionaries"})
            continue
        entry = available[0][1]
        kind = entry["field_type"]
        choice_map = sources.choice_map(entry)
        dictionary.append({"Field": q, "Availability": "Measured", "Type": kind,
                           "Question": core._plain(entry["field_label"]),
                           "Choices": core._plain(entry["select_choices_or_calculations"]),
                           "Branching": entry["branching_logic"],
                           "Scale minimum": entry.get("text_validation_min", ""),
                           "Scale maximum": entry.get("text_validation_max", ""),
                           "Dictionary PIDs": ",".join(str(pid) for pid, _ in available)})
        if kind == "checkbox":
            present = [f"{q}___{code}" for code in choice_map if f"{q}___{code}" in raw]
            values = raw[present].apply(pd.to_numeric, errors="coerce")
            observed = values.eq(1).any(axis=1)
            for code, label in choice_map.items():
                col = f"{q}___{code}"
                if col in raw:
                    n = int(pd.to_numeric(raw[col], errors="coerce").eq(1).sum())
                    rows.append({"Field": q, "Code": code, "Response": core._plain(label), "n": n,
                                 "Observed denominator": int(observed.sum()),
                                 "Percent observed": 100*n/observed.sum() if observed.sum() else np.nan,
                                 "Denominator note": "At least one checkbox selected; all-zero is unreported or gated"})
        elif q in raw:
            values = raw[q].astype("string").fillna("").str.strip()
            observed = values.ne("")
            eligible = pd.Series(True, index=raw.index)
            if q == "tfa_test_future":
                eligible = pd.to_numeric(raw["tfa_test_today"], errors="coerce").eq(5)
            outside = int((observed & ~eligible).sum())
            values = values.where(eligible, "")
            observed = values.ne("")
            if kind in {"notes", "text"}:
                rows.append({"Field": q, "Response": "Optional text answered (content not exported)",
                             "n":int(observed.sum()), "Observed denominator":int(eligible.sum())})
                continue
            if choice_map:
                for code, label in choice_map.items():
                    n = int(values.eq(str(code)).sum())
                    rows.append({"Field": q, "Code": code, "Response": core._plain(label), "n": n,
                                 "Observed denominator": int(observed.sum()),
                                 "Percent observed": 100*n/observed.sum() if observed.sum() else np.nan,
                                 "Branch eligible n":int(eligible.sum()),"Out-of-gate answered n":outside,
                                 "Denominator note": "Nonblank raw responses within documented gate"})
            else:
                numeric = pd.to_numeric(values, errors="coerce")
                rows.append({"Field": q, "Response": "Numeric summary", "n": int(numeric.notna().sum()),
                             "Observed denominator": int(numeric.notna().sum()), "Mean": numeric.mean(),
                             "Median": numeric.median(), "Min": numeric.min(), "Max": numeric.max()})
                for code,n in numeric.dropna().value_counts().sort_index().items():
                    rows.append({"Field":q,"Code":code,"Response":f"Raw scale value {code:g}","n":int(n),
                                 "Observed denominator":int(numeric.notna().sum()),
                                 "Percent observed":100*n/numeric.notna().sum(),
                                 "Denominator note":"Raw slider scale; direction given by dictionary anchors"})
    pd.DataFrame(dictionary).to_csv(output / "aim1_question_coverage.csv", index=False)
    pd.DataFrame(rows).to_csv(output / "aim1_response_distributions.csv", index=False)


def fit_adjusted(covariates, posterior, posterior_draws, bootstrap_posteriors, bootstrap_indices, output):
    """Reexecute the audited technical models against this newly fitted live cohort."""
    import nbformat
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    path = PROJECT / "archive" / "2026-10-22-technical-reference" / "caregiver_cluster_technical.ipynb"
    notebook = nbformat.read(path, as_version=4)
    code = next(c.source for c in notebook.cells if c.cell_type == "code" and c.source.lstrip().startswith("import statsmodels.api"))
    code = code.replace('_cats = ["income_band", "education", "race_ethnicity", "study"]',
                        '_cats = ["income_band", "education", "race_ethnicity", "study", "current_context"]')
    code = code.replace('"study": ["CAN Registry", "Global Online", "Prisma List", "ICIS"],',
                        '"study": ["CAN Registry", "Global Online", "Prisma List", "ICIS"],\n    "current_context": ["Only older children", "Child <=12 months"],')
    code = code.replace('_a[_cats] = _a[_cats].replace("Unknown", np.nan)',
                        '_a[_cats] = _a[_cats].replace({"Unknown": np.nan, "Age not reported": np.nan})')
    # Stop before presentation: this routine returns current computations, never cached associations.
    code = code.split('if len(adjusted_associations):')[0]
    (output / "adjusted_model_source.py").write_text(code)
    namespace = {"np": np, "pd": pd, "analysis_covariates": covariates,
                 "posterior": posterior, "posterior_draws": posterior_draws,
                 "bootstrap_posteriors": bootstrap_posteriors, "bootstrap_indices": bootstrap_indices}
    exec(compile(code, str(output / "adjusted_model_source.py"), "exec"), namespace)
    associations, audit = namespace["adjusted_associations"], namespace["adjusted_model_audit"]
    if len(associations):
        associations["Conditional FDR q"] = np.nan
        for _, part in associations.groupby("Family"):
            p = part["Conditional p"].dropna().sort_values()
            q = np.minimum.accumulate((p.to_numpy()*len(p)/np.arange(1, len(p)+1))[::-1])[::-1]
            associations.loc[p.index, "Conditional FDR q"] = np.minimum(q, 1.)
    associations.to_csv(output / "adjusted_associations.csv", index=False)
    audit.to_csv(output / "adjusted_model_audit.csv", index=False)
    plt.close("all")
    return associations, audit


def analyze(inputs):
    raw, metadata, output, restricted = (inputs[k] for k in ["raw", "metadata", "output", "restricted"])
    scale_item, make_scores, question_guide = core._score_functions(metadata, sources)
    scores = make_scores(raw)
    eligible = scores.notna().sum(axis=1).ge(core.MIN_DOMAINS)
    model_scores = scores.loc[eligible]
    covariates = core._covariates(raw, scale_item)
    assert model_scores.notna().any().all() and (scores.isna() | (scores.ge(0) & scores.le(100))).all().all()
    print(f"Fitting fresh six-domain model: {len(raw)} eligible responses, {len(model_scores)} classifiable, {int((~eligible).sum())} descriptive only.", flush=True)
    save_aim1_distributions(raw, metadata, output)
    draws, completed_draws, fits, silhouettes = [], [], [], []
    grid_rows, kmeans_rows = [], []
    with threadpool_limits(limits=1):
        for m in range(core.IMPUTATIONS):
            imp, scaler, gm, completed, centers = core._fit_pipeline(model_scores, core.SEED+m)
            if m == 0:
                order = np.argsort(centers.mean(axis=1))
                reference_centers = centers[order]
            else:
                order = core._align_order(centers, reference_centers)
            z = scaler.transform(completed)
            p = gm.predict_proba(z)[:, order]
            draws.append(p)
            fits.append((imp, scaler, gm, order))
            completed_draws.append(completed)
            silhouettes.append(silhouette_score(z, p.argmax(axis=1)))
            for covariance in ["tied", "diag"]:
                for k in range(1, 7):
                    candidate = GaussianMixture(n_components=k, covariance_type=covariance,
                        n_init=3, max_iter=400, reg_covar=1e-4, random_state=core.SEED+m).fit(z)
                    labels = candidate.predict(z)
                    separation = silhouette_score(z, labels) if 1 < len(np.unique(labels)) < len(labels) else np.nan
                    grid_rows.append({"Imputation":m+1,"Covariance":covariance,"k":k,"BIC":candidate.bic(z),
                                      "AIC":candidate.aic(z),"Silhouette":separation,"Converged":candidate.converged_})
            km = KMeans(n_clusters=2, n_init=30, random_state=core.SEED+m).fit(z)
            kmeans_rows.append({"Imputation":m+1,"Silhouette":silhouette_score(z, km.labels_),
                                "ARI vs working GMM":adjusted_rand_score(p.argmax(axis=1), km.labels_)})
        posterior = pd.DataFrame(np.mean(draws, axis=0), index=model_scores.index, columns=core.PROFILE_NAMES)
        modal = posterior.to_numpy().argmax(axis=1)
        bootstrap_posteriors, bootstrap_indices, bootstrap_rows, failures = [], [], [], []
        rng = np.random.default_rng(core.SEED)
        for b in range(core.BOOTSTRAPS):
            ix = rng.integers(0, len(model_scores), len(model_scores))
            try:
                imp, scaler, gm, completed, centers = core._fit_pipeline(model_scores.iloc[ix], core.SEED+1000+b)
                order = core._align_order(centers, reference_centers)
                p = gm.predict_proba(scaler.transform(imp.transform(model_scores)))[:, order]
                assert np.isfinite(p).all() and np.allclose(p.sum(axis=1), 1)
                bootstrap_posteriors.append(p)
                bootstrap_indices.append(ix)
                bootstrap_rows.append({"Run":b+1,"ARI":adjusted_rand_score(modal,p.argmax(axis=1)),
                    "Label agreement":(modal==p.argmax(axis=1)).mean(),"Profile 2 share %":100*p[ix,1].mean()})
            except (ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
                failures.append({"Run":b+1,"Failure":type(exc).__name__})
        assert len(bootstrap_posteriors) >= .9*core.BOOTSTRAPS
        print(f"Fresh 20-imputation + {len(bootstrap_posteriors)} full bootstrap fits complete; refitting adjusted associations.", flush=True)
        associations, model_audit = fit_adjusted(covariates, posterior, draws, bootstrap_posteriors, bootstrap_indices, output)
        sensitivities = []
        source = raw.loc[model_scores.index,"study"]
        weights = source.map(len(source)/(len(source.unique())*source.value_counts()))
        sensitivities.append({"Analysis":"Primary unweighted","Training n":len(model_scores),"ARI":1.,"Profile 2 share %":100*posterior.iloc[:,1].mean()})
        sensitivities.append({"Analysis":"Equal-source reporting weights","Training n":len(model_scores),"ARI":1.,"Profile 2 share %":100*core._weighted_mean(posterior.iloc[:,1],weights)})
        balanced = np.random.default_rng(core.SEED+3000).choice(len(source),len(source),replace=True,p=weights/weights.sum())
        trains = [("Equal-source resampled refit",model_scores.iloc[balanced])]
        trains += [(f"Leave out {s}",model_scores.loc[source.ne(s)]) for s,n in source.value_counts().items() if n>=20]
        trains += [(f"At least {n}/6 domains",model_scores.loc[model_scores.notna().sum(axis=1).ge(n)]) for n in [5,6]]
        for j,(name,train) in enumerate(trains):
            imp, scaler, gm, _, centers = core._fit_pipeline(train,core.SEED+3100+j)
            order = core._align_order(centers,reference_centers)
            p = gm.predict_proba(scaler.transform(imp.transform(model_scores)))[:,order]
            sensitivities.append({"Analysis":name,"Training n":len(train),"ARI":adjusted_rand_score(modal,p.argmax(axis=1)),"Profile 2 share %":100*p[:,1].mean()})
    summarize = lambda frame: core._probability_summary(frame,posterior,bootstrap_posteriors,bootstrap_indices)
    intention = covariates.intention
    intervention = core._numeric(raw,"tfa_intervene",1,4)
    heldout = pd.DataFrame({"Definitely take free screening (%)":intention.eq(4).astype(float).where(intention.notna())*100,
        "Probably/definitely take screening (%)":intention.ge(3).astype(float).where(intention.notna())*100,
        "Early support very important (%)":intervention.eq(4).astype(float).where(intervention.notna())*100,
        "Doctor confidence (0–100)":covariates.trust})
    profile_table, heldout_table = summarize(scores), summarize(heldout)
    method_table = summarize(pd.DataFrame({name:scale_item(raw,q) for q,name in core.METHODS.items()}))
    bootstrap_shares = np.array([p[ix].mean(axis=0)*100 for p,ix in zip(bootstrap_posteriors,bootstrap_indices)])
    share_table = pd.DataFrame({"Profile":core.PROFILE_NAMES,"Modal n":np.bincount(modal,minlength=2),
        "Probability-weighted n":posterior.sum().values,"Share %":posterior.mean().values*100,
        "Lower 95%":np.percentile(bootstrap_shares,2.5,axis=0),"Upper 95%":np.percentile(bootstrap_shares,97.5,axis=0)})
    counts = intention.value_counts().reindex(range(5),fill_value=0).rename_axis("Code").to_frame("n")
    counts["Percent observed"] = counts.n/intention.notna().sum()*100
    context_rows = []
    for attribute in ["Overall","income_band","education","race_ethnicity","study","autistic_child","current_context"]:
        strata = pd.Series("All respondents",index=raw.index) if attribute=="Overall" else covariates[attribute]
        for value,ix in strata.groupby(strata,dropna=False).groups.items():
            yy = intention.loc[ix].dropna(); n=len(yy); yes=int(yy.eq(4).sum()); lo,hi=wilson(yes,n)
            classified = posterior.index.intersection(ix)
            context_rows.append({"Attribute":attribute,"Stratum":str(value),"All valid n":len(ix),"Observed intention n":n,
                "Definitely yes n":yes,"Definitely yes %":100*yes/n if n>=10 else np.nan,
                "Lower 95%":lo if n>=10 else np.nan,"Upper 95%":hi if n>=10 else np.nan,
                "Classified n":len(classified),"Profile 2 share %":100*posterior.loc[classified,"Profile 2"].mean() if len(classified)>=10 else np.nan})
    grid = pd.DataFrame(grid_rows)
    grid_summary = grid.groupby(["Covariance","k"]).agg(BIC=("BIC","mean"),AIC=("AIC","mean"),Silhouette=("Silhouette","mean"),Converged=("Converged","all")).reset_index()
    bdiag = pd.DataFrame(bootstrap_rows)
    idiag = pd.DataFrame([{"Imputation":i+1,"ARI":adjusted_rand_score(modal,p.argmax(axis=1)),"Profile 2 share %":100*p[:,1].mean()} for i,p in enumerate(draws)])
    missingness = pd.DataFrame({"Observed n":scores.notna().sum(),"Missing n":scores.isna().sum(),"Missing %":scores.isna().mean()*100}).reset_index(names="Domain")
    tables={"profile_shares":share_table,"observed_profiles":profile_table,"heldout_associations":heldout_table,
        "methods":method_table,"screening_distribution":counts.reset_index(),"context_summary":pd.DataFrame(context_rows),
        "gmm_model_grid":grid,"gmm_grid_summary":grid_summary,"kmeans_comparison":pd.DataFrame(kmeans_rows),
        "bootstrap_diagnostics":bdiag,"imputation_diagnostics":idiag,"recruitment_sensitivity":pd.DataFrame(sensitivities),
        "domain_missingness":missingness,"question_guide":question_guide,
        "screening_intervention_crosstab":pd.crosstab(intention,intervention).reset_index()}
    for name,table in tables.items():
        table.to_csv(output/f"{name}.csv",index=False)
    private_csv(raw[["study","verification_route"]].join(scores).join(posterior),restricted/"respondent_profile_probabilities.csv")
    joblib.dump({"models":fits,"posterior_draws":draws,"bootstrap_posteriors":bootstrap_posteriors,"bootstrap_indices":bootstrap_indices},restricted/"fitted_models.joblib")
    (restricted/"fitted_models.joblib").chmod(0o600)
    flow=pd.DataFrame({"Stage":["All live original responses","Current final-valid complete responses","Classifiable >=4/6 domains","Fewer than4 domains"],
                       "n":[inputs["summary"]["raw_n"],len(raw),len(model_scores),int((~eligible).sum())]})
    flow.to_csv(output/"participant_flow.csv",index=False)
    provenance={**inputs["summary"],"analysis_completed_at_utc":datetime.now(ZoneInfo("UTC")).isoformat(),
        "seed":core.SEED,"imputations":core.IMPUTATIONS,"bootstraps_requested":core.BOOTSTRAPS,"bootstraps_successful":len(bootstrap_posteriors),
        "bootstrap_failures":failures,"classifiable_n":len(model_scores),"descriptive_only_n":int((~eligible).sum()),
        "fully_observed_domain_n":int(model_scores.notna().all(axis=1).sum()),"primary_features":list(core.SCORE_SPECS),
        "working_silhouette_mean":float(np.mean(silhouettes)),"bootstrap_ARI_mean":bdiag.ARI.mean(),"bootstrap_ARI_median":bdiag.ARI.median(),
        "confidence_below_0_8_percent":100*posterior.max(axis=1).lt(.8).mean(),
        "definitely_yes_n":int(intention.eq(4).sum()),"observed_intention_n":int(intention.notna().sum()),
        "probably_definitely_yes_n":int(intention.ge(3).sum()),"early_support_very_important_n":int(intervention.eq(4).sum()),
        "early_support_important_n":int(intervention.ge(3).sum()),"early_support_observed_n":int(intervention.notna().sum()),
        "source_files":inputs["manifest"]["files"],"analysis_script_sha256":sources._digest(Path(__file__)),
        "core_sha256":sources._digest(PROJECT/"caregiver_stakeholder_core.py"),
        "versions":{p:importlib.metadata.version(p) for p in ["pandas","numpy","scikit-learn","scipy","statsmodels"]},
        "adjusted_models":"Freshly refitted on this cohort; current context (child <=12 months vs only older children) included; no cached associations reused",
        "caveats":["Configured two-component tied-covariance GMM is an exploratory summary, not proven natural types or model-selection winner",
                   "Convenience recruitment and verification selection prevent population inference or causal interpretation",
                   "Household child-age checkboxes do not establish an index child or actual screening eligibility",
                   "Early-intervention importance is measured; trial willingness, dose, duration and intervention target are not",
                   "Profile means and held-out associations are observed values weighted by estimated class probabilities"]}
    (output/"provenance.json").write_text(json.dumps(provenance,indent=2))
    print(json.dumps({k:provenance[k] for k in ["valid_n","classifiable_n","working_silhouette_mean","bootstrap_ARI_mean","definitely_yes_n","probably_definitely_yes_n"]}),flush=True)
    print("Profile shares:\n"+share_table.to_string(index=False),flush=True)
    print(f"Analysis complete: {output}",flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", help="Explicitly rerun this verified extraction, without a fresh request")
    parser.add_argument("--fetch-only", action="store_true")
    parser.add_argument("--analysis-inputs", type=Path, help="Recompute analysis from this run's explicit owner-only input bundle")
    args = parser.parse_args()
    if args.analysis_inputs:
        if args.snapshot or args.fetch_only:
            parser.error("--analysis-inputs cannot be combined with --snapshot or --fetch-only")
        inputs = joblib.load(args.analysis_inputs)
    else:
        inputs = load_live_or_snapshot(args.snapshot)
    if not args.fetch_only:
        analyze(inputs)


if __name__ == "__main__":
    main()
