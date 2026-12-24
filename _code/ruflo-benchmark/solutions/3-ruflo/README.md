# roombook

Shows available meeting rooms and books them. Python 3, standard library only.

    python3 -m roombook --db data.json room add Oak --capacity 4
    python3 -m roombook --db data.json book Oak 2027-03-01T09:00 2027-03-01T10:00 --by Ann
    python3 -m roombook --db data.json free Oak 2027-03-01

Every command prints JSON. A broken rule prints `{"error": CODE}` on stderr, exits with 1 and changes nothing.
Tests: `python3 -m unittest`.

## Commands

- `room add NAME --capacity N`, `room list`, `room remove NAME`. A room with bookings or waiting requests can't be
  removed (`room_in_use`).
- `book ROOM START END --by WHO [--people N]`. A booking may start at the moment another one ends. Ids are never reused.
  - `--repeat daily|weekly|monthly --count N` books N times, or not at all if one of them conflicts. Monthly repeats
    keep the day of the month; a month that is too short uses its last day (31 Jan, 28 Feb, 31 Mar).
  - `--wait` puts the request on the waiting list if the slot is taken, and prints `{"ids": [], "waiting": W}`.
    It can't be combined with `--repeat` (`bad_value`).
- `waitlist` shows the waiting requests, oldest first.
- `cancel ID [--series]` prints `{"cancelled": ID, "promoted": [ids]}`. `promoted` has the new bookings made from waiting
  requests that now fit. With `--series` the later bookings made by the same `book` command are cancelled too, and
  `cancelled` is a list. Repeats booked before this option existed aren't linked, so there it cancels only that booking.
- `list [--room ROOM] [--from DAY] [--to DAY] [--by WHO]`. `--by` ignores upper and lower case.
- `free ROOM DAY [--minutes N] [--open 07:30] [--close 18:00]` shows the free gaps.
- `export FILE.csv` and `import FILE.csv` use the columns `room,start,end,by,people`. Import skips bad rows and reports
  the line of the file where each one ends (the header is line 1).
- `report --from DAY --to DAY` shows the usage per room.

## Sharing a data file

Several people can use the same data file at once: commands take turns, using a lock file next to it (`data.json.lock`,
safe to leave there). Saving replaces the data file in one step, so a crash can't leave it half-written.
