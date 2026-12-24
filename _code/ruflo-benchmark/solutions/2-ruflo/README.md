# roombook

Shows available meeting rooms and books them. Python 3, standard library only.

    python3 -m roombook --db data.json room add Oak --capacity 4
    python3 -m roombook --db data.json book Oak 2027-03-01T09:00 2027-03-01T10:00 --by Ann
    python3 -m roombook --db data.json free Oak 2027-03-01

Other commands:

- `room list`, `room remove NAME`: a room with bookings or waiting requests can't be removed (`room_in_use`).
- `book ... --repeat daily|weekly|monthly --count N` books a series. Monthly uses the last day of a month that is too short.
- `book ... --wait` joins the waiting list if the slot is taken. It can't be combined with `--repeat` or a `--count`
  above 1 (`bad_value`).
- `waitlist` prints the waiting requests, oldest first.
- `cancel ID` cancels a booking, then books every waiting request that now fits (`promoted`). `cancel ID --series` also
  cancels the later bookings made by the same `book` command; series booked before this option existed aren't known, so
  there it cancels only that booking.
- `list [--room NAME] [--from DAY] [--to DAY] [--by WHO]`: `--by` ignores upper and lower case.
- `free ROOM DAY [--minutes N] [--open 07:30] [--close 18:00]` shows the gaps between bookings.
- `export FILE.csv` writes all bookings, `import FILE.csv` reads them back. Both use UTF-8 and the header
  `room,start,end,by,people`. For a bad row, `import` gives the line of the file where the row ends.
- `report --from DAY --to DAY` shows the usage per room.

One booking may start when another ends. Ids are never reused.

Several people can use the same data file at once: each command waits for its turn, using a lock file next to the data
file (`data.json.lock`, safe to leave there), and the data file is replaced only once the new one is complete.

Every command prints JSON. A broken rule prints `{"error": CODE}` on stderr, exits with 1 and changes nothing.
Tests: `python3 -m unittest`.
