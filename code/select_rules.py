"""
Choose the 24 rules used in the paper (section Evaluation).

For each of four head relations:
    1. Take the rules with two body atoms that pass TLogic's filter.
    2. Keep those with at least 300 cases. A case is a distinct triple (x, y, t2) that completes the body.
    3. Sort them by the median time between their two body facts.
    4. Take six rules at evenly spaced positions, from the first to the last.

Only training facts are used, and no window results are looked at.

Usage:
    python code/select_rules.py <TLogic rules file (.txt)> <ICEWS14 train.txt>
Output:
    results/rules.csv
"""


from collections import defaultdict
from datetime import date
from pathlib import Path

import bisect
import csv
import re
import sys


HEAD_RELATIONS = [
    "Make_statement",
    "Consult",
    "Make_an_appeal_or_request",
    "Express_intent_to_meet_or_negotiate",
]
MIN_CONFIDENCE = 0.01         # TLogic's filter
MIN_BODY_SUPPORT = 2          # TLogic's filter
MIN_CASES = 300
RULES_PER_RELATION = 6
FIRST_DAY = date(2014, 1, 1)  
LAST_CASE_DAY = 254           # cases are counted through this day
OUTPUT = Path(__file__).resolve().parent.parent / "results" / "rules.csv"
ATOM = re.compile(r"(\S+)\((X\d),(X\d),T\d\)")


def read_facts(path):
    """
    Return the training facts as {relation: [(subject, object, day), ...]}.
    """
    facts = defaultdict(list)
    with open(path, encoding="utf-8") as file:
        for line in file:
            subject, relation, obj, day = line.rstrip("\n").split("\t")
            day_number = (date.fromisoformat(day) - FIRST_DAY).days
            facts[relation].append((subject, obj, day_number))
    
    return facts


def read_two_atom_rules(path, head_relation):
    """
    Return the rules  head(x, y, t) <- first(x, z, t1), second(z, y, t2) that pass TLogic's filter.
    """
    rules = []
    
    with open(path, encoding="utf-8") as file:
        for line in file:
            confidence, _, body_support, text = line.strip().split(None, 3)
            atoms = ATOM.findall(text.replace("), ", ") "))
            
            if len(atoms) != 3:        # the head and two body atoms
                continue
            
            head, first, second = atoms
            
            if head != (head_relation, "X0", "X2"):
                continue
            
            if first[1:] != ("X0", "X1") or second[1:] != ("X1", "X2"):
                continue
            
            if float(confidence) >= MIN_CONFIDENCE and int(body_support) >= MIN_BODY_SUPPORT:
                rules.append({"text": text, "confidence": confidence,
                              "first": first[0], "second": second[0]})
    
    return rules


def facts_of(relation, facts):
    """
    Return the facts of a relation. TLogic writes the inverse of a relation with a leading underscore.
    """
    if relation.startswith("_"):
        return [(obj, subject, day) for subject, obj, day in facts[relation[1:]]]
    
    return facts[relation]


def find_cases(rule, facts):
    """
    Return {(x, y, t2): days between the two body facts}, using the most recent first fact.
    """
    first_days = defaultdict(lambda: defaultdict(list))    # z -> x -> days of first(x, z)
    
    for x, z, day in facts_of(rule["first"], facts):
        first_days[z][x].append(day)
    
    for by_subject in first_days.values():
        for days in by_subject.values():
            days.sort()

    cases = {}
    
    for z, y, t2 in facts_of(rule["second"], facts):
        if t2 > LAST_CASE_DAY or z not in first_days:
            continue
        
        for x, days in first_days[z].items():
            position = bisect.bisect_right(days, t2)   # first facts on or before t2
            
            if position == 0:
                continue
            
            days_between = t2 - days[position - 1]
            case = (x, y, t2)
            cases[case] = min(days_between, cases.get(case, days_between))
    
    return cases


def readable(rule, head_relation):
    """
    Write the rule with x, y, z and without inverse relations.
    """
    def atom(relation, subject, obj, time):
        if relation.startswith("_"):
            relation, subject, obj = relation[1:], obj, subject
        
        return f"{relation}({subject}, {obj}, {time})"
    
    return (f"{atom(rule['first'], 'x', 'z', 't1')} AND {atom(rule['second'], 'z', 'y', 't2')}"
            f" => {head_relation}(x, y, t)")


def select_six(head_relation, rules_path, facts):
    rules = read_two_atom_rules(rules_path, head_relation)
    kept = []
    
    for rule in rules:
        days_between = sorted(find_cases(rule, facts).values())
        
        if len(days_between) >= MIN_CASES:
            rule["cases"] = len(days_between)
            rule["median_days"] = days_between[len(days_between) // 2]
            kept.append(rule)
    
    kept.sort(key=lambda rule: (rule["median_days"], rule["text"]))

    last = len(kept) - 1
    positions = [round(i * last / (RULES_PER_RELATION - 1)) for i in range(RULES_PER_RELATION)]
    
    print(f"{head_relation}: {len(rules)} rules pass the filter, "
          f"{len(kept)} have at least {MIN_CASES} cases, {len(positions)} selected")
    
    for rank, rule in enumerate(kept, start=1):
        rule["rank"] = f"{rank} of {len(kept)}"
    
    return [kept[position] for position in positions]


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    
    rules_path, facts_path = sys.argv[1:]
    facts = read_facts(facts_path)

    rows = []

    for head_relation in HEAD_RELATIONS:
        for number, rule in enumerate(select_six(head_relation, rules_path, facts), start=1):
            rows.append({
                "id": f"{head_relation}_R{number}",
                "head_relation": head_relation,
                "rule": readable(rule, head_relation),
                "tlogic_confidence": rule["confidence"],
                "cases": rule["cases"],
                "median_days_between_body_facts": rule["median_days"],
                "rank_by_median_days": rule["rank"],
                "rule_as_written_by_tlogic": rule["text"],
            })

    OUTPUT.parent.mkdir(exist_ok=True)
    
    with open(OUTPUT, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    
    print(f"{len(rows)} rules written to results/rules.csv")


if __name__ == "__main__":
    main()
