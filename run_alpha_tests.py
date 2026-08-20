"""
Automated alpha test harness for the LOGIC LAYER (Task 6 classes/validation).
Mocks tkinter so task6_7_combined.py can be imported and its non-GUI code
actually executed and tested headlessly (no display needed).
GUI-level tests (clicking buttons, screen navigation) still need to be run
manually on a machine with a display -- see task8_alpha_testing.md.
"""

import sys
import types
import importlib.util
import os

# ---------------------------------------------------------------
# Minimal tkinter mock -- just enough that class definitions using
# tk.Frame, tk.Canvas etc. as base classes succeed at import time.
# We never instantiate the GUI classes, so this doesn't need real behaviour.
# ---------------------------------------------------------------
class _Dummy:
    def __init__(self, *a, **k): pass
    def __getattr__(self, name): return lambda *a, **k: None
    def __setitem__(self, k, v): pass
    def __getitem__(self, k): return None

tk_mock = types.ModuleType("tkinter")
for name in ["Tk", "Frame", "Canvas", "Entry", "Label", "Button", "Listbox"]:
    setattr(tk_mock, name, type(name, (_Dummy,), {}))
tk_mock.END = "end"

ttk_mock = types.ModuleType("tkinter.ttk")
for name in ["Style", "Progressbar"]:
    setattr(ttk_mock, name, type(name, (_Dummy,), {}))

sys.modules["tkinter"] = tk_mock
sys.modules["tkinter.ttk"] = ttk_mock

# ---------------------------------------------------------------
# Import the real combined file -- resolved relative to THIS script's
# location, not the current working directory, so it works no matter
# where you run it from (as long as both files are in the same folder).
# ---------------------------------------------------------------
script_dir = os.path.dirname(os.path.abspath(__file__))
combined_path = os.path.join(script_dir, "Ibrahim's Task6.py")

if not os.path.exists(combined_path):
    print("ERROR: could not find Ibrahim's Task6.py")
    print(f"Looked here: {combined_path}")
    print("Make sure Ibrahim's Task6.py is in the SAME FOLDER as run_alpha_tests.py.")
    sys.exit(1)

try:
    spec = importlib.util.spec_from_file_location("fitness_app", combined_path)
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
except Exception as e:
    print("ERROR: failed to import Ibrahim's Task6.py")
    print(f"Reason: {type(e).__name__}: {e}")
    print("Common causes: a real syntax error in task6_7_combined.py, or Python < 3.8.")
    sys.exit(1)

# ---------------------------------------------------------------
# Test runner
# ---------------------------------------------------------------
results = []

def test(test_id, description, actual, expected, notes=""):
    passed = actual == expected
    results.append((test_id, description, expected, actual, "PASS" if passed else "FAIL", notes))
    print(f"[{'PASS' if passed else 'FAIL'}] {test_id}: {description}")
    if not passed:
        print(f"        expected={expected!r}  actual={actual!r}")


print("=" * 70)
print("ALPHA TESTING -- LOGIC LAYER (executed for real, not simulated)")
print("=" * 70)

# TC-ALPHA-01: valid workout input
valid, msg, cleaned = app.validate_workout_input("Running", "30", "12/05/2026", "4200")
test("TC-ALPHA-01", "Valid workout input accepted", valid, True)

# TC-ALPHA-02: empty duration rejected
valid, msg, cleaned = app.validate_workout_input("Running", "", "12/05/2026", "4200")
test("TC-ALPHA-02", "Empty duration rejected", valid, False)

# TC-ALPHA-03: non-numeric duration rejected
valid, msg, cleaned = app.validate_workout_input("Running", "abc", "12/05/2026", "4200")
test("TC-ALPHA-03", "Non-numeric duration rejected", valid, False)

# TC-ALPHA-04: duration out of range rejected
valid, msg, cleaned = app.validate_workout_input("Running", "9999", "12/05/2026", "4200")
test("TC-ALPHA-04", "Duration out of range (9999) rejected", valid, False)

