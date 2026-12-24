# roombook

Shows available meeting rooms and books them. Python 3, standard library only.

    python3 -m roombook --db data.json room add Oak --capacity 4
    python3 -m roombook --db data.json book Oak 2027-03-01T09:00 2027-03-01T10:00 --by Ann
    python3 -m roombook --db data.json free Oak 2027-03-01

## Commands

- `room add NAME --capacity N`, `room list`, `room remove NAME`. A room with bookings or waiting requests can't be
  removed (`room_in_use`).
- `book ROOM START END --by WHO [--people N]`. A booking may start at the moment another one ends.
  - `--repeat daily|weekly|monthly --count N` books a series. Monthly uses the last day of months that are too short
    (31 Jan, 28 Feb, 31 Mar).
  - `--wait` puts the request on the waiting list if the slot is taken, and prints `{"ids": [], "waiting": W}`. It can't
    be combined with `--repeat` (`bad_value`).
- `waitlist` shows the waiting requests, oldest first.
- `cancel ID [--series]` cancels a booking; `--series` also cancels the later ones made by the same `book` command
  (bookings made before series were recorded are cancelled alone). Waiting requests that now fit are booked, oldest
  first, and their new ids are printed as `promoted`. Ids are never reused.
- `list [--room ROOM] [--from DAY] [--to DAY] [--by WHO]`. `--by` ignores upper and lower case.
- `free ROOM DAY [--minutes N] [--open 07:30] [--close 18:00]` shows the available gaps.
- `export FILE.csv` writes all bookings with the header `room,start,end,by,people`; `import FILE.csv` reads such a file.
  Rows that can't be booked are reported with the line of the file where they end.
- `report --from DAY --to DAY` shows the usage per room.

## Sharing the data file

Several people can use the same data file at once: each command waits for its turn, using a lock file next to the data
file (`data.json.lock`, safe to leave there). Saving replaces the data file in one step, so a crash can't leave half a
file. Everyone needs write access to the folder.

## Output and tests

Every command prints JSON. A broken rule prints `{"error": CODE}` on stderr, exits with 1 and changes nothing.
Tests: `python3 -m unittest`.
