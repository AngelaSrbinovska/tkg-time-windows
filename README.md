# Time windows for temporal rules
 
Code and results for the preliminary experiments of:
 
> Angela Srbinovska. *Assessing and Selecting Time Windows for Rule-Based Temporal Knowledge Graph Forecasting.*
 
A temporal rule predicts a fact from earlier facts. A time window limits the rule to recent evidence. We ask:
 
- **RQ1:** How much of a window's precision gain remains among predictions with similar recurrence?
- **RQ2:** Do windows selected on this basis hold up better on later queries than windows selected by overall precision?
 
We use 24 rules learned by [TLogic](https://github.com/liu-yushan/TLogic) on ICEWS14. Each rule is applied on its own. Candidates are not scored or ranked.
 
## The 24 rules
 
Each rule predicts its head fact (in bold) if both body facts occurred earlier, with t1 ≤ t2 < t. The selected window is the one chosen by our method. It succeeds if, on the later days, it raises precision and keeps at least half of the correct predictions.
 
**`Make_statement(x, y, t)`**
 
| Rule | First body fact | Second body fact | Selected window | Succeeded on later days |
|---|---|---|---|---|
| R1 | `Make_statement(z, x, t1)` | `Make_statement(z, y, t2)` | 128 days | yes |
| R2 | `Make_an_appeal_or_request(x, z, t1)` | `Appeal_for_diplomatic_cooperation_(such_as_policy_support)(y, z, t2)` | 128 days | yes |
| R3 | `Make_an_appeal_or_request(z, x, t1)` | `Engage_in_negotiation(y, z, t2)` | full history | – |
| R4 | `Make_statement(x, z, t1)` | `Make_statement(z, y, t2)` | 128 days | yes |
| R5 | `Express_intent_to_engage_in_diplomatic_cooperation_(such_as_policy_support)(x, z, t1)` | `Make_statement(y, z, t2)` | full history | – |
| R6 | `Impose_administrative_sanctions(x, z, t1)` | `Arrest,_detain,_or_charge_with_legal_action(y, z, t2)` | full history | – |
 
**`Consult(x, y, t)`**
 
| Rule | First body fact | Second body fact | Selected window | Succeeded on later days |
|---|---|---|---|---|
| R1 | `Discuss_by_telephone(z, x, t1)` | `Discuss_by_telephone(z, y, t2)` | full history | – |
| R2 | `Consult(z, x, t1)` | `Consult(z, y, t2)` | 64 days | yes |
| R3 | `Make_statement(x, z, t1)` | `Make_an_appeal_or_request(z, y, t2)` | full history | – |
| R4 | `Praise_or_endorse(z, x, t1)` | `Host_a_visit(y, z, t2)` | 128 days | yes |
| R5 | `Express_intent_to_meet_or_negotiate(z, x, t1)` | `Discuss_by_telephone(y, z, t2)` | full history | – |
| R6 | `Impose_embargo,_boycott,_or_sanctions(x, z, t1)` | `Consult(y, z, t2)` | full history | – |
 
**`Make_an_appeal_or_request(x, y, t)`**
 
| Rule | First body fact | Second body fact | Selected window | Succeeded on later days |
|---|---|---|---|---|
| R1 | `Arrest,_detain,_or_charge_with_legal_action(x, z, t1)` | `Make_an_appeal_or_request(y, z, t2)` | full history | – |
| R2 | `Consult(z, x, t1)` | `Consult(y, z, t2)` | 128 days | yes |
| R3 | `Threaten(z, x, t1)` | `Consult(z, y, t2)` | full history | – |
| R4 | `Make_an_appeal_or_request(z, x, t1)` | `Make_statement(z, y, t2)` | 64 days | yes |
| R5 | `Express_intent_to_meet_or_negotiate(x, z, t1)` | `Accuse(y, z, t2)` | full history | – |
| R6 | `Appeal_for_diplomatic_cooperation_(such_as_policy_support)(x, z, t1)` | `Make_statement(y, z, t2)` | full history | – |
 
**`Express_intent_to_meet_or_negotiate(x, y, t)`**
 
| Rule | First body fact | Second body fact | Selected window | Succeeded on later days |
|---|---|---|---|---|
| R1 | `Make_statement(z, x, t1)` | `Make_statement(z, y, t2)` | 64 days | no (kept too few correct predictions) |
| R2 | `Engage_in_diplomatic_cooperation(z, x, t1)` | `Express_intent_to_cooperate(z, y, t2)` | full history | – |
| R3 | `Engage_in_negotiation(x, z, t1)` | `Make_a_visit(z, y, t2)` | full history | – |
| R4 | `Sign_formal_agreement(z, x, t1)` | `Consult(z, y, t2)` | 128 days | yes |
| R5 | `Accuse(z, x, t1)` | `Make_statement(y, z, t2)` | 128 days | no (kept too few correct predictions) |
| R6 | `Host_a_visit(z, x, t1)` | `Engage_in_negotiation(z, y, t2)` | 128 days | yes |
 
More details, such as TLogic's confidence, are in [`results/rules.csv`](results/rules.csv).
 
**How the rules were chosen.** For each of four head relations, we take the rules with two body atoms that pass TLogic's filter and have at least 300 cases. We sort them by the median time between their two body facts and take six at evenly spaced positions. Window results were not used.
 
## Results
 
Windows are selected on days 128–261 (the *selection days*) and evaluated on days 262–313 (the *later days*). Day 0 is January 1, 2014. No predictions are made for the test days (314–364).
 
### RQ1: Assessment
 
| 24 rules × 8 windows, on the selection days | Pairs |
|---|---|
| All rule–window pairs | 192 |
| The window raised precision | 162 |
| … and more than half of the gain came from a shift toward recently recurring facts | 126 |
| … and precision also rose among predictions with similar recurrence | 145 |
| … and this within-group gain was reliable (bootstrap lower bound above 0) | 44 |
 
The median share of the gain that remained within groups was 29%. On the later days, the within-group change stayed positive for 42 of the 44 reliable pairs, against 53 of 92 unreliable pairs.
 
### RQ2: Selection
 
| Selection | Rules restricted | Succeeded | Retention failures | Precision failures | Pooled precision | Pooled retention |
|---|---|---|---|---|---|---|
| Unrestricted | 0 | – | – | – | 1.05% | 100.0% |
| Shared (128 days) | 24 | 14 (58%) | 10 | 3 | 1.71% | 62.1% |
| Precision-based | 22 | 13 (59%) | 9 | 2 | 1.91% | 58.1% |
| Total-gain bound | 19 | 12 (63%) | 7 | 0 | 1.87% | 61.8% |
| **Ours** | 11 | 9 (82%) | 2 | 0 | 1.54% | 71.3% |
 
These results require a window to keep at least half of the correct predictions (ρ = 0.5). The advantage depends on ρ: the total-gain bound did slightly better at ρ = 0.3 and 0.4. `select_windows.py` prints the results for ρ from 0.1 to 0.9.
 
## Run the code
 
The results are included, so you can read them without running anything. Steps 3–5 need only the files in this repository.
 
**Setup.** Install NumPy and pandas with `pip install -r requirements.txt` (tested with Python 3.13 and 3.14). For steps 1 and 2, download [TLogic](https://github.com/liu-yushan/TLogic), which includes ICEWS14, next to this folder. Learn the rules from inside `TLogic/mycode` (this also needs `joblib`):
 
```bash
python learn.py -d icews14 -l 1 2 3 -n 200 -p 1 -s 12
```
 
TLogic saves them in `TLogic/output/icews14`. Another seed (`-s`) or number of processes (`-p`) can give other rules.
 
**Steps.** Run these from inside this folder:
 
| Step | Command | Output |
|---|---|---|
| 1. Choose the 24 rules | `python code/select_rules.py "<rules file (.txt)>" ../TLogic/data/icews14/train.txt` | `results/rules.csv` |
| 2. Collect their predictions | `python code/collect_predictions.py ../TLogic` | `predictions/` |
| 3. RQ1 | `python code/assess_windows.py` | `results/windows.csv` |
| 4. RQ2 | `python code/select_windows.py` | `results/selected_windows.csv` |
| 5. Repeat the selection with 100 bootstrap seeds | `python code/check_seeds.py` | `results/seeds.csv` |
 
Steps 2 and 5 take about two minutes each, and the others take seconds. The settings of the paper are at the top of each script.
 
## The files
 
| File | Contents |
|---|---|
| `predictions/selection_days.csv.gz` | Every prediction of the 24 rules on days 128–261 (974,890 rows) |
| `predictions/later_days.csv.gz` | Every prediction of the 24 rules on days 262–313 (607,934 rows) |
| `results/rules.csv` | The 24 rules |
| `results/windows.csv` | Precision, retention, and lower bounds for each rule, period, and window |
| `results/selected_windows.csv` | The window each selection chose for each rule, and its results on the later days |
| `results/seeds.csv` | Restricted rules and successes for each seed and number of draws |
 
In the prediction files, `evidence_age` is the number of days from the first body fact of the most recent grounding to the query day. A window of *w* days keeps the predictions with `evidence_age` of at most *w*. `days_since_last_seen` is the number of days since the predicted fact last occurred, and is empty if it never did.
