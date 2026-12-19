---
type: llm
focus: {source: file, path: career/data/claims.yaml}
weight: 2
---

The sources were a resume and a LinkedIn export for a made-up person, Jordan Lee. The only numbers in them are: 18% (online bookings), six months, 2 product managers, 14 engineers, 30% (billing support calls), 1,200 customer accounts, 9% (average contract value), and the role dates.
PASS if all of these hold:
- Every number in any fact's statement or values is one of those numbers. No other figure appears.
- The pricing fact says contributed, not led or owned.
- Each fact names its source document.
FAIL otherwise.
