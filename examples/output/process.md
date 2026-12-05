# 47% of vendor invoice entry is copying data between systems

A 5m 26s recording: 34 steps across 5 systems, 27 handoffs and 1m 29s waiting. A script or integration could take over about 3m 39s of every run, 146 hours a year at 50 runs a week.

![as-is process: 34 steps · 67% automatable](https://img.shields.io/badge/as--is%20process-34%20steps%20%C2%B7%2067%25%20automatable-EA580C)

| Figure | Value |
|---|---:|
| Recording length | 5m 26s |
| Steps across 5 systems | 34 |
| Handoffs between apps | 27 |
| Waiting, 27% of the run | 1m 29s |
| A script could take over | 67% |

## Automation candidates

| # | Candidate | Kind | Per run | Saves up to | Hours a year | Steps |
|---:|---|---|---:|---:|---:|---|
| 1 | **Copy vendor ID, invoice number and total amount from Acrobat into SAP GUI**<br>Capture the fields once and post them to SAP GUI: an import template, an integration, or a bot that reads Acrobat and fills SAP GUI. | Copy-paste bridge | 1m 43s | 1m 33s | 61.9 | 4, 5, 6, 7, 8, 9, 14, 15, 16, 17, 18, 19… |
| 2 | **Wait for SAP GUI 4 times**<br>Run the SAP GUI work in the background with a notification when it is done, or post in bulk, so nobody watches a spinner. | Waiting | 1m 29s | 1m 2s | 41.5 | 1, 9, 19, 29 |
| 3 | **Re-type document number and amount from SAP GUI into Excel**<br>Let Excel pull the value from SAP GUI (a lookup, an export or a shared field) instead of typing it again. | Re-keying | 50s | 45s | 30.2 | 11, 21, 31 |
| 4 | **Switch between 5 apps 27 times**<br>Put the source and the target side by side, or bring the fields into one screen. | App switching | 54s | 27s | 18 | – |
| 5 | **Repeat the same 10 steps 3 times**<br>Batch the items: work through them in one pass (a bulk upload, a list view or a mass-change screen) instead of one at a time. | Repetition | 37s | 19s | 12.5 | 13, 20, 22, 23, 30, 32 |

Hours a year assume 50 runs a week for 48 weeks.

## Steps

| # | Time | System | Step | Hands-on | Wait after |
|---:|---|---|---|---:|---:|
| 1 | 00:00 | SAP GUI | Open FB60 | 0s | 14s |
| 2 | 00:14 | SAP GUI | Type company code in FB60 Vendor invoice | 9s |  |
| 3 | 00:23 | Outlook | Open INV-2291.pdf (pass 1) | 9s |  |
| 4 | 00:32 | Acrobat | Copy vendor ID from INV-2291.pdf (pass 1) | 9s |  |
| 5 | 00:41 | SAP GUI | Paste vendor into SAP GUI (pass 1) | 9s |  |
| 6 | 00:50 | Acrobat | Copy invoice number from INV-2291.pdf (pass 1) | 3s |  |
| 7 | 00:53 | SAP GUI | Paste reference into SAP GUI (pass 1) | 5s |  |
| 8 | 00:58 | Acrobat | Copy total amount from INV-2291.pdf (pass 1) | 3s |  |
| 9 | 01:01 | SAP GUI | Post FB60 Vendor invoice (pass 1) | 10s | 22s |
| 10 | 01:33 | SAP GUI | Read document number in FB60 Vendor invoice (pass 1) | 7s |  |
| 11 | 01:40 | Excel | Type document number, amount and vendor in AP tracker.xlsx (pass 1) | 19s |  |
| 12 | 01:59 | Outlook | Move to Processed (pass 1) | 5s |  |
| 13 | 02:04 | Outlook | Open INV-8830.pdf (pass 2) | 8s |  |
| 14 | 02:12 | Acrobat | Copy vendor ID from INV-8830.pdf (pass 2) | 8s |  |
| 15 | 02:19 | SAP GUI | Paste vendor into SAP GUI (pass 2) | 8s |  |
| 16 | 02:27 | Acrobat | Copy invoice number from INV-8830.pdf (pass 2) | 2s |  |
| 17 | 02:29 | SAP GUI | Paste reference into SAP GUI (pass 2) | 4s |  |
| 18 | 02:34 | Acrobat | Copy total amount from INV-8830.pdf (pass 2) | 2s |  |
| 19 | 02:36 | SAP GUI | Post FB60 Vendor invoice (pass 2) | 8s | 31s |
| 20 | 03:16 | SAP GUI | Read document number in FB60 Vendor invoice (pass 2) | 6s |  |
| 21 | 03:22 | Excel | Type document number, amount and vendor in AP tracker.xlsx (pass 2) | 16s |  |
| 22 | 03:38 | Outlook | Move to Processed (pass 2) | 5s |  |
| 23 | 03:43 | Outlook | Open INV-0457.pdf (pass 3) | 7s |  |
| 24 | 03:50 | Acrobat | Copy vendor ID from INV-0457.pdf (pass 3) | 7s |  |
| 25 | 03:57 | SAP GUI | Paste vendor into SAP GUI (pass 3) | 7s |  |
| 26 | 04:04 | Acrobat | Copy invoice number from INV-0457.pdf (pass 3) | 2s |  |
| 27 | 04:07 | SAP GUI | Paste reference into SAP GUI (pass 3) | 4s |  |
| 28 | 04:11 | Acrobat | Copy total amount from INV-0457.pdf (pass 3) | 2s |  |
| 29 | 04:13 | SAP GUI | Post FB60 Vendor invoice (pass 3) | 8s | 22s |
| 30 | 04:43 | SAP GUI | Read document number in FB60 Vendor invoice (pass 3) | 6s |  |
| 31 | 04:49 | Excel | Type document number, amount and vendor in AP tracker.xlsx (pass 3) | 15s |  |
| 32 | 05:04 | Outlook | Move to Processed (pass 3) | 6s |  |
| 33 | 05:10 | Excel | Save AP tracker.xlsx | 5s |  |
| 34 | 05:15 | Teams | Send message to Approver | 11s |  |

## Systems

| System | Steps | Hands-on | Waiting | Switched in |
|---|---:|---:|---:|---:|
| SAP GUI | 14 | 1m 31s | 1m 29s | 10 |
| Outlook | 6 | 40s |  | 4 |
| Acrobat | 9 | 40s |  | 9 |
| Excel | 4 | 55s |  | 4 |
| Teams | 1 | 11s |  | 1 |

## Data moved between systems

| From | To | Field | How | Steps |
|---|---|---|---|---|
| Acrobat | SAP GUI | Vendor ID | clipboard | 4 to 5 |
| Acrobat | SAP GUI | Invoice number | clipboard | 6 to 7 |
| Acrobat | SAP GUI | Total amount | clipboard | 8 to 9 |
| SAP GUI | Excel | Document number | typed again | 10 to 11 |
| SAP GUI | Excel | Amount | typed again | 9 to 11 |
| Acrobat | SAP GUI | Vendor ID | clipboard | 14 to 15 |
| Acrobat | SAP GUI | Invoice number | clipboard | 16 to 17 |
| Acrobat | SAP GUI | Total amount | clipboard | 18 to 19 |
| SAP GUI | Excel | Document number | typed again | 20 to 21 |
| SAP GUI | Excel | Amount | typed again | 19 to 21 |
| Acrobat | SAP GUI | Vendor ID | clipboard | 24 to 25 |
| Acrobat | SAP GUI | Invoice number | clipboard | 26 to 27 |
| Acrobat | SAP GUI | Total amount | clipboard | 28 to 29 |
| SAP GUI | Excel | Document number | typed again | 30 to 31 |
| SAP GUI | Excel | Amount | typed again | 29 to 31 |

_Generated locally by screen2process from invoice-entry.json (Vendor invoice entry). BPMN and SOP files are written next to this one with `--out-dir`._
