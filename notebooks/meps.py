import marimo

__generated_with = "0.26.0"
app = marimo.App(
    width="medium",
    app_title="MEPS 2023 with svy",
    css_file="custom.css",
)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # MEPS 2023 with svy

    Health care expenditures from the 2023 Medical Expenditure Panel Survey public-use files:
    - **merge** the person and event files,
    - **declare** the design,
    - **estimate** with Taylor linearization, and
    - **check** the results against AHRQ's published figures.

    *Documentation: [svy](https://svylab.com/docs/svy/), starting with its [quick tour](https://svylab.com/docs/svy/tutorials/sample_quicktour.html); [marimo](https://docs.marimo.io) for the notebook itself.*
    """)


@app.cell
def _():
    import os

    import altair as alt
    import marimo as mo
    import polars as pl
    import svy_io

    import svy

    # marimo's output is not a terminal; this keeps the colors in svy's printed results
    os.environ["FORCE_COLOR"] = "1"

    # Set the folder with the MEPS data
    MEPS = mo.notebook_dir().parent / "data" / "meps"

    # Set the chart colors: svy estimates in teal, AHRQ's published figures in dark gray
    SVY_COLOR = "#0d9488"
    PUBLISHED_COLOR = "#1e293b"
    return MEPS, PUBLISHED_COLOR, SVY_COLOR, alt, mo, pl, svy, svy_io


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    The check below confirms that the 9 expected datasets are present in the MEPS folder:

    - [`h251`](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files_detail.jsp?cboPufNumber=HC-251): **full-year consolidated** file, one row per person:
        - demographics,
        - the **design variables** (`VARSTR`, `VARPSU`, `PERWT23F`) and
        - **total expenditure** (`TOTEXP23`)
    - [`h248a`](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files_detail.jsp?cboPufNumber=HC-248A): prescribed medicines
    - [`h248b`](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files_detail.jsp?cboPufNumber=HC-248B): dental visits
    - [`h248c`](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files_detail.jsp?cboPufNumber=HC-248C): other medical expenses
    - [`h248d`](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files_detail.jsp?cboPufNumber=HC-248D): hospital inpatient stays
    - [`h248e`](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files_detail.jsp?cboPufNumber=HC-248E): emergency room visits
    - [`h248f`](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files_detail.jsp?cboPufNumber=HC-248F): outpatient visits
    - [`h248g`](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files_detail.jsp?cboPufNumber=HC-248G): office-based visits
    - [`h248h`](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files_detail.jsp?cboPufNumber=HC-248H): home health

    Each file name links to its documentation and codebook on the MEPS site.

    The eight event files have **one row per event**.

    *If a file is missing, run `uv run get_data.py` from the repository folder.*
    """)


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

    The person file (HC-251) and the eight event files (HC-248A to H) are merged here using Polars:

    - **read** the person file and keep the columns used in this notebook,
    - **read** the eight event files and **stack** their expenditures,
    - **sum** each person's expenditures by event type, and **add** them to the person file,
    - **declare** the design.
    """)


@app.cell
def _(MEPS, svy_io):
    # Read the person file: svy_io.read_stata returns the data and the variable labels
    persons_all, labels = svy_io.read_stata(MEPS / "h251.dta")

    # One row per person, and over a thousand columns
    persons_all.shape
    return persons_all, labels


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Keep only the columns used in this notebook.
    """)


