# Load times by HTTP version, 12 sites every engine loaded

## Content ready, ms (median of visits)

| Site | headless-shell | headless-shell-h1 | obscura | obscura2 |
|---|--:|--:|--:|--:|
| wikipedia | 9927 | 148 | 395 | 533 |
| npr | 3628 | 2626 | 7587 | 21986 |
| mdn | 224 | 151 | 1126 | 699 |
| svelte | 349 | 321 | 521 | 355 |
| github | 641 | 572 | 2071 | 1010 |
| python-docs | 174 | 224 | 371 | 526 |
| books-shop | 547 | 549 | 1833 | 1420 |
| hackernews | 663 | 746 | 1223 | 1036 |
| react-dev | 316 | 259 | 1355 | 949 |
| coinmarketcap | 456 | 472 | 5966 | 2554 |
| bbc | 463 | 514 | 3858 | 3980 |
| pypi | 257 | 358 | 2560 | 8426 |
| **median of sites** | **460** | **415** | **1594** | **1023** |

- headless-shell-h1 / headless-shell: median ratio 0.96, slower on 6 of 12 sites
- obscura / headless-shell: median ratio 3.29, slower on 11 of 12 sites
- obscura2 / headless-shell: median ratio 3.02, slower on 11 of 12 sites

## Load event, ms (median of visits)

| Site | headless-shell | headless-shell-h1 | obscura | obscura2 |
|---|--:|--:|--:|--:|
| wikipedia | 10070 | 400 | 5681 | 474 |
| npr | 5838 | 4960 | 12178 | 21942 |
| mdn | 411 | 408 | 1043 | 680 |
| svelte | 432 | 608 | 948 | 328 |
| github | 838 | 823 | 1591 | 988 |
| python-docs | 192 | 265 | 386 | 502 |
| books-shop | 998 | 1448 | 2354 | 1391 |
| hackernews | 1013 | 1272 | 1524 | 1006 |
| react-dev | 626 | 669 | 2103 | 901 |
| coinmarketcap | 1193 | 1094 | 15388 | 1460 |
| bbc | 5918 | 816 | 3871 | 3434 |
| pypi | 6102 | 4452 | 4226 | 8400 |
| **median of sites** | **1006** | **820** | **2228** | **997** |

- headless-shell-h1 / headless-shell: median ratio 0.99, slower on 5 of 12 sites
- obscura / headless-shell: median ratio 2.05, slower on 9 of 12 sites
- obscura2 / headless-shell: median ratio 1.30, slower on 8 of 12 sites

Failed visits: headless-shell 7, headless-shell-h1 7, obscura 3, obscura2 6

Requests by protocol: headless-shell {'h2': 1018, '?': 731, 'h3': 121}; headless-shell-h1 {'http/1.1': 1131, '?': 550}; obscura {}; obscura2 {}
