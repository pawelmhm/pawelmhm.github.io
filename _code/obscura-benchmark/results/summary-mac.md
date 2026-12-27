## Cold start: new process per page, ms

| page | obscura | headless-shell | chrome |
|---|--:|--:|--:|
| static | 12 (11-31) ok 10/10 | 148 (134-189) ok 10/10 | 477 (389-671) ok 10/10 |
| js+fetch | 13 (13-15) ok 10/10 | 144 (129-166) ok 10/10 | 461 (411-705) ok 10/10 |

## Kept open, local pages, ms from goto to the content being there

| page | obscura | headless-shell | chrome |
|---|--:|--:|--:|
| starting the browser | 22 (22-22) | 66 (66-66) | 225 (225-225) |
| static, ready | 9 (8-19) | 10 (9-13) | 25 (15-47) |
| static, load | 5 (4-8) | 5 (5-8) | 17 (7-28) |
| js+fetch, ready | 9 (8-18) | 7 (7-12) | 28 (17-55) |
| js+fetch, load | 5 (5-10) | 6 (5-9) | 16 (13-29) |

## Memory, MB (rounds where a page failed are left out of the five-page rows)

| state | obscura | headless-shell | chrome |
|---|--:|--:|--:|
| idle_mb | 10 (10-10) | 40 (40-40) | 182 (177-183) |
| five_pages_mb | 462 (461-464) | 647 (646-648) | 1,113 (1,102-1,124) |
| processes | 1 (1-1) | 9 (9-9) | 27 (27-27) |
| pages_ok | 5 (1-5) | 5 (1-5) | 5 (2-5) |

