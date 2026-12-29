"""
RQ1: How much of a window's precision gain remains among predictions with similar recurrence?

For each of the 24 rules and each window, we calculate (equation numbers as in the paper):
    precision and retention                     Eq. 2
    composition and within-group change         Eqs. 3 and 4 (Kitagawa's decomposition)
    bootstrap lower bounds                      selection days only

The later days are used only to check whether a within-group change stays positive.

Usage:
    python code/assess_windows.py
Input:
    results/rules.csv
    predictions/selection_days.csv.gz
    predictions/later_days.csv.gz
Output:
    results/windows.csv                         one row per rule, period, and window
"""


from pathlib import Path

import numpy as np
import pandas as pd


WINDOWS = [1, 2, 4, 8, 16, 32, 64, 128, np.inf]          # in days, infinity is the full history
FIRST_DAY = {"selection_days": 128, "later_days": 262}
GROUPS = 4                                               # last seen 1-7, 8-30, or more than 30 days ago, or never
WEEKS = 20                                               # days 128-261, the last week is incomplete
DRAWS = 20_000
ALPHA = 0.05 / 8                                         # Bonferroni correction for the eight finite windows
SEED = 0
PROJECT = Path(__file__).resolve().parent.parent


def read_predictions(period):
    """
    Read the predictions of one period and add the week and the recurrence group of each prediction.
    """
    predictions = pd.read_csv(PROJECT / "predictions" / f"{period}.csv.gz")
    last_seen = predictions["days_since_last_seen"]
    predictions["group"] = np.select([last_seen <= 7, last_seen <= 30, last_seen > 30], [0, 1, 2], default=3)
    predictions["week"] = (predictions["day"] - FIRST_DAY[period]) // 7
    
    return predictions


def count(predictions, window):
    """
    Count the kept predictions, and the correct ones among them, per week and recurrence group.
    """
    kept = predictions[predictions["evidence_age"] <= window]
    shape = (WEEKS, GROUPS)
    cells = kept["week"] * GROUPS + kept["group"]
    n = np.bincount(cells, minlength=WEEKS * GROUPS).reshape(shape)
    c = np.bincount(cells, weights=kept["correct"], minlength=WEEKS * GROUPS).reshape(shape)
    
    return n, c


def decompose(n, c, n_all, c_all):
    """
    Split the change in precision into composition and within-group change (Eq. 4).

    n and c count the predictions kept by the window, and n_all and c_all those with the full history.
    The last axis is the recurrence group, so the function works for one count and for all draws at once.
    """
    share = n / n.sum(-1, keepdims=True)
    share_all = n_all / n_all.sum(-1, keepdims=True)
    precision_all = np.where(n_all > 0, c_all / np.maximum(n_all, 1), 0)
    precision = np.where(n > 0, c / np.maximum(n, 1), precision_all)                # an emptied group keeps its precision
    composition = ((precision + precision_all) / 2 * (share - share_all)).sum(-1)
    within_group = ((share + share_all) / 2 * (precision - precision_all)).sum(-1)

    return composition, within_group


def lower_bounds(n, c, n_all, c_all, draws):
    """
    Bootstrap lower bounds. draws[i, j] is how often draw i picks week j.
    """
    n, c, n_all, c_all = draws @ n, draws @ c, draws @ n_all, draws @ c_all
    bounds = {}
    
    if (n.sum(1) > 0).all():                            # otherwise precision is undefined in some draw
        composition, within_group = decompose(n, c, n_all, c_all)
        bounds["precision_change_lower_bound"] = np.quantile(composition + within_group, ALPHA)
        bounds["within_group_lower_bound"] = np.quantile(within_group, ALPHA)
    
    if (c_all.sum(1) > 0).all():                        # otherwise retention is undefined in some draw
        bounds["retention_lower_bound"] = np.quantile(c.sum(1) / c_all.sum(1), ALPHA)
    
    return bounds


def assess(predictions, draws=None):
    """
    Assess every window for one rule. Lower bounds are calculated only if draws are given.
    """
    n_all, c_all = count(predictions, np.inf)
    rows = []
    
    for window in WINDOWS:
        n, c = count(predictions, window)
        row = {"window": "all" if window == np.inf else window, "predictions": n.sum(), "correct": int(c.sum())}
        
        if n.sum() > 0:
            row["precision"] = c.sum() / n.sum()
        
        row["retention"] = c.sum() / c_all.sum()
        
        if window != np.inf and n.sum() > 0:
            row["precision_change"] = c.sum() / n.sum() - c_all.sum() / n_all.sum()
            row["composition_change"], row["within_group_change"] = decompose(
                n.sum(0), c.sum(0), n_all.sum(0), c_all.sum(0))
            
            if draws is not None:
                row.update(lower_bounds(n, c, n_all, c_all, draws))
        
        rows.append(row)
    
    return rows


def assess_all_rules(seed=SEED):
    """
    Assess the 24 rules in both periods.
    """
    rules = pd.read_csv(PROJECT / "results" / "rules.csv")
    generator = np.random.default_rng(seed)
    draws = {relation: generator.multinomial(WEEKS, np.full(WEEKS, 1 / WEEKS), size=DRAWS)
             for relation in rules["head_relation"].unique()}               # shared by the rules of a head relation
    rows = []
    
    for period in FIRST_DAY:
        predictions = dict(list(read_predictions(period).groupby("rule")))
        for rule, relation in zip(rules["id"], rules["head_relation"]):
            for row in assess(predictions[rule], draws[relation] if period == "selection_days" else None):
                rows.append({"rule": rule, "period": period, **row})
    
    return pd.DataFrame(rows)


def print_answer(windows):
    """
    Print the RQ1 numbers.
    """
    finite = windows[windows["window"] != "all"]
    pairs = finite[finite["period"] == "selection_days"]
    later = finite[finite["period"] == "later_days"].set_index(["rule", "window"])["within_group_change"]
    pairs = pairs.join(later.rename("later_change"), on=["rule", "window"])

    gains = pairs[pairs["precision_change"] > 0]
    within_share = gains["within_group_change"] / gains["precision_change"]
    mostly_composition = gains["composition_change"] / gains["precision_change"] > 0.5
    positive = gains[gains["within_group_change"] > 0]
    reliable = positive[positive["within_group_lower_bound"] > 0]
    unreliable = positive[(positive["within_group_lower_bound"] <= 0) & positive["later_change"].notna()]

    print("RQ1: How much of a window's precision gain remains among predictions with similar recurrence?")
    print(f"  rule-window pairs                                   {len(pairs)}")
    print(f"  the window raised precision                         {len(gains)}")
    print(f"    more than half of the gain from composition       {mostly_composition.sum()}")
    print(f"    median share of the gain within groups            {within_share.median():.0%}")
    print(f"    positive within-group change                      {len(positive)}")
    print(f"      reliable (lower bound above 0)                  {len(reliable)}")
    print("On the later days, the within-group change stayed positive for")
    print(f"  reliable pairs                                      {(reliable['later_change'] > 0).sum()}"
          f" of {len(reliable)}")
    print(f"  unreliable pairs                                    {(unreliable['later_change'] > 0).sum()}"
          f" of {len(unreliable)}")
    print(f"  not comparable (no bound or no later predictions)   {len(positive) - len(reliable) - len(unreliable)}")


def main():
    windows = assess_all_rules()
    windows.to_csv(PROJECT / "results" / "windows.csv", index=False, float_format="%.6g")
    
    print_answer(windows)


if __name__ == "__main__":
    main()
