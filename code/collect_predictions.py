"""
Collect every prediction of the 24 rules (paper: "Predictions, precision, and retention").

A query asks: to whom does this subject do this, on this day? For each rule and each query, TLogic's own
code finds the candidates in the full history before the query day. Each candidate is one prediction.
Each rule is used on its own: candidates are not scored or ranked.

For each prediction, we record:
    correct                  1 if the candidate is a recorded answer, else 0
    evidence_age             days from the first body fact of the most recent grounding to the query day
    days_since_last_seen     days since the predicted fact last occurred (empty if it never did)

A window w keeps the predictions with evidence_age <= w, so no window is applied here.
The selection days (128-261) and the later days (262-313) are saved in separate files, so that windows can be
chosen without opening the later days. The test days are never used as queries.

Usage:
    python code/collect_predictions.py <TLogic folder>
Input:
    results/rules.csv
Output:
    predictions/selection_days.csv.gz
    predictions/later_days.csv.gz
"""


from bisect import bisect_left
from collections import defaultdict
from pathlib import Path

import csv
import gzip
import re
import sys


PERIODS = {"selection_days": (128, 261), "later_days": (262, 313)}        # first and last day of each period
COLUMNS = ["rule", "day", "subject", "candidate", "correct", "evidence_age", "days_since_last_seen"]
PROJECT = Path(__file__).resolve().parent.parent
ATOM = re.compile(r"(\S+)\(X\d,X\d,T\d\)")


def read_rules(relation_ids):
    """
    Read the 24 rules and write them in the form that TLogic's code expects.
    """
    rules = []

    with open(PROJECT / "results" / "rules.csv", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            head, first, second = ATOM.findall(row["rule_as_written_by_tlogic"])
            rules.append({
                "id": row["id"],
                "head": relation_ids[head],
                "tlogic_rule": {"body_rels": [relation_ids[first], relation_ids[second]], "var_constraints": []},
            })
    
    return rules


def find_candidates(rule, subject, facts_by_relation, tlogic):
    """
    Return {candidate: day of the first body fact of its most recent grounding}.
    """
    matches = tlogic.match_body_relations(rule, facts_by_relation, subject)
    
    if any(len(match) == 0 for match in matches):
        return {}
    
    groundings = tlogic.get_walks(rule, matches)
    
    if groundings.empty:
        return {}
    
    return groundings.groupby("entity_2")["timestamp_0"].max().to_dict()


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    
    tlogic_folder = Path(sys.argv[1])
    sys.path.insert(0, str(tlogic_folder / "mycode"))

    from grapher import Grapher
    import rule_application as tlogic

    data = Grapher(str(tlogic_folder / "data" / "icews14") + "/")
    rules = read_rules(data.relation2id)
    head_relations = {rule["head"] for rule in rules}

    # The recorded answers of each query, and the days on which each fact occurred
    answers = defaultdict(set)
    days_of_fact = defaultdict(set)
    
    for facts in (data.train_idx, data.valid_idx):
        for subject, relation, obj, day in facts.tolist():
            if relation in head_relations:
                answers[day, relation, subject].add(obj)
                days_of_fact[subject, relation, obj].add(day)
    
    days_of_fact = {fact: sorted(days) for fact, days in days_of_fact.items()}


    def predictions_of(query):
        """
        Yield one row for each candidate that a rule proposes for this query.
        """
        day, relation, subject = query

        for rule in rules:
            if rule["head"] != relation:
                continue
            
            candidates = find_candidates(rule["tlogic_rule"], subject, facts_by_relation, tlogic)
            
            for candidate, first_fact_day in candidates.items():
                earlier_days = days_of_fact.get((subject, relation, candidate), [])
                position = bisect_left(earlier_days, day)
                
                yield [
                    rule["id"], day, data.id2entity[subject], data.id2entity[candidate],
                    int(candidate in answers[query]),
                    day - int(first_fact_day),
                    day - earlier_days[position - 1] if position > 0 else "",
                ]


    (PROJECT / "predictions").mkdir(exist_ok=True)

    for period, (first_day, last_day) in PERIODS.items():
        print(f"{period}: days {first_day} to {last_day}", flush=True)
        predicted = correct = 0
        
        with gzip.open(PROJECT / "predictions" / f"{period}.csv.gz", "wt", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(COLUMNS)
            current_day = None
           
            for query in sorted(query for query in answers if first_day <= query[0] <= last_day):
                if query[0] != current_day:
                    current_day = query[0]
                    facts_by_relation = tlogic.get_window_edges(data.all_idx, current_day, None, 0)  # 0: full history
                
                for row in predictions_of(query):
                    writer.writerow(row)
                    predicted += 1
                    correct += row[COLUMNS.index("correct")]
        
        print(f"  {predicted:,} predictions, {correct:,} correct", flush=True)


if __name__ == "__main__":
    main()
