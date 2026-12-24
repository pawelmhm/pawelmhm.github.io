# roombook

Shows available meeting rooms and books them. Python 3, standard library only.

    python3 -m roombook --db data.json room add Oak --capacity 4
    python3 -m roombook --db data.json book Oak 2027-03-01T09:00 2027-03-01T10:00 --by Ann
    python3 -m roombook --db data.json free Oak 2027-03-01

More commands (each has `--help`):

- `room list`, `room remove NAME`: a room with bookings or waiting requests can't be removed (`room_in_use`).
- `book ... --repeat daily|weekly|monthly --count N` books a series. Monthly uses the last day of a month that is too short.
- `book ... --wait` joins the waiting list if the slot is taken; it can't be combined with `--repeat`. `waitlist` shows the
  list, oldest first. Every cancellation books the waiting requests that now fit and prints their new ids as `promoted`.
- `cancel ID` cancels one booking. `cancel ID --series` also cancels the later ones made by the same `book` command. Series
  booked before this option existed are not linked, so there it only cancels the one booking.
- `list [--room ROOM] [--by WHO] [--from DAY] [--to DAY]`: `--by` ignores upper and lower case.
- `free ROOM DAY [--minutes N] [--open 07:30] [--close 18:00]` shows the gaps; the times shown are the defaults.
- `export FILE.csv` and `import FILE.csv` use UTF-8 and the header `room,start,end,by,people`. Import skips bad rows and
  reports the line of the file where each one ends.
- `report --from DAY --to DAY` shows the usage per room.

A booking may start at the moment another one ends. Ids are never reused.

Several people can use the same data file at once: commands wait for each other using `data.json.lock`, which stays next to
the data file (don't delete it while the tool is in use). Everyone needs write access to the folder. Saving replaces the
file in one step, so a crash can't leave it half-written.

Every command prints JSON. A broken rule prints `{"error": CODE}` on stderr, exits with 1 and changes nothing.
Tests: `python3 -m unittest`.
