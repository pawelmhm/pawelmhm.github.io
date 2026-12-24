# roombook

Shows available meeting rooms and books them. Python 3, standard library only.

    python3 -m roombook --db data.json room add Oak --capacity 4
    python3 -m roombook --db data.json book Oak 2027-03-01T09:00 2027-03-01T10:00 --by Ann
    python3 -m roombook --db data.json free Oak 2027-03-01

- `room add NAME --capacity N`, `room list`, `room remove NAME`: a room with bookings or waiting requests can't be
  removed (`room_in_use`).
- `book ROOM START END --by WHO [--people N]`: a booking may start at the moment another one ends.
  - `--repeat daily|weekly|monthly --count N` makes a series. Monthly uses the same day each month, or the last day
    of months that are too short (31 Jan, 28 Feb, 31 Mar).
  - `--wait` puts the request on the waiting list if the slot is taken. It can't be combined with `--repeat`.
- `cancel ID [--series]`: `--series` also cancels the later bookings made by the same `book` command. Waiting requests
  that now fit are booked, oldest first, and their new ids are printed as `promoted`. Ids are never reused.
- `waitlist`: the waiting requests, oldest first.
- `list [--room ROOM] [--from DAY] [--to DAY] [--by WHO]`: `--by` ignores upper and lower case.
- `free ROOM DAY [--minutes N] [--open 07:30] [--close 18:00]`: the free gaps on a day.
- `export FILE.csv`, `import FILE.csv`: all bookings as CSV (UTF-8) with the header `room,start,end,by,people`. For a
  row that can't be imported, `line` is the line of the file where the row ends.
- `report --from DAY --to DAY`: usage per room.

Every command prints JSON. A broken rule prints `{"error": CODE}` on stderr, exits with 1 and changes nothing.

Several people can use the same data file at once: commands take turns using a lock on `data.json.lock`. Leave that file
in place. Everyone needs write access to the folder. Saving replaces the data file in one step, so a crash can't leave
it half-written.

Tests: `python3 -m unittest`.
