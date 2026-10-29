"""Independent aggregate checks for the final report; no API calls/bootstrap refits."""
from pathlib import Path
import copy
import hashlib
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from threadpoolctl import threadpool_limits

import caregiver_stakeholder_core as core
import refined_sources as sources


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    project=Path(__file__).resolve().parent
    parent=project/"Caregiver Outputs"
    source=parent/"report_refresh_2026-10-28_20261028T141415608974Z"
    reviews=[parent/"report_review_2026-10-28",parent/"refinement_review_2026-10-28_153025"]
    output=parent/"final_report_2026-10-28"
    output.mkdir(exist_ok=True)
    restricted=parent/"restricted"/source.name
    receipt=json.loads((reviews[0]/"review_provenance.json").read_text())
    for name,expected in receipt["input_sha256"].items():
        assert digest(restricted/name)==expected, f"Changed trusted bundle: {name}"
    provenance=json.loads((source/"provenance.json").read_text())
    snapshot=parent/"restricted"/"cache"/provenance["source_snapshot"]
    for name,details in provenance["source_files"].items():
        assert Path(name).name==name and digest(snapshot/name)==details["sha256"]
    data=joblib.load(restricted/"analysis_inputs.joblib")
    fitted=joblib.load(restricted/"fitted_models.joblib")
    raw=data["raw"]
    scale,make_scores,_=core._score_functions(data["metadata"],sources)
    scores=make_scores(raw)
    scores=scores.loc[scores.notna().sum(axis=1).ge(core.MIN_DOMAINS)]
    assert len(raw)==664 and len(scores)==645
    assert raw.index.is_unique and scores.index.is_unique
    draws=np.array(fitted["posterior_draws"])
    posterior=draws.mean(axis=0)
    assert posterior.shape==(len(scores),2) and np.allclose(posterior.sum(axis=1),1)
    z_versions=[]
    replay_errors=[]
    for m,(imp,scaler,gm,order) in enumerate(fitted["models"]):
        replay=copy.deepcopy(imp)
        replay.random_state_=np.random.RandomState(core.SEED+m)
        completed=replay.transform(scores)
        z=scaler.transform(completed)
        error=float(np.abs(gm.predict_proba(z)[:,order]-draws[m]).max())
        assert error<1e-9
        replay_errors.append(error)
        z_versions.append(z)
    runs=[]
    pairs=[]
    with threadpool_limits(limits=1):
        for m,z in enumerate(z_versions):
            labels={"GMM":draws[m].argmax(axis=1),
                    "K-means":KMeans(n_clusters=2,n_init=30,random_state=core.SEED+m).fit_predict(z),
                    "Hierarchical":AgglomerativeClustering(n_clusters=2,linkage="ward").fit_predict(z)}
            for name,lab in labels.items():
                runs.append({"Imputation":m+1,"Method":name,"Silhouette":silhouette_score(z,lab),
                             "ARI vs GMM":adjusted_rand_score(labels["GMM"],lab)})
            for a,b in [("GMM","K-means"),("GMM","Hierarchical"),("K-means","Hierarchical")]:
                pairs.append({"Method 1":a,"Method 2":b,"ARI":adjusted_rand_score(labels[a],labels[b])})
        methods=pd.DataFrame(runs).groupby("Method",sort=False).agg(Silhouette_mean=("Silhouette","mean"),
            Silhouette_min=("Silhouette","min"),Silhouette_max=("Silhouette","max"),
            ARI_mean=("ARI vs GMM","mean"),ARI_min=("ARI vs GMM","min"),ARI_max=("ARI vs GMM","max")).reset_index()
        for review in reviews:
            old=pd.read_csv(review/"method_comparison_summary.csv")
            assert old.Method.tolist()==methods.Method.tolist()
            assert np.allclose(old.drop(columns="Method"),methods.drop(columns="Method"),atol=1e-10)
        source_labels=raw.loc[scores.index,"study"]
        source_counts=source_labels.value_counts()
        weights=source_labels.map(len(scores)/(len(source_counts)*source_counts))
        equal_share=100*core._weighted_mean(posterior[:,1],weights)
        balanced=np.random.default_rng(core.SEED+3000).choice(len(scores),len(scores),replace=True,p=weights/weights.sum())
        imp,scaler,gm,_,centers=core._fit_pipeline(scores.iloc[balanced],core.SEED+3100)
        reference_imp,reference_scaler,reference_gm,reference_order=fitted["models"][0]
        reference_centers=reference_scaler.inverse_transform(reference_gm.means_)[reference_order]
        order=core._align_order(centers,reference_centers)
        refit_p=gm.predict_proba(scaler.transform(imp.transform(scores)))[:,order]
    sensitivities=pd.DataFrame([
        {"Analysis":"Primary unweighted","Training n":len(scores),"ARI":1.,"Profile 2 share %":100*posterior[:,1].mean()},
        {"Analysis":"Equal-source reporting weights","Training n":len(scores),"ARI":1.,"Profile 2 share %":equal_share},
        {"Analysis":"Equal-source resampled refit","Training n":len(scores),"ARI":adjusted_rand_score(posterior.argmax(axis=1),refit_p.argmax(axis=1)),
         "Profile 2 share %":100*refit_p[:,1].mean()}])
    for review in reviews:
        old=pd.read_csv(review/"reviewed_recruitment_sensitivity.csv").iloc[:3]
        assert old.Analysis.tolist()==sensitivities.Analysis.tolist()
        assert np.allclose(old.drop(columns="Analysis"),sensitivities.drop(columns="Analysis"),atol=1e-9)
    project_rows=[]
    name_map={"CAN Registry":"CAN Registry project (PID 4797)","Global Online":"Global Online project (PID 4581)",
              "Prisma List":"Mixed bilingual / archived online project (PID 5749)","ICIS":"ICIS project (PID 4931)"}
    for name,n in source_counts.items():
        mask=source_labels.eq(name).to_numpy()
        project_rows.append({"Source project":name_map[name],"All final-valid n":int(raw.study.eq(name).sum()),
                             "Classifiable n":int(n),"Observed cohort weight %":100*n/len(scores),
                             "Equal-project target weight %":25.,
                             "Profile 2 probability share %":100*posterior[mask,1].mean(),
                             "Note":"ICIS has only 3 responses; equal-project weighting deliberately gives this tiny source 25%" if name=="ICIS" else
                                    "Includes 80 verified archived online and 17 newer bilingual-project responses" if name=="Prisma List" else ""})
    pca=PCA(n_components=2,svd_solver="full")
    coordinates=pca.fit_transform(z_versions[0])
    width=.65
    bin_x=np.floor(coordinates[:,0]/width).astype(int)
    bin_y=np.floor(coordinates[:,1]/width).astype(int)
    pooled_labels=posterior.argmax(axis=1)
    bins=pd.DataFrame({"x":bin_x,"y":bin_y,"pooled_profile2":pooled_labels}).groupby(["x","y"]).agg(
        n=("pooled_profile2","size"),profile2_n=("pooled_profile2","sum")).reset_index()
    retained=bins.loc[bins.n.ge(5)].copy()
    retained["PC1"]=(retained.x+.5)*width
    retained["PC2"]=(retained.y+.5)*width
    retained["Dominant profile"]=np.where(retained.profile2_n*2>retained.n,"More comfortable with screening",
        np.where(retained.profile2_n*2<retained.n,"Support with more concern","Mixed"))
    safe_bins=retained[["PC1","PC2","n","Dominant profile"]]
    plot_metadata={"projection":"PCA of standardized six-domain data, first of 20 replayed imputations",
        "labels":"Bin majority of modal assignments from averaged 20-imputation probabilities, matched by response order",
        "denominator_n":len(scores),"plotted_n":int(safe_bins.n.sum()),"suppressed_n":int(len(scores)-safe_bins.n.sum()),
        "min_bin_n":5,"bin_width_pc_units":width,"pc1_percent":100*pca.explained_variance_ratio_[0],
        "pc2_percent":100*pca.explained_variance_ratio_[1],"total_first_two_percent":100*pca.explained_variance_ratio_.sum(),
        "disclaimer":"Bins contain at least five responses; omitted small bins account for the rest of the 645-response denominator. Colors show pooled-label bin majorities, not individual assignments. This 2D projection does not establish separate natural parent types."}
    assert plot_metadata["plotted_n"]+plot_metadata["suppressed_n"]==645
    bootstrap=fitted["bootstrap_posteriors"]
    boot_ari=np.array([adjusted_rand_score(pooled_labels,p.argmax(axis=1)) for p in bootstrap])
    summary={"verified_n":len(raw),"classifiable_n":len(scores),"uncertain_n":int((posterior.max(axis=1)<.8).sum()),
        "uncertain_percent":100*(posterior.max(axis=1)<.8).mean(),"bootstrap_models_reused":len(bootstrap),"bootstrap_refits_performed":0,
        "bootstrap_ARI_mean":float(boot_ari.mean()),"bootstrap_ARI_median":float(np.median(boot_ari)),
        "max_replay_error":max(replay_errors),"input_sha256":receipt["input_sha256"],"source_snapshot":provenance["source_snapshot"],
        "checks":"Both review folders agree with independently replayed method metrics and independently recalculated source-weight sensitivities",
        "caveats":["GMM, k-means and Ward all compared at configured k=2; comparisons do not select natural types",
                   "ARI measures agreement of fitted assignments, not predictive accuracy",
                   "Equal-project reporting weights change the target to 25% per project, including ICIS n=3; they do not establish community representativeness",
                   "The source-balanced refit retrains on resampled project balance, then reports assignments on the original 645-response cohort"]}
    assert summary["uncertain_n"]==61
    methods.to_csv(output/"verified_method_comparison.csv",index=False)
    pd.DataFrame(pairs).groupby(["Method 1","Method 2"]).agg(ARI_mean=("ARI","mean"),ARI_min=("ARI","min"),ARI_max=("ARI","max")).reset_index().to_csv(output/"verified_method_agreement.csv",index=False)
    sensitivities.to_csv(output/"verified_source_sensitivity.csv",index=False)
    pd.DataFrame(project_rows).to_csv(output/"verified_source_composition.csv",index=False)
    safe_bins.to_csv(output/"pca_density_bins.csv",index=False)
    (output/"pca_density_metadata.json").write_text(json.dumps(plot_metadata,indent=2))
    (output/"independent_verification_summary.json").write_text(json.dumps(summary,indent=2))
    print(methods.to_string(index=False))
    print(sensitivities.to_string(index=False))
    print(json.dumps(plot_metadata,indent=2))
    print(f"Saved verified aggregates: {output}")


if __name__=="__main__":
    main()
