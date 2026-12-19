#!/usr/bin/env bash
# Alex Rivera is made up. Seeds Alex's career files and one evaluated job. Run only with --scaffold.
set -euo pipefail
mkdir -p career/data
cat > career/data/profile.yaml <<'XEOF'
# Alex Rivera is made up. Every fact in this example is invented.
name: "Alex Rivera"
contact_line: "Springfield, USA   ·   alex.rivera@example.com   ·   linkedin.com/in/example"
headline: "Digital product leader · Loyalty and growth · Experimentation"

targets:
  roles: ["VP, Digital Product", "VP, Digital Experience", "Head of Product"]
  levels: [VP, head of]
  kinds_of_company: [growth, established]

must_haves:
  - {id: level, text: "VP or head-of level"}
  - {id: pay-floor, text: "Base pay of at least 220,000"}
  - {id: consumer, text: "A consumer business"}

nice_to_haves: ["Membership or loyalty is core to the business", "Two office days or fewer"]

pay: {floor: 220000, good: 250000, great: 280000}
work: {max_commute_minutes: 45, max_office_days: 3}
weights: {fit: 30, scope: 20, org: 15, pay: 15, work: 10, culture: 10}

why_now: "I've built Harborline's product team into one that tests its way to growth. I want a membership brand where the digital experience is the product."
XEOF
mkdir -p career/data
cat > career/data/claims.yaml <<'XEOF'
# Alex Rivera is made up. Every fact in this example is invented.
# Example claims ledger for a fictional persona (Alex Rivera). Shape matches the real ledger; every fact is invented.
version: 1.0
updated: 2026-10-10

roles:
  - {company: Harborline, title: "VP, Digital Product", start: 2023-04, end: present, location: "Springfield, USA"}
  - {company: Harborline, title: "Director, Digital Product", start: 2020-06, end: 2023-04, location: "Springfield, USA"}
  - {company: Cedarpoint, title: "Senior Product Manager", start: 2016-01, end: 2020-06, location: "Shelbyville, USA"}

education:
  - {degree: "B.A., Economics", school: "Example State University"}

claims:
  - id: harborline-descriptor
    statement: "Harborline is a ~$400M online home-goods retailer."
    values: ["~$400M"]
    company: Harborline
    period: 2020-present
    ownership: owned
    source: "Example fixture"
    verified: 2026-10-01
    confidence: high
    tier: 1
    usage: resume
    status: active
    tags: [context]

  - id: harborline-scope
    statement: "I lead 45 people across product management, design, and web engineering."
    values: ["45"]
    company: Harborline
    period: 2023-present
    ownership: owned
    source: "Example fixture"
    verified: 2026-10-01
    confidence: high
    tier: 1
    usage: resume
    status: active
    tags: [team]

  - id: harborline-checkout
    statement: "I led the checkout rebuild that lifted conversion 12%."
    values: ["12%"]
    company: Harborline
    period: 2022
    ownership: led
    source: "Example fixture"
    verified: 2026-10-01
    confidence: high
    tier: 1
    usage: resume
    status: active
    tags: [growth, experimentation]

  - id: harborline-loyalty
    statement: "I launched a loyalty program that reached 300K members in its first year."
    values: ["300K"]
    company: Harborline
    period: 2024
    ownership: owned
    source: "Example fixture"
    verified: 2026-10-01
    confidence: high
    tier: 1
    usage: resume
    status: active
    tags: [loyalty, growth]

  - id: harborline-budget-detail
    statement: "The platform budget is about $6M a year."
    values: ["$6M"]
    company: Harborline
    period: 2024-present
    ownership: owned
    source: "Example fixture"
    verified: 2026-10-01
    confidence: medium
    tier: 2
    usage: interview
    status: active
    tags: [budget]
    notes: "Spoken only: shows how interview-only claims are kept off paper."

  - id: cedarpoint-search
    statement: "I rebuilt site search, cutting zero-result searches by half."
    values: []
    company: Cedarpoint
    period: 2018
    ownership: led
    source: "Example fixture"
    verified: 2026-10-01
    confidence: high
    tier: 1
    usage: resume
    status: active
    tags: [search]

  - id: cedarpoint-old-metric
    statement: "Grew revenue $90M."
    values: ["$90M"]
    company: Cedarpoint
    period: 2019
    ownership: contributed
    source: "Example fixture"
    verified: 2026-10-01
    confidence: low
    tier: 1
    usage: never
    status: retired
    retired: {date: 2026-10-01, reason: "Not owned by the persona; shows how retired figures are blocked by lint."}
    tags: [growth]

  - id: general-years
    statement: "Fifteen years in consumer digital product."
    values: []
    company: General
    period: 2011-present
    ownership: owned
    source: "Example fixture"
    verified: 2026-10-01
    confidence: high
    tier: 1
    usage: resume
    status: active
    tags: [summary]
