import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="MEPS 2023 with svy")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # MEPS 2023 with svy

    Health care expenditures from the 2023 Medical Expenditure Panel Survey public-use files:
    merge the person and event files, declare the design, estimate with Taylor linearization,
    and check the results against AHRQ's published figures.
    """)


@app.cell
def _():
    import altair as alt
    import marimo as mo
    import polars as pl
    import svy
    import svy_io

    MEPS = mo.notebook_dir().parent / "data" / "meps"
    SVY_COLOR = "#0d9488"
    PUBLISHED_COLOR = "#1e293b"
    return MEPS, PUBLISHED_COLOR, SVY_COLOR, alt, mo, pl, svy, svy_io


@app.cell(hide_code=True)
def _(MEPS, mo, svy):
    _files = [MEPS / f"{name}.dta" for name in ["h251", *(f"h248{c}" for c in "abcdefgh")]]
    _missing = [path.name for path in _files if not path.exists()]
    mo.callout(
        mo.md(
            f"svy {svy.__version__}. Missing: {', '.join(_missing)}. Run `uv run get_data.py` from the repository folder."
            if _missing
            else f"svy {svy.__version__}. All {len(_files)} MEPS files found."
        ),
        kind="danger" if _missing else "success",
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

    A person file (HC-251) and eight event files (HC-248A to H), merged here with Polars.
    """)


@app.cell
def _(MEPS, svy_io):
    fyc, labels = svy_io.read_stata(MEPS / "h251.dta")
    fyc = fyc.select(
        "DUPERSID",
        "VARSTR",
        "VARPSU",
        "PERWT23F",
        "AGELAST",
        "SEX",
        "RACETHX",
        "INSCOV23",
        "POVCAT23",
        "TOTEXP23",
    )
    fyc.shape
    return fyc, labels


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Eight event files (HC-248A to H), one row per event. Stack their expenditures.
    """)


@app.cell
def _(MEPS, pl, svy_io):
    EVENT_FILES = {  # file: (event type, expenditure column)
        "h248a": ("rx", "RXXP23X"),
        "h248b": ("dental", "DVXP23X"),
        "h248c": ("other_med", "OMXP23X"),
        "h248d": ("inpatient", "IPXP23X"),
        "h248e": ("er", "ERXP23X"),
        "h248f": ("outpatient", "OPXP23X"),
        "h248g": ("office", "OBXP23X"),
        "h248h": ("home_health", "HHXP23X"),
    }
    EVENTS = [event for event, _ in EVENT_FILES.values()]

    events = pl.concat([
        svy_io.read_stata(MEPS / f"{file}.dta")[0]  # (frame, metadata)
        .select("DUPERSID", event=pl.lit(event), exp=pl.col(xp))
        for file, (event, xp) in EVENT_FILES.items()
    ])

    events.group_by("event").agg(n=pl.len(), min_exp=pl.col("exp").min()).sort("event")
    return EVENTS, events


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Home health codes inapplicable payments as `-1`: a code, not a dollar amount. Drop those rows,
    then make one row per person and event type; persons with no events get zero.
    """)


@app.cell
def _(EVENTS, events, fyc, pl):
    person_exp = events.filter(pl.col("exp") >= 0).pivot(
        on="event",
        index="DUPERSID",
        values="exp",
        aggregate_function="sum",
    )
    meps = fyc.join(person_exp, on="DUPERSID", how="left").with_columns(
        pl.col(EVENTS).fill_null(0)
    )
    meps.shape
    return (meps,)


@app.cell
def _(EVENTS, meps, mo, pl):
    _gap = meps.select((pl.sum_horizontal(EVENTS) - pl.col("TOTEXP23")).abs().max()).item()
    mo.callout(mo.md(f"The event files add up to the person file's total: largest gap per person ${_gap:.2f}."), kind="success")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Declare the design once, in the producer's terms: MEPS ships strata (`VARSTR`) and PSUs (`VARPSU`).
    """)


@app.cell
def _(svy):
    meps_design = svy.Design(stratum="VARSTR", psu="VARPSU", wgt="PERWT23F")
    return (meps_design,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 2. Wrangle through the sample

    Bind the data to the design, then derive variables through `sample.wrangling`: the design follows the data.
    """)


