"""
RQ2: Do windows selected on this basis hold up better on later queries than windows selected by overall precision?

    1. Select one window for each rule, using the selection days only (Eq. 5), with our selection and
       with the four alternatives (a)-(d) of the paper.
    2. Evaluate the selected windows on the later days (Table 1).
    3. Repeat both steps for other values of the minimum retention rho.
    4. Measure how the retention of a fixed 128-day window falls over time.

Usage:
    python code/select_windows.py
Input:
    results/windows.csv                      written by assess_windows.py
    results/rules.csv                        for step 4
    predictions/selection_days.csv.gz        for step 4
    predictions/later_days.csv.gz            for step 4
Output:
    results/selected_windows.csv             for rho = 0.5: the window that each selection chose for
                                             each rule, and its results on the later days
"""


from pathlib import Path

import pandas as pd


MIN_RETENTION = 0.5  # rho
OTHER_MIN_RETENTIONS = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
SELECTIONS = ["Unrestricted", "Shared", "Precision-based", "Total-gain bound", "Ours"]
PROJECT = Path(__file__).resolve().parent.parent


def most_precise(windows, allowed):
    """
    Return the most precise allowed window. The full history is always allowed; ties go to the longest window.
    """
    candidates = windows[allowed | (windows["window"] == "all")]
    best = candidates[candidates["precision"] == candidates["precision"].max()]

    return best["window"].iloc[-1]  # windows are listed from the shortest to the longest


def shared_window(selection_days, rho):
    """
    Alternative (b): the most precise window on the pooled predictions of all rules.
    """
    pooled = selection_days.groupby("window", sort=False)[["predictions", "correct"]].sum().reset_index()
    pooled["precision"] = pooled["correct"] / pooled["predictions"]
    all_correct = pooled.loc[pooled["window"] == "all", "correct"].item()
    
    return most_precise(pooled, pooled["correct"] / all_correct >= rho)


def select(selection_days, rho):
    """
    Select a window for each rule. Only the selection days are given to this function.
    """
    shared = shared_window(selection_days, rho)
    rows = []
    
    for rule, windows in selection_days.groupby("rule", sort=False):
        keeps_enough = windows["retention_lower_bound"] >= rho          # an undefined bound fails
        chosen = {
            "Unrestricted": "all",
            "Shared": shared,
            "Precision-based": most_precise(windows, keeps_enough),
            "Total-gain bound": most_precise(windows, keeps_enough & (windows["precision_change_lower_bound"] > 0)),
            "Ours": most_precise(windows, keeps_enough & (windows["within_group_lower_bound"] > 0)),
        }
        rows += [{"rule": rule, "selection": name, "window": chosen[name]} for name in SELECTIONS]
    
    return pd.DataFrame(rows)


def evaluate(selected, later_days, rho):
    """
    Add how each selected window performs on the later days.
    """
    columns = ["rule", "window", "predictions", "correct", "precision", "precision_change", "retention"]
    result = selected.merge(later_days[columns], on=["rule", "window"], how="left", validate="many_to_one")
    result["restricted"] = result["window"] != "all"
    result["precision_failure"] = result["restricted"] & ~(result["precision_change"] > 0)
    result["retention_failure"] = result["restricted"] & ~(result["retention"] >= rho)
    result["succeeded"] = result["restricted"] & ~result["precision_failure"] & ~result["retention_failure"]
    
    return result


def summarize(result):
    """
    Return one row per selection, as in Table 1.
    """
    table = result.groupby("selection", sort=False)[
        ["restricted", "succeeded", "retention_failure", "precision_failure", "predictions", "correct"]].sum()
    table["pooled_precision"] = table["correct"] / table["predictions"]                         # Eq. 6
    table["pooled_retention"] = table["correct"] / table.loc["Unrestricted", "correct"]         # Eq. 6
    
    return table


def print_table(table):
    print(f"RQ2: selected windows on the later days (rho = {MIN_RETENTION})")
    print(f"  {'':18}{'':>10}  {'':>10}  {'Failures':^22}  {'Pooled':^22}")
    print(f"  {'Selection':18}{'Restricted':>10}  {'Succeeded':>10}  {'Retention':>11}{'Precision':>11}"
          f"  {'Precision':>11}{'Retention':>11}")
    
    for name, row in table.iterrows():
        n = int(row["restricted"])
        succeeded = f"{int(row['succeeded'])} ({row['succeeded'] / n:.0%})" if n else "--"
        failures = [int(row["retention_failure"]), int(row["precision_failure"])] if n else ["--", "--"]
        print(f"  {name:18}{n:>10}  {succeeded:>10}  {failures[0]:>11}{failures[1]:>11}"
              f"  {row['pooled_precision']:>11.2%}{row['pooled_retention']:>11.1%}")


def print_other_retentions(selection_days, later_days):
    print("\nOther values of rho: succeeded / restricted")
    print(f"  {'rho':5}" + "".join(f"{name:>18}" for name in SELECTIONS[1:]))
    
    for rho in OTHER_MIN_RETENTIONS:
        table = summarize(evaluate(select(selection_days, rho), later_days, rho))
        cells = []
        
        for name in SELECTIONS[1:]:
            succeeded, restricted = int(table.loc[name, "succeeded"]), int(table.loc[name, "restricted"])
            share = f" ({succeeded / restricted:.0%})" if restricted else ""
            cells.append(f"{f'{succeeded}/{restricted}{share}':>18}")
        
        print(f"  {rho:<5}" + "".join(cells))


def print_retention_over_time():
    predictions = pd.concat(pd.read_csv(PROJECT / "predictions" / f"{period}.csv.gz",
                                        usecols=["rule", "day", "correct", "evidence_age"])
                            for period in ("selection_days", "later_days"))
    correct = predictions[predictions["correct"] == 1]
    rules = pd.read_csv(PROJECT / "results" / "rules.csv").set_index("id")["head_relation"]
    relation = correct["rule"].map(rules).rename("relation")
    days = pd.cut(correct["day"], [127, 194, 261, 313], labels=["128-194", "195-261", "262-313"])
    kept = (correct["evidence_age"] <= 128).groupby([relation, days], observed=True).mean().unstack()
    print("\nRetention of a fixed 128-day window, by query days")
    print(f"  {'':38}" + "".join(f"{label:>9}" for label in kept.columns))
    
    for name, row in kept.loc[rules.unique()].iterrows():
        print(f"  {name:38}" + "".join(f"{value:>9.0%}" for value in row))


def main():
    windows = pd.read_csv(PROJECT / "results" / "windows.csv", dtype={"window": str})
    selection_days = windows[windows["period"] == "selection_days"]
    later_days = windows[windows["period"] == "later_days"]

    result = evaluate(select(selection_days, MIN_RETENTION), later_days, MIN_RETENTION)
    result.to_csv(PROJECT / "results" / "selected_windows.csv", index=False)

    print_table(summarize(result))
    ours = result[result["selection"] == "Ours"]["window"].value_counts()
    print("\nWindows chosen by our selection")
    
    for window, rules in ours.items():
        print(f"  {'full history' if window == 'all' else window + ' days':14}{rules:>3} rules")
    
    print_other_retentions(selection_days, later_days)
    print_retention_over_time()


if __name__ == "__main__":
    main()
