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
- `book ROOM START END --by WHO [--people N]`. A booking may start at the moment another one ends.
  - `--repeat daily|weekly|monthly --count N` books a series. Monthly uses the last day of months that are too short.
  - `--wait` joins the waiting list if the slot is taken. It can't be combined with `--repeat`, and
    `--count` above 1 is still a `conflict`.
- `waitlist` shows the waiting requests, oldest first.
- `cancel ID [--series]`. `--series` also cancels the later bookings made by the same `book` command; bookings made
  before series were recorded are cancelled on their own. Waiting requests that now fit are booked, oldest first, and
  their new ids are printed as `promoted`. Ids are never reused.
- `list [--room ROOM] [--by WHO] [--from DAY] [--to DAY]`. `--by` ignores upper and lower case.
- `free ROOM DAY [--minutes N] [--open 07:30] [--close 18:00]` shows the free gaps.
- `import FILE.csv` and `export FILE.csv` use the columns `room,start,end,by,people`. Import reports the bad rows with
  the line of the file where each one ends.
- `report --from DAY --to DAY` shows the usage per room.

Several people can use the same data file at once: each command locks `FILE.lock` next to it (leave that file in place),
and saving replaces the data file in one step. The folder must therefore be writable.
