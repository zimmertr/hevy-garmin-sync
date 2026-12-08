# Privacy

What the app reads, where it sends it, what it keeps, and how to disconnect it. The app runs on your own machine with your own keys. It sends nothing to this project's author, and it has no analytics.

## What it reads

| From | What | When |
|---|---|---|
| Hevy's public API | Your routines, routine folders and exercise templates. For last time's sets and Hevy Trainer, the workouts you saved, edited or deleted and an exercise's logged sets | Always, with `HEVY_API_KEY` |
| Hevy's private API | Your Hevy Trainer program, your username, weight unit and first weekday, the weights you own, the exercises you log in the other unit, and your logged workouts | Only with `HEVY_SESSION` set |
| Garmin Connect | Your unit system and time zone, your workout list, and your calendar from 31 days back through today | Always, with `GARMIN_TOKEN` |
| Apple's App Store | The newest Hevy version. The request says nothing about you | Once a day, only with `HEVY_SESSION` set |

[DATA.md](DATA.md) lists every call and when it is made.

## Where it goes

- **Garmin Connect, in your own account**: each routine and Hevy Trainer workout as a strength workout. That is its name and folder, its exercises, sets, reps, weights and rests, Hevy's name for each exercise in the set's note, and the Hevy id of the routine or Trainer template in the description. With `ENABLE_SCHEDULED_WORKOUTS` on, each routine and Hevy Trainer's next workout also get an entry on today's calendar. Last time's sets never reach Garmin.
- **The status page**: the same workouts, with last time's logged sets, to anyone who can reach its port, since it has no sign-in. Compose publishes it on your own machine only, and the chart inside the cluster only ([CONFIGURATION.md](CONFIGURATION.md)).
- **The log**: routine, folder and exercise names with their Hevy ids, and Hevy Trainer's weights. Never a key, token, cookie, password or email.
- **Hevy and Apple**: every request carries a `User-Agent` that names the app, its version and this repo.

The app never calls Strava. What your Garmin account does with a workout or a recording afterwards, such as forwarding an activity to Strava, is set in Garmin Connect.

## What it keeps

The app writes one folder, `DATA_DIR`, and only sign-in tokens go in it ([CONFIGURATION.md](CONFIGURATION.md#the-data-folder)): Garmin's current tokens, Hevy's current session when Hevy Trainer is on, and a hash of the value each started from. The app writes each file readable by its own user alone. No routine, workout or logged set is written to disk.

The status page's data and the last 5,000 log lines are held in memory and go when the app stops. The log also goes wherever your container runtime keeps logs.

The tokens stay until the service replaces them or you delete the folder. A Garmin workout stays until the app removes it, because its routine is gone from Hevy, or until you do.

## Disconnecting

The app has no command that removes what it made (spec S-3), so the last step is by hand.

1. Set `ENABLE_SCHEDULED_WORKOUTS=false`, unset `HEVY_SESSION` if you set it, and restart the app. Leave it running for a few minutes. It takes its entries off your Garmin calendar, removes Hevy Trainer's Garmin workouts and deletes the stored Hevy session.
2. Stop the app and delete its data, which is where the tokens are. `docker compose down -v` removes the container and the data volume. `helm uninstall hevy-garmin-sync` removes the pod and the chart's volume claim. A Secret or a claim you made yourself is yours to delete, and so is a volume your storage class keeps after its claim is gone.
3. Revoke your Hevy API key at https://developers.hevy.com/api-key. Anything using the key stops working at once.
4. In Garmin Connect, delete the routines' workouts. Each is named `Hevy: ...` or `Hevy/<folder>: ...`, and its description starts with `Synced from Hevy`. A copy in the watch's saved workouts stays until you delete it on the watch.

## Security problems

Report a flaw through the [security policy](https://github.com/zimmertr/hevy-garmin-sync/security/policy), not a public issue. When one exposes a Hevy key, a Hevy session or Hevy data, the maintainer tells Hevy as well.
