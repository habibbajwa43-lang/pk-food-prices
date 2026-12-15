# PBS SPI Reports, weeks ending 12-11-2026 to 10-12-2026

**What this is.** The price table ("Page 2") of the five *SPI Report (Excel)* files that PBS published
after our first download, read on 16-12-2026 from the Weekly SPI archive
(https://www.pbs.gov.pk/price-statistics/, tab "Weekly Sensitive Price Index (SPI)"):
`3.-SPI-Report-12.11.2026.xlsx`, `…19.11.2026`, `…26.11.2026`, `…03.12.2026`, `…10.12.2026`
(all under `https://www.pbs.gov.pk/wp-content/uploads/2020/07/`).

**How.** As for `data/raw/pbs_report_extract/`: the PBS site does not allow downloads from the project's
code environment, so the files were opened in a normal web browser and the "Page 2" sheet was read there
with SheetJS. For every item row we kept the item name, unit and the three prices (this week, previous
week, same week a year earlier) and the three dates. They are stored as a plain CSV,
`new_reports_nov_dec_2026.csv` (one row per report × role × item; prices in Rs).

**Checks.**
1. The sum of all prices (in paisa) per report equals the sum computed in the browser:
   12-11: 11,060,870; 19-11: 11,053,857; 26-11: 10,996,012; 03-12: 10,961,941; 10-12: 10,975,299.
2. Each report has 51 items.
3. The 255 item-weeks that overlap data we already had (the "previous week" column of the 12-11 report
   and the "same week last year" columns) all agree with our earlier prices to the paisa.
4. The 12-11 report labels gas as "Gas Charges upto 3.3719 MMBTU"; `src/parse_reports.py` merges it
   with "Gas Charges for Q1" (CLEANING.md entry 7).
