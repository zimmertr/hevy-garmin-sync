"""Hevy Trainer's program as planned workouts, with the weights the Hevy app would show (spec section 6, F-31, F-33).

The program comes from Hevy's private API without weights; trainer_rules.py
works them out from the user's logged workouts and preferences. What is read
when (F-4): the program on every poll; the preferences and the logged workouts
at startup, at local midnight, and after a workout was saved, edited or
deleted, which app.py learns from the public workout events and passes on with
`logged`. Only the workout the program says is next goes on today's calendar
(F-31, #25).
"""

import logging
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

from . import trainer_rules as rules
from .exercises import ExerciseMap
from .hevy import ASSISTED, WEIGHTED_BODYWEIGHT, Hevy
from .hevy_private import HevyPrivate, parse_time
from .previous import Previous
from .sync import Plans
from .trainer_rules import Prescription, RepRange
from .workout import TRAINER, Exercise, Set, Workout

log = logging.getLogger(__name__)

Json = dict[str, Any]
_FREQUENCY = re.compile(r"^\d+x$")
_WEIGHT_TYPES = ("weight_reps", *WEIGHTED_BODYWEIGHT)
# Logged by weight and distance, or weight and time: the Hevy app repeats the last session (F-46a).
_REPEATED_TYPES = ("short_distance_weight", "weight_duration")
_ONE_REP_MAX_WINDOWS_DAYS = (91, 365)  # the last 3 months, else the last 12 (F-46)
_LAST_SESSION_MONTHS = 3  # since Hevy 3.6.0, a new exercise looks this far back for its last session (F-46)
# How a prescription compares with the last session, in the words the log uses.
_DIRECTIONS = {
    "increase": "up",
    "decrease": "down",
    "none": "no change",
    "deload": "deload week",
    "new": "new exercise",
    "repeat": "as last time",
}
# Why an exercise gets no weight: the status page's words, then the log's fragment (O-3, #81).
Why = tuple[str, str]
_NOT_PLANNED: Why = ("Trainer plans no weight or rep range for it", "Trainer plans no weight or rep range")
_NO_WORKING_SET: Why = (
    "its last session has no working set, or no weight the equipment can load",
    "last session has no working set, or no weight the equipment can load",
)
_NOT_LOGGED: Why = ("it has not been logged in this workout yet", "not logged in this workout yet")
_NO_START: Why = (
    "it is new to this workout and nothing gives it a starting weight",
    "new to this workout, nothing gives it a starting weight",
)
_NO_REASON: Why = ("", "")


def template_name(template: Json) -> str:
    """The template's name; from its key when Hevy sends none ('full_body_3x_b' is 'Full Body').

    Hevy sent the key as the name too on 2026-11-10 ('upper_2x_a'), so a name in a key's form is
    read as a key.
    """
    name, key = str(template.get("name") or ""), str(template.get("key") or "")
    if name and not any(_FREQUENCY.match(token) for token in name.split("_")):
        return name
    words = []
    for token in (key or name).split("_"):
        if _FREQUENCY.match(token):
            break
        words.append(token.capitalize())
    return " ".join(words) or key or name or "Workout"


def shape(value: Any) -> Any:
    """A reply's keys and types with every value left out, safe to log."""
    if isinstance(value, dict):
        return {str(key): shape(item) for key, item in value.items()}
    if isinstance(value, list):
        return [shape(value[0])] if value else []
    return type(value).__name__


def _units(reply: Any) -> dict[str, str]:
    """Per-exercise unit overrides from the units reply, a list of rows (U-15, seen 2026-11-11).

    A reply or row of another shape is skipped, so a change on Hevy's side falls back to the account's unit.
    """
    rows = reply
    if isinstance(reply, dict):
        rows = next((v for v in reply.values() if isinstance(v, list)), [])
    found = {}
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict):
            unit = row.get("weight_unit") or row.get("unit")
            if row.get("exercise_template_id") and unit in ("kg", "lbs"):
                found[str(row["exercise_template_id"])] = unit
    return found