@app.cell
def _(persons_all):
    persons = persons_all.select(
        "DUPERSID",  # person identifier
        "VARSTR",    # variance stratum
        "VARPSU",    # variance PSU, within the stratum
        "PERWT23F",  # person weight
        "AGELAST",   # age in years
        "SEX",       # 1 male, 2 female
        "RACETHX",   # race and ethnicity, 5 categories
        "INSCOV23",  # insurance coverage: 1 any private, 2 public only, 3 uninsured
        "POVCAT23",  # family income relative to the poverty line, 5 categories
        "TOTEXP23",  # total health care expenditure in 2023, dollars
    )

    persons.head()
    return (persons,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Eight event files (HC-248A to H), **one row per event**. Stack their expenditures.
    """)


@app.cell
def _(MEPS, pl, svy_io):
    # For each event file: the event type it holds, and its expenditure column
    EVENT_FILES = {
        "h248a": ("rx", "RXXP23X"),
        "h248b": ("dental", "DVXP23X"),
        "h248c": ("other_med", "OMXP23X"),
        "h248d": ("inpatient", "IPXP23X"),
        "h248e": ("er", "ERXP23X"),
        "h248f": ("outpatient", "OPXP23X"),
        "h248g": ("office", "OBXP23X"),
        "h248h": ("home_health", "HHXP23X"),
    }

    # The eight event types, used below as column names
    EVENTS = [event for event, _ in EVENT_FILES.values()]

    # From each file, keep the person id, the event type and the expenditure.
    # Names starting with _ stay local to this cell in marimo.
    _pieces = []
    for _file, (_event, _col) in EVENT_FILES.items():
        _data, _labels = svy_io.read_stata(MEPS / f"{_file}.dta")
        _pieces.append(_data.select("DUPERSID", event=pl.lit(_event), exp=pl.col(_col)))

    # Stack the eight files into one table
    events = pl.concat(_pieces)

    events
    return EVENTS, events


@app.cell
def _(events, pl):
    # Number of events and the smallest expenditure, by event type
    events.group_by("event").agg(n=pl.len(), min_exp=pl.col("exp").min()).sort(
        "event"
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Home health codes inapplicable payments as `-1`: **a code, not a dollar amount**.

    Drop those rows, then make one row per person and event type; persons with no events get zero.
    """)


@app.cell
def _(events, pl):
    # Keep real amounts only: -1 means "not applicable", not a payment
    events_paid = events.filter(pl.col("exp") >= 0)

    # Number of rows dropped
    events.height - events_paid.height
    return (events_paid,)


@app.cell
def _(events_paid):
    # One row per person, one column per event type: the sum of that person's expenditures
    per_person = events_paid.pivot(
        on="event",
        index="DUPERSID",
        values="exp",
        aggregate_function="sum",
    )

    per_person
    return (per_person,)


@app.cell
def _(EVENTS, per_person, persons, pl):
    # Add the event columns to the person file; persons with no events get 0
    meps = persons.join(
        other=per_person,
        on="DUPERSID",
        how="left",
    ).with_columns(pl.col(EVENTS).fill_null(0))

    meps
    return (meps,)


