# Usage

What you see when it runs, and what to do when it breaks.

## In Garmin Connect and on the watch

- One strength workout per Hevy routine: `Hevy: {routine}` for a routine in no folder, `Hevy/{folder}: {routine}` for one in a folder.
- With Hevy Trainer on, one per Trainer workout: `Hevy/Trainer: Upper (C2-W2)`, with the cycle and week the Hevy app shows.
- Each has a three-line description that marks it as the app's. Don't edit it: without it the app no longer knows the workout and makes a new one.
- Every routine is on today's calendar, so the watch offers them when you start a strength activity. Of the Trainer workouts, only the one Hevy says is next is on the calendar. When that changes in Hevy, because you logged one or reordered them, the calendar follows within a minute. The others stay in the watch's saved workouts.
- With many workouts on today, the watch's prompt lists them all under "Dismiss" (eight, on 2026-11-10). Dismiss it and it comes back the next time you start a strength activity. Once you've done one of today's workouts, the prompt stops offering that one and keeps the others; it is still in the saved list. One evening the next Trainer workout was missing from the prompt as well, after another workout had been recorded that day (spec U-10); it was still in the saved list.
- A change in Hevy reaches Garmin Connect within a minute, and the watch at its next sync with your phone.
- Every set has a note, one page down from the main screen during the set. It starts with Hevy's name for the exercise, then shows what the watch's set-info screen shows, which is otherwise buried in the step list:

  ```text
  Seal Row (Dumbbell)
  Warm Up Set
  4-6 Reps
  35 lbs
  ```

  The watch's own screens always show Garmin's name for the exercise, because Garmin drops any other name the app sends, so the note is where Hevy's shows. The type is `Warm Up Set`, `Normal Set`, `Failure Set` or `Drop Set`. The target is the reps, a time such as `0:30`, or a distance such as `22 yd`. A weight is whole unless Hevy has a fraction (`17.5 lbs`), and an assisted exercise's weight reads `Assisted 20 lbs`.
