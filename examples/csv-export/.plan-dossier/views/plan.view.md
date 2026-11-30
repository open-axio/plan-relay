# csv-export — v1

Orders page gets an Export CSV button that downloads exactly the currently filtered orders

## Constraints

- **c1** Do not change the public /api/orders response shape — The mobile app parses it and ships on its own schedule *(checked)*
- **c2** Exports run in the request; no background job system — Max ~5k rows per shop (L-0004); the job queue is being replaced next quarter *(unverified)*

## Decisions

- **d1** Reuse the page's current filters as export parameters; no export dialog — Matches the reference (Shopify admin) and needs no new UI *(by reference)*
- **d2** UTF-8 with BOM — Excel on Windows garbles UTF-8 without BOM; support tickets #4411, #4502 *(by planner)*

## Excluded

- **x1** src/legacy/reports/** — Old PDF reports; not on the orders page call chain (L-0002)
- **x2** Building the CSV in the browser from the table rows — Tried in PR #812: the table is paginated, so it exported 50 rows only (detected by k3)

## Checks

| id | kind | what |
|---|---|---|
| k1 | command | `pytest tests/orders/test_export.py` |
| k2 | evidence | `python .plan-dossier/bin/image_diff.py .plan-dossier/refs/orders_header.png .plan-dossier/evidence/orders.png --region 0,0,1440,120 --mask 1200,20,200,40 --tol 6` |
| k3 | command | `! grep -rn 'new Blob(' src/web/orders/` |
| k4 | command | `pytest tests/orders/test_export_perf.py -k 5000` |
| k5 | manual | Open the downloaded file in Excel on Windows; Chinese product names are readable |
| k6 | command | `pytest tests/api/test_orders_contract.py` |

## Acceptance

- **a1** Export downloads exactly the filtered rows → k1
- **a2** Orders page header matches the design → k2
- **a3** Public orders API unchanged → k6

## Tasks

| task | action | depends on | touch | acceptance |
|---|---|---|---|---|
| s1 | Add GET /orders/export.csv that streams the orders matching the page's filters | — | src/orders/**, tests/orders/** | Only filtered rows, same order as the page; 5,000 rows in under 3 s locally; File starts with a UTF-8 BOM and opens in Excel |
| s2 | Add the Export CSV button to the orders page header, linking to s1's endpoint with current filters | s1 | src/web/orders/**, tests/web/orders/** | Header matches the design; Download is server-generated, not built in the browser |

## Risks

- **r1** Large shops time out → s1.a2
- **r2** Excel shows garbled Chinese → s1.a3

## Gaps

- Column order beyond the first five columns