class Trainer:
    def __init__(
        self,
        private: HevyPrivate,
        public: Hevy,
        exercises: ExerciseMap,
        now: Callable[[], datetime],  # the current time in the user's zone
        previous: Previous | None = None,  # None: ENABLE_PREVIOUS_VALUES is false
        *,
        scheduled: bool = True,  # ENABLE_SCHEDULED_WORKOUTS, for what the log says of the calendar (F-30a)
    ) -> None:
        self._private = private
        self._public = public
        self._exercises = exercises
        self._now = now
        self._previous = previous
        self._scheduled = scheduled
        self._read_on: date | None = None
        self._logged_since_read = False
        self._units_shape_said = False
        self._user: Json = {}
        self._available: Json = {}
        self._overrides: dict[str, str] = {}
        self._workouts: list[Json] = []
        self._workouts_since: datetime | None = None
        self._histories: dict[str, list[Json]] = {}  # an exercise new to its workout: its last 12 months (F-46)
        self._said: dict[str, str] = {}
        self._no_program_said = False
        self._no_next_said = False

    @property
    def private_calls(self) -> int:
        """How many calls Hevy's private API has had, for the per-poll DEBUG line."""
        return self._private.calls

    def check(self) -> None:
        """At startup: one call with the session, so a rejected one shows before the loop (section 11)."""
        self._private.user_preferences()

    def logged(self) -> None:
        """A workout was saved, edited or deleted. Kept until the workouts are read again, so a failure
        in between, or Trainer's own wait after one, does not lose it."""
        self._logged_since_read = True

    def plans(self) -> Plans:
        now = self._now()
        program = self._private.program()
        if program is None:
            if not self._no_program_said:
                self._no_program_said = True
                log.info("This Hevy account has no Hevy Trainer program; syncing routines only")
            return Plans(TRAINER, ())
        self._no_program_said = False

        created = parse_time(program.get("created_at")) or now
        if self._logged_since_read or self._read_on != now.date() or self._workouts_since != created:
            self._read_inputs(created)
            self._read_on = now.date()
            self._logged_since_read = False

        zone = now.tzinfo or UTC
        first_weekday = str(self._user.get("first_weekday") or "monday")
        deloads = bool(program.get("deloads_enabled"))

        def week_of(moment: datetime) -> int:
            return rules.program_week(created, moment, first_weekday, zone)

        def in_deload(moment: datetime) -> bool:
            return rules.is_deload_week(week_of(moment), deloads)

        week = week_of(now)
        label = f"(C{rules.cycle(week, deloads)}-W{rules.week_of_cycle(week, deloads)})"
        deload = rules.is_deload_week(week, deloads)
        this_week = rules.week_start(now, first_weekday, zone)

        workouts = []
        done = set()
        templates = sorted(program.get("templates") or [], key=lambda t: t.get("index") or 0)
        for template in templates:
            template_id = str(template.get("id") or "")
            if not template_id:
                continue
            # This template's logged sessions, each with its start, oldest first.
            sessions = sorted(
                (
                    (started, logged)
                    for logged in self._workouts
                    if logged.get("trainer_workout_template_id") == template_id
                    and (started := parse_time(logged.get("start_time"))) is not None
                ),
                key=lambda session: session[0],
            )
            if any(started.astimezone(zone).date() >= this_week for started, _ in sessions):
                done.add(template_id)  # logged this week: the calendar rule when Hevy names no next workout (F-33)
            history = [logged for started, logged in sessions if not in_deload(started)]
            title = f"{template_name(template)} {label}"
            name = f"Hevy/Trainer: {title}"  # as Garmin and the watch show it, which each exercise's line starts with
            exercises = tuple(
                self._exercise(template_id, name, planned, history, deload, in_deload, now)
                for planned in sorted(template.get("exercises") or [], key=lambda e: e.get("index") or 0)
            )
            workouts.append(Workout(TRAINER, template_id, name, exercises, title=title))
        return Plans(TRAINER, workouts, off_calendar=self._off_calendar(program, templates, workouts, done))

    def _off_calendar(
        self, program: Json, templates: list[Json], workouts: list[Workout], done: set[str]
    ) -> frozenset[str]:
        """Every workout but the one Hevy would start next (F-31, #25).

        `next_workout_index` counts the templates in their `index` order. When
        it names no workout, the week's logged workouts are off instead (F-33),
        so the calendar still shows what is left to do.
        """
        if not workouts:
            return frozenset()
        index = program.get("next_workout_index")
        chosen = ""
        if isinstance(index, int) and not isinstance(index, bool) and 0 <= index < len(templates):
            chosen = str(templates[index].get("id") or "")
        if not chosen:
            if not self._no_next_said:
                self._no_next_said = True
                log.warning(
                    "[Hevy Trainer] Program names no next workout: next_workout_index %r%s",
                    index,
                    ". Every workout not logged this week on today's calendar" if self._scheduled else "",
                )
            return frozenset(done)
        self._no_next_said = False
        return frozenset(w.source_id for w in workouts if w.source_id != chosen)

    def _read_inputs(self, program_created: datetime) -> None:
        self._user = self._private.user_preferences()
        self._available = self._private.trainer_preferences().get("availableWeights") or {}
        overrides = self._private.unit_overrides()
        if not self._units_shape_said:
            self._units_shape_said = True
            log.info("Hevy's per-exercise units reply has this shape (values left out): %s", shape(overrides))
        self._overrides = _units(overrides)
        self._workouts = self._private.workouts_since(str(self._user.get("username") or ""), program_created)
        self._workouts_since = program_created
        self._histories = {}

    def _exercise(
        self,
        template_id: str,
        workout: str,
        planned: Json,
        history: list[Json],
        deload: bool,
        in_deload: Callable[[datetime], bool],
        now: datetime,
    ) -> Exercise:
        exercise_id = str(planned.get("exercise_template_id") or "")
        details = self._public.template(exercise_id) or {}
        title = str(details.get("title") or planned.get("title") or exercise_id)
        garmin = self._exercises.find(exercise_id, title, lambda: details)
        bounds = planned.get("rep_range") or {}
        rep_range: RepRange | None = None
        if bounds.get("start") and bounds.get("end"):
            rep_range = (int(bounds["start"]), int(bounds["end"]))

        prescription, (why_not, said_why) = self._prescribe(
            exercise_id, details, planned, rep_range, history, deload, in_deload, now
        )
        self._say(template_id, exercise_id, f"[{workout}] {title}", prescription, said_why)
        if details.get("type") in _REPEATED_TYPES:
            rep_range = None  # the Hevy app shows the distance or time, not the program's rep range (TJ, 2026-11-17)
        elif prescription and prescription.rep_range:
            rep_range = prescription.rep_range
        weight_kg = prescription.weight_kg if prescription else None
        warmups_kg = prescription.warmups_kg if prescription else ()
        repeated = prescription.repeated if prescription else ()
        set_count = int(planned.get("set_count") or 0)

        # Since Hevy 3.3.0 a warm-up is a rung below the working sets' range; until then it had theirs (F-22).
        warmup_range = rules.warmup_rep_range(rep_range) if rep_range else None
        warmup_sets = [
            Set(kind="warmup", rep_range=warmup_range, weight_kg=warmups_kg[i] if i < len(warmups_kg) else None)
            for i in range(int(planned.get("warmup_set_count") or 0))
        ]
        if repeated:
            # Set by set as last time; a set more than last time repeats its last.
            working = [
                Set(weight_kg=r.weight_kg, meters=r.meters, seconds=r.seconds)
                for r in (repeated[min(i, len(repeated) - 1)] for i in range(set_count))
            ]
        else:
            working = [Set(rep_range=rep_range, weight_kg=weight_kg)] * set_count
        rest = planned.get("rest_seconds")
        return Exercise(
            title=title,
            category=garmin.category,
            name=garmin.name,
            sets=(*warmup_sets, *working),
            rest_seconds=int(rest) if rest else None,
            assisted=details.get("type") in ASSISTED,
            previous=self._previous.sets(exercise_id, title) if self._previous else (),
            chosen_by=garmin.chosen_by,
            direction=_DIRECTIONS.get(prescription.direction) if prescription else None,
            no_weight=None if prescription else why_not,
        )

    def _prescribe(
        self,
        exercise_id: str,
        details: Json,
        planned: Json,
        rep_range: RepRange | None,
        history: list[Json],
        deload: bool,
        in_deload: Callable[[datetime], bool],
        now: datetime,
    ) -> tuple[Prescription | None, Why]:
        """Trainer's prescription for one exercise, or None and the reason there is none (F-46a)."""
        if planned.get("kind") != "resistance" or rep_range is None:
            return None, _NOT_PLANNED
        kind = details.get("type")
        set_count = int(planned.get("set_count") or 0)
        logs = []
        for logged in history:
            done = next(
                (e for e in logged.get("exercises") or [] if e.get("exercise_template_id") == exercise_id), None
            )
            if done is not None:
                logs.append(
                    [
                        # The private API calls a set's type its `indicator`.
                        {
                            "type": s.get("indicator") or s.get("type"),
                            "reps": s.get("reps"),
                            "weight_kg": s.get("weight_kg"),
                            "distance_meters": s.get("distance_meters"),
                            "duration_seconds": s.get("duration_seconds"),
                        }
                        for s in done.get("sets") or []
                    ]
                )
        if kind == "reps_only":
            return rules.next_rep_range(logs, set_count, rep_range, deload), _NO_REASON
        unit = self._overrides.get(exercise_id) or ("lbs" if self._user.get("weight_unit") == "lbs" else "kg")
        if kind in _REPEATED_TYPES:
            if not logs:
                return None, _NOT_LOGGED
            repeated = rules.repeat(logs[-1], unit)
            return repeated, _NO_REASON if repeated else _NO_WORKING_SET
        gear = rules.equipment(details.get("equipment"), unit, self._available)
        if kind not in _WEIGHT_TYPES or gear is None:
            what = f"a {kind or 'unknown'} exercise on {details.get('equipment') or 'unknown'} equipment"
            return None, (f"Trainer suggests no weight for {what}", f"Trainer suggests none for {what}")
        warmups = rules.warmup_count(planned.get("warmup_set_count"))
        if logs:
            found = rules.next_weight(logs, set_count, rep_range, warmups, gear, deload)
            return found, _NO_REASON if found else _NO_WORKING_SET
        # New to this workout: a share of the one-rep max, which only weight and reps have, and since Hevy 3.6.0
        # what its last session in any workout earns (F-46).
        rows = self._history(exercise_id, now)
        best = _best_one_rep_max(rows, now) if kind == "weight_reps" else None
        last = _last_session(rows, rules.months_before(now, _LAST_SESSION_MONTHS), in_deload)
        found = rules.starting_weight(best, last, set_count, rep_range, warmups, gear, deload)
        return found, _NO_REASON if found else _NO_START

    def _history(self, exercise_id: str, now: datetime) -> list[Json]:
        """The exercise's sets of the last 12 months: one call per exercise, kept until the next logged workout."""
        if exercise_id not in self._histories:
            longest = timedelta(days=max(_ONE_REP_MAX_WINDOWS_DAYS))
            self._histories[exercise_id] = self._public.exercise_history(exercise_id, now - longest, now)
        return self._histories[exercise_id]

    def _say(self, template_id: str, exercise_id: str, said: str, found: Prescription | None, why_not: str) -> None:
        """Log each exercise's prescription at INFO when it is first worked out and whenever it changes (O-3).

        `said` is the workout's name in brackets and the exercise's. The name
        carries the cycle and week, so a new week logs every exercise again.
        """
        if found is None:
            text = f"{said}: no weight, {why_not}"
        elif found.rep_range:
            text = f"{said}: {found.rep_range[0]}-{found.rep_range[1]} reps, {_DIRECTIONS[found.direction]}"
        elif found.weight is None:
            text = f"{said}: {_DIRECTIONS[found.direction]}"
        else:
            text = f"{said}: {found.weight:g} {found.unit}, {_DIRECTIONS[found.direction]}"
            if found.warmups:
                text += ", warm-ups " + ", ".join(f"{w:g}" for w in found.warmups)
        key = f"{template_id}/{exercise_id}"
        if self._said.get(key) != text:
            self._said[key] = text
            log.info("%s", text)


