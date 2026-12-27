# Profile folder and cache (Mac, local server, medians)

`node obscura_cache.mjs --runs 10`

## Start and load one page, ms

| Browser | Empty profile | Used profile | Profile after one page |
|---|--:|--:|---|
| obscura | 27 | 30 | 1 files, 0.0 MB |
| headless-shell | 148 | 147 | 55 files, 1.8 MB |
| chrome | 494 | 427 | 158 files, 2.7 MB |

## 12 cacheable scripts: visit time in ms (scripts downloaded)

| Browser | First visit | Again, same context | New context | New process, same profile |
|---|--:|--:|--:|--:|
| obscura | 57 (12) | 9 (0) | 52 (12) | 57 (12) |
| headless-shell | 101 (12) | 11 (0) | 96 (12) | 14 (0) |
| chrome | 101 (12) | 33 (0) | 109 (12) | 42 (0) |
