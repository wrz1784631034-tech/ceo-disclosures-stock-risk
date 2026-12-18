# Stock Returns and Risk Around Public Reports of CEOs’ Romantic Relationships

Intermediate Econometrics | Manuscript and companion materials v50

**Search period** January 2005 through November 2026. The 14 eligible disclosures at 13 firms with US-listed securities run from March 7, 2005 through September 9, 2024. LYG represents the US-traded Lloyds ADR.

Download [RP_replication_v50.zip](RP_replication_v50.zip) for the same files as this revision. Notebook suffixes such as v29 and v30 identify analysis stages. They are kept stable for cross-references.

## Scope of verification

This is a partial replication package. The 13 CSVs contain reported table values. Arithmetic checks cannot independently establish that the estimates follow from the original observations. Vendor records and the original execution state are absent. The reconstructed event study uses seed 20261218. The historical placebo probabilities are retained as reported.

## Specification checks

After installing the requirements, run `python check_methods.py` from this directory. It uses simulated observations only. It checks the split statistic against direct OLS, recalculates bootstrap probabilities, compares the variance recursion against a scalar implementation, and checks zero-lag covariance against HC1.

* Equation (3) uses supW, twice the maximum F statistic for two restrictions. The maximizing split and bootstrap tail count are invariant to the positive factor.
* Equation (4) uses v = mean(e²), pre-event target v exp(u), post-event target v exp(u+d), and standard deviation ratio exp(d/2). The notebook calls the lagged variance coefficient g. Each fit starts from (a,g) = (0.06,0.90) and (0.15,0.55).
* Table 8 uses HC1 at lag zero and Newey–West HAC at lags five and ten. The numerical entries are unchanged from the earlier release.

## Check the reported results

From the project root run `python verify.py` with Python 3.11 or later. This checks the 13 CSV tables, arithmetic, sample sizes, and notebook source without a WRDS connection. It does not re-estimate the models.

Tables 01–03 cover search periods, screening, and trading dates. Table 04 contains two panels, event groups and ARMA orders. Tables 05–08 cover returns and structural stability. Tables 09–11 cover variance diagnostics and model comparisons. Table 12 reports three-day cumulative abnormal returns. Table 13 reports indexed prices and daily standard deviations. CSVs retain printed rounding. Percent signs indicate percentages. Missing fits reduce some denominators. The eight price paths and eight extended histories are different subsets.

## Re-estimation with authorized inputs

Use an isolated Python environment and install with `python -m pip install -r requirements.txt`. Run original WRDS scripts in a private working directory outside this repository. Keep exports, credentials, notebook outputs and account paths private.

1. For the historical RavenPack screen use programs/RP_history_06.py and RP_five_year_review_02.py. Read the module headers before running. RP_WRDS_batch and RP_triage_01 are earlier stages. Manual review and public-source verification are represented by the study's Table 3. The screening register and provider headlines are not included.
2. Review RP_CRSP_v24 in WRDS. Its verification step expects a prior extraction. For a fresh run inspect the optional extraction cell and RUN_NEW flag first. Review historical security matches before proceeding. Replace RP_CRSP_private_YYYYMMDD_HHMMSS in the notebooks with your actual private folder. RP_CRSP_v23 and analysis v26–27 are archived predecessors.
3. Run RP_analysis_v28 for preliminary diagnostics, then RP_checks_v29 for ARMA, break scans and GARCH comparisons. Point RP_matched_v30 to the actual checks29 output directory before running it. Use the v29 candidate list and the assigned trading sessions in Table 3. The original filenames for Amazon and Norfolk Southern use their calendar anchors.
4. Run `python programs/event_study.py PATH_TO_PRIVATE_CSV_FOLDER` to compute group estimates and Holm tests. The reconstructed script uses the paper's equations and a new fixed seed. It expects one file per event with dt, ret, market and valid, with decimal returns. Its 50,000-draw probabilities may differ from the original. The original exploratory volatility timing routine and complete private execution state are unavailable here.
5. For Table 13 and Figures 6–7 place the authorized version 22 RP_daily_250.csv in private/ and run `python programs/price_panels.py`. It expects 501 chronological rows per ticker with date, ticker and adj_close. It writes LaTeX chart fragments to private/chart_panels.tex and prints the rows.

The package contains aggregate results and event dates. It excludes CRSP extracts, RavenPack stories, daily price files, private review notes and personal identifiers. Access to vendor data must be arranged separately. The published estimates are observational associations. Inclusion records a public report and does not verify an allegation.
