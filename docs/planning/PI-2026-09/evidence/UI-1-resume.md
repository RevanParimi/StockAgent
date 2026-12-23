# UI-1 resume (24 Dec 2026, autopilot 1224-0316-p23, Sonnet; light lane)

**Uncommitted on main:** `scripts/ui/` (screens.mjs, demo-api.json, web-design-guidelines/),
`tests/frontend/ui_screens.test.mjs`, `package.json`, `package-lock.json` (lighthouse 13.9.1, axe-core 4.14.1).

**Done:** last code state: the 9 tests passed. A full run drew 36 of 36 screens (before the last
click-reload change). `--live` opened the deployed app twice, sw v24, 24 Dec 03:50.

**Facts for the receipt:** licences: Lighthouse Apache-2.0, axe-core MPL-2.0 (dev only, unchanged),
guidelines MIT. Sends: nothing but the two Google Fonts hosts the app loads (none with --offline);
Lighthouse error reporting never on; --live GETs the app and what it loads. First findings:
color-contrast 866 elements, button-name 80, Lighthouse accessibility 79 to 88, performance 53 to 69.

**Decisions:** script in StockAgent, on demo data plus invented answers; "after each deploy" is a
rule in AGENTS.md, not a runner hook.

**Next, in order**
1. AGENTS.md: beside "A push is checked against GitHub's CI", add: a UI change runs `npm run
   ui:screens` before and after; after a deploy, `node scripts/ui/screens.mjs --live`. REVIEW.md:
   the reviewer reads the images and checks `scripts/ui/web-design-guidelines/command.md`.
2. TEAM_TESTING_GUIDE HT-11: one case. BACKLOG: the axe findings; retire
   `scripts/ui_responsive_audit.mjs`.
3. One more `npm run ui:screens` (only when no other browser runs; it refuses otherwise).
4. Packet (CARD stories/UI-1.md, BASE HEAD), Opus check beside the guarded suite.
5. Receipt, STATE done, delete this file, one commit led `UI-1`, then `autopilot.sh proof`.
