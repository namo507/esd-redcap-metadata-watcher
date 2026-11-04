# Caregiver Perspectives on Infant Autism Screening: Comprehensive Cluster Analysis Recap Summary

**Latest Verified Snapshot:** `20261028T141415608974Z` (Refreshed October 28, 2026 at 10:14 a.m. Eastern Time; final report revised October 29, 2026)  
**Primary Sources:** `Cluster Analysis Report.docx`, `caregiver_cluster_simple_metrics.ipynb`, `caregiver_report_verification.ipynb`, `cluster-refinements.md`, `caregiver_stakeholder_core.py`, `report_live_analysis.py`, `report_verify_final_inputs.py`, and `Aims_ResearchStrategy_BradshawR21.pdf`

## 1. Executive Summary and Core Takeaway

Across **N = 664 verified caregiver responses** from four University of South Carolina REDCap projects, **n = 645 (97.1%)** met domain-completeness rules (at least 4 of 6 attitude scores observed) to enter the refined attitude clustering pipeline.

The central substantive finding of the study is that **strong support for infant autism screening frequently coexists with emotional discomfort and practical concern**:

1. **Broad Overall Receptivity (N = 664):** When asked if they would complete a free autism screening test for their 4-month-old baby (`tfa_free_screen`), **53.8% (n = 357)** answered *"Definitely yes"* and **34.2% (n = 227)** answered *"Probably"*, totaling **88.0% (n = 584, 95% range: 85.3% to 90.2%)** positive screening interest.
2. **Two Overlapping Working Attitude Profiles (n = 645):** Using a 2-component tied-covariance Gaussian Mixture Model (GMM) pooled across M = 20 multiple imputations and B = 100 full-preprocessing bootstrap refits (`seed = 20261022`), caregiver attitudes organize into two repeatable working profiles (median bootstrap Adjusted Rand Index ARI = 0.915; mean silhouette = 0.233):
   - **More Comfortable with Screening (59.2%, 95% range: 52.0% to 63.6%):** High comfort and low emotional distress across all six domains, with **91.7%** probable/definite screening interest.
   - **Support with More Concern (40.8%, 95% range: 36.4% to 48.0%):** Substantially higher emotional distress (*Less distress* = 39.2/100 vs. 73.6/100) and aversion (*Less anger or disgust* = 41.8/100 vs. 90.8/100), yet strong endorsement of *Result usefulness* (**74.8/100**) and *Ethical/moral endorsement* (**72.9/100**), with **83.9%** still expressing probable/definite screening interest.
3. **Modality Specificity (n = 631 to 640):** General comfort with screening transfers to non-invasive procedures like saliva sampling (81.6 vs. 67.2/100) and video/doctor observation (76.7 to 76.9 vs. 60.0 to 64.6/100), but **not** to invasive or prolonged procedures such as blood draws (60.7 vs. 61.5/100), awake EEG (55.4 vs. 57.0/100), or naptime MRI (50.7 vs. 56.4/100).
4. **The Lived-Experience Paradox (n = 617):** Caregivers raising an autistic child are **−13.8 percentage points** (95% range: −20.4 to −6.4) less likely to belong to the *More comfortable* profile (showing greater emotional concern and visit-burden sensitivity), yet their unadjusted probable/definite screening interest is **higher** than that of caregivers without an autistic child (**90.5% [324/358] vs. 85.0% [260/306]**).

## 2. Evolution of the Analytical Pipeline Across Phases

The cluster analysis progressed through three distinct methodological phases to eliminate circularity, expand from an initial single-export pilot to the verified multi-project cohort, and properly propagate classification uncertainty:

