import marimo

__generated_with = "0.26.0"
app = marimo.App(
    width="medium",
    app_title="PIAAC 2023 with svy",
    css_file="custom.css",
)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # PIAAC 2023 with svy

    Literacy, numeracy and adaptive problem solving from the U.S. public-use file of the Survey of Adult Skills 2023:

    - **read** the file and **declare** the design with Fay's BRR replicate weights,
    - **estimate** with replication,
    - **combine** the ten plausible values with Rubin's rules: name them once with `declare()`, and
    - **check** the results against the figures NCES publishes.

    *Documentation: [svy](https://svylab.com/docs/svy/), starting with its [quick tour](https://svylab.com/docs/svy/tutorials/sample_quicktour.html); [marimo](https://docs.marimo.io) for the notebook itself; [PIAAC at NCES](https://nces.ed.gov/surveys/piaac/) for the survey.*
    """)


@app.cell
def _():
    import os

    import marimo as mo
    import polars as pl

    import svy

    # marimo's output is not a terminal; this keeps the colors in svy's printed results
    os.environ["FORCE_COLOR"] = "1"

    # Set the path to the PIAAC data file
    PIAAC = mo.notebook_dir().parent / "data" / "piaac" / "prgusap2.csv"
    return PIAAC, mo, pl, svy


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    The check below confirms that the U.S. public-use file, [`prgusap2.csv`](https://webfs.oecd.org/piaac/cy2-puf-data/CSV/), is present in the PIAAC folder.
    It has **one row per adult**, with:

    - the **full-sample weight** `SPFWT0` and the **replicate weights** `SPFWT1` to `SPFWT80`: only the first **44** are real replicates, the rest repeat `SPFWT0`,
    - the **variance method** the file documents: `VEMETHOD`, `VEFAYFAC`, `VENREPS`,
    - **ten plausible values** per domain: `PVLIT1` to `PVLIT10` (literacy), `PVNUM1` to `PVNUM10` (numeracy), `PVAPS1` to `PVAPS10` (adaptive problem solving),
    - background variables such as gender (`GENDER_R`) and age group (`AGEG10LFS`).

    *If the file is missing, run `uv run get_data.py` from the repository folder.*
    """)


@app.cell(hide_code=True)
def _(PIAAC, mo, svy):
    mo.callout(
        mo.md(
            f"svy {svy.__version__}. PIAAC file found."
            if PIAAC.exists()
            else f"svy {svy.__version__}. Missing: {PIAAC.name}. Run `uv run get_data.py` from the repository folder."
        ),
        kind="success" if PIAAC.exists() else "danger",
    )


@app.cell(hide_code=True)
def _(mo, pl):
    def compare(rows):
        """Rows of (statistic, svy est, svy se, published est, published se), compared at the published precision."""

        def as_published(value, published):
            decimals = len(published.split(".")[1]) if "." in published else 0
            return f"{value:,.{decimals}f}"

        table = []
        for statistic, est, se, pub_est, pub_se in rows:
            svy_est = as_published(est, pub_est)
            svy_se = as_published(se, pub_se) if pub_se else f"{se:.1f}"
            same = svy_est == pub_est and (pub_se is None or svy_se == pub_se)
            table.append({
                "statistic": statistic,
                "svy": svy_est,
                "svy SE": svy_se,
                "published": pub_est,
                "published SE": pub_se or "not published",
                "match": "✓" if same else "✗",
            })
        return mo.ui.table(pl.DataFrame(table), selection=None, pagination=False, show_column_summaries=False)

    return (compare,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 1. The data and the design

    - **read** the file: `;`-separated, with SAS-style missing codes (`.`, `.n`, `.v`, ...),
    - **look up** the variance method the file documents,
    - **declare** the design: the full-sample weight and its replicate weights,
    - **bind** the data to the design and **recode** gender and age group.
    """)


@app.cell
def _(PIAAC, pl):
    # The file uses ; between fields, and SAS-style codes for missing values
    piaac = pl.read_csv(
        PIAAC,
        separator=";",
        null_values=[".", ".n", ".v", ".r", ".d", ".a", ".u"],
        infer_schema_length=10_000,  # read more rows before deciding each column's type
    )

    # One row per adult, and a few thousand columns
    piaac.shape
    return (piaac,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    The file names its own variance method: **Fay's BRR**, factor 0.3, **44 replicates**.
    """)


@app.cell
def _(piaac):
    # The same value on every row: the method, Fay's factor, and the number of replicates
    piaac.select("VEMETHOD", "VEFAYFAC", "VENREPS").unique()


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    **Declare the design once**, in the producer's terms: the full-sample weight `SPFWT0`, and its replicate weights described by `svy.BrrWgts`:

    - `prefix="SPFWT"`: the replicate weights are the columns `SPFWT1`, `SPFWT2`, ...,
    - `n_reps=44`: as `VENREPS` says,
    - `fay_coef=0.3`: Fay's factor, as `VEFAYFAC` says,
    - `variance_center="estimate"`: deviations are measured from the full-sample estimate, as PIAAC does.

    *svy docs: [Replicate weights](https://svylab.com/docs/svy/tutorials/weighting-replicates.html).*
    """)


@app.cell
def _(svy):
    piaac_design = svy.Design(
        wgt="SPFWT0",
        rep_wgts=svy.BrrWgts(prefix="SPFWT", n_reps=44, fay_coef=0.3, variance_center="estimate"),
    )

    print(piaac_design)
    return (piaac_design,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Bind the data to the design, then derive variables through `sample.wrangling`: *the design follows the data*.
    The block below:

    - **binds** the data to the design in a `Sample`,
    - **recodes** gender (`GENDER_R`) into `gender`: Men, Women,
    - **recodes** age group (`AGEG10LFS`) into `age_grp`: 16-24 to 55-65.
    """)