- A Hevy Trainer exercise logged by weight and distance, such as Walking Lunge (Dumbbell), gets last session's weight and distance, as the Hevy app fills them in. Its set ends when you press Lap.
- A Hevy Trainer warm-up gets the rep range a step below the sets after it, as the Hevy app shows it since 3.3.0: 6-8 before sets of 8-12. At 4-6, the lowest, it gets the same range. Like every set with reps, it waits for the Lap press.
- A Hevy Trainer exercise new to its workout, after a rotation or a swap, starts from the last time you did it in any workout in the last 3 months, as the Hevy app does since 3.6.0, or from a share of your best one-rep max when that is heavier. In a deload week it gets 60% of that, like every other weight.
- An exercise swapped in a Trainer workout reaches Garmin only when you answer "Replace permanently?" with Yes. A swap for that workout only (No) stays on your phone, and the watch keeps the old exercise ([issue 44](https://github.com/zimmertr/hevy-garmin-sync/issues/44)). To do the new exercise from the watch, answer Yes, and swap back after the session. Routines work the same way: only an edit to the routine itself reaches Garmin, not an exercise replaced in a workout you've started from it.
- A unit set for one exercise in Hevy reaches Garmin at midnight, or after you save, edit or delete a workout, not within a minute. Press Sync now to send it at once.
- A routine deleted in Hevy leaves Garmin Connect and the calendar. The copy in the watch's saved workout list stays until you delete it on the watch.

## On the status page

Open `http://localhost:8080` under Compose, or the Service's address under Kubernetes (`kubectl port-forward svc/hevy-garmin-sync 8080` if it has none outside the cluster). The page has no sign-in: anyone who can reach the port sees your workouts and can press its buttons.

- **Sync now** reads Hevy and syncs all workouts to Garmin Connect. It writes what changed, tries again any workout Garmin refused, sends every workout to the watch again, and reads Hevy Trainer's preferences and logged workouts again. A hand edit in Garmin Connect stays.
- **Force sync** reads Hevy and overwrites all workouts on Garmin Connect, which undoes any hand edit there. Each workout keeps its place on the calendar. It also reads last time's sets for the status page from Hevy again.
- From a terminal, the same with `sync` and `sync --force`: `docker compose exec hevy-garmin-sync python3 -m hevy_garmin_sync sync`, or `kubectl exec deploy/hevy-garmin-sync -- python3 -m hevy_garmin_sync sync`.
- One sync a minute. Within a minute of the last one, the page and `sync` say how many seconds are left. A press while a sync runs joins it. While Garmin is making the app wait, the sync runs when the wait ends, and the page says so. Force sync stays on while a sync waits to start, and a press makes that sync forced. Once a sync runs it is too late, and `sync --force` says its force wasn't applied.
- No sync can run while Hevy's or Garmin's sign-in is rejected. The page turns both buttons off, and the API and `sync` answer `No sync can run:` with the fix. A rejected Hevy Trainer session doesn't stop routines from syncing.
- A sync costs about 3 Garmin calls per workout, and Garmin is known to block accounts that call too often. Use it when something looks wrong, not on a timer.
- Services: Hevy, Hevy Trainer and Garmin, each working, waiting with the reason and the next try, or sign-in rejected with the fix. The tab's title and icon turn yellow while one waits, and red while one is rejected or Garmin refuses a workout.
- The header shows the app's version and its Hevy Compatibility: the Hevy app version Trainer's rules match, linked to them. When Hevy has a newer version out, a yellow warning sign appears beside Hevy Compatibility, and Hevy Trainer reads "Warning" in yellow with the reason. Hovering the sign shows the reason too. Trainer still syncs, but a weight, rep range or warm-up may not match the Hevy app, so check them against the app before you lift until a release of this app catches up.
- A sync's result and the last daily run say how many workouts were written and deleted, and how many Garmin refused once any were. A manual sync that Garmin refused any of shows in red.
- Workouts: each one's schedule, when it last synced, links to Hevy and Garmin Connect, and Garmin's reason if it refused it, with the next try. Its exercises show the Garmin exercise each got, the sets, the rest and the weight, and with Hevy Trainer the direction, also beside "No weight". One matched by muscle group and equipment has "Report this match", which opens an issue with both exercises filled in.
- Under a workout's links, "Garmin Connect is in sync with Hevy." while Garmin and the workout's source work. While one of them has its sign-in rejected or waits, the line says so and that you see the workout as it was last synced.
- A workout marked "Not syncing" is one the app keeps in Garmin as it was while its source can't list it, such as the Trainer workouts after a restart with `HEVY_SESSION` rejected, or the routines of a folder in `INCLUDE_HEVY_FOLDERS`, or a routine in `INCLUDE_HEVY_ROUTINES`, that was renamed or deleted in Hevy. It shows its Garmin link and when it last synced, but no exercises, until the source works again.
- The log, under Workouts: the last 5,000 lines, 200 at a time, and folded, its newest line. "Errors and warnings only" hides INFO and DEBUG, and Copy log then copies only what is shown. Copy log works over plain HTTP too; if the browser still refuses, it says "Couldn't copy" and leaves the lines selected, so your keyboard's copy works. The page's own requests and the health checks aren't logged unless they fail.
- Settings, at the bottom: every variable, with the secrets shown only as set or unset. It is folded until you open it. The log and Settings each stay as you left them, open or folded, after a reload.

## In the log

A line about one workout starts with its name in brackets, as Garmin and the watch show it, then the facts. A line about a request starts with its service in brackets instead.

| Line | Means |
|---|---|
| `Sync: created 2, updated 0, deleted 0, scheduled 2, unscheduled 0, failed 0` | One per full run, and one per poll that changed something |
| `hevy-garmin-sync 0.18.13 (Hevy compatibility 3.6.0)` | The first line: the app's version, and the Hevy app version Trainer's rules match |
| `[Hevy Trainer] Hevy 3.6.1 is out, and the app follows Hevy 3.6.0's rules. ...` | At WARNING, once per new Hevy version: Trainer's numbers may not match the Hevy app until this app catches up, so check them against it |
| `Nothing changed in the last hour (60 polls)` | The app is alive and Hevy didn't change |
| `Hevy routine folder: id 42, title 'Push Pull Legs'` | At startup, every folder, for `INCLUDE_HEVY_FOLDERS` |
| `Hevy routine: id 1a2b3c4d, title 'Mobility'` | At startup, every routine, for `INCLUDE_HEVY_ROUTINES`. Logged only once it or `INCLUDE_HEVY_FOLDERS` is set |
| `Custom Hevy exercise 'My Cable Raise' (muscle group shoulders, equipment machine) is Garmin's SHOULDER_PRESS / SMITH_MACHINE_OVERHEAD_PRESS, by muscle group and equipment` | The Garmin exercise one of your own Hevy exercises got, logged the first time it syncs and when that changes. Ends `from CUSTOM_EXERCISE_MAP` when the variable chose it |
| `[Hevy/Trainer: Lower (C2-W3)] Goblet Squat: 80 lbs, no change, warm-ups 30, 50` | A Trainer prescription in one workout, logged when it is first worked out, when it changes, and again under the new name when the week turns |
| `[Hevy/Trainer: Upper (C2-W3)] Lat Pulldown (Cable): no weight, not logged in this workout yet` | Trainer gives that exercise no weight, and why |
| `Manual sync asked for (forced: every workout is rewritten)` | Sync now, Force sync or `sync` started a run. A plain one ends at `asked for`. A sync that waited for Garmin logs it when it starts, forced if a Force joined it while it waited |
| `No manual sync can run: ... rejected the app's credentials` | A sync was asked for just as Hevy's or Garmin's sign-in was rejected, so it ended without running. Fix the sign-in the line names and restart the app |
| `[Hevy/Push: Push A] Trying again, Garmin refused it before` | Another try at a workout Garmin refused earlier. If Garmin refuses it again, an ERROR line follows |
| `[Hevy/Legs: Leg Day] Deleted from Garmin` | At DEBUG: a workout whose routine is gone from Hevy, named as Garmin had it. `Created in Garmin` and `Updated in Garmin` are the same for a write |

## When it breaks

| You see | Do |
|---|---|
| It exits at startup naming a variable | Fix that variable. The message says how |
| The status page shows a sign-in rejected, or the pod isn't ready (`0/1`) | A sign-in was rejected. The app keeps running and leaves that service alone; the page and the log say which one, and the rows below say what to do. Set the new value, then restart the app |
| `login` says `Sign-in failed` and names a cloud server | Garmin blocks sign-ins from a lot of cloud IPs. Run `login` at home, even if the app runs in the cloud, and set `GARMIN_TOKEN` there |
| `[Garmin] Rejected the app's credentials` | Nothing reaches Garmin until it is fixed. Run `login` again and set `GARMIN_TOKEN` to the new value |
| `[Hevy] Rejected the app's credentials, check HEVY_API_KEY` | Nothing is read from Hevy until it is fixed. Make a new key at https://hevy.com/settings?developer. The key needs Hevy Pro |
| `[Hevy Trainer] Rejected the app's credentials` | Copy the `auth2.0-token` cookie from hevy.com again, in a private window you then close without logging out, and set `HEVY_SESSION` to it. Routines keep syncing meanwhile, and the Trainer workouts stay in Garmin as they were. If the app restarted with the session already rejected, it can't tell which Trainer workout is next: the one on today's calendar stays there until midnight, and none is added until the session works again |
| `... unreachable or failing ... Next try in N min` | Nothing. It retries by itself, waiting longer each time, up to 30 minutes. For Hevy and Hevy Trainer the line names the request, such as `[Hevy] routines` |
| `[Hevy Trainer] user_workouts_paged refused: HTTP 400. Next try in 1 min` | Hevy refused that one request. It is tried again after the same waits. If it keeps coming back, open an issue with the line |
| `... Rate limiting the app, waiting as long as it asked` | Nothing. It waits as long as Hevy or Garmin asked, even past 30 minutes. The line says how long |
| `[Garmin] Rate limiting the app` | Nothing. It waits at least 15 minutes |
| `[Hevy/Push: Push A] Garmin refused it: 61 steps, "Invalid workout". Next try 12:05, or when it changes in Hevy` | Garmin won't take that one workout. The others still sync. It is tried again 5 minutes later, then at gaps that double until midnight, then once a day at midnight; the line says when. A change in Hevy is tried at once, and so is a restart. Undo the change in Hevy and Garmin's reason leaves the status page at the next poll. Open an issue with the line |
| `No exercise map row for Hevy exercise ...` | A built-in Hevy exercise the map doesn't know. It still syncs, under the closest exercise by muscle group. Open an issue so it gets a proper row |
| `[Hevy Trainer] Program names no next workout` | Hevy didn't say which Trainer workout is next. Until it does, every Trainer workout not logged this week is on today, while calendar entries are on. Open an issue with the line |
| `[Hevy: Push] Garmin didn't send it to the watch: ...` | Garmin didn't put the workout in the watch's saved list, once for each workout until a send of it works. If it is on today's calendar, the watch still gets it from there. Check that the account has a watch that has synced with Garmin Connect |
| `[Hevy] Bench Press (Barbell) history refused: ...` | Hevy won't give that exercise's history, so the status page shows no last time for it. Everything still syncs |
| `'<folder>' in INCLUDE_HEVY_FOLDERS is gone` | The folder was renamed or deleted in Hevy. Its workouts are kept. Fix the variable and restart |
| `'<routine>' in INCLUDE_HEVY_ROUTINES is gone` | The routine was renamed or deleted in Hevy. Its workout is kept. Fix the variable and restart |
| A workout shows the wrong exercise name on the watch | For a built-in Hevy exercise, the map has a poor row for it. Open an issue or a PR against `src/hevy_garmin_sync/data/exercise_map.csv`. For one of your own, find its `Custom Hevy exercise` line and set `CUSTOM_EXERCISE_MAP` ([CONFIGURATION.md](CONFIGURATION.md)). The workout is rewritten and sent to the watch again |
| `CUSTOM_EXERCISE_MAP names CURL/CURLS, which Garmin doesn't have` | It exits at startup. Pick a category and an exercise from [`garmin_exercises.json`](../src/hevy_garmin_sync/data/garmin_exercises.json), in capitals as written there |
| `CUSTOM_EXERCISE_MAP entry '...' is not title-or-id=CATEGORY/NAME` | It exits at startup. Write the entry as `My Cable Raise=LATERAL_RAISE/CABLE_FRONT_RAISE`. A title with a comma in it goes by its exercise template id |
| `CUSTOM_EXERCISE_MAP names '...', a built-in Hevy exercise, and is ignored for it` | The variable is for your own exercises only. Remove the entry; if the built-in's Garmin exercise is wrong, open an issue |
| `sync` says `The app isn't running here: nothing answers on port 8080.` | Run it inside the app's container, as above. If the app runs, `HTTP_PORT` names another port there |
| Two copies of a workout in the watch's saved list | An old copy from before a delete. Remove it on the watch |
