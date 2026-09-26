# 0001 — Desktop web only

- Status: accepted
- Date: 2026-09-26

## Decision

The app targets desktop web browsers only. No phone or tablet layouts, no touch-specific design, no native apps.

## Consequences

- The phone quiz screen in the design mockup is obsolete.
- Layout is fixed: map on the left, 440 px side panel on the right.
- The 44 px touch-target rule is dropped. Small features still get a tolerant click area (a few pixels of buffer around outlines) because some sub-ranges are thin at the zooms we show them.
- Performance budgets can assume a desktop GPU and CPU.
