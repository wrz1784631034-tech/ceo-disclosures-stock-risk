# CEO Relationship Disclosures, Stock Returns, and Risk

Intermediate Econometrics | 2005–2026 | Replication materials, revision 47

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
