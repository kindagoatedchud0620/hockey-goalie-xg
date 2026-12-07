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
