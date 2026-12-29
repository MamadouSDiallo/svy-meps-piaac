# MEPS and PIAAC with svy

Two worked examples of design-based survey analysis in Python with [svy](https://svylab.com/docs/svy), on public-use files, each checked against the figures the data producer publishes:

**`notebooks/meps.py`**: Medical Expenditure Panel Survey 2023, checked against AHRQ's published tables.

- **merge** the person file and the eight event files with Polars,
- **declare** the design: strata, PSUs and the person weight,
- **wrangle** through the sample: recode and group variables, with the design following the data,
- **estimate** totals, means, shares and medians with Taylor linearization, for any domain,
- handle **strata with one PSU** inside a domain,
- **tables, tests and models**: the Rao-Scott test, a design-based t-test, and a logistic regression with its average marginal effects, checked against R's `survey`.

**`notebooks/piaac.py`**: Survey of Adult Skills (PIAAC) 2023, U.S. public-use file, checked against NCES.

- **declare** the design with Fay's BRR replicate weights, as the file documents them,
- **estimate** with replication,
- **combine** the ten plausible values with Rubin's rules, by naming them once with `declare()`,
- see **what goes into the standard error**: the variance method, the replicates declared, the plausible values combined,
- **check** the means by domain, gender and age group, and the share at Level 1 or below.

The notebooks are [marimo](https://marimo.io) notebooks, stored as plain Python. They are reactive: change a dropdown or a slider and the cells that depend on it rerun.
Each step is its own cell showing its result, and a table puts svy's results next to the published figures.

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

3. Install the packages at the versions in `uv.lock` (Python 3.14, svy 2026.3 with its `report` extra for formatted results, Polars, Altair, marimo):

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
