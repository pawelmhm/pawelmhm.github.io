# roombook

Shows available meeting rooms and books them. Python 3 on Linux or macOS, standard library only.

    python3 -m roombook --db data.json room add Oak --capacity 4
    python3 -m roombook --db data.json book Oak 2027-03-01T09:00 2027-03-01T10:00 --by Ann
    python3 -m roombook --db data.json free Oak 2027-03-01

Every command prints JSON. A broken rule prints `{"error": CODE}` on stderr, exits with 1 and changes nothing.
Tests: `python3 -m unittest`.

## Commands

- `room add NAME --capacity N`, `room list`, `room remove NAME`. A room with bookings or waiting requests can't be
  removed (`room_in_use`).
- `book ROOM START END --by WHO [--people N]`. A booking may start at the minute another one ends.
  - `--repeat daily|weekly|monthly --count N` books a series. Monthly uses the last day of months that are too short
    (31 Jan, 28 Feb, 31 Mar).
  - `--wait` joins the waiting list if the slot is taken: `{"ids": [], "waiting": W}`. It can't be combined with
    `--repeat` (`bad_value`).
- `cancel ID [--series]` cancels a booking, then books every waiting request that now fits, oldest first:
  `{"cancelled": ID, "promoted": [new ids]}`. With `--series` it also cancels the later bookings made by the same
  `book` command, and `cancelled` is a list. Repeats booked before this option existed are not known as a series, so
  there only the given booking is cancelled.
- `waitlist` prints the waiting requests, oldest first.
- `list [--room ROOM] [--from DAY] [--to DAY] [--by WHO]`. `--by` ignores upper and lower case.
- `free ROOM DAY [--minutes N] [--open HH:MM] [--close HH:MM]` shows the gaps, by default between 07:30 and 18:00.
- `export FILE.csv` writes all bookings with the header `room,start,end,by,people`; `import FILE.csv` reads such a
  file. For each row it can't book, `import` reports the line of the file where that row ends. Files are UTF-8.
- `report --from DAY --to DAY` prints the usage per room.

Ids are never reused.

## Data file

Several people can use the same data file at once: each command locks `FILE.lock` next to it (leave that file there)
and replaces the data file in one step, so everybody needs write access to the folder.
