# One small change, then one size read: ms, median

| What changes | headless shell, 250 rows | headless shell, 1000 rows | headless shell, 4000 rows | Obscura, 250 rows | Obscura, 1000 rows | Obscura, 4000 rows |
|---|--:|--:|--:|--:|--:|--:|
| nothing, only read | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| title attribute (no visual effect) | 0.000 | 0.000 | 0.000 | 6.50 | 30 | 129 |
| text colour | 0.000 | 0.000 | 0.000 | 6.50 | 30 | 131 |
| text of one element | 0.005 | 0.005 | 0.005 | 6.50 | 30 | 140 |
| text in a box outside the flow | 0.005 | 0.005 | 0.005 | 6.50 | 31 | 142 |
| height of one element | 0.005 | 0.005 | 0.005 | 6.50 | 30 | 131 |
| innerHTML of one element | 0.010 | 0.010 | 0.010 | 8.00 | 37 | 160 |
| add and remove one element | 0.005 | 0.005 | 0.005 | 6.50 | 30 | 132 |
| the same, CSS has two :has() rules | 0.005 | 0.005 | 0.005 | 7.50 | 33 | 144 |
