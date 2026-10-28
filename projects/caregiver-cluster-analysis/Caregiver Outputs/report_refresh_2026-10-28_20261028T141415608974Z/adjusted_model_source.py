
import statsmodels.api as sm
from scipy.special import expit
from scipy import stats

_cats = ["income_band", "education", "race_ethnicity", "study", "current_context"]
_orders = {
    "income_band": ["<=$60k", "$60–100k", ">$100k"],
    "education": ["No bachelor's", "Bachelor's+"],
    "race_ethnicity": ["White non-Hispanic", "Black non-Hispanic", "Hispanic", "Multiracial or another race"],
    "study": ["CAN Registry", "Global Online", "Prisma List", "ICIS"],
    "current_context": ["Only older children", "Child <=12 months"],
}
_a = analysis_covariates.reindex(posterior.index).copy()
_a[_cats] = _a[_cats].replace({"Unknown": np.nan, "Age not reported": np.nan})
_a["definite_screen"] = pd.to_numeric(_a["intention"], errors="coerce").eq(4).astype(float).where(_a["intention"].between(0, 4))
_audit, _results = [], []
_boot_indices = globals().get("bootstrap_indices", [])
if len(_boot_indices) != len(bootstrap_posteriors):
    raise ValueError("Adjusted intervals require matching respondent-resample indices for every bootstrap refit.")
if not posterior.index.is_unique or any(np.asarray(z).shape != (len(posterior),2) for z in posterior_draws + bootstrap_posteriors):
    raise ValueError("Association inputs must use the same unique respondent order and two matched profiles.")

def _prepare(extra=None):
    needed = _cats + ["autistic_child"] + ([extra] if extra else [])
    d = _a[needed].replace([np.inf, -np.inf], np.nan).dropna().copy()
    complete_n = len(d)
    # Remove sparse levels after complete-case filtering, including small recruitment sources.
    while len(d):
        keep = pd.Series(True, index=d.index)
        for c in _cats + ["autistic_child"] + ([extra] if extra == "definite_screen" else []):
            keep &= d[c].map(d[c].value_counts()).ge(20)
        if keep.all():
            break
        d = d.loc[keep]
    _audit.append({"Model": extra or "Demographic context", "Eligible profiles": len(_a),
                   "Complete predictors": complete_n, "Adjusted n": len(d),
                   "Missing predictors excluded": len(_a)-complete_n,
                   "Sparse categories excluded": complete_n-len(d)})
    if len(d) < 100:
        return None
    for c in _cats:
        levels = [v for v in _orders[c] if v in set(d[c])]
        if set(d[c]) - set(levels):
            raise ValueError(f"Unexpected covariate category in {c}")
        d[c] = pd.Categorical(d[c], categories=levels)
    return d

def _matrix(d):
    x = pd.get_dummies(d, columns=_cats, drop_first=True, dtype=float).astype(float)
    return sm.add_constant(x, has_constant="add")

def _estimate(y, x, x0, x1):
    fit = sm.GLM(np.asarray(y), x, family=sm.families.Binomial()).fit(cov_type="HC1", maxiter=150)
    if not fit.converged:
        raise ValueError("Association model did not converge")
    p0, p1 = expit(x0 @ fit.params), expit(x1 @ fit.params)
    q = float(np.mean(p1-p0))
    grad = np.mean(np.asarray(x1)*np.asarray(p1*(1-p1))[:, None] - np.asarray(x0)*np.asarray(p0*(1-p0))[:, None], axis=0)
    return q, max(0., float(grad @ fit.cov_params() @ grad))

def _pool(q, u):
    q, u = np.asarray(q), np.asarray(u)
    m, within, between = len(q), u.mean(), q.var(ddof=1) if len(q)>1 else 0.
    variance = within + (1+1/m)*between
    se = np.sqrt(variance)
    df = (m-1)*(1+within/((1+1/m)*between))**2 if between>0 and m>1 else np.inf
    critical = stats.t.ppf(.975, df)
    p = 2*stats.t.sf(abs(q.mean()/se), df) if se>0 else np.nan
    return q.mean(), q.mean()-critical*se, q.mean()+critical*se, p

def _run(extra=None):
    d = _prepare(extra)
    if d is None:
        return
    x = _matrix(d)
    if np.linalg.matrix_rank(x.to_numpy()) < x.shape[1]:
        print(f"Association model withheld ({extra or 'demographics'}): rank-deficient predictors")
        return
    position = posterior.index.get_indexer(d.index)
    specifications = []
    if extra:
        lo, hi = (0., 1.) if extra=="definite_screen" else d[extra].quantile([.25,.75]).to_numpy(float)
        if hi<=lo:
            return
        names = {"trust":"Screening-specific trusting item", "definite_screen":"Definitely screen vs other measured response"}
        label = names.get(extra, extra.replace("value_", "Value: ").replace("_", " "))
        if extra!="definite_screen":
            label += f" ({hi:g} vs {lo:g})"
        specifications.append(("Values" if extra.startswith("value_") else "Context", label, extra, lo, hi))
    else:
        for c in _cats:
            levels = list(d[c].cat.categories)
            specifications += [("Demographics", f"{c}: {v} vs {levels[0]}", c, levels[0], v) for v in levels[1:]]
        if d["autistic_child"].nunique()==2:
            specifications.append(("Demographics", "Autistic child: yes vs no", "autistic_child", 0., 1.))
    for family, label, variable, lo, hi in specifications:
        d0, d1 = d.copy(), d.copy()
        d0[variable], d1[variable] = lo, hi
        for c in _cats:
            d0[c] = pd.Categorical(d0[c], categories=d[c].cat.categories)
            d1[c] = pd.Categorical(d1[c], categories=d[c].cat.categories)
        x0, x1 = (_matrix(z).reindex(columns=x.columns, fill_value=0.) for z in (d0,d1))
        qs, us, bq = [], [], []
        try:
            for draw in posterior_draws:
                q,u = _estimate(np.asarray(draw)[position,1], x, x0, x1)
                qs.append(q); us.append(u)
            point, conditional_lo, conditional_hi, p = _pool(qs, us)
            lookup = pd.Series(np.arange(len(d)), index=position)
            for bp, sampled in zip(bootstrap_posteriors, _boot_indices):
                picked = lookup.reindex(np.asarray(sampled)).dropna().astype(int).to_numpy()
                if len(picked)<max(80, x.shape[1]*5):
                    continue
                try:
                    qb,_ = _estimate(np.asarray(bp)[position[picked],1], x.iloc[picked], x0.iloc[picked], x1.iloc[picked])
                    if np.isfinite(qb): bq.append(qb)
                except (ValueError, np.linalg.LinAlgError):
                    continue
            blo,bhi = np.quantile(bq,[.025,.975]) if len(bq)>=50 else (np.nan,np.nan)
            _results.append({"Family":family, "Contrast":label, "n":len(d), "Difference pp":point*100,
                             "Refit 95% low":blo*100, "Refit 95% high":bhi*100,
                             "Conditional 95% low":conditional_lo*100, "Conditional 95% high":conditional_hi*100,
                             "Conditional p":p, "Successful bootstrap fits":len(bq)})
        except (ValueError, np.linalg.LinAlgError) as exc:
            print(f"Association withheld ({label}): {type(exc).__name__}")

_run()
for _extra in ["definite_screen", "trust"] + [c for c in _a if c.startswith("value_")]:
    _run(_extra)
adjusted_associations = pd.DataFrame(_results)
adjusted_model_audit = pd.DataFrame(_audit)
