Results archive - Dissertation 230249686

Title: Integrating Construction Operational Data using Software Engineering Techniques
Author: Gustas Juska

This folder contains the data, output files, charts, and Excel workbooks that back up the results in Chapter 4 of the dissertation.


Folders

data/synthetic
The generated dataset used for the main evaluation: 15 sites, 70 workers, 8 months. Built with a fixed random seed (42) so it can be regenerated identically by running scripts/generate_data.py from the code.

data/anonymised
The second dataset used in 4.5. Three sites, 90 workers, around two months of timesheets. Patterns are based on the author's industry experience but no real company data is included.

outputs
The output files behind each results section.

charts
The PNG figures used in Chapter 4 (300 DPI).

Baselines
The two Excel workbooks used in the evaluation.


What goes with what

4.1 Gold reference accuracy
- Baselines/Evaluation_Gold_Reference.xlsx: 18 hand-calculated data points across SITE-006, SITE-010, and SITE-013. Each row shows the manual lookup of pay rate, charge rate, overtime multiplier, and allowance for a specific worker on a specific date, with the cost, revenue, and margin worked through.
- charts/figure_4_1_gold_reference.png

4.2 Latency
- outputs/latency_raw.csv: raw response times per endpoint, 100 requests each.
- outputs/latency_summary.csv: p50, p95, p99, and max per endpoint.
- outputs/benchmark_results.md: latency benchmark tables (pre and post anonymised load) with the p95 <= 150ms target check.
- charts/figure_4_2_latency.png

4.3 Fault injection
- outputs/benchmark_results.md: the "Fault Injection (8 fault types)" section lists each fault, whether it was caught, and which check fired.

4.4 Spreadsheet baseline
- Baselines/Spreadsheet_Baseline.xlsx: 690-formula Excel workbook using VLOOKUP across pay rates, charge rates, overtime rules, and allowances. Two scenarios are recorded: rate unchanged at £21.89 (matched gold within 0.005pp), and rate overwritten to £22.44 (£27.23 cost error across SITE-013, November 10-14).
- charts/figure_4_3_spreadsheet_error.png

4.5 Anonymised dataset
- data/anonymised/: the CSV inputs.
- outputs/all_sites_summary.json: per-site daily margin summary across the combined dataset, including the three anonymised sites.
- outputs/site_a002_margins.json: per-day margin breakdown for SITE-A002 (the consistently negative-margin site).
- outputs/benchmark_results.md: the "Anonymised Site Margins" section summarising average, min, and max margin per anonymised site.
- charts/figure_4_4_anonymised_sites.png
- charts/figure_4_5_site_a002_decomposition.png: cost decomposition for 18 February showing how the non-billable allowances drive the negative margin on SITE-A002.


Reproducing the results

The synthetic dataset is built from a fixed seed so the same data comes out every time. To regenerate from source:

    python scripts/generate_data.py
    python scripts/run_etl.py
    python scripts/benchmark_latency.py
    python scripts/fault_injection.py

A reference-date parameter is provided so the freshness check behaves consistently no matter when the evaluation is rerun.


Ethics

This research was reviewed and approved through York St John University's research ethics process in December 2025 and classed as low risk. All data in this folder is either synthetic or structurally anonymised. No real client names, worker names, or commercial rates are included.