| Analytical Dimension | Phase 1: Initial Baseline Notebook (`caregiver_cluster_analysis.ipynb`) | Phase 2: Expanded Simple-Metrics Pipeline (`caregiver_cluster_simple_metrics.ipynb` & `caregiver_analysis_pipeline.py`) | Phase 3: Refined Final Report Architecture (`caregiver_stakeholder_core.py` & `report_live_analysis.py`) |
| :--- | :--- | :--- | :--- |
| Data Snapshot & Sample Size | Jan 20, 2026 export (`2026-01-20_0940`); N = 177 raw rows → N = 135 selected IDs → n = 131 clustered (≥ 8/10 domains) | Multi-project validated cohort filtered via deterministic rules R1–R10 + PU anomaly detection; N = 664 verified (`20261021T192955575131Z`) | Oct 28, 2026 snapshot (`20261028T141415608974Z`); N = 664 verified across 4 REDCap PIDs → n = 645 clustered (≥ 4/6 domains; 19 descriptive only) |
| Clustering Input Features | 10 TFA composite domains (24 items): bundled `tfa_trusting` with positive affect, included 3 procedure-openness domains and `tfa_screen_accuracy` | First evaluated the 10-domain hard partition on N = 664, then transitioned in `caregiver_cluster_simple_metrics.ipynb` to the refined 6 attitude domains | 6 pure attitude scores from 15 TFA items; held out `tfa_trusting` (doctor confidence), all 7 procedure ease ratings, and `tfa_screen_accuracy` to prevent circularity |
| Missing Data & Scaling | Single median imputation (`SimpleImputer(strategy="median")`) + `StandardScaler` (`SEED = 20260725`) | Transitioned from single imputation to M = 20 chained-equation multiple imputations | M = 20 multiple imputations (`IterativeImputer`, bounded 0 to 100) for the 21/645 responses missing 1–2 scores (624/645 complete); within-imputation z-score standardization (`seed = 20261022`) |
| Primary Clustering Model | Hard-partition K-Means (k = 2, `n_init = 100`); silhouette = 0.180; 80% subsample ARI = 0.704 | Evaluated StepMix Latent Profile Analysis (BCH 3-step) and 2-component tied-covariance GMM vs. K-Means and Ward | 2-component tied-covariance GMM pooled across M = 20 imputations; mean silhouette = 0.233; B = 100 full-preprocessing bootstrap median ARI = 0.915 |
| Profile Labels & Shares | Higher acceptability (64.1%, n = 84) vs. Conditional acceptability (35.9%, n = 47) | Unadjusted 10-domain K-Means descriptive split vs. stakeholder-facing 6-domain GMM profiles | More comfortable with screening (59.2%, 95% range: 52.0% to 63.6%; modal n = 383) vs. Support with more concern (40.8%, 95% range: 36.4% to 48.0%; modal n = 262) |
| Downstream Inference | Unadjusted bivariate Mann–Whitney / Fisher exact tests on hard labels; strict "Definitely yes" endpoint (70.0% vs. 27.7%) | Highlighted unadjusted descriptive shifts (67.6% vs. 41.2% definite intent; 45.8% vs. 62.7% autistic child) and switched to probability-weighted multivariable models | Probability-weighted domain/procedure means; multivariable regressions (n = 617 / n = 611) adjusted for REDCap project with full-refit 95% ranges, Rubin's rules, ipsatized Schwartz values, and Benjamini–Hochberg FDR q-values |

### Why Key Refinements Were Made (`cluster-refinements.md`)

- **Eliminating Feature Circularity:** In Phase 1, including `tfa_trusting` (doctor confidence), the seven procedure ease ratings (`tfa_saliva`, `tfa_blood`, `tfa_mri`, etc.), and `tfa_screen_accuracy` inside the clustering features made it impossible to test whether attitude profiles independently differed across specific screening procedures or whether doctor trust predicted profile membership. Moving those variables outside the clustering step enabled clean downstream hypothesis testing in Questions 4, 5, and 7.
- **Replacing Hard K-Means Partitions with Soft Tied-Covariance GMM:** Because attitude scores form a correlated, continuous cloud rather than isolated islands (61/645 respondents [9.5%] have maximum assignment probability < 0.80), hard K-Means assignment introduces misclassification attenuation in downstream regressions and forces equal spherical variance. A 2-component Gaussian Mixture Model with shared (`tied`) covariance accounts for inter-domain correlation and propagates continuous assignment probabilities (0 to 1) into all downstream summaries.
- **Reframing Profile Names and Screening Intention Endpoints:** Labeling the second group *"Conditional acceptability"* and testing only *"Definitely yes"* obscured the fact that 83.9% of the more-concerned profile still answered *"Definitely yes"* or *"Probably"* to free 4-month screening. Renaming the profiles **Support with more concern** and **More comfortable with screening** accurately reflects that both profiles endorse the usefulness and ethics of screening while differing in emotional comfort and visit feasibility.
- **Correcting Scale Bounds and Ipsatizing Personal Values:** Auditing the four English REDCap data dictionaries confirmed that both `tfa_scan_any` and `tfa_scan_mine` use a 1 to 6 ordinal scale (fixing an early Phase 1 script setting that scaled `tfa_scan_any` as 1 to 5), enforced the branch condition `tfa_test_today = 5` on `tfa_test_future` (excluding 39 out-of-branch answers), and subtracted each respondent's 10-item mean from the Schwartz value items (`q1`–`q10`) to remove individual scale-use/acquiescence bias.

## 3. Data Provenance, Verification Rules, and Sample Characteristics

### 3.1 REDCap Source Projects and Verification Pipeline

The analysis uses the October 28, 2026 REDCap snapshot (`20261028T141415608974Z`) merged across four English REDCap projects:

- **Eligibility and Identity Verification Gate (N = 664):** Requires completion of all four core survey sections (`family_information_form_complete`, `tfa_complete`, `demographics_complete`, and `values_complete`), verified `(pid, record_id)` key integrity, and either active screening clearance (`Pay Now` / `PASS`) or exact cross-field verification matching on birth year, ZIP code, and educational attainment.
- **Bot and Fraud Auditing Architecture (`caregiver_analysis_pipeline.py`):** Calibrated against the 131-record supervised human reference cohort using 10 deterministic rules—**R1** (total survey time floor), **R2** (TFA block time floor), **R3** (fast instrument < 1st percentile), **R4** (psychometric straightlining SD ≤ 1st percentile), **R5** (SHA-256 Likert response fingerprint duplicate), **R6** (temporal submission burst ≥ 3), **R7** (open-text TF-IDF cosine similarity), **R8** (branching logic impossibility, e.g., reporting zero special-needs children while reporting ≥ 1 autistic child), **R9** (demographic implausibility such as maternal age at birth < 10), and **R10** (embedded attention/age validation checks)—augmented by a Positive-Unlabeled (PU) anomaly ensemble (Isolation Forest, Local Outlier Factor, Robust Covariance Mahalanobis distance, and Elkan–Noto Gradient Boosting propensity scoring) retaining only verified Tier 4 and adjudicated Tier 3 records.

### 3.2 Sample Denominators Across Analyses

| Analytic Subset | Sample Size | Inclusion Rule and Role in Pipeline |
| :--- | :---: | :--- |
| All Verified Responses | N = 664 | Met 4-section completion and verification rules across the 4 REDCap projects; used for Question 1 (`tfa_free_screen`), Question 6 (`tfa_intervene`), and Question 7 (design preferences). |
| Descriptive-Only Verified Responses | n = 19 | Verified respondents with < 4 of 6 attitude scores observed; retained in overall descriptive tables but excluded from attitude clustering. |
| Profile (Clustering) Analysis Sample | n = 645 (97.1%) | Verified respondents with ≥ 4 of 6 attitude scores observed (624 had all 6 scores observed; 21 had 4 or 5 scores observed and were completed via M = 20 multiple imputation). |
| Multivariable Background & Values Sample | n = 617 | Clustered respondents with complete data on income, education, non-missing/major race-ethnicity categories, source project, child autism status, and household child age context. |
| Doctor-Confidence Regression Sample | n = 611 | Clustered respondents in the n = 617 background sample who also had an observed `tfa_trusting` score. |

### 3.3 Demographic Characteristics (Table 1 of Final Report)

| Characteristic | All Verified (N = 664) n (%) | Profile Analysis (n = 645) n (%) | Notes and Coding Definitions |
| :--- | :---: | :---: | :--- |
| Source Project: Global Online (PID 4581) | 506 (76.20%) | 492 (76.28%) | Broad online volunteer recruitment |
| Source Project: Mixed bilingual / archived online (PID 5749) | 97 (14.61%) | 94 (14.57%) | Combines 80 archived online and 17 newer responses |
| Source Project: CAN Registry (PID 4797) | 58 (8.73%) | 56 (8.68%) | Carolina Autism & Neurodevelopment Registry |
| Source Project: ICIS (PID 4931) | 3 (0.45%) | 3 (0.47%) | International Congress of Infant Studies cohort |
| Caregiver Gender: Woman | 443 (66.72%) | 430 (66.67%) | `demo_gender` Code 2 |
| Caregiver Gender: Man | 220 (33.13%) | 214 (33.18%) | `demo_gender` Code 1 |
| Caregiver Gender: Non-binary | 1 (0.15%) | 1 (0.16%) | `demo_gender` Code 3 |
| Household Income: $60,000 or less | 109 (16.42%) | 101 (15.66%) | `demo_income` Codes 1–2 (≤ $30k, $30k–$60k) |
| Household Income: $60,001–$100,000 | 266 (40.06%) | 262 (40.62%) | `demo_income` Code 3 |
| Household Income: Over $100,000 | 282 (42.47%) | 276 (42.79%) | `demo_income` Codes 4–6 ($100k–$150k, $150k–$200k, > $200k) |
| Household Income: Unknown / prefer not to answer | 7 (1.05%) | 6 (0.93%) | `demo_income` Code 7 or missing |
| Caregiver Education: Below bachelor's degree | 125 (18.83%) | 119 (18.45%) | `demo_cg1education` Codes 1–6 (less than 8th grade through associate's) |
| Caregiver Education: Bachelor's degree or higher | 539 (81.17%) | 526 (81.55%) | `demo_cg1education` Codes 7–9 (bachelor's, master's, MD/PhD/JD) |
| Race/Ethnicity: White non-Hispanic | 426 (64.16%) | 416 (64.50%) | Single race White + unambiguous non-Hispanic |
| Race/Ethnicity: Black non-Hispanic | 135 (20.33%) | 133 (20.62%) | Single race Black/African American + non-Hispanic |
| Race/Ethnicity: Hispanic | 55 (8.28%) | 52 (8.06%) | Unambiguous Hispanic/Latino ethnicity takes precedence |
| Race/Ethnicity: Multiracial or another race | 27 (4.07%) | 26 (4.03%) | Asian, AI/AN, NH/PI, or multiple non-Hispanic races |
| Race/Ethnicity: Unknown / unreported / ambiguous | 21 (3.16%) | 18 (2.79%) | Missing, all-zero, or conflicting ethnicity flags |
| Has an Autistic Child: No | 306 (46.08%) | 293 (45.43%) | `fif_num_autistic == 0` |
| Has an Autistic Child: Yes | 358 (53.92%) | 352 (54.57%) | `fif_num_autistic > 0` (1, 2, 3, or > 3 autistic children) |
| Household Child Age: Any child 12 months or younger | 114 (17.17%) | 111 (17.21%) | `fif_childrens_ages` Code 1 (≤ 4 mo) or Code 2 (5–12 mo) |
| Household Child Age: Only children older than 12 months | 548 (82.53%) | 532 (82.48%) | `fif_childrens_ages` Codes 3–7 only (1 yr to > 18 yrs) |
| Household Child Age: Unknown / not reported | 2 (0.30%) | 2 (0.31%) | No child age checkboxes marked |

