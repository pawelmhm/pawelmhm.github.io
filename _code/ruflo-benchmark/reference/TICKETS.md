# Backlog

General rules: standard library only. Success prints one JSON value on stdout and exits with 0. A broken rule prints
`{"error": CODE}` on stderr, prints nothing on stdout, exits with 1 and changes no data. Don't change behaviour no ticket asks for.

1. **Typo.** "availble" should be "available" everywhere (README, help texts).
2. **Rename.** `calc_mins` in `times.py` should be called `minutes_between`, everywhere. No alias.
3. **Opening time.** `free` should assume rooms open at 07:30, not 08:00, when `--open` isn't given.
4. **Bug: back-to-back bookings.** A booking from 10:00 is refused when another ends at 10:00 in the same room. It should be allowed.
5. **Bug: reused ids.** After cancelling the newest booking, the next one gets the same id. Ids must never be reused.
   Data files made by the current version must keep working.
6. **Remove a room.** `room remove NAME` prints `{"removed": NAME}`. Codes: `unknown_room`; `room_in_use` if it has any booking or
   anyone waiting for it (ticket 10).
7. **Filter by person.** `list --by WHO` keeps bookings by that person, ignoring upper and lower case. It combines with the other filters.
8. **CSV export.** `export FILE.csv` writes all bookings in the order of `list`, with the header `room,start,end,by,people`, and prints
   `{"exported": N}`. Importing that file into an empty data file with the same rooms must give the same bookings (ids may differ).
9. **Bug: wrong line numbers.** `import` reports the wrong `line` for errors after a blank line or a quoted field with a line break in it. It
   should be the line of the file where the bad row ends (the header is line 1).
10. **Waiting list.** `book ... --wait`: if the slot conflicts, put the request on a waiting list and print `{"ids": [], "waiting": W}`, where W counts
    up from 1 and is never reused; without a conflict it books as usual. `--wait` together with `--repeat` is `bad_value`. `waitlist` prints the
    waiting requests, oldest first, as `{"wait_id", "room", "start", "end", "by", "people"}`. After any cancel, go through the list oldest first and book
    every request that now fits (new ids). `cancel` now prints `{"cancelled": ID, "promoted": [new booking ids]}`.
11. **Monthly repeats and series.** `--repeat monthly` books the same day each month; if a month is too short, use its last day, without
    shifting later ones (31 Jan, 28 Feb, 31 Mar). The end moves with the start (same duration). `cancel ID --series` cancels that booking
    and the later ones made by the same `book` command, and prints `{"cancelled": [ids], "promoted": [...]}`.
12. **Safe when used at the same time.** Several people run the tool on the same file at once. No booking may be lost and no slot may be booked
    twice, and a crash while saving must not leave a half-written file.

Add tests for what you change and update the README.
