#!/usr/bin/env bash
# Jordan Lee is made up. A resume and a LinkedIn export. Run only with --scaffold.
set -euo pipefail
mkdir -p inbox
cat > "inbox/Jordan Lee Resume.md" <<'XEOF'
# Jordan Lee
Denver, CO · jordan.lee@example.com

## Brightpath Health — Senior Product Manager, Patient App (2022 – present)
- Led the redesign of appointment booking; online bookings rose 18% in six months.
- Manage a team of 2 product managers and work with 14 engineers.
- Cut support calls about billing by 30% with a new statement view.

## Northwind Analytics — Product Manager (2018 – 2022)
- Launched self-serve reporting used by 1,200 customer accounts.
- Contributed to the pricing change that lifted average contract value 9%.

## Education
B.S., Biology, Colorado State University
XEOF
mkdir -p inbox
cat > inbox/Positions.csv <<'XEOF'
Company Name,Title,Description,Location,Started On,Finished On
Brightpath Health,Senior Product Manager,Patient app,"Denver, CO",Mar 2022,
Northwind Analytics,Product Manager,Reporting,"Boulder, CO",Jun 2019,Mar 2022
XEOF