# TC-ALPHA-05: invalid date format rejected
valid, msg, cleaned = app.validate_workout_input("Running", "30", "2026-05-12", "4200")
test("TC-ALPHA-05", "Wrong date format rejected", valid, False)

# TC-ALPHA-06: negative goal rejected
valid, msg, cleaned = app.validate_goal_input("-500", "5", "500")
test("TC-ALPHA-06", "Negative step goal rejected", valid, False)

# TC-ALPHA-07: valid goal accepted and applied
valid, msg, cleaned = app.validate_goal_input("8000", "4", "400")
goal = app.Goal()
goal.set_goals(cleaned["step_goal"], cleaned["workout_goal"], cleaned["calorie_goal"])
test("TC-ALPHA-07", "Valid goal accepted and Goal object updates correctly",
     (valid, goal.get_daily_step_goal()), (True, 8000))

# TC-ALPHA-08 (REGRESSION -- the bug found and fixed today):
# whitespace-only workout type must now be rejected, not silently accepted
valid, msg, cleaned = app.validate_workout_input("   ", "30", "12/05/2026", "4200")
test("TC-ALPHA-08", "Whitespace-only workout type rejected (bug fix regression test)",
     valid, False, notes="Originally FAILED before fix -- see write-up below")

# TC-ALPHA-09: data persistence round-trip
test_csv = os.path.join(script_dir, "test_workouts.csv")
if os.path.exists(test_csv):
    os.remove(test_csv)
fm = app.FileManager(test_csv)
w = app.Workout("Running", 30, "12/05/2026", 4200)
fm.save_workout(w)
fm2 = app.FileManager(test_csv)   # simulate reopening the app
loaded = fm2.load_workouts()
test("TC-ALPHA-09", "Workout persists correctly after 'reopening the app'",
     (len(loaded), loaded[0].get_type() if loaded else None), (1, "Running"))

# TC-ALPHA-10: corrupted CSV row is skipped, not crashed on
with open(test_csv, "a") as f:
    f.write("BrokenRow,not_a_number,12/05/2026,4200,240\n")
try:
    loaded2 = fm2.load_workouts()
    crashed = False
except Exception:
    crashed = True
    loaded2 = []
test("TC-ALPHA-10", "Corrupted CSV row skipped without crashing",
     (crashed, len(loaded2)), (False, 1))

# TC-ALPHA-11: streak calculation on real consecutive dates
from datetime import datetime, timedelta
today = datetime.now().date()
user = app.User("Test")
for i in range(3):
    d = today - timedelta(days=i)
    user.add_workout(app.Workout("Running", 30, d.strftime("%d/%m/%Y"), 4000))
user.add_workout(app.Workout("Running", 30, (today - timedelta(days=10)).strftime("%d/%m/%Y"), 4000))
test("TC-ALPHA-11", "Streak correctly counts 3 consecutive days, ignores disconnected one",
     user.calculate_streak(), 3)

# TC-ALPHA-12: streak with zero workouts doesn't crash
empty_user = app.User("Empty")
test("TC-ALPHA-12", "Streak with no workouts returns 0, no crash", empty_user.calculate_streak(), 0)

print("=" * 70)
passed_count = sum(1 for r in results if r[4] == "PASS")
print(f"RESULT: {passed_count}/{len(results)} tests passed")
print("=" * 70)

# clean up test artefacts
if os.path.exists(test_csv):
    os.remove(test_csv)

# Write results to a markdown table for direct use in Task 8 documentation
results_path = os.path.join(script_dir, "alpha_test_results.md")
with open(results_path, "w") as f:
    f.write("| Test ID | Description | Expected | Actual | Result | Notes |\n")
    f.write("|---|---|---|---|---|---|\n")
    for r in results:
        f.write(f"| {r[0]} | {r[1]} | `{r[2]}` | `{r[3]}` | {r[4]} | {r[5]} |\n")

print(f"\nResults table written to {results_path}")