| check | lightpanda | kitesurf | chromium |
|---|---|---|---|
| click a button | yes | yes | yes |
| type and submit a form | yes | yes | yes |
| choose from a dropdown | yes | yes | yes |
| element position (layout) | yes | no (wrong result) | yes |
| read inside an iframe | no: locator.textContent: Timeout 8000ms exceeded. | no: locator.textContent: Timeout 8000ms exceeded. | yes |
| read inside shadow DOM | yes | yes | yes |
| cookies kept per session | yes | yes | yes |
| block a request | no (wrong result) | yes | yes |
| download a file | yes | no: page.waitForEvent: Timeout 8000ms exceeded while waiting for event "download" | yes |
| draw on a 2D canvas | no (wrong result) | yes | yes |
| WebGL | no (wrong result) | no (wrong result) | no (wrong result) |
| PDF | yes | no: page.pdf: The first argument must be of type string or an instance of Buffer, ArrayBuffer, | yes |
| screenshot | yes | yes | yes |
