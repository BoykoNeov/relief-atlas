# 0005 — Frontend: React + Vite + TypeScript

- Status: accepted
- Date: 2026-09-26

## Context

The app is a single-page static site (map + side panel), no server. Candidates were SvelteKit and React + Vite.

## Decision

React + Vite + TypeScript, with MapLibre GL JS.

## Reasons

- The React integrations for MapLibre are more mature.
- SvelteKit's server-side features would go unused. Its smaller bundle matters little on desktop (ADR 0001).

## Consequences

- Deploy is a static build plus the PMTiles files. The host must support HTTP range requests.
- Quiz progress (spaced repetition) is stored in the browser only. It does not follow the user to another browser or machine. Accounts and sync stay out of scope.
