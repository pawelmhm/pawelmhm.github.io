# roombook

Shows available meeting rooms and books them. Python 3, standard library only.

    python3 -m roombook --db data.json room add Oak --capacity 4
    python3 -m roombook --db data.json book Oak 2027-03-01T09:00 2027-03-01T10:00 --by Ann
    python3 -m roombook --db data.json free Oak 2027-03-01

Every command prints JSON. A broken rule prints `{"error": CODE}` on stderr, exits with 1 and changes nothing.
Tests: `python3 -m unittest`.

## Rooms

- `room add NAME --capacity N`, `room list`
- `room remove NAME` prints `{"removed": NAME}`. It fails with `room_in_use` if the room has any booking or waiting
  request, and with `unknown_room` if there is no such room.
- `free ROOM DATE [--minutes N] [--open 07:30] [--close 18:00]` shows the free gaps on a day.

## Booking

- `book ROOM START END --by WHO [--people N]` prints `{"ids": [...]}`. A booking may start at the minute another ends.
  Ids are never reused.
- `--repeat daily|weekly|monthly --count N` makes N bookings, or none if any of them conflicts. `monthly` keeps the day of
  the month and uses the last day of months that are too short (31 Jan, 28 Feb, 31 Mar). The duration stays the same.
- `--wait` puts the request on the waiting list if the slot is taken, and prints `{"ids": [], "waiting": W}`. It can't be
  combined with `--repeat` (`bad_value`). With `--count` above 1 it never waits, as one slot can't be booked twice.
- `waitlist` prints the waiting requests, oldest first.
- `cancel ID` prints `{"cancelled": ID, "promoted": [ids]}`. After a cancel, every waiting request that now fits is booked,
  oldest first; `promoted` has the new booking ids.
- `cancel ID --series` also cancels the later bookings made by the same `book` command, and prints the list of cancelled
  ids. Bookings made before this feature existed don't know their series, so only the booking itself is cancelled.
- `list [--room ROOM] [--from DATE] [--to DATE] [--by WHO]` lists bookings. `--by` ignores upper and lower case.

## CSV

- `export FILE.csv` writes all bookings with the header `room,start,end,by,people` and prints `{"exported": N}`.
- `import FILE.csv` reads the same format (UTF-8). Rows that break a rule are reported with the line of the file where the
  row ends; the header is line 1.

## Several people at once

Commands on the same data file wait for each other, using a lock file next to it (`data.json.lock`, safe to leave there).
Changes are written to a temporary file that then replaces the data file, so a crash can't leave it half-written.
