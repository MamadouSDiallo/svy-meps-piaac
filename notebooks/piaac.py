import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="PIAAC 2023 with svy", css_file="custom.css")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # PIAAC 2023 with svy

    Literacy, numeracy and adaptive problem solving from the U.S. public-use file of the Survey of Adult Skills 2023:
    Fay's BRR replicate weights and ten plausible values per domain, checked against the figures NCES publishes.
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

    The U.S. public-use file: `;`-separated, with SAS-style missing codes (`.`, `.n`, `.v`, ...).
    """)


@app.cell
def _(PIAAC, pl):
    piaac = pl.read_csv(
        PIAAC,
        separator=";",
        null_values=[".", ".n", ".v", ".r", ".d", ".a", ".u"],
        infer_schema_length=10_000,
    )
    piaac.select("VEMETHOD", "VEFAYFAC", "VENREPS").unique()
    return (piaac,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    The file names its own variance method: Fay's BRR, factor 0.3, 44 replicates.
    Declare the design once, in the producer's terms: a full-sample weight and its replicate weights.
    """)


@app.cell
def _(svy):
    piaac_design = svy.Design(
        wgt="SPFWT0",
        rep_wgts=svy.BrrWgts(prefix="SPFWT", n_reps=44, fay_coef=0.3, variance_center="estimate"),
    )
    return (piaac_design,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Bind the data to the design, then derive variables through `sample.wrangling`: the design follows the data.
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

    One plausible value. Replication is asked for explicitly; the design's `variance_center="estimate"` centres replicates on the full-sample estimate, as PIAAC does.
    """)


@app.cell
def _(piaac_sample):
    print(piaac_sample.estimation.mean(y="PVLIT1", method="replication"))


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Ten plausible values per domain. `pv_mean` below estimates all ten in one call, then combines them with Rubin's rules:
    the sampling variance averaged over the ten, plus (1 + 1/10) times the variance between them. svy has no built-in combining yet.
    """)


@app.cell
def _(pl):
    def pv_mean(sample, prefix, by=None, n_pv=10, method="replication"):
        per_pv = sample.estimation.mean(
            y=[f"{prefix}{i}" for i in range(1, n_pv + 1)], by=by, method=method
        ).to_polars()
        keys = [by] if by else []
        return (
            per_pv.group_by(keys, maintain_order=True)
            .agg(
                est=pl.col("est").mean(),
                sampling_var=(pl.col("se") ** 2).mean(),
                imputation_var=pl.col("est").var(ddof=1).fill_null(0),
            )
            .with_columns(
                se=(
                    pl.col("sampling_var")
                    + (1 + 1 / n_pv) * pl.col("imputation_var")
                ).sqrt()
            )
        )

    return (pv_mean,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    What goes into the standard error of mean literacy. Change one choice at a time; NCES publishes 258 (SE 1.4).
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
def _(method, n_pv, n_reps, piaac_sample, pv_mean, svy):
    lit_sample = (
        piaac_sample if n_reps.value == 44
        else piaac_sample.update_design(rep_wgts=svy.BrrWgts(prefix="SPFWT", n_reps=80, fay_coef=0.3, variance_center="estimate"))
    )
    lit = pv_mean(lit_sample, "PVLIT", n_pv=n_pv.value, method=method.value).row(0, named=True)
    return (lit,)


@app.cell(hide_code=True)
def _(lit, mo, n_pv):
    _sampling_se = lit["sampling_var"] ** 0.5
    _imputation_se = ((1 + 1 / n_pv.value) * lit["imputation_var"]) ** 0.5
    mo.hstack([
        mo.stat(f"{lit['est']:.1f}", label="Mean literacy", caption="NCES: 258"),
        mo.stat(f"{lit['se']:.2f}", label="Standard error", caption="NCES: 1.4"),
        mo.stat(f"{_sampling_se:.2f}", label="Sampling part", caption="averaged over plausible values"),
        mo.stat(f"{_imputation_se:.2f}", label="Imputation part", caption="between plausible values"),
    ], justify="start", gap=2)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Taylor with no strata or PSUs treats the sample as simple random: the SE shrinks. Declaring all 80 columns shrinks it by
    a quarter, because `SPFWT45` to `SPFWT80` repeat the full-sample weight. One plausible value drops the imputation part.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Against NCES ([International Data Explorer](https://nces.ed.gov/surveys/piaac/ideuspiaac/)): averages by domain, literacy by gender and age,
    and the share at Level 1 or below (under 226 points; one indicator per plausible value, then the same combining).
    """)


@app.cell
def _(piaac_sample, pl, pv_mean, svy):
    piaac_low = piaac_sample.wrangling.mutate({
        f"{domain}LOW{i}": (svy.col(f"PV{domain}{i}") < 226).cast(pl.Float64)
        for domain in ["LIT", "NUM"]
        for i in range(1, 11)
    })

    by_domain_pv = {name: pv_mean(piaac_sample, f"PV{d}").row(0, named=True) for d, name in [("LIT", "Literacy"), ("NUM", "Numeracy"), ("APS", "Adaptive problem solving")]}
    lit_by_gender = pv_mean(piaac_sample, "PVLIT", by="gender")
    lit_by_age = pv_mean(piaac_sample, "PVLIT", by="age_grp")
    low = {d: pv_mean(piaac_low, f"{d}LOW").row(0, named=True) for d in ["LIT", "NUM"]}
    return by_domain_pv, lit_by_age, lit_by_gender, low


@app.cell(hide_code=True)
def _(by_domain_pv, compare, lit_by_age, lit_by_gender, low):
    _gender = {row["gender"]: row for row in lit_by_gender.iter_rows(named=True)}
    _age = {row["age_grp"]: row for row in lit_by_age.iter_rows(named=True)}
    compare([
        *((f"{name}, mean", by_domain_pv[name]["est"], by_domain_pv[name]["se"], est, se) for name, est, se in [
            ("Literacy", "258", "1.4"), ("Numeracy", "249", "1.6"), ("Adaptive problem solving", "247", "1.4"),
        ]),
        *((f"Literacy, {g}", _gender[g]["est"], _gender[g]["se"], est, se) for g, est, se in [
            ("Men", "257", "2.0"), ("Women", "260", "1.7"),
        ]),
        *((f"Literacy, age {a}", _age[a]["est"], _age[a]["se"], est, se) for a, est, se in [
            ("16-24", "261", "2.7"), ("25-34", "265", "2.8"), ("35-44", "260", "3.1"), ("45-54", "257", "3.2"), ("55-65", "248", "2.4"),
        ]),
        ("Literacy, Level 1 or below (%)", 100 * low["LIT"]["est"], 100 * low["LIT"]["se"], "28", None),
        ("Numeracy, Level 1 or below (%)", 100 * low["NUM"]["est"], 100 * low["NUM"]["se"], "34", None),
    ])


if __name__ == "__main__":
    app.run()
