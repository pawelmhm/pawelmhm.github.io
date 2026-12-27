## Cold start: new process per page, ms

| page | obscura | headless-shell | chrome |
|---|--:|--:|--:|
| static | 18 (17-19) ok 10/10 | 156 (152-165) ok 10/10 | 566 (544-600) ok 10/10 |
| js+fetch | 24 (24-25) ok 10/10 | 166 (160-182) ok 10/10 | 569 (552-606) ok 10/10 |

## Kept open, local pages, ms from goto to the content being there

| page | obscura | headless-shell | chrome |
|---|--:|--:|--:|
| starting the browser | 60 (56-64) | 104 (98-111) | 268 (265-271) |
| static, ready | 22 (20-47) | 28 (25-35) | 80 (54-107) |
| static, load | 15 (14-39) | 21 (18-31) | 51 (40-72) |
| js+fetch, ready | 23 (22-35) | 28 (25-56) | 91 (68-126) |
| js+fetch, load | 16 (15-25) | 24 (21-43) | 60 (45-81) |

## Memory, MB (rounds where a page failed are left out of the five-page rows)

| state | obscura | headless-shell | chrome |
|---|--:|--:|--:|
| idle_mb | 26 (25-26) | 148 (145-148) | 402 (402-404) |
| five_pages_mb | 521 (508-527) | 663 (661-665) | 1,147 (1,145-1,149) |
| processes | 1 (1-1) | 11 (11-11) | 21 (21-21) |
| pages_ok | 5 (5-5) | 5 (1-5) | 5 (4-5) |

## Real websites: ms until the content is there (median of runs; n/N = runs that got it)

| site | obscura | headless-shell | chrome |
|---|--:|--:|--:|
| wikipedia | 436 | 134 | 323 |
| github-trending | 1,202 | 610 | 674 |
| svelte | 413 | 344 | 382 |
| pypi | 2,003 | 351 | 378 |
| angular | 718 | 258 | 290 |
| hackernews | 1,008 | 648 | 654 |
| books-shop | 1,687 | 535 | 768 |
| lobsters | 1,194 | 441 | 473 |
| npm | never (0/3) | never (0/3) | never (0/3) |
| bbc | 1,182 | 250 | 480 |
| crates | 1,301 | 975 | 1,356 |
| quotes-js | 1,258 | 930 | 987 |
| mdn | 1,096 | 213 | 199 |
| hn-search | 1,054 | 1,001 | 882 |
| guardian | 582 | 253 | 233 |
| coinmarketcap | 6,221 | 678 | 836 |
| arstechnica | 2,850 | 634 | 775 |
| python-docs | 357 | 222 | 308 |
| npr | 11,432 | 2,578 | 2,688 |
| react-dev | 1,448 | 258 | 307 |
| ikea | 4,611 | 744 | 1,210 |
| vue | 815 | 356 | 354 |
| stackoverflow | never (0/3) | never (0/3) | never (0/3) |
| github | 2,158 | 566 | 906 |

24 sites; all three browsers got the content every time on 22. On those:

| median over sites | obscura | headless-shell | chrome |
|---|--:|--:|--:|
| ready, ms | 1,198 | 488 | 567 |
| load, ms | 1,471 | 850 | 862 |
| sites with content in every run | 22/24 | 22/24 | 22/24 |

Obscura time / headless-shell time per site: median 2.97x, 1.05-9.18; Obscura faster on 0 of 22.

Obscura time / chrome time per site: median 2.42x, 0.96-7.44; Obscura faster on 1 of 22.

## Misses

- npm, obscura, run 1: status 403, load 222,  saw: Just a moment... | 261 chars
- npm, obscura, run 2: status 403, load 217,  saw: Just a moment... | 261 chars
- npm, obscura, run 3: status 403, load 227,  saw: Just a moment... | 261 chars
- npm, headless-shell, run 1: status 403, load 2246,  saw: Just a moment... | 261 chars
- npm, headless-shell, run 2: status 403, load 480,  saw: Just a moment... | 261 chars
- npm, headless-shell, run 3: status 403, load 453,  saw: Just a moment... | 261 chars
- npm, chrome, run 1: status 403, load 539,  saw: Just a moment... | 261 chars
- npm, chrome, run 2: status 403, load 517,  saw: Just a moment... | 261 chars
- npm, chrome, run 3: status 403, load 520,  saw: Just a moment... | 261 chars
- stackoverflow, obscura, run 1: status 403, load 226,  saw: Just a moment... | 265 chars
- stackoverflow, obscura, run 2: status 403, load 251,  saw: Just a moment... | 265 chars
- stackoverflow, obscura, run 3: status 403, load 265,  saw: Just a moment... | 265 chars
- stackoverflow, headless-shell, run 1: status 403, load 507,  saw: Page not found - Stack Overflow | 3160 chars
- stackoverflow, headless-shell, run 2: status 403, load 331,  saw: Page not found - Stack Overflow | 3160 chars
- stackoverflow, headless-shell, run 3: status 403, load 315,  saw: Page not found - Stack Overflow | 3160 chars
- stackoverflow, chrome, run 1: status 403, load 611,  saw: Just a moment... | 265 chars
- stackoverflow, chrome, run 2: status 403, load 399,  saw: Page not found - Stack Overflow | 4435 chars
- stackoverflow, chrome, run 3: status 403, load 383,  saw: Just a moment... | 265 chars