@app.cell
def _(labels, meps, meps_design, svy):
    _sample = svy.Sample(data=meps, design=meps_design)
    _sample.meta.import_labels(labels)
    meps_sample = (
        _sample.wrangling.mutate({"any_exp": svy.col("TOTEXP23") > 0})
        .wrangling.categorize(
            "AGELAST",
            bins=[0, 18, 65, 120],
            labels=["0-17", "18-64", "65+"],
            right=False,
            into="age_grp",
        )
        .wrangling.recode("SEX", {"Male": [1], "Female": [2]}, into="sex")
        .wrangling.recode(
            "RACETHX",
            {
                "Hispanic": [1],
                "White": [2],
                "Black": [3],
                "Asian": [4],
                "Other or multiple": [5],
            },
            into="race_eth",
        )
        .wrangling.recode(
            "INSCOV23",
            {"Any private": [1], "Public only": [2], "Uninsured": [3]},
            into="insurance",
        )
        .wrangling.recode(
            "POVCAT23",
            {
                "Poor": [1],
                "Near poor": [2],
                "Low income": [3],
                "Middle income": [4],
                "High income": [5],
            },
            into="income",
        )
    )
    print(meps_sample)
    return (meps_sample,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Why `right=False`: `categorize` defaults to `right=True`, like pandas `cut`, which closes intervals on the right
    and puts an 18-year-old in "0-17".
    """)


@app.cell
def _(meps, meps_design, pl, svy):
    for _right in [True, False]:
        _grp = (
            svy.Sample(data=meps, design=meps_design)
            .wrangling.categorize("AGELAST", bins=[0, 18, 65, 120], labels=["0-17", "18-64", "65+"], right=_right, into="age_grp")
            .data.filter(pl.col("AGELAST") == 18)["age_grp"].unique().to_list()
        )
        print(f"right={_right}: age 18 falls in {_grp}")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3. Estimate: Taylor linearization, single-PSU strata

    National totals by event type, against AHRQ's published 2023 summary tables
    ([MEPS-HC Data Tools, Use, Expenditures, and Population](https://datatools.ahrq.gov/meps-hc?tab=use-expenditures-and-population&dash=12): Total expenditures, grouped by event type, $ millions).
    """)


@app.cell
def _(EVENTS, meps_sample, pl):
    totals = pl.concat([est.to_polars() for est in meps_sample.estimation.total(y=EVENTS)])
    return (totals,)


@app.cell(hide_code=True)
def _():
    AHRQ_TOTALS = {  # event: (total, se), $ millions
        "office": (631_228, 22_957),
        "rx": (569_277, 26_475),
        "inpatient": (556_274, 31_788),
        "outpatient": (285_337, 16_668),
        "dental": (151_252, 6_594),
        "other_med": (111_493, 4_657),
        "home_health": (111_060, 8_882),
        "er": (88_795, 6_171),
    }
    return (AHRQ_TOTALS,)


@app.cell(hide_code=True)
def _(AHRQ_TOTALS, mo, pl, totals):
    _table = (
        totals.select(
            event="y_var",
            svy=(pl.col("est") / 1e6).round(0).cast(pl.Int64),
            ahrq=pl.col("y_var").replace_strict({k: v[0] for k, v in AHRQ_TOTALS.items()}),
            svy_se=(pl.col("se") / 1e6).round(0).cast(pl.Int64),
            ahrq_se=pl.col("y_var").replace_strict({k: v[1] for k, v in AHRQ_TOTALS.items()}),
        )
        .with_columns(difference=pl.col("svy") - pl.col("ahrq"))
        .select("event", "svy", "ahrq", "difference", "svy_se", "ahrq_se")
        .sort("svy", descending=True)
    )
    mo.vstack([
        mo.ui.table(_table, selection=None, pagination=False, show_column_summaries=False, format_mapping={c: "{:,}".format for c in ["svy", "ahrq", "svy_se", "ahrq_se"]}),
        mo.md("Standard errors agree exactly. AHRQ sums the person file's totals, rounded per person; summing the events moves a total by at most $5 million."),
    ])


@app.cell(hide_code=True)
def _(AHRQ_TOTALS, PUBLISHED_COLOR, SVY_COLOR, alt, pl, totals):
    _plot = totals.select(
        event="y_var",
        svy=pl.col("est") / 1e9,
        lci=pl.col("lci") / 1e9,
        uci=pl.col("uci") / 1e9,
        ahrq=pl.col("y_var").replace_strict({k: v[0] / 1e3 for k, v in AHRQ_TOTALS.items()}),
    )
    _y = alt.Y("event:N", sort="-x", title=None)
    _chart = (
        alt.Chart(_plot).mark_bar(color=SVY_COLOR, opacity=0.25).encode(y=_y, x=alt.X("svy:Q", title="Total expenditure, $ billions"))
        + alt.Chart(_plot).mark_rule(color=SVY_COLOR, strokeWidth=2).encode(y=_y, x="lci:Q", x2="uci:Q")
        + alt.Chart(_plot).mark_tick(color=PUBLISHED_COLOR, thickness=3, size=22).encode(y=_y, x="ahrq:Q")
    ).properties(width=560, height=280, title="svy: bar and 95% CI. AHRQ: tick.")
    _chart


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Mean expense per person, the share with any expense, and the mean among persons with an expense by age.
    `where=` keeps the full design; filtering the rows would not. Published values from the same AHRQ tables.
    """)


@app.cell
def _(meps_sample, svy):
    meps_mean = meps_sample.estimation.mean(y="TOTEXP23")
    meps_share = meps_sample.estimation.prop(y="any_exp")
    meps_by_age = meps_sample.estimation.mean(y="TOTEXP23", by="age_grp", where=svy.col("any_exp"))
    print(meps_by_age)
    return meps_by_age, meps_mean, meps_share


@app.cell(hide_code=True)
def _(compare, meps_by_age, meps_mean, meps_share, pl):
    _mean = meps_mean.to_polars().row(0, named=True)
    _share = meps_share.to_polars().filter(pl.col("any_exp").cast(pl.String) == "true").row(0, named=True)
    _age = {row["age_grp"]: row for row in meps_by_age.to_polars().iter_rows(named=True)}
    compare([
        ("Mean expense per person ($)", _mean["est"], _mean["se"], "7,487", "173.4"),
        ("Persons with any expense (%)", 100 * _share["est"], 100 * _share["se"], "85.6", "0.5"),
        ("Mean among those with expense, 0-17 ($)", _age["0-17"]["est"], _age["0-17"]["se"], "3,418", "207.8"),
        ("Mean among those with expense, 18-64 ($)", _age["18-64"]["est"], _age["18-64"]["se"], "8,147", "260.8"),
        ("Mean among those with expense, 65+ ($)", _age["65+"]["est"], _age["65+"]["se"], "16,000", "517.8"),
    ])


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Any domain is one argument away. Pick one:
    """)