*Note on Caregiver Age (`age_confirm_elig`):* Available for 155/664 respondents; mean = 34.3 years (SD = 6.1), median = 34 years (interquartile range 30 to 37); unavailable or out of range for 509 respondents.

## 4. Complete Cluster Analysis Methodology

### 4.1 Conceptual Organizing Framework

The report groups the six scored attitude domains under three conceptual organizing terms—**Support for screening** (*Positive feelings*, *Result usefulness*, *Ethical/moral endorsement*), **Concern** (*Less distress*, *Less anger or disgust*), and **Perceived burden** (*Visit feasibility*)—which serve as interpretive labels for the six attitude scores rather than separate composite scales.

### 4.2 Rescaling and Direction Alignment of the 15 Source Survey Items

1. **Linear Rescaling to 0–100:** Each valid observed item response `x` with documented lower endpoint `L` and upper endpoint `U` is mapped to a 0 to 100 scale (out-of-range or undeclared codes are treated as missing):
   - `s = 100 × (x − L) / (U − L)`
2. **Direction Alignment (Reversal):** For items where higher raw numbers indicate negative affect, lower doability, lower usefulness, or ethical/moral opposition, the rescaled score is reversed via:
   - `s_aligned = 100 − s = 100 × (U − x) / (U − L)`
   so that **higher scores on all six domains uniformly represent more favorable, comfortable, manageable, useful, or endorsing views**.
3. **Worked Example (*Less distress*):** On a 1 to 5 slider (`L = 1, U = 5`), a response of `tfa_scared = 2` rescales to `s = 100 × (2 − 1) / (5 − 1) = 25` and reverses to `100 − 25 = 75`; a response of `tfa_sad = 1` rescales to `0` and reverses to `100`. Averaging both yields a *Less distress* score of `(75 + 100) / 2 = 87.5`.

### 4.3 Mapping of the 15 Survey Items to the 6 Attitude Scores (Table 2 & Appendix A)

