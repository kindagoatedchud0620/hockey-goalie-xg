# NHL play-by-play field notes

Checked against real game 2024020001 (2024-25, game 1) using `src/inspect_one_game.py`.

## Where each field lives

| Plan name | Real location | Notes |
|---|---|---|
| `xCoord`, `yCoord`, `zoneCode` | `play.details` | On shot events. |
| `shotType` | `play.details` | Values: wrist, slap, snap, tip-in, backhand (and more). |
| `shootingPlayerId` | `play.details` | Shooter. Plan name `shooter_id`. |
| `goalieInNetId` | `play.details` | Goalie facing the shot. Missing = empty net. |
| shooting team | `play.details.eventOwnerTeamId` | **No `shootingTeamId` field exists.** |
| `situationCode` | `play` (top level, not in details) | 4 digits: away goalie, away skaters, home skaters, home goalie. |
| `homeTeamDefendingSide` | `play` (top level, per play) | Values: `left` / `right`. Not a game-level key. |
| period | `play.periodDescriptor.number`, `periodType` | `REG`, `OT`, `SO`. |
| time | `play.timeInPeriod` ("MM:SS") | |

## Which event types count as shots

- `shot-on-goal`: a save or a shot that hits the net.
- `goal`: **its own event type.** A goal is not also a `shot-on-goal` event. So shots on goal = `shot-on-goal` + `goal`.
- `missed-shot`, `blocked-shot`: not shots on goal. Excluded.

## Empty net

- `goalieInNetId` missing on the event, and/or home or away goalie digit = 0 in `situationCode`.
- Example: `situationCode` `1560` (home has 6 skaters, home goalie pulled).

## Penalty shots and shootouts

- Penalty shots: no event flag. They show up as 1 skater vs 0 skaters in `situationCode`
  (172 such shots over 5 seasons, 30% scored, which matches normal penalty-shot success).
  Rule: drop any shot where either side has fewer than 3 skaters (also drops 1 odd 0-vs-1 row).
- Shootout: `periodDescriptor.periodType == "SO"`. Excluded.
- Goal events name the shooter `scoringPlayerId`, not `shootingPlayerId`.

## MoneyPuck (checked against real files, 2022, 2023, 2024)

Source: `https://moneypuck.com/data.htm`, which links the shot files at
`https://peter-tanner.com/moneypuck/downloads/shots_{year}.zip`. The year is the season's starting year
(`shots_2023.zip` = 2023-24), same as our `season`. Downloaded by `src/download_moneypuck.py` to
`data/external/moneypuck/` (not in git). 2025 is never downloaded.

**Terms (from the page):** "The data below is free to use for non-commercial purposes and by journalists for ad-hoc
use. Please clearly credit MoneyPuck.com in all cases where you are showing anything using our data as an input."
Other uses: ask them. "Non-approved scraping of the MoneyPuck website will be blocked." So we fetch only the
three files the page lists, once each. This project is non-commercial. The report must say "Source: MoneyPuck.com".

**Columns we rely on** (the file has 124 columns, one row per shot attempt, about 120,000 a season):
| need | column | notes |
|---|---|---|
| shot id | `shotID` | row order inside a game follows time; used only as a tie-break order |
| game | `game_id` | 5 digits, e.g. `20001`. Our `game_id` `2023020001` = last 5 digits. Playoffs start at 30001. |
| period | `period` | 1 to 4, and 5 = shootout |
| time | `time` | whole seconds since the START OF THE GAME (not of the period). Same as our `game_seconds`. |
| event | `event` | `SHOT` (on goal, saved), `GOAL`, `MISS` (off target). No blocked shots. |
| on goal | `shotWasOnGoal` | 1 for `SHOT` and `GOAL`, 0 for `MISS` |
| goal | `goal` | 0 or 1 |
| shooter | `shooterPlayerId` | a float, same NHL player id as our `shooter_id`. A few are empty (3 in 2022, 0 in 2023) |
| xG | `xGoal` | MoneyPuck's probability of a goal for every attempt, so its mean (about 0.072) is below the on-goal goal rate (about 0.097). It is NOT on a shots-on-goal footing, hence the conversion in D39. |
| empty net | `shotOnEmptyNet` | 1 for 843 rows in 2023; also `homeEmptyNet`, `awayEmptyNet` |
| playoffs | `isPlayoffGame` | 0 or 1 |
| season | `season` | starting year |
Nothing needed was missing. Our filter on their side: `isPlayoffGame == 0`, `shotWasOnGoal == 1`, `shotOnEmptyNet == 0`, `period <= 4`, shooter id present.