@app.cell
def _(EVENTS, meps, mo, pl):
    # Check: for each person, the event columns should add up to TOTEXP23,
    # within a few dollars because the person file rounds its totals
    _gap = meps.select(
        (pl.sum_horizontal(EVENTS) - pl.col("TOTEXP23")).abs().max()
    ).item()

    mo.callout(
        mo.md(
            f"Largest gap per person between the event files and the person file's total: ${_gap:.2f}."
        ),
        kind="success" if _gap < 5 else "warn",
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    **Declare the design once**, in the producer's terms: MEPS ships strata (`VARSTR`) and PSUs (`VARPSU`).

    AHRQ describes them in [Computing Standard Errors for MEPS Estimates](https://meps.ahrq.gov/mepsweb/survey_comp/standard_errors.jsp).
    """)


@app.cell
def _(svy):
    # Strata, PSUs within strata, and the person weight, by their column names
    meps_design = svy.Design(stratum="VARSTR", psu="VARPSU", wgt="PERWT23F")

    print(meps_design)
    return (meps_design,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 2. Wrangle through the sample

    Bind the data to the design, then derive variables through `sample.wrangling`: *the design follows the data*.
    The block below:

    - **binds** the data to the design in a `Sample`, and attaches the Stata variable labels,
    - **adds** `any_exp`: True when total expenditure is above zero,
    - **groups** age into `age_grp`: 0-17, 18-64, 65+,
    - **recodes** the coded variables into readable labels, each in a new column: `sex`, `race_eth`, `insurance`, `income`.

    *svy docs: [Wrangling](https://svylab.com/docs/svy/tutorials/wrangling.html).*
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
    **Why `right=False`:** `categorize` defaults to `right=True`, like pandas `cut`, which closes intervals on the right
    and puts an 18-year-old in "0-17".
    """)


@app.cell
def _(meps, meps_design, pl, svy):
    # Where does an 18-year-old fall with each setting?
    for _right in [True, False]:
        # Group the ages with this setting
        _cut = svy.Sample(data=meps, design=meps_design).wrangling.categorize(
            "AGELAST",
            bins=[0, 18, 65, 120],
            labels=["0-17", "18-64", "65+"],
            right=_right,
            into="age_grp",
        )

        # The group given to persons aged 18
        _age_18 = _cut.data.filter(pl.col("AGELAST") == 18)
        print(f"right={_right}: age 18 falls in {_age_18['age_grp'].unique().to_list()}")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3. Estimate: Taylor linearization, single-PSU strata

    - **National totals** by event type, against AHRQ's published 2023 summary tables
      ([MEPS-HC Data Tools, Use, Expenditures, and Population](https://datatools.ahrq.gov/meps-hc?tab=use-expenditures-and-population&dash=12): Total expenditures, grouped by event type, $ millions).
    - **Means and shares**, overall and within a domain.
    - **Any domain** from a dropdown, and **medians**.
    - **Strata with a single PSU** inside a domain.

    *svy docs: [Estimation](https://svylab.com/docs/svy/tutorials/estimation.html).*
    """)


@app.cell
def _(EVENTS, meps_sample):
    # One total per event type; Taylor linearization is the default for this design
    event_totals = meps_sample.estimation.total(y=EVENTS)

    # svy returns one result per variable: the first one, prescribed medicines
    print(event_totals[0])
    return (event_totals,)


@app.cell
def _(event_totals, pl):
    # Stack the eight results into one table
    totals = pl.concat([est.to_polars() for est in event_totals])

    totals.select("y_var", "est", "se", "lci", "uci")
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
    Three estimates, each checked below against the same AHRQ tables:

    - the **mean expense** per person,
    - the **share of persons** with any expense,
    - the **mean among persons with an expense**, by age group.
    """)


@app.cell
def _(meps_sample):
    # Mean expenditure per person, over all persons
    meps_mean = meps_sample.estimation.mean(y="TOTEXP23")

    print(meps_mean)
    return (meps_mean,)


@app.cell
def _(meps_sample):
    # Share of persons with any expense: a proportion for each value of any_exp
    meps_share = meps_sample.estimation.prop(y="any_exp")

    print(meps_share)
    return (meps_share,)


@app.cell
def _(meps_sample, svy):
    # Mean among persons with an expense, by age group.
    # where= keeps every row in the variance; filtering the rows first would not.
    meps_by_age = meps_sample.estimation.mean(
        y="TOTEXP23", by="age_grp", where=svy.col("any_exp")
    )

    print(meps_by_age)
    return (meps_by_age,)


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
    Any domain is **one argument away**. Pick one:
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
    # The same estimate as by age group; only by= changes, to the column picked above
    by_domain = meps_sample.estimation.mean(
        y="TOTEXP23", by=domain.value, where=svy.col("any_exp")
    )

    print(by_domain)
    return (by_domain,)


@app.cell(hide_code=True)
def _(SVY_COLOR, alt, by_domain, domain, meps_sample, pl):
    _df = by_domain.to_polars()
    # Recoded levels are strings and sort alphabetically; plot them in the file's code order.
    _code = {"age_grp": "AGELAST", "sex": "SEX", "race_eth": "RACETHX", "insurance": "INSCOV23", "income": "POVCAT23"}[domain.value]
    _order = meps_sample.data.group_by(domain.value).agg(pl.col(_code).min()).drop_nulls(domain.value).sort(_code)[domain.value].to_list()
    _y = alt.Y(f"{domain.value}:N", sort=_order, title=None)
    _chart = (
        alt.Chart(_df).mark_rule(color=SVY_COLOR, strokeWidth=2).encode(y=_y, x=alt.X("lci:Q", title="Mean expense, $ (95% CI)"), x2="uci:Q")
        + alt.Chart(_df).mark_point(color=SVY_COLOR, filled=True, size=90).encode(y=_y, x="est:Q")
    ).properties(width=420, height=40 * _df.height)
    _chart


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    **Medians** work the same way.
    """)


@app.cell
def _(meps_sample, svy):
    # Median expense among persons with an expense, by age group
    print(
        meps_sample.estimation.median(
            y="TOTEXP23", by="age_grp", where=svy.col("any_exp")
        )
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Strata with one PSU

    - No MEPS stratum has a single PSU, **but domains do**: among the uninsured, many strata have rows of a race group in one PSU only.
    - By default svy, like R, uses the **usual domain variance**.
    - `domains="apply"` handles those strata with the **design's singleton rule** instead.

    *svy docs: [Singleton PSUs](https://svylab.com/docs/svy/tutorials/singletons.html).*
    """)


@app.cell
def _(meps_sample, svy):
    # The domain: persons without insurance
    uninsured = svy.col("insurance") == "Uninsured"

    # Strata where a race group of the uninsured has rows in one PSU only
    singletons = meps_sample.domain_singletons(by="race_eth", where=uninsured)

    singletons
    return (uninsured,)


@app.cell
def _(meps_sample, pl, svy, uninsured):
    # The same sample three ways: standard is the default;
    # center and scale apply a singleton rule to the strata found above
    _samples = {
        "standard": meps_sample,
        "center": meps_sample.update_design(singleton=svy.Singleton("center", domains="apply")),
        "scale": meps_sample.update_design(singleton=svy.Singleton("scale", domains="apply")),
    }

    # Mean expense of the uninsured by race and ethnicity: keep the SE, named after the rule
    _ses = []
    for _rule, _smp in _samples.items():
        _est = _smp.estimation.mean(y="TOTEXP23", by="race_eth", where=uninsured).to_polars()
        _ses.append(_est.select("race_eth", "n", pl.col("se").alias(_rule)))

    # One row per race group, one column per rule
    _keys = ["race_eth", "n"]
    _ses[0].join(_ses[1], on=_keys).join(_ses[2], on=_keys).sort("race_eth")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 4. Tables, tests, and models

    - **Insurance coverage by age group**, as column percentages, with the Rao-Scott test of independence.
    - **Mean expense by sex**, with a design-based two-sample t-test.
    - **A logistic regression** for having any expense, and its average marginal effects.

    *svy docs: [Categorical data analysis](https://svylab.com/docs/svy/tutorials/categorical.html), [GLMs](https://svylab.com/docs/svy/tutorials/glm.html).*
    """)


@app.cell
def _(meps_sample):
    # Column percentages: each age group's coverage adds up to 100
    print(
        meps_sample.categorical.tabulate(
            row="insurance", col="age_grp", units="percent", share_of="col"
        )
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Mean expense by sex: a **design-based two-sample t-test**, on the design degrees of freedom.
    """)


@app.cell
def _(meps_sample):
    # Compares the two means; the degrees of freedom come from the design (PSUs minus strata)
    print(meps_sample.categorical.ttest(y="TOTEXP23", group="sex"))


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    A **design-based logistic regression** for having any expense:

    - age in years enters as a plain column name,
    - `svy.Cat` marks a categorical term, with the first level in alphabetical order as the reference: *Any private* and *Female*.
    """)


@app.cell
def _(meps_sample, svy):
    model = meps_sample.glm.fit(
        y="any_exp",
        x=["AGELAST", svy.Cat("insurance"), svy.Cat("sex")],
        family="binomial",  # logistic regression
    )

    print(model)
    return (model,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    **Average marginal effects** of insurance coverage: the change in the probability of any expense
    compared with private coverage, averaged over the sample.
    """)


@app.cell
def _(model):
    print(model.margins(variables=["insurance"]))


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    *Checked against R's [`survey`](https://r-survey.r-forge.r-project.org/survey/)* (`svychisq`, `svyttest`, `svyglm` with `quasibinomial`): the same table, test statistic and coefficients, **to five decimals**.

    More comparisons: [svy vs R's survey across 37 estimators](https://svylab.com/learn/notes/posts/svy-vs-r-comparison/).
    """)


if __name__ == "__main__":
    app.run()