| Attitude Score | Item Numbers & REDCap Variables | Exact Survey Wording and Context | Raw Scale (L to U) and Direction Rule | Minimum Required |
| :--- | :--- | :--- | :--- | :---: |
| 1. Positive feelings | 1. `tfa_happy`; 2. `tfa_comfortable` | "How do you feel about being offered this test?" — Happy; Comfortable | 1 to 5 slider (not at all to a lot); Keep direction (`s`) | 2 of 2 |
| 2. Less distress | 3. `tfa_scared`; 4. `tfa_sad` | "How do you feel about being offered this test?" — Scared; Sad | 1 to 5 slider (not at all to a lot); Reverse both (`100 − s`) | 2 of 2 |
| 3. Less anger or disgust | 5. `tfa_disgusted`; 6. `tfa_angry` | "How do you feel about being offered this test?" — Disgusted; Angry | 1 to 5 slider (not at all to a lot); Reverse both (`100 − s`) | 2 of 2 |
| 4. Visit feasibility | 7. `tfa_difficult`; 8. `tfa_doable`; 9. `tfa_separate_difficult`; 10. `tfa_separate_doable`; 11. `tfa_series_difficult`; 12. `tfa_series_doable` | Difficulty & doability across 3 pathways: extra 15–30 min at checkup, ONE separate specialist appointment, and a SERIES of specialist appointments | Difficulty items (7, 9, 11): 1 to 4 (Very difficult to Very easy) → Keep direction. Doability items (8, 10, 12): 1 to 4 (Very doable to Impossible) → Reverse all 3 (`100 − s`). | At least 4 of 6 |
| 5. Result usefulness | 13. `tfa_overall_help` | "It turns out, this test only tells you if your baby is autistic. It does NOT tell you how much help they will need. How helpful is this test for you?" | 1 to 4 (1 = Very helpful, 2 = Somewhat helpful, 3 = Not helpful at all, 4 = Don't want to know); Reverse (`100 − s`) | 1 of 1 |
| 6. Ethical/moral endorsement | 14. `tfa_scan_any`; 15. `tfa_scan_mine` | 14: "Is it ethical for pediatricians to offer free infant autism screenings at 4-month well-child checkups to all babies...?" 15: "Is it morally right to have a 4-month-old screened for autism...?" | 1 to 6 (1 = Very ethically/morally right to 6 = Very ethically/morally wrong); Reverse both (`100 − s`) | 2 of 2 |

### 4.4 Eligibility Threshold, Multiple Imputation (M = 20), and Standardization

- **Domain-Level Eligibility Rule:** Raw missing items are **never** imputed before applying the minimum-item rules in Table A1. Once the six domain scores are formed, a respondent must have **at least 4 of the 6 scores observed** to enter the clustering sample (n = 645). The 19 respondents with fewer than 4 scores remain in descriptive analyses only.
- **Multiple Imputation of Partially Missing Domain Scores:** Among the n = 645 eligible respondents, 624 (96.7%) had all six scores observed and 21 (3.3%) were missing 1 or 2 domain scores. For those 21 cases, **20 completed versions (M = 20)** of the six-score matrix are generated via chained equations (`IterativeImputer`, bounded to 0–100, random seed `20261022`) using only the six attitude scores so external predictors and outcomes never leak into imputation.
- **Within-Imputation Standardization:** Within each of the M = 20 completed datasets separately, each of the six score columns is standardized to zero mean and unit variance (mean = 0, SD = 1) before fitting the clustering model.

### 4.5 Two-Component Tied-Covariance Gaussian Mixture Model (GMM) and Uncertainty Propagation

- **Model Specification:** Within each standardized completed dataset `m` (1 to 20), the pipeline fits a **2-component Gaussian Mixture Model with shared (`tied`) covariance matrix**. Sharing one covariance matrix captures elliptical correlation among the six attitude scores while preventing skewed bounded scales from producing degenerate single-tail clusters.
- **Deterministic Label Alignment and Soft Assignment Pooling:** Component labels are aligned across all imputations and resamples so that the profile with higher overall comfort is consistently indexed as **More comfortable with screening** (`Profile 2`, `p_i,m`) and the second profile as **Support with more concern** (`Profile 1`, `1 − p_i,m`). Respondent `i`'s pooled assignment probability is the mean across the 20 imputations (`p_bar`).
- **Probability-Weighted Summaries vs. Hard Counts:** Profile shares (40.8% and 59.2%), attitude score means (Figure 1), and held-out procedure means (Figure 3) weight every respondent by their continuous assignment probabilities (`p_bar` and `1 − p_bar`) rather than treating boundary respondents as 100% belonging to a single group. Using modal (≥ 0.50) hard assignments yields **262** respondents in *Support with more concern* and **383** in *More comfortable with screening*, with **61/645 (9.5%)** having maximum assignment probability < 0.80.
- **Full-Preprocessing Bootstrap Refits (B = 100):** Uncertainty ranges (95% intervals) for profile shares, domain means, and regression contrasts are obtained from **100 nonparametric bootstrap resamples** that re-run the entire preprocessing, imputation, standardization, and GMM clustering pipeline on each resample (`seed = 20261022`).

## 5. Most Accurate Verified Results (Question-by-Question Breakdown)

### Question 1: Overall Screening Interest at 4 Months (N = 664)

**Survey Question (`tfa_free_screen`):** *"If YOU were offered a free autism screening test for YOUR 4-month-old baby, would you do it?"*

| Response Option | Observed Count (n) | Percentage (%) | 95% Wilson Uncertainty Range |
| :--- | :---: | :---: | :---: |
| Definitely yes | 357 | 53.8% | 50.0% to 57.5% |
| Probably | 227 | 34.2% | 30.6% to 37.9% |
| I'm not sure | 50 | 7.5% | 5.7% to 9.8% |
| Probably not | 19 | 2.9% | 1.8% to 4.4% |
| Definitely no | 11 | 1.7% | 0.9% to 2.9% |
| Combined Positive Interest (Definitely yes + Probably) | 584 | 88.0% | 85.3% to 90.2% |
| Combined Unsure or Less Interested | 80 | 12.0% | 9.8% to 14.7% |

### Question 2: Attitude Patterns and Working Profiles (n = 645)

**Table 4 & Figure 1 Summary — Profile Shares, Screening Interest, and Attitude Score Means (0 to 100 Scale):**

| Metric or Attitude Domain (0–100 Scale) | Support with More Concern | More Comfortable with Screening | Difference (Comfortable − Concerned) | Substantive Interpretation |
| :--- | :---: | :---: | :---: | :--- |
| Estimated Profile Share (95% Range) | 40.8% (36.4% to 48.0%) | 59.2% (52.0% to 63.6%) | +18.4 pp | Modal hard counts: 262 vs. 383 (n = 645) |
| Probably / Definitely Screen (`tfa_free_screen`) | 83.9% | 91.7% | +7.8 pp | Both profiles show > 80% positive screening interest |
| 1. Positive feelings (`tfa_happy`, `tfa_comfortable`) | 53.7 | 70.1 | +16.4 pts | Moderate vs. high positive feelings about the offer |
| 2. Less distress (`tfa_scared`, `tfa_sad` reversed) | 39.2 | 73.6 | +34.4 pts | Primary separator: higher fear/sadness in concerned group |
| 3. Less anger or disgust (`tfa_disgusted`, `tfa_angry` rev.) | 41.8 | 90.8 | +49.0 pts | Largest gap (49.0 pts): near-zero aversion in comfortable group |
| 4. Visit feasibility (6 difficulty/doability items across 3 visits) | 54.7 | 68.7 | +14.0 pts | Extra time and specialist visits rated more manageable by comfortable group |
| 5. Result usefulness (`tfa_overall_help` reversed) | 74.8 | 83.0 | +8.2 pts | Both groups find detection-only information highly useful |
| 6. Ethical/moral endorsement (`tfa_scan_any`, `tfa_scan_mine` rev.) | 72.9 | 83.4 | +10.5 pts | Strong universal ethical and personal moral endorsement in both groups |

### Question 3: Profile Clarity, Repeatability, and Sensitivity Checks (n = 645)

**Table 5 — Comparison of Three Two-Group Clustering Approaches on Identical Completed, Standardized Data (M = 20):**

| Clustering Approach (k = 2) | Separation Score (Mean Silhouette) | Agreement with Probability Model (Adjusted Rand Index) | Structural Notes |
| :--- | :---: | :---: | :--- |
| Probability-based model (Tied-Covariance GMM) | 0.233 | Reference (1.000) | Captures correlated elliptical variance and continuous assignment uncertainty |
| K-means (k = 2) | 0.254 | 0.589 | Maximizes spherical Euclidean centroid separation; shifts boundary cases |
| Hierarchical grouping (Ward, k = 2) | 0.223 | 0.590 | Bottom-up variance-minimizing agglomeration; aligns closely with K-means |

- **Boundary Overlap and Repeatability:** Assignments were uncertain (maximum posterior probability < 0.80) for **61/645 responses (9.5%)**. Across B = 100 bootstrap refits, **median resampling agreement (ARI) was 0.915**, demonstrating that while the two patterns overlap along a continuum (Figure 2 PCA: PC1 = 40.1% of variance, PC2 = 21.8%, total = 61.9%), the partition dividing them is highly stable.
- **Source-Project Mixture Sensitivity:** The estimated share of the *More comfortable with screening* profile is **59.2%** in the observed sample mix, **60.5%** in a source-balanced refit, and **78.8%** under equal-source reporting weights (an extreme stress test where ICIS [n = 3] receives 25% of the total weight).

### Question 4: Perceived Ease of Seven Screening Procedures (n = 631 to 640)

All seven procedures were held out of clustering and rated on a 1 to 7 slider (*Very difficult*, *Moderately difficult*, *Very easy*) rescaled to 0 to 100, measuring **perceived ease for the baby** (Figure 3 of `Cluster Analysis Report.docx`):

| Screening Procedure (REDCap Variable & Duration) | Observed n | Support with More Concern (Mean / 100) | More Comfortable with Screening (Mean / 100) | Difference (Comfortable − Concerned) | Pattern Across Profiles |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Saliva sampling (`tfa_saliva`: 5–10 min test) | 634 | 67.2 | 81.6 | +14.4 | Substantially easier in comfortable profile |
| Heart monitoring (`tfa_heart`: 10–15 min test) | 637 | 63.9 | 78.0 | +14.1 | Substantially easier in comfortable profile |
| Doctor observation (`tfa_observe`: 30–60 min behavioral test) | 635 | 64.6 | 76.9 | +12.3 | Substantially easier in comfortable profile |
| Video observation (`tfa_video`: 15–30 min eye-tracking movie test) | 639 | 60.0 | 76.7 | +16.7 | Largest positive separation among procedures |
| Blood sampling (`tfa_blood`: 10–15 min blood draw) | 631 | 61.5 | 60.7 | −0.8 | Converges: general comfort does not ease blood-draw concern |
| EEG (`tfa_eeg`: 1 hr brain test while baby is awake) | 639 | 57.0 | 55.4 | −1.6 | Converges: rated moderately difficult by both profiles |
| MRI (`tfa_mri`: 2–3 hr brain imaging while baby naps) | 640 | 56.4 | 50.7 | −5.7 | Converges/Reverses: lowest perceived ease in both profiles |

### Question 5: Family Background, Doctor Confidence, and Personal Values (Tables 6 & D1)

Exploratory multivariable regression models predict **percentage-point membership in the *More comfortable with screening* profile**. All background predictors are entered simultaneously (n = 617, adjusted for source REDCap project). Doctor confidence (n = 611) and each ipsatized Schwartz personal value item (n = 617, contrasting upper vs. lower quartile after subtracting each person's 10-item mean) are evaluated in separate background-adjusted models:

| Model and Predictor Comparison | Analytic n | Difference in More Comfortable Membership (Points) | Full-Refit 95% Uncertainty Range | Conditional FDR Adjusted q | Key Interpretation |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Background: Income $60,001–$100,000 vs. ≤ $60,000 | 617 | −18.5 | −29.8 to −6.6 | — | Middle-income families show higher concern than ≤ $60k |
| Background: Income > $100,000 vs. ≤ $60,000 | 617 | +11.3 | +0.01 to +24.5 | 0.0752 | Non-linear income pattern; range barely above zero |
| Background: Bachelor's degree or higher vs. below bachelor's | 617 | −3.8 | −15.2 to +7.7 | — | Inconclusive adjusted education difference |
| Background: Black vs. White, both non-Hispanic | 617 | +0.3 | −7.6 to +8.3 | — | Null profile gap; 91.9% vs. 86.6% probable/definite interest (42.2% vs. 57.5% definite) |
| Background: Hispanic/Latino vs. White non-Hispanic | 617 | +16.0 | +4.1 to +24.5 | — | Higher adjusted membership in comfortable profile |
| Background: Has an autistic child vs. no autistic child | 617 | −13.8 | −20.4 to −6.4 | — | Higher concern, yet 90.5% vs. 85.0% unadjusted screening interest |
| Background: Child ≤ 12 months vs. only older children | 617 | +0.8 | −9.8 to +10.0 | — | Inconclusive household child-age effect |
| Scenario Trust: Doctor confidence 100 vs. 75/100 (`tfa_trusting`) | 611 | +13.4 | +8.3 to +20.3 | — | Strong modifiable correlate of screening comfort |
| Personal Value: Universalism (`q4`, equal treatment & opportunity) | 617 | +8.3 | +4.2 to +13.1 | 0.001 | Strong positive association with screening comfort |
| Personal Value: Benevolence (`q3`, helping people around oneself) | 617 | +6.5 | +1.8 to +10.7 | 0.008 | Positive association with screening comfort |
| Personal Value: Conformity (`q1`, respect for elders & obedience) | 617 | +6.4 | +2.8 to +11.5 | 0.008 | Positive association with screening comfort |
| Personal Value: Self-Direction (`q5`, curiosity & understanding) | 617 | +3.3 | −2.0 to +8.0 | 0.205 | Inconclusive |
| Personal Value: Security (`q10`, organization & cleanliness) | 617 | +2.6 | −1.9 to +6.8 | 0.271 | Inconclusive |
| Personal Value: Hedonism (`q7`, seeking fun & pleasure) | 617 | −1.8 | −6.0 to +1.8 | 0.376 | Inconclusive |
| Personal Value: Achievement (`q8`, success & impressing others) | 617 | −2.1 | −5.9 to +2.8 | 0.370 | Inconclusive |
| Personal Value: Tradition (`q2`, religious belief & observance) | 617 | −3.3 | −6.2 to +0.6 | 0.134 | Inconclusive |
| Personal Value: Stimulation (`q6`, risk-taking & adventure) | 617 | −6.4 | −10.9 to −1.5 | 0.008 | Associated with Support with more concern |
| Personal Value: Power (`q9`, being in charge & directing others) | 617 | −10.0 | −13.9 to −5.5 | < .001 | Associated with Support with more concern |

### Question 6: Early Help and Support Valuation by Screening Intention (N = 664)

**Survey Question (`tfa_intervene`):** *"How important is early intervention (early help and support) for babies and children?"* (*Very important*, *Somewhat important*, *Not very important*, *Not important at all*)

| Screening Intention Group (`tfa_free_screen`) | Total n | Rated Early Support Somewhat or Very Important (n) | Percentage (%) | 95% Wilson Range |
| :--- | :---: | :---: | :---: | :---: |
| Definitely yes / Probably | 584 | 568 | 97.3% | 95.6% to 98.3% |
| I'm not sure / Probably not / Definitely no | 80 | 71 | 88.8% | 80.0% to 94.0% |
| All Verified Respondents | 664 | 639 | 96.2% | 94.5% to 97.4% |

**Key Finding:** Even among the 80 parents who were unsure or reluctant to complete infant autism screening at 4 months, **88.8% (71/80)** still valued early help and support as somewhat or very important.

### Question 7: Additional Screening Design Preferences (N = 664, Table 8)

| Screening Design Topic and Variable | Observed n | Verified Results |
| :--- | :---: | :--- |
| When to screen (`tfa_test_today` & `tfa_test_future`) | 662; 122 | Do it now (4 months): 299 (45.2%); at birth or 1 month: 226 (34.1% — combined 79.3% at ≤ 4 months); wait until future: 122 (18.4%); do not want test: 15 (2.3%). Among the 122 eligible respondents who would wait (excluding 39 out-of-branch answers), 2 years of age was most common: 30 (24.6%). |
| Required accuracy (`tfa_screen_accuracy`) | 664 | 90–97% accuracy: 247 (37.2%); 98–100% accuracy: 149 (22.4%) — totaling 59.6% requiring ≥ 90% accuracy. Only 4 (0.6%) would not do this kind of test at all. |
| Predicting help needs (`tfa_future` × `tfa_overall_help`) | 664; 344 | Very sure / exact help forecast: 344 (51.8%); somewhat sure / rough idea: 242 (36.4%). Crucially, of the 344 wanting exact help forecasts, 314 (91.3%) still rated a detection-only test as very or somewhat helpful. |
| Belief in hypothetical results (`tfa_believe_positive`, `tfa_believe_negative`) | 663; 656 | Both positive (98% chance of autism) and negative (< 2% chance) scenarios had median = 3 (IQR 2 to 4) on a 1 (very much) to 7 (not at all) scale. |
| Regret 5 years after incorrect results (`tfa_regret_pos`, `tfa_regret`) | 664 each | Initially positive (false positive): median = 5 (IQR 4 to 6); initially negative (false negative): median = 6 (IQR 4 to 6) on a 1 (yes, a lot) to 7 (no, not at all) scale (higher = less regret). |
| Plans after a positive result (`tfa_plans`, multi-select) | 664 | Look up therapies: 463 (69.7%); connect with local autism community: 398 (59.9%); enroll in therapy right away: 351 (52.9%). |
| Who should be offered screening (`tfa_test_choice`) | 664 | Choice for all parents: 345 (52.0%); required for all: 213 (32.1%); choice for some (high-risk): 87 (13.1%); test should not exist: 19 (2.9%). |

## 6. Alignment with R21 Proposal Aims and Methodological Boundaries

- **What This Analysis Establishes for Aim 1 (Infant Biomarker Screening Acceptability):** Quantifies strong hypothetical screening interest (88.0% probable/definite) in a verified sample (N = 664) more than triple the original quantitative target, demonstrates that emotional discomfort and practical visit concerns coexist with high perceived usefulness and ethical support, separates non-invasive procedure ease from invasive/prolonged procedure burden, and identifies family autism experience, income, clinician trust, and prosocial/conformity values as key correlates of attitude profile membership.
- **What This Analysis Provides for Aim 2 (Prediagnostic Intervention):** Demonstrates that 96.2% of all caregivers—and 88.8% of screening-hesitant caregivers—value early help and support, and documents intended family actions following a positive result (69.7% look up therapies, 59.9% connect locally, 52.9% enroll immediately).
- **Explicit Limits on Interpretation:**
  1. **Volunteer Recruitment Mix:** Global Online (`PID 4581`) contributed 76.2% of verified responses and 81.2% of respondents held at least a bachelor's degree; statistical verification cannot eliminate volunteer recruitment bias.
  2. **Working Summary vs. Discrete Taxon:** Purely statistical information criteria (such as BIC) favor more than two Gaussian components to fit mild skewness, whereas silhouette separation and interpretability favor k = 2. The two profiles represent an actionable working summary of an overlapping continuum rather than rigid parent types.
  3. **Survey vs. Proposal Age Cutoffs & Qualitative Triangulation:** The survey's child-age indicator contrasts households with any child ≤ 12 months (17.2%) against only children > 12 months, rather than the R21 proposal's exact < 15 months vs. > 3 years stratification, and qualitative interview findings (N = 40) have not yet been integrated with these survey models.
  4. **Unanswered Clinical Questions:** Direct measures of prediagnostic clinical-trial enrollment willingness, intervention targets, dose, duration, delivery setting, and real-world reactions to receiving biomarker disclosures require dedicated Aim 2 investigation.

## 7. Repository and Codebase File Architecture Reference

| File or Script | Role in the Cluster Analysis Project |
| :--- | :--- |
| `Cluster Analysis Report.docx` | Final stakeholder-facing report (revised Oct 29, 2026) containing Tables 1–8, Figures 1–3, and Appendices A–D. |
| `caregiver_cluster_simple_metrics.ipynb` | Interactive notebook presenting the simplified 6-score stakeholder metrics, visual summaries, and descriptive comparisons. |
| `caregiver_report_verification.ipynb` | Verification notebook replaying method comparisons, cross-tabulations, and provenance checks against the October 28, 2026 snapshot. |
| `config.yaml` & `cluster-refinements.md` | Configuration parameters (`seed: 20261022`, M = 20, B = 100, domain item mappings) and documentation of methodological refinements. |
| `caregiver_stakeholder_core.py` | Core implementation of 0–100 item rescaling, reversals, minimum-item rules, M = 20 MICE imputation, standardization, and 2-component tied-covariance GMM clustering. |
| `caregiver_stakeholder_views.py` | Generates publication figures (Figure 1 domain profile bars, Figure 2 binned PCA overlap plot, Figure 3 procedure ease plot). |
| `stakeholder_cluster_extensions.py` | Implements B = 100 full-preprocessing bootstrap stability, K-Means/Ward comparisons, source-project reweighting, Rubin's rules pooling, and multivariable background/trust/values models. |
| `report_live_analysis.py` & `report_verify_final_inputs.py` | End-to-end execution and audit scripts binding the live REDCap snapshot (`20261028T141415608974Z`) to the final report tables and figures. |
| `caregiver_analysis_pipeline.py` & `valid_data_clusters.py` | Earlier Phase 2 pipeline implementing deterministic screening rules R1–R10, PU anomaly detection, and initial 10-domain clustering explorations. |