@app.cell
def _(piaac, piaac_design, svy):
    piaac_sample = (
        svy.Sample(data=piaac, design=piaac_design)
        .wrangling.recode("GENDER_R", {"Men": [1], "Women": [2]}, into="gender")
        .wrangling.recode(
            "AGEG10LFS",
            {"16-24": [1], "25-34": [2], "35-44": [3], "45-54": [4], "55-65": [5]},
            into="age_grp",
        )
    )
    print(piaac_sample)
    return (piaac_sample,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 2. Replicate weights and plausible values

    - **One plausible value** first, with replication,
    - then **all ten**, named once with `declare()` and combined with **Rubin's rules**,
    - and **what goes into the standard error**, one choice at a time.

    *svy docs: [Estimation](https://svylab.com/docs/svy/tutorials/estimation.html), [Imputation](https://svylab.com/docs/svy/tutorials/imputation.html).*
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Replication is **asked for explicitly** with `method="replication"`; without it, svy uses Taylor linearization.
    """)


@app.cell
def _(piaac_sample):
    # Mean literacy from the first plausible value, with the 44 replicate weights
    print(piaac_sample.estimation.mean(y="PVLIT1", method="replication"))


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    PIAAC gives each adult **ten plausible values** per domain, not one score. svy estimates with each, then combines them with **Rubin's rules**:

    - the estimate is the **average** of the ten, $\bar\theta$,
    - its variance $T$ adds the **sampling variance** $\bar U$, the average of the ten squared SEs,
      and the **imputation variance** $B$, the variance between the ten estimates, times (1 + 1/10):

    $$T = \bar U + \left(1 + \tfrac{1}{M}\right) B, \qquad \text{SE} = \sqrt{T}, \qquad M = 10$$

    `sample.imputation.declare()` names the ten columns once; `{}` stands for the number of the plausible value.
    It is experimental in svy 2026.3, and svy warns about it the first time.
    """)


@app.cell
def _(piaac_sample):
    # One name for the ten plausible values of each domain
    pv_sample = (
        piaac_sample
        .imputation.declare("literacy", y_imputed="PVLIT{}", method="plausible_values")
        .imputation.declare("numeracy", y_imputed="PVNUM{}", method="plausible_values")
        .imputation.declare("problem_solving", y_imputed="PVAPS{}", method="plausible_values")
    )
    return (pv_sample,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    `literacy` is now a variable like any other: svy estimates it once per plausible value and combines the ten.
    """)


@app.cell
def _(pv_sample):
    # Mean literacy from all ten plausible values
    print(pv_sample.estimation.mean("literacy", method="replication"))


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    **What goes into the standard error** of mean literacy. Change one choice at a time; NCES publishes 258 (SE 1.4).
    """)


@app.cell(hide_code=True)
def _(mo):
    method = mo.ui.radio(
        {"Replication (Fay BRR)": "replication", "Taylor, the default for this design": "taylor"},
        value="Replication (Fay BRR)",
        label="Variance method",
    )
    n_reps = mo.ui.radio(
        {"44, as the file documents": 44, "80, every SPFWT column": 80},
        value="44, as the file documents",
        label="Replicate weights declared",
    )
    n_pv = mo.ui.slider(1, 10, value=10, label="Plausible values combined", show_value=True)
    mo.hstack([method, n_reps, n_pv], justify="start", gap=3)
    return method, n_pv, n_reps


@app.cell
def _(method, n_pv, n_reps, piaac_sample, svy):
    # Declare all 80 SPFWT columns when asked
    lit_sample = (
        piaac_sample
        if n_reps.value == 44
        else piaac_sample.update_design(
            rep_wgts=svy.BrrWgts(prefix="SPFWT", n_reps=80, fay_coef=0.3, variance_center="estimate")
        )
    )

    # Mean literacy with the variance method and the number of plausible values picked above
    pv_cols = [f"PVLIT{i}" for i in range(1, n_pv.value + 1)]
    lit_per_pv = lit_sample.estimation.mean(pv_cols, method=method.value).to_polars()
    if n_pv.value == 1:  # declare() needs at least two columns
        lit = lit_per_pv.row(0, named=True)
    else:
        lit = (
            lit_sample.imputation.declare("literacy", y_imputed=pv_cols)
            .estimation.mean("literacy", method=method.value)
            .to_polars()
            .row(0, named=True)
        )
    return lit, lit_per_pv


@app.cell(hide_code=True)
def _(lit, lit_per_pv, mo):
    # The sampling part averages the squared SEs; the imputation part is the rest of the variance
    _sampling_var = (lit_per_pv["se"] ** 2).mean()
    _imputation_var = max(lit["se"] ** 2 - _sampling_var, 0)
    mo.hstack([
        mo.stat(f"{lit['est']:.1f}", label="Mean literacy", caption="NCES: 258"),
        mo.stat(f"{lit['se']:.2f}", label="Standard error", caption="NCES: 1.4"),
        mo.stat(f"{_sampling_var ** 0.5:.2f}", label="Sampling part", caption="averaged over plausible values"),
        mo.stat(f"{_imputation_var ** 0.5:.2f}", label="Imputation part", caption="between plausible values"),
    ], justify="start", gap=2)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    - **Taylor**, with no strata or PSUs in the design, treats the sample as simple random: the SE shrinks, and svy warns about it.
    - **All 80 columns** shrinks it by a quarter, because `SPFWT45` to `SPFWT80` repeat the full-sample weight.
    - **One plausible value** drops the imputation part.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3. Check against NCES

    Against NCES's [International Data Explorer](https://nces.ed.gov/surveys/piaac/ideuspiaac/):

    - the **average score** in each of the three domains,
    - **literacy by gender** and **by age group**,
    - the **share at Level 1 or below**: under 226 points, as one indicator per plausible value, declared the same way.
    """)


@app.cell
def _(pv_sample):
    # Mean score in each domain, in one call
    by_domain = pv_sample.estimation.mean(
        ["literacy", "numeracy", "problem_solving"], method="replication"
    )

    print(by_domain)
    return (by_domain,)


@app.cell
def _(pv_sample):
    # Literacy by gender
    lit_by_gender = pv_sample.estimation.mean("literacy", by="gender", method="replication")

    print(lit_by_gender)
    return (lit_by_gender,)


@app.cell
def _(pv_sample):
    # Literacy by age group
    lit_by_age = pv_sample.estimation.mean("literacy", by="age_grp", method="replication")

    print(lit_by_age)
    return (lit_by_age,)


@app.cell
def _(piaac_sample, pl, svy):
    # One indicator per plausible value, LITLOW1 to LITLOW10 and NUMLOW1 to NUMLOW10:
    # a score under 226 is Level 1 or below. The cast turns True/False into 1/0, so the mean is a share.
    low_sample = (
        piaac_sample
        .wrangling.mutate({f"LITLOW{i}": (svy.col(f"PVLIT{i}") < 226).cast(pl.Float64) for i in range(1, 11)})
        .wrangling.mutate({f"NUMLOW{i}": (svy.col(f"PVNUM{i}") < 226).cast(pl.Float64) for i in range(1, 11)})
        .imputation.declare("low_literacy", y_imputed="LITLOW{}", method="plausible_values")
        .imputation.declare("low_numeracy", y_imputed="NUMLOW{}", method="plausible_values")
    )

    low = low_sample.estimation.mean(["low_literacy", "low_numeracy"], method="replication")
    print(low)
    return (low,)


@app.cell(hide_code=True)
def _(by_domain, compare, lit_by_age, lit_by_gender, low):
    _domain = {row["y_var"]: row for row in by_domain.to_polars().iter_rows(named=True)}
    _gender = {row["gender"]: row for row in lit_by_gender.to_polars().iter_rows(named=True)}
    _age = {row["age_grp"]: row for row in lit_by_age.to_polars().iter_rows(named=True)}
    _low = {row["y_var"]: row for row in low.to_polars().iter_rows(named=True)}
    compare([
        ("Literacy, mean", _domain["literacy"]["est"], _domain["literacy"]["se"], "258", "1.4"),
        ("Numeracy, mean", _domain["numeracy"]["est"], _domain["numeracy"]["se"], "249", "1.6"),
        ("Adaptive problem solving, mean", _domain["problem_solving"]["est"], _domain["problem_solving"]["se"], "247", "1.4"),
        ("Literacy, Men", _gender["Men"]["est"], _gender["Men"]["se"], "257", "2.0"),
        ("Literacy, Women", _gender["Women"]["est"], _gender["Women"]["se"], "260", "1.7"),
        ("Literacy, age 16-24", _age["16-24"]["est"], _age["16-24"]["se"], "261", "2.7"),
        ("Literacy, age 25-34", _age["25-34"]["est"], _age["25-34"]["se"], "265", "2.8"),
        ("Literacy, age 35-44", _age["35-44"]["est"], _age["35-44"]["se"], "260", "3.1"),
        ("Literacy, age 45-54", _age["45-54"]["est"], _age["45-54"]["se"], "257", "3.2"),
        ("Literacy, age 55-65", _age["55-65"]["est"], _age["55-65"]["se"], "248", "2.4"),
        ("Literacy, Level 1 or below (%)", 100 * _low["low_literacy"]["est"], 100 * _low["low_literacy"]["se"], "28", None),
        ("Numeracy, Level 1 or below (%)", 100 * _low["low_numeracy"]["est"], 100 * _low["low_numeracy"]["se"], "34", None),
    ])


if __name__ == "__main__":
    app.run()
