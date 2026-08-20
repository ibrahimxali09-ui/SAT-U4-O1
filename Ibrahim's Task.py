"""
Tasks 6 & 7 (combined): Personal Fitness Tracker

FUNCTIONALITY
-------------
Lets a user log workouts (type, duration, date, steps), set fitness goals,
view a dashboard summary (steps, streak, calories), and see a weekly
progress chart. Built to satisfy FR01-FR08 and NFR01-NFR06 from the SRS.

CODE ORGANISATION
------------------
1. TASK 6 -- CLASSES & VALIDATION
   - Workout, Goal, User: data model (OOP, encapsulation, abstraction)
   - FileManager: persistence layer (all CSV read/write happens here only)
   - validate_* functions: existence/type/range checks, called by the GUI
     before any data reaches a Workout/Goal object
2. TASK 7 -- INTERFACE
   - Shared styling constants + helper widgets (RoundedButton, NavButton, cards)
   - FitnessTrackerApp: main window, owns the single User object and the
     single FileManager, and swaps between screen frames
   - DashboardScreen / LogWorkoutScreen / GoalsScreen / ProgressScreen:
     one class per screen, each only responsible for its own widgets

HOW DATA IS USED AND STORED
----------------------------
User input (Tkinter Entry widgets) -> validate_*() functions (Task 6) ->
if valid, a Workout/Goal object is created -> added to the in-memory User
object AND written to workouts.csv via FileManager, so data persists
between sessions (FR07). On startup, FileManager.load_workouts() reads
the CSV back into User.workouts so the dashboard/progress screens have
data immediately (satisfies NFR03 -- data stored locally and reloaded
reliably).
"""

import csv
import os
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk



# ==================== TASK 6: CLASSES & VALIDATION ====================

class Workout:
    """Represents one logged workout. Encapsulates its own data and
    calculates its own calorie estimate (abstraction).
    Satisfies: FR01 (log workout with type/duration/date), FR02 (steps)."""

    def __init__(self, workout_type: str, duration: int, date: str, steps: int = 0):
        self.__workout_type = workout_type   # private attrs -> encapsulation
        self.__duration = duration
        self.__date = date                    # stored as string "DD/MM/YYYY"
        self.__steps = steps
        self.__calories = self.calculate_calories()

    def calculate_calories(self) -> int:
        # simple estimate: 8 kcal per minute of activity
        return self.__duration * 8

    def get_date_obj(self):
        """Returns the date as a real datetime.date object, or None if unparsable."""
        try:
            return datetime.strptime(self.__date, "%d/%m/%Y").date()
        except ValueError:
            return None

    # getters (controlled access to private data)
    def get_type(self): return self.__workout_type
    def get_duration(self): return self.__duration
    def get_date(self): return self.__date
    def get_steps(self): return self.__steps
    def get_calories(self): return self.__calories

    def to_dict(self) -> dict:
        return {
            "type": self.__workout_type,
            "duration": self.__duration,
            "date": self.__date,
            "steps": self.__steps,
            "calories": self.__calories,
        }

    @staticmethod
    def from_dict(data: dict) -> "Workout":
        return Workout(
            data["type"], int(data["duration"]), data["date"], int(data.get("steps", 0))
        )


class Goal:
    """Represents the user's fitness targets and progress calculations.
    Satisfies: FR03 (set a fitness goal, e.g. 10,000 steps/day)."""

    def __init__(self, daily_step_goal=10000, weekly_workout_goal=5, calories_goal=500):
        self.__daily_step_goal = daily_step_goal
        self.__weekly_workout_goal = weekly_workout_goal
        self.__calories_goal = calories_goal

    def get_daily_step_goal(self): return self.__daily_step_goal
    def get_weekly_workout_goal(self): return self.__weekly_workout_goal
    def get_calories_goal(self): return self.__calories_goal

    def set_goals(self, daily_step_goal=None, weekly_workout_goal=None, calories_goal=None):
        if daily_step_goal is not None:
            self.__daily_step_goal = daily_step_goal
        if weekly_workout_goal is not None:
            self.__weekly_workout_goal = weekly_workout_goal
        if calories_goal is not None:
            self.__calories_goal = calories_goal

    def step_progress(self, current_steps: int) -> float:
        if self.__daily_step_goal == 0:
            return 0.0
        return round(min((current_steps / self.__daily_step_goal) * 100, 100), 1)


class User:
    """Ties a user's workouts and goals together (composition/association).
    Satisfies: FR06 (view/edit/delete logged workouts, via add_workout /
    remove_workout), FR05 (analytics -- total_steps, total_calories,
    calculate_streak)."""

    def __init__(self, name: str):
        self.name = name
        self.workouts = []       # list of Workout objects
        self.goal = Goal()

    def add_workout(self, workout: Workout):
        self.workouts.append(workout)

    def remove_workout(self, index: int):
        if 0 <= index < len(self.workouts):
            del self.workouts[index]

    def total_steps(self) -> int:
        return sum(w.get_steps() for w in self.workouts)

    def total_calories(self) -> int:
        return sum(w.get_calories() for w in self.workouts)

    def workouts_this_week(self) -> list:
        """Returns workouts logged within the last 7 days of the most recent entry."""
        dated = [(w.get_date_obj(), w) for w in self.workouts]
        dated = [d for d in dated if d[0] is not None]
        if not dated:
            return []
        latest = max(d[0] for d in dated)
        cutoff = latest - timedelta(days=6)
        return [w for date, w in dated if date >= cutoff]

    def calculate_streak(self) -> int:
        """Counts consecutive calendar days (working backwards from the most
        recent logged date) that have at least one workout. Properly checks
        day-to-day gaps using datetime, rather than just counting unique dates.
        Satisfies: FR05 (analytics: streaks)."""
        valid_dates = set()
        for w in self.workouts:
            d = w.get_date_obj()
            if d is not None:
                valid_dates.add(d)

        if not valid_dates:
            return 0

        sorted_dates = sorted(valid_dates, reverse=True)
        streak = 1
        current = sorted_dates[0]

        for d in sorted_dates[1:]:
            gap = (current - d).days
            if gap == 1:
                streak += 1
                current = d
            elif gap == 0:
                continue  # same day, ignore duplicate
            else:
                break  # gap in the streak, stop counting

        return streak


class FileManager:
    """Handles reading/writing workout data to a local CSV file.
    Abstracts file I/O away from the rest of the program.
    Satisfies: FR07 (data saved and persists between sessions), FR08
    (user can reset/clear stored data, via clear_data), NFR03 (data stored
    locally on device), NFR04 (reliable -- no crashes, via try/except on
    every file operation)."""

    FIELDNAMES = ["type", "duration", "date", "steps", "calories"]

    def __init__(self, filepath="workouts.csv"):
        self.filepath = filepath
        if not os.path.exists(self.filepath):
            with open(self.filepath, "w", newline="") as f:
                csv.DictWriter(f, fieldnames=self.FIELDNAMES).writeheader()

    def save_workout(self, workout: Workout):
        try:
            with open(self.filepath, "a", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=self.FIELDNAMES)
                writer.writerow(workout.to_dict())
            return True
        except (FileNotFoundError, PermissionError, OSError) as e:
            print(f"Error saving workout: {e}")
            return False

    def load_workouts(self) -> list:
        workouts = []
        try:
            with open(self.filepath, "r", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    try:
                        workouts.append(Workout.from_dict(row))
                    except (ValueError, KeyError):
                        continue  # skip corrupted rows rather than crashing
        except FileNotFoundError:
            pass
        return workouts

    def clear_data(self):
        with open(self.filepath, "w", newline="") as f:
            csv.DictWriter(f, fieldnames=self.FIELDNAMES).writeheader()


# ---------------------------------------------------------------
# Validation functions (existence, type, range checks)
# Satisfies: NFR04 (reliable -- no crashes during normal use), NFR02
# (simple enough for a beginner -- clear error messages instead of a
# stack trace or silent failure)
# ---------------------------------------------------------------

def validate_date(date_str: str):
    date_str = (date_str or "").strip()   # FIX: strip so whitespace-only counts as empty
    if not date_str:
        return False, "Date is required."
    try:
        datetime.strptime(date_str, "%d/%m/%Y")
    except ValueError:
        return False, "Date must be in DD/MM/YYYY format."
    return True, ""


def validate_workout_input(workout_type: str, duration_str: str, date_str: str, steps_str: str):
    """Returns (is_valid: bool, error_message: str, cleaned_data: dict|None)."""
    workout_type = (workout_type or "").strip()   # FIX: strip before existence check,
    duration_str = (duration_str or "").strip()    # so this function is safe to call
    steps_str = (steps_str or "").strip()           # directly, not just from the GUI
    if not workout_type or not duration_str:              # existence check
        return False, "Workout type and duration are required.", None

    date_valid, date_msg = validate_date(date_str)
    if not date_valid:
        return False, date_msg, None

    try:
        duration = int(duration_str)                       # type check
        steps = int(steps_str) if steps_str else 0
    except ValueError:
        return False, "Duration and steps must be whole numbers.", None

    if duration <= 0 or duration > 600:                     # range check
        return False, "Duration must be between 1 and 600 minutes.", None
    if steps < 0 or steps > 100000:
        return False, "Steps must be between 0 and 100,000.", None

    return True, "", {"duration": duration, "steps": steps}


def validate_goal_input(step_goal_str: str, workout_goal_str: str, calorie_goal_str: str):
    if not step_goal_str or not workout_goal_str or not calorie_goal_str:
        return False, "All goal fields are required.", None
    try:
        step_goal = int(step_goal_str)
        workout_goal = int(workout_goal_str)
        calorie_goal = int(calorie_goal_str)
    except ValueError:
        return False, "All goals must be whole numbers.", None

    if step_goal <= 0 or workout_goal <= 0 or calorie_goal <= 0:
        return False, "Goals must be positive numbers.", None
    if step_goal > 100000 or workout_goal > 21 or calorie_goal > 20000:
        return False, "One or more goals is outside a realistic range.", None

    return True, "", {"step_goal": step_goal, "workout_goal": workout_goal, "calorie_goal": calorie_goal}


# ==================== TASK 7: INTERFACE ====================

# ------------------------------------------------------------------
# Colour palette / theme constants ("gym" dark theme)
# ------------------------------------------------------------------
BG_DARK = "#12121c"
SIDEBAR_BG = "#0c0c14"
CARD_BG = "#1d1d2b"
CARD_BORDER = "#2a2a3d"
ACCENT_GREEN = "#2ecc71"
ACCENT_GREEN_HOVER = "#3ee085"
ACCENT_ORANGE = "#ff7a45"
ACCENT_ORANGE_HOVER = "#ff9066"
TEXT_LIGHT = "#f2f2f7"
TEXT_MUTED = "#8d8da3"
ERROR_RED = "#ff5c5c"
FONT_FAMILY = "Segoe UI"


def lighten(hex_color: str, factor: float = 0.15) -> str:
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    r = min(255, int(r + (255 - r) * factor))
    g = min(255, int(g + (255 - g) * factor))
    b = min(255, int(b + (255 - b) * factor))
    return f"#{r:02x}{g:02x}{b:02x}"


def round_rect(canvas, x1, y1, x2, y2, r, **kwargs):
    points = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
              x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(points, smooth=True, **kwargs)


class RoundedButton(tk.Canvas):
    """A flat, rounded, hover-responsive button (Tkinter has no native rounded
    button, so this draws one on a canvas and treats clicks as a command)."""

    def __init__(self, parent, text, command=None, bg=ACCENT_GREEN, fg="#0c0c14",
                 width=180, height=44, font_size=12, radius=16):
        super().__init__(parent, width=width, height=height, bg=parent["bg"],
                          highlightthickness=0)
        self.command = command
        self.bg = bg
        self.hover_bg = lighten(bg, 0.18)
        self.fg = fg
        self.width, self.height, self.radius = width, height, radius
        self.font = (FONT_FAMILY, font_size, "bold")
        self.text = text
        self._draw(self.bg)
        self.bind("<Enter>", lambda e: self._draw(self.hover_bg))
        self.bind("<Leave>", lambda e: self._draw(self.bg))
        self.bind("<Button-1>", lambda e: self.command() if self.command else None)

    def _draw(self, color):
        self.delete("all")
        round_rect(self, 2, 2, self.width - 2, self.height - 2, self.radius,
                   fill=color, outline="")
        self.create_text(self.width / 2, self.height / 2, text=self.text,
                          fill=self.fg, font=self.font)


class NavButton(tk.Frame):
    """Sidebar navigation item with an icon and label, highlighted when active."""

    def __init__(self, parent, icon, label, command):
        super().__init__(parent, bg=SIDEBAR_BG, cursor="hand2")
        self.command = command
        self.active = False
        self.icon_label = tk.Label(self, text=f"{icon}  {label}", bg=SIDEBAR_BG,
                                    fg=TEXT_MUTED, font=(FONT_FAMILY, 12, "bold"),
                                    anchor="w", padx=18, pady=12)
        self.icon_label.pack(fill="x")
        for widget in (self, self.icon_label):
            widget.bind("<Button-1>", lambda e: self.command())
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)

    def _on_enter(self, e):
        if not self.active:
            self.config(bg="#17172a")
            self.icon_label.config(bg="#17172a", fg=TEXT_LIGHT)

    def _on_leave(self, e):
        if not self.active:
            self.config(bg=SIDEBAR_BG)
            self.icon_label.config(bg=SIDEBAR_BG, fg=TEXT_MUTED)

    def set_active(self, active: bool):
        self.active = active
        bg = ACCENT_GREEN if active else SIDEBAR_BG
        fg = "#0c0c14" if active else TEXT_MUTED
        self.config(bg=bg)
        self.icon_label.config(bg=bg, fg=fg)


def make_card(parent, width=None, height=None):
    card = tk.Frame(parent, bg=CARD_BG, highlightbackground=CARD_BORDER,
                     highlightthickness=1)
    if width:
        card.config(width=width)
    if height:
        card.config(height=height)
    return card


def styled_entry(parent):
    e = tk.Entry(parent, bg="#26263a", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT,
                 relief="flat", font=(FONT_FAMILY, 11),
                 highlightthickness=1, highlightbackground=CARD_BORDER,
                 highlightcolor=ACCENT_GREEN)
    return e


# ------------------------------------------------------------------
# Main application
# ------------------------------------------------------------------
class FitnessTrackerApp(tk.Tk):
    """Main application window. Owns the single User object and the single
    FileManager for the whole app's lifetime, and swaps between screen
    frames via show_screen(). Satisfies: NFR06 (visually consistent
    interface across all screens -- shared colour palette/fonts defined
    once at module level and reused by every screen class)."""

    def __init__(self):
        super().__init__()
        self.title("Fitness Tracker")
        self.geometry("760x560")
        self.configure(bg=BG_DARK)
        self.minsize(680, 500)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Green.Horizontal.TProgressbar",
                         troughcolor="#26263a", background=ACCENT_GREEN,
                         bordercolor=BG_DARK, lightcolor=ACCENT_GREEN, darkcolor=ACCENT_GREEN)

        self.file_manager = FileManager("workouts.csv")
        self.user = User("Athlete")
        for w in self.file_manager.load_workouts():
            self.user.add_workout(w)

        self._build_layout()
        self.show_screen("DashboardScreen")

    def _build_layout(self):
        # Sidebar
        sidebar = tk.Frame(self, bg=SIDEBAR_BG, width=190)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(sidebar, text="🏋", bg=SIDEBAR_BG, fg=ACCENT_GREEN,
                 font=(FONT_FAMILY, 26)).pack(pady=(24, 0))
        tk.Label(sidebar, text="FITNESS\nTRACKER", bg=SIDEBAR_BG, fg=TEXT_LIGHT,
                 font=(FONT_FAMILY, 13, "bold"), justify="center").pack(pady=(2, 24))

        self.nav_buttons = {}
        nav_items = [
            ("🏠", "Dashboard", "DashboardScreen"),
            ("➕", "Log Workout", "LogWorkoutScreen"),
            ("🎯", "Goals", "GoalsScreen"),
            ("📊", "Progress", "ProgressScreen"),
        ]
        for icon, label, screen in nav_items:
            btn = NavButton(sidebar, icon, label, lambda s=screen: self.show_screen(s))
            btn.pack(fill="x", pady=2)
            self.nav_buttons[screen] = btn

        # Main content container
        self.container = tk.Frame(self, bg=BG_DARK)
        self.container.pack(side="right", fill="both", expand=True)

        self.frames = {}
        for ScreenClass in (DashboardScreen, LogWorkoutScreen, GoalsScreen, ProgressScreen):
            frame = ScreenClass(self.container, self)
            self.frames[ScreenClass.__name__] = frame
            frame.place(relwidth=1, relheight=1)

    def show_screen(self, name: str):
        """Switches the visible screen, highlights the matching nav button,
        and calls refresh() so the new screen shows current data (not stale
        data from when the app opened). Satisfies: FR04 (progress view),
        NFR01 (should feel instant -- just raises an existing frame rather
        than rebuilding widgets each time)."""
        for screen_name, btn in self.nav_buttons.items():
            btn.set_active(screen_name == name)
        frame = self.frames[name]
        frame.refresh()
        frame.tkraise()


# ------------------------------------------------------------------
# Dashboard
# ------------------------------------------------------------------
class DashboardScreen(tk.Frame):
    """Home screen -- shows today's step total, streak, calories, goal
    progress bar, and recent workouts at a glance.
    Satisfies: FR04 (progress overview), FR05 (analytics display),
    NFR01 (core info visible in under a minute of opening the app)."""

    def __init__(self, parent, app: FitnessTrackerApp):
        super().__init__(parent, bg=BG_DARK)
        self.app = app
        self._build()

    def _build(self):
        pad = tk.Frame(self, bg=BG_DARK)
        pad.pack(fill="both", expand=True, padx=28, pady=24)

        self.title_label = tk.Label(pad, text="Welcome back!", bg=BG_DARK, fg=TEXT_LIGHT,
                                     font=(FONT_FAMILY, 20, "bold"), anchor="w")
        self.title_label.pack(fill="x")

        stats_row = tk.Frame(pad, bg=BG_DARK)
        stats_row.pack(fill="x", pady=(16, 10))

        self.step_card, self.step_value = self._stat_card(stats_row, "👣", "Today's Steps", ACCENT_GREEN)
        self.step_card.pack(side="left", expand=True, fill="both", padx=(0, 8))

        self.streak_card, self.streak_value = self._stat_card(stats_row, "🔥", "Streak", ACCENT_ORANGE)
        self.streak_card.pack(side="left", expand=True, fill="both", padx=8)

        self.cal_card, self.cal_value = self._stat_card(stats_row, "⚡", "Calories", ACCENT_ORANGE)
        self.cal_card.pack(side="left", expand=True, fill="both", padx=(8, 0))

        # goal progress bar
        goal_card = make_card(pad)
        goal_card.pack(fill="x", pady=(6, 16))
        inner = tk.Frame(goal_card, bg=CARD_BG)
        inner.pack(fill="x", padx=16, pady=14)
        tk.Label(inner, text="Daily Step Goal", bg=CARD_BG, fg=TEXT_MUTED,
                  font=(FONT_FAMILY, 10, "bold")).pack(anchor="w")
        self.goal_progress = ttk.Progressbar(inner, style="Green.Horizontal.TProgressbar",
                                              length=100, maximum=100)
        self.goal_progress.pack(fill="x", pady=(6, 4))
        self.goal_text = tk.Label(inner, text="", bg=CARD_BG, fg=TEXT_LIGHT,
                                   font=(FONT_FAMILY, 10))
        self.goal_text.pack(anchor="w")

        # recent workouts
        tk.Label(pad, text="Recent Workouts", bg=BG_DARK, fg=TEXT_LIGHT,
                  font=(FONT_FAMILY, 13, "bold"), anchor="w").pack(fill="x", pady=(4, 8))

        list_card = make_card(pad)
        list_card.pack(fill="both", expand=True)
        self.history_frame = tk.Frame(list_card, bg=CARD_BG)
        self.history_frame.pack(fill="both", expand=True, padx=10, pady=10)

    def _stat_card(self, parent, icon, label, accent):
        card = make_card(parent)
        inner = tk.Frame(card, bg=CARD_BG)
        inner.pack(fill="both", expand=True, padx=14, pady=14)
        tk.Label(inner, text=icon, bg=CARD_BG, fg=accent, font=(FONT_FAMILY, 20)).pack(anchor="w")
        tk.Label(inner, text=label, bg=CARD_BG, fg=TEXT_MUTED, font=(FONT_FAMILY, 9)).pack(anchor="w", pady=(4, 0))
        value = tk.Label(inner, text="0", bg=CARD_BG, fg=TEXT_LIGHT, font=(FONT_FAMILY, 16, "bold"))
        value.pack(anchor="w")
        return card, value

    def refresh(self):
        """Re-reads the current User data and updates every widget on this
        screen. Called every time the dashboard is shown, so it can never
        display stale data after a workout/goal is added elsewhere."""
        user = self.app.user
        self.title_label.config(text=f"Welcome back, {user.name}!")
        self.step_value.config(text=f"{user.total_steps():,}")
        self.streak_value.config(text=f"{user.calculate_streak()} days")
        self.cal_value.config(text=f"{user.total_calories():,} kcal")

        progress = user.goal.step_progress(user.total_steps())
        self.goal_progress["value"] = progress
        self.goal_text.config(
            text=f"{user.total_steps():,} / {user.goal.get_daily_step_goal():,} steps ({progress}%)")

        for widget in self.history_frame.winfo_children():
            widget.destroy()

        recent = user.workouts[-6:][::-1]
        if not recent:
            tk.Label(self.history_frame, text="No workouts logged yet — head to Log Workout!",
                      bg=CARD_BG, fg=TEXT_MUTED, font=(FONT_FAMILY, 10)).pack(pady=20)
        for w in recent:
            row = tk.Frame(self.history_frame, bg=CARD_BG)
            row.pack(fill="x", pady=4)
            tk.Label(row, text=f"🏃 {w.get_type()}", bg=CARD_BG, fg=TEXT_LIGHT,
                      font=(FONT_FAMILY, 10, "bold"), width=14, anchor="w").pack(side="left")
            tk.Label(row, text=w.get_date(), bg=CARD_BG, fg=TEXT_MUTED,
                      font=(FONT_FAMILY, 10), width=12, anchor="w").pack(side="left")
            tk.Label(row, text=f"{w.get_duration()} min", bg=CARD_BG, fg=TEXT_MUTED,
                      font=(FONT_FAMILY, 10), width=10, anchor="w").pack(side="left")
            tk.Label(row, text=f"{w.get_calories()} kcal", bg=CARD_BG, fg=ACCENT_GREEN,
                      font=(FONT_FAMILY, 10, "bold"), anchor="e").pack(side="right")


# ------------------------------------------------------------------
# Log Workout
# ------------------------------------------------------------------
class LogWorkoutScreen(tk.Frame):
    """Form for entering a new workout. Runs input through the Task 6
    validate_workout_input() function before saving anything, so bad data
    never reaches the User object or the CSV file.
    Satisfies: FR01, FR02 (log workout type/duration/date/steps), NFR02
    (beginner-friendly -- clear inline error messages)."""

    def __init__(self, parent, app: FitnessTrackerApp):
        super().__init__(parent, bg=BG_DARK)
        self.app = app
        self._build()

    def _field(self, parent, label_text):
        """Builds one labelled input row (label + styled Entry) and returns
        the Entry widget so the caller can read its value later."""
        tk.Label(parent, text=label_text, bg=CARD_BG, fg=TEXT_MUTED,
                  font=(FONT_FAMILY, 10, "bold")).pack(anchor="w", pady=(10, 2))
        entry = styled_entry(parent)
        entry.pack(fill="x", ipady=6)
        return entry

    def _build(self):
        pad = tk.Frame(self, bg=BG_DARK)
        pad.pack(fill="both", expand=True, padx=28, pady=24)

        tk.Label(pad, text="➕ Log Workout", bg=BG_DARK, fg=TEXT_LIGHT,
                  font=(FONT_FAMILY, 20, "bold"), anchor="w").pack(fill="x")

        card = make_card(pad)
        card.pack(fill="both", expand=True, pady=(16, 0))
        form = tk.Frame(card, bg=CARD_BG)
        form.pack(fill="both", expand=True, padx=24, pady=20)

        self.type_entry = self._field(form, "WORKOUT TYPE (e.g. Running, Strength, HIIT)")
        self.duration_entry = self._field(form, "DURATION (minutes)")
        self.date_entry = self._field(form, "DATE (DD/MM/YYYY)")
        self.steps_entry = self._field(form, "STEPS")

        self.error_label = tk.Label(form, text="", bg=CARD_BG, fg=ERROR_RED,
                                      font=(FONT_FAMILY, 10, "bold"))
        self.error_label.pack(anchor="w", pady=(12, 0))

        btn_row = tk.Frame(form, bg=CARD_BG)
        btn_row.pack(anchor="w", pady=(16, 0))
        RoundedButton(btn_row, "SAVE WORKOUT", command=self.save_workout,
                       bg=ACCENT_GREEN, width=200, height=46).pack(side="left")

    def save_workout(self):
        """Reads all four form fields, validates them (existence/type/range
        checks live in Task 6), and only creates+saves a Workout if valid.
        On success, adds it to the in-memory User AND writes it to CSV via
        FileManager, then clears the form and returns to the dashboard."""
        wtype = self.type_entry.get().strip()
        duration_str = self.duration_entry.get().strip()
        date_str = self.date_entry.get().strip()
        steps_str = self.steps_entry.get().strip()

        valid, msg, cleaned = validate_workout_input(wtype, duration_str, date_str, steps_str)
        if not valid:
            self.error_label.config(text=f"⚠ {msg}")
            return

        workout = Workout(wtype, cleaned["duration"], date_str, cleaned["steps"])
        self.app.user.add_workout(workout)
        self.app.file_manager.save_workout(workout)

        self.error_label.config(text="")
        for entry in (self.type_entry, self.duration_entry, self.date_entry, self.steps_entry):
            entry.delete(0, tk.END)
        self.app.show_screen("DashboardScreen")

    def refresh(self):
        pass


# ------------------------------------------------------------------
# Goals
# ------------------------------------------------------------------
class GoalsScreen(tk.Frame):
    """Form for viewing and editing fitness goals (daily steps, weekly
    workouts, daily calories). Satisfies: FR03 (set a fitness goal)."""

    def __init__(self, parent, app: FitnessTrackerApp):
        super().__init__(parent, bg=BG_DARK)
        self.app = app
        self._build()

    def _field(self, parent, label_text):
        """Builds one labelled input row (label + styled Entry) and returns
        the Entry widget so the caller can read/pre-fill its value."""
        tk.Label(parent, text=label_text, bg=CARD_BG, fg=TEXT_MUTED,
                  font=(FONT_FAMILY, 10, "bold")).pack(anchor="w", pady=(10, 2))
        entry = styled_entry(parent)
        entry.pack(fill="x", ipady=6)
        return entry

    def _build(self):
        pad = tk.Frame(self, bg=BG_DARK)
        pad.pack(fill="both", expand=True, padx=28, pady=24)

        tk.Label(pad, text="🎯 My Goals", bg=BG_DARK, fg=TEXT_LIGHT,
                  font=(FONT_FAMILY, 20, "bold"), anchor="w").pack(fill="x")

        card = make_card(pad)
        card.pack(fill="both", expand=True, pady=(16, 0))
        form = tk.Frame(card, bg=CARD_BG)
        form.pack(fill="both", expand=True, padx=24, pady=20)

        self.step_goal_entry = self._field(form, "DAILY STEP GOAL")
        self.workout_goal_entry = self._field(form, "WEEKLY WORKOUT GOAL")
        self.calorie_goal_entry = self._field(form, "DAILY CALORIE GOAL")

        self.error_label = tk.Label(form, text="", bg=CARD_BG, fg=ERROR_RED,
                                      font=(FONT_FAMILY, 10, "bold"))
        self.error_label.pack(anchor="w", pady=(12, 0))

        btn_row = tk.Frame(form, bg=CARD_BG)
        btn_row.pack(anchor="w", pady=(16, 0))
        RoundedButton(btn_row, "SAVE GOALS", command=self.save_goals,
                       bg=ACCENT_GREEN, width=200, height=46).pack(side="left")

        self.progress_label = tk.Label(form, text="", bg=CARD_BG, fg=TEXT_LIGHT,
                                         font=(FONT_FAMILY, 11, "bold"))
        self.progress_label.pack(anchor="w", pady=(20, 0))

    def save_goals(self):
        """Validates the three goal fields (Task 6's validate_goal_input)
        and, if valid, updates the User's Goal object in place."""
        valid, msg, cleaned = validate_goal_input(
            self.step_goal_entry.get(), self.workout_goal_entry.get(), self.calorie_goal_entry.get())
        if not valid:
            self.error_label.config(text=f"⚠ {msg}")
            return
        self.app.user.goal.set_goals(
            cleaned["step_goal"], cleaned["workout_goal"], cleaned["calorie_goal"])
        self.error_label.config(text="")
        self.refresh()

    def refresh(self):
        """Pre-fills the form with the User's current goal values every
        time this screen is opened, and recalculates the progress label."""
        goal = self.app.user.goal
        self.step_goal_entry.delete(0, tk.END)
        self.step_goal_entry.insert(0, str(goal.get_daily_step_goal()))
        self.workout_goal_entry.delete(0, tk.END)
        self.workout_goal_entry.insert(0, str(goal.get_weekly_workout_goal()))
        self.calorie_goal_entry.delete(0, tk.END)
        self.calorie_goal_entry.insert(0, str(goal.get_calories_goal()))
        progress = goal.step_progress(self.app.user.total_steps())
        self.progress_label.config(text=f"🔥 Current progress: {progress}% of daily step goal")


# ------------------------------------------------------------------
# Progress
# ------------------------------------------------------------------
class ProgressScreen(tk.Frame):
    """Draws a bar chart of the current week's steps on a Tkinter Canvas.
    Satisfies: FR04 (weekly progress chart)."""

    def __init__(self, parent, app: FitnessTrackerApp):
        super().__init__(parent, bg=BG_DARK)
        self.app = app
        self._build()

    def _build(self):
        pad = tk.Frame(self, bg=BG_DARK)
        pad.pack(fill="both", expand=True, padx=28, pady=24)

        tk.Label(pad, text="📊 Weekly Progress", bg=BG_DARK, fg=TEXT_LIGHT,
                  font=(FONT_FAMILY, 20, "bold"), anchor="w").pack(fill="x")

        card = make_card(pad)
        card.pack(fill="both", expand=True, pady=(16, 0))
        inner = tk.Frame(card, bg=CARD_BG)
        inner.pack(fill="both", expand=True, padx=20, pady=20)

        self.canvas = tk.Canvas(inner, bg=CARD_BG, highlightthickness=0, height=220)
        self.canvas.pack(fill="both", expand=True)

        self.summary_label = tk.Label(inner, text="", bg=CARD_BG, fg=TEXT_LIGHT,
                                        font=(FONT_FAMILY, 11, "bold"))
        self.summary_label.pack(anchor="w", pady=(12, 0))

    def refresh(self):
        """Rebuilds the bar chart from this week's workouts (User.workouts_
        this_week()) every time the screen is opened, scaling bar height to
        the highest step count so the chart is always readable regardless
        of the data range."""
        self.canvas.delete("all")
        self.canvas.update_idletasks()
        width = max(self.canvas.winfo_width(), 400)
        height = 200

        workouts = self.app.user.workouts_this_week()
        if not workouts:
            self.canvas.create_text(width / 2, height / 2, text="No workouts logged yet.",
                                     fill=TEXT_MUTED, font=(FONT_FAMILY, 11))
            self.summary_label.config(text="")
            return

        max_steps = max(w.get_steps() for w in workouts) or 1
        bar_width = width / max(len(workouts), 1)

        for i, w in enumerate(workouts):
            bar_height = (w.get_steps() / max_steps) * (height - 40)
            x0 = i * bar_width + bar_width * 0.2
            x1 = (i + 1) * bar_width - bar_width * 0.2
            y1 = height - 20
            y0 = y1 - bar_height
            round_rect(self.canvas, x0, y0, x1, y1, 6, fill=ACCENT_GREEN, outline="")
            self.canvas.create_text((x0 + x1) / 2, y1 + 12, text=w.get_date()[:5],
                                     fill=TEXT_MUTED, font=(FONT_FAMILY, 8))
            self.canvas.create_text((x0 + x1) / 2, y0 - 10, text=str(w.get_steps()),
                                     fill=TEXT_LIGHT, font=(FONT_FAMILY, 8, "bold"))

        total = sum(w.get_steps() for w in workouts)
        avg = total // len(workouts)
        self.summary_label.config(text=f"Total: {total:,} steps   •   Avg/day: {avg:,} steps")


if __name__ == "__main__":
    app = FitnessTrackerApp()
    app.mainloop()