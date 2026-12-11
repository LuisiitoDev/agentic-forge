---
name: react-test-conventions
description: How to add or change frontend tests in multiverse-explorer, a Vite and React app tested with Vitest and Testing Library
agents: [coder, reviewer]
scope: LuisiitoDev/multiverse-explorer
version: 1
origin: manual
---

# React test conventions for multiverse-explorer

Use it when a task adds or changes code under `frontend/src/`.

## Procedure

1. Put the test next to the code it tests, named after it: `Favorites.tsx` is tested by `Favorites.test.tsx`, and
   `services/queryParams.ts` by `services/queryParams.test.ts`.
2. Write component tests with Vitest and Testing Library, as the existing tests do. Query by role and visible text,
   drive the component with `@testing-library/user-event`, and assert with the `jest-dom` matchers.
3. Keep tests in the same change as the code they test. The repository's own rules ask for that.
4. Run the checks from `frontend/`: `npm run lint`, `npm test` and `npm run build`. Report each one as it ran.

## What not to do

- Do not add a test framework, a snapshot test of a whole page, or a new test dependency the plan does not name.
- Do not loosen a lint rule or skip a failing test to make the checks pass: report `blocked` instead.
