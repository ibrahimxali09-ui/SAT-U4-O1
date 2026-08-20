| Test ID | Description | Expected | Actual | Result | Notes |
|---|---|---|---|---|---|
| TC-ALPHA-01 | Valid workout input accepted | `True` | `True` | PASS |  |
| TC-ALPHA-02 | Empty duration rejected | `False` | `False` | PASS |  |
| TC-ALPHA-03 | Non-numeric duration rejected | `False` | `False` | PASS |  |
| TC-ALPHA-04 | Duration out of range (9999) rejected | `False` | `False` | PASS |  |
| TC-ALPHA-05 | Wrong date format rejected | `False` | `False` | PASS |  |
| TC-ALPHA-06 | Negative step goal rejected | `False` | `False` | PASS |  |
| TC-ALPHA-07 | Valid goal accepted and Goal object updates correctly | `(True, 8000)` | `(True, 8000)` | PASS |  |
| TC-ALPHA-08 | Whitespace-only workout type rejected (bug fix regression test) | `False` | `False` | PASS | Originally FAILED before fix -- see write-up below |
| TC-ALPHA-09 | Workout persists correctly after 'reopening the app' | `(1, 'Running')` | `(1, 'Running')` | PASS |  |
| TC-ALPHA-10 | Corrupted CSV row skipped without crashing | `(False, 1)` | `(False, 1)` | PASS |  |
| TC-ALPHA-11 | Streak correctly counts 3 consecutive days, ignores disconnected one | `3` | `3` | PASS |  |
| TC-ALPHA-12 | Streak with no workouts returns 0, no crash | `0` | `0` | PASS |  |