def _best_one_rep_max(rows: list[Json], now: datetime) -> float | None:
    """The best estimated one-rep max over the last 3 months, else the last 12, in kilograms (F-46)."""
    best = None
    for days in _ONE_REP_MAX_WINDOWS_DAYS:
        since = now - timedelta(days=days)
        estimates = [
            rules.one_rep_max_kg(float(s.get("weight_kg") or 0), int(s.get("reps") or 0))
            for s in rows
            if s.get("set_type") != "warmup" and (parse_time(s.get("workout_start_time")) or since) >= since
        ]
        best = max(estimates, default=0.0) or None
        if best:
            break
    return best


def _last_session(rows: list[Json], since: datetime, in_deload: Callable[[datetime], bool]) -> list[Json]:
    """The sets of the newest workout since `since` that holds the exercise, a deload week's left out (F-46).

    Warm-ups count toward choosing it, as the Hevy app counts any workout that
    holds the exercise. An exercise done twice in one workout is one session.
    """
    sessions: dict[str, tuple[datetime, list[Json]]] = {}
    for row in rows:
        started = parse_time(row.get("workout_start_time"))
        if started is None or started < since or in_deload(started):
            continue
        session = sessions.setdefault(str(row.get("workout_id") or ""), (started, []))
        session[1].append({"type": row.get("set_type"), "reps": row.get("reps"), "weight_kg": row.get("weight_kg")})
    return max(sessions.values(), key=lambda session: session[0], default=(since, []))[1]