XEOF
mkdir -p career/data
cat > career/data/stories.yaml <<'XEOF'
# Alex Rivera is made up. Every fact in this example is invented.
version: 1.0
updated: 2026-10-10
stories:
  - id: s-checkout
    title: "The checkout rebuild"
    claims: [harborline-checkout]
    answers: [experimentation, growth, biggest-accomplishment, platform-migration]
    tier: 1
    status: reviewed
    situation: "Checkout had the highest drop-off on the site."
    task: "Rebuild it without a freeze in peak season."
    action: "Ran the rebuild behind feature flags and tested each step."
    result: "Conversion rose 12%."
    short: "Checkout was our biggest leak. We rebuilt it step by step behind flags and tested every change. Conversion rose 12%."
    probes: ["What would you do differently?"]
  - id: s-loyalty
    title: "Launching loyalty"
    claims: [harborline-loyalty]
    answers: [new-product, zero-to-one, customer-research, growth]
    tier: 1
    status: draft
    situation: "Repeat purchase was flat."
    task: "Launch a loyalty program in a year."
    action: "Interviewed members, piloted two models, launched the winner."
    result: "300K members in the first year."
    short: "Repeat purchase was flat, so we piloted two loyalty models with real members and launched the winner. It reached 300K members in year one."
    probes: ["How did you measure incrementality?"]
XEOF
mkdir -p career/data/postings
cat > career/data/postings/example-target.md <<'XEOF'
---
company: Example Co
role: VP, Digital Experience
url: https://example.com/careers/vp-digital
retrieved: 2026-10-10
method: example
---

*Alex Rivera and Example Co are made up.*
## Posting text
Example Co is hiring a VP, Digital Experience to own the site, app, and loyalty program, lead product and design, and set the testing culture.
- 10+ years leading digital product at a consumer company
- Loyalty or membership program experience
- Experimentation leadership
XEOF
mkdir -p career/data/evaluations
cat > career/data/evaluations/example-target.yaml <<'XEOF'
# Alex Rivera is made up. Every fact in this example is invented.
company: Example Co
role: "VP, Digital Experience"
evaluated: 2026-10-10
posting: career/data/postings/example-target.md
profile: growth
coverage:
  - {req: "10+ years consumer digital product leadership", type: must, rating: strong, claims: [general-years, harborline-scope]}
  - {req: "Loyalty or membership program", type: must, rating: strong, claims: [harborline-loyalty]}
  - {req: "Experimentation leadership", type: must, rating: strong, claims: [harborline-checkout]}
  - {req: "App ownership", type: pref, rating: gap, claims: []}
scope: bigger
org: {grade: B, adjustments: {"growing membership base": 5}}
pay: {low: 240000, high: 270000}
work: {commute_minutes: 35, office_days: 2}
culture: mixed
must_haves: {level: Pass, pay-floor: Pass, consumer: Pass}
required_terms: [site, app, loyalty program, membership, product, design, testing, experimentation, consumer]
company_notes:
  - {fact: "Example Co is a made-up membership retailer used only in this example.", source: "https://example.com"}
recruiter_questions:
  - "How many office days a week does this team keep in practice?"
  - "Who owns the mobile app today, and would it move to this role?"
XEOF
mkdir -p career/data/specs
mkdir -p career/data/prep
