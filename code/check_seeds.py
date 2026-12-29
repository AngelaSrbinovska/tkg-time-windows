"""
Does the selection depend on the random seed or on the number of bootstrap draws?

The bootstrap lower bounds are random, so another seed could give other bounds and other windows. We repeat the
selection (rho = 0.5) with 100 seeds, first with 20,000 draws as in the paper and then with fewer draws.
The rules, the predictions, and the evaluation on the later days stay the same.

Usage:
    python code/check_seeds.py
Input:
    results/rules.csv
    results/windows.csv                      written by assess_windows.py
    predictions/selection_days.csv.gz
Output:
    results/seeds.csv                        one row per number of draws, seed, and selection
"""


from assess_windows import PROJECT, WEEKS, WINDOWS, count, lower_bounds, read_predictions
from select_windows import MIN_RETENTION, evaluate, select, summarize

import numpy as np
import pandas as pd


SEEDS = range(100)
NUMBERS_OF_DRAWS = [20_000, 5_000, 1_000, 500]
COMPARED = ["Precision-based", "Total-gain bound", "Ours"]
BOUNDS = ["precision_change_lower_bound", "within_group_lower_bound", "retention_lower_bound"]


def bounds_for_seed(counts, relations, seed, number_of_draws):
    """
    Calculate the lower bounds of every rule and finite window with this seed, as in assess_windows.py.
    """
    generator = np.random.default_rng(seed)
    draws = {relation: generator.multinomial(WEEKS, np.full(WEEKS, 1 / WEEKS), size=number_of_draws)
             for relation in relations.unique()}  # shared by the rules of a head relation
    rows = []
    
    for rule, relation in relations.items():
        n_all, c_all = counts[rule][np.inf]

        for window in WINDOWS[:-1]:
            n, c = counts[rule][window]
            bounds = lower_bounds(n, c, n_all, c_all, draws[relation]) if n.sum() > 0 else {}
            rows.append({"rule": rule, "window": str(window), **bounds})
    
    return pd.DataFrame(rows)


def main():
    relations = pd.read_csv(PROJECT / "results" / "rules.csv").set_index("id")["head_relation"]
    windows = pd.read_csv(PROJECT / "results" / "windows.csv", dtype={"window": str})
    selection_days = windows[windows["period"] == "selection_days"].drop(columns=BOUNDS)
    later_days = windows[windows["period"] == "later_days"]
    counts = {rule: {window: count(predictions, window) for window in WINDOWS}
              for rule, predictions in read_predictions("selection_days").groupby("rule")}

    results, chosen = [], []
    
    for number_of_draws in NUMBERS_OF_DRAWS:
        for seed in SEEDS:
            if seed % 20 == 0:
                print(f"{number_of_draws:,} draws: seed {seed} of {len(SEEDS)}", flush=True)
            
            bounds = bounds_for_seed(counts, relations, seed, number_of_draws)
            selected = select(selection_days.merge(bounds, on=["rule", "window"], how="left"), MIN_RETENTION)
            table = summarize(evaluate(selected, later_days, MIN_RETENTION)).loc[COMPARED]
            results.append(table[["restricted", "succeeded"]].reset_index().assign(draws=number_of_draws, seed=seed))
            chosen.append(selected[selected["selection"] == "Ours"].assign(draws=number_of_draws))
    
    results = pd.concat(results)[["draws", "seed", "selection", "restricted", "succeeded"]]
    results.to_csv(PROJECT / "results" / "seeds.csv", index=False)
    chosen = pd.concat(chosen)
    results["share"] = results["succeeded"] / results["restricted"]
    
    for number_of_draws in NUMBERS_OF_DRAWS:
        print(f"\n{len(SEEDS)} seeds, {number_of_draws:,} draws")
        print(f"  {'Selection':18}{'Restricted':>12}{'Succeeded':>12}")
        
        for name, rows in results[results["draws"] == number_of_draws].groupby("selection", sort=False):
            restricted = f"{rows['restricted'].min()}-{rows['restricted'].max()}"
            share = f"{rows['share'].min():.0%}-{rows['share'].max():.0%}"
            print(f"  {name:18}{restricted:>12}{share:>12}")
        
        different = chosen[chosen["draws"] == number_of_draws].groupby("rule")["window"].nunique()
        print(f"  Ours: {(different > 1).sum()} of {len(different)} rules changed windows across seeds")


if __name__ == "__main__":
    main()
