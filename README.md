# MEPS and PIAAC with svy

Two worked examples of design-based survey analysis in Python with [svy](https://svylab.com/docs/svy), on public-use files, each checked against the figures the data producer publishes:

- `notebooks/meps.py`: Medical Expenditure Panel Survey 2023. Merge the person and event files, declare strata and PSUs, estimate totals, means, shares and medians with Taylor linearization, handle strata with one PSU in a domain, then tables with the Rao-Scott test, a t-test and a logistic regression. Checked against AHRQ.
- `notebooks/piaac.py`: Survey of Adult Skills (PIAAC) 2023, U.S. file. Fay's BRR replicate weights and ten plausible values combined with Rubin's rules. Checked against NCES.

The notebooks are [marimo](https://marimo.io) notebooks, stored as plain Python. They are reactive: change a dropdown or a slider and the cells that depend on it rerun.

## Setup

1. Install uv, which also installs Python. No administrator rights are needed.

   Windows (PowerShell):

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   macOS or Linux:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   Then close the terminal and open a new one.

2. Get this repository and go to its folder:

   ```bash
   git clone https://github.com/MamadouSDiallo/svy-meps-piaac.git
   cd svy-meps-piaac
   ```

3. Install the packages at the versions in `uv.lock` (Python 3.13, svy 2026.0, Polars, marimo):

   ```bash
   uv sync
   ```

4. Download the data into `data/`: about 50 MB, 215 MB once the MEPS files are unzipped:

   ```bash
   uv run get_data.py
   ```

   Files already downloaded are skipped, so the script is safe to run again after an interruption.

5. Open a notebook. It opens in your browser and runs itself; the check near the top says whether its data files were found.

   ```bash
   uv run marimo edit notebooks/meps.py
   ```

   ```bash
   uv run marimo edit notebooks/piaac.py
   ```

## Data

`get_data.py` downloads these files from their producers; they are not stored in this repository.

- MEPS 2023, Agency for Healthcare Research and Quality: HC-251 (full-year consolidated) and HC-248A to H (event files), Stata format, into `data/meps/`. <https://meps.ahrq.gov/mepsweb/data_stats/download_data_files.jsp>. Use is subject to the MEPS data use agreement on that site.
- PIAAC 2023, OECD Survey of Adult Skills, U.S. public-use file `prgusap2.csv`, into `data/piaac/`. <https://webfs.oecd.org/piaac/cy2-puf-data/>