@app.cell(hide_code=True)
def _(mo):
    domain = mo.ui.dropdown(
        {
            "Age group": "age_grp",
            "Sex": "sex",
            "Race and ethnicity": "race_eth",
            "Insurance coverage": "insurance",
            "Family income": "income",
        },
        value="Age group",
        label="Mean expense among persons with an expense, by",
    )
    domain
    return (domain,)


@app.cell
def _(domain, meps_sample, svy):
    by_domain = meps_sample.estimation.mean(y="TOTEXP23", by=domain.value, where=svy.col("any_exp"))
    return (by_domain,)


@app.cell(hide_code=True)
def _(SVY_COLOR, alt, by_domain, domain, meps_sample, mo, pl):
    _df = by_domain.to_polars()
    # Recoded levels are strings and sort alphabetically; plot them in the file's code order.
    _code = {"age_grp": "AGELAST", "sex": "SEX", "race_eth": "RACETHX", "insurance": "INSCOV23", "income": "POVCAT23"}[domain.value]
    _order = meps_sample.data.group_by(domain.value).agg(pl.col(_code).min()).drop_nulls(domain.value).sort(_code)[domain.value].to_list()
    _y = alt.Y(f"{domain.value}:N", sort=_order, title=None)
    _chart = (
        alt.Chart(_df).mark_rule(color=SVY_COLOR, strokeWidth=2).encode(y=_y, x=alt.X("lci:Q", title="Mean expense, $ (95% CI)"), x2="uci:Q")
        + alt.Chart(_df).mark_point(color=SVY_COLOR, filled=True, size=90).encode(y=_y, x="est:Q")
    ).properties(width=420, height=40 * _df.height)
    mo.hstack([mo.plain_text(str(by_domain)), _chart], justify="start", gap=2)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Medians work the same way.
    """)


@app.cell
def _(meps_sample, svy):
    print(meps_sample.estimation.median(y="TOTEXP23", by="age_grp", where=svy.col("any_exp")))


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Strata with one PSU

    No MEPS stratum has a single PSU, but domains do: among the uninsured, many strata have rows of a race group in one PSU only.
    By default svy, like R, uses the usual domain variance; `domains="apply"` handles those strata with the design's singleton rule.
    """)


@app.cell
def _(meps_sample, pl, svy):
    _uninsured = svy.col("insurance") == "Uninsured"
    print(meps_sample.domain_singletons(by="race_eth", where=_uninsured).height, "strata with one PSU in a domain")

    _ses = []
    for _rule in ["standard", "center", "scale"]:
        _smp = meps_sample if _rule == "standard" else meps_sample.update_design(singleton=svy.Singleton(_rule, domains="apply"))
        _est = _smp.estimation.mean(y="TOTEXP23", by="race_eth", where=_uninsured).to_polars()
        _ses.append(_est.select("race_eth", "n", pl.col("se").alias(_rule)))
    _ses[0].join(_ses[1].drop("n"), on="race_eth").join(_ses[2].drop("n"), on="race_eth").sort("race_eth")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 4. Tables, tests, and models

    Insurance coverage by age group, as column percentages, with the Rao-Scott test of independence.
    """)


@app.cell
def _(meps_sample):
    print(meps_sample.categorical.tabulate(row="insurance", col="age_grp", units="percent", share_of="col"))


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Mean expense by sex: a design-based two-sample t-test, on the design degrees of freedom.
    """)


@app.cell
def _(meps_sample):
    print(meps_sample.categorical.ttest(y="TOTEXP23", group="sex"))


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    A design-based logistic regression for having any expense. Age in years enters as a plain column name; `svy.Cat` marks a categorical term, with the first level as the reference.
    Then average marginal effects of insurance coverage, on the probability scale.
    """)


@app.cell
def _(meps_sample, svy):
    model = meps_sample.glm.fit(
        y="any_exp",
        x=["AGELAST", svy.Cat("insurance"), svy.Cat("sex")],
        family="binomial",
    )
    print(model)
    print(model.margins(variables=["insurance"]))


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Same table, test statistic and coefficients in R's `survey` (`svychisq`, `svyttest`, `svyglm` with `quasibinomial`), to five decimals.
    """)


if __name__ == "__main__":
    app.run()
