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
- `book ROOM START END --by WHO [--people N]`. A booking may start when another one ends.
  - `--repeat daily|weekly|monthly --count N` makes N bookings. Monthly uses the last day of months that are too short.
  - `--wait` puts the request on the waiting list if the slot is taken. It can't be combined with `--repeat` or a
    `--count` above 1 (`bad_value`).
- `cancel ID [--series]`. `--series` also cancels the later bookings made by the same `book` command (bookings made
  before this option existed count as single ones). Waiting requests that now fit are booked, oldest first; their new
  ids are in `promoted`. Ids are never reused.
- `waitlist` prints the waiting requests, oldest first.
- `list [--room ROOM] [--from DAY] [--to DAY] [--by WHO]`. `--by` ignores upper and lower case.
- `free ROOM DAY [--minutes N] [--open 07:30] [--close 18:00]` prints the free gaps.
- `export FILE.csv` and `import FILE.csv` use the columns `room,start,end,by,people`. `import` skips bad rows and
  reports for each the line of the file where it ends.
- `report --from DAY --to DAY` prints the usage per room.

## Data file

Several people can use the same data file at once: commands wait for each other, using a lock file next to it
(`data.json.lock`, which can stay there). Saving replaces the data file in one step, so a crash can't leave it half-written.
