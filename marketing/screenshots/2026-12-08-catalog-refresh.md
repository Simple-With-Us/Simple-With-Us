# December 8 catalog refresh

These galleries show real application captures, not generated mockups.  Fixture accounts and readings are illustrative.  The original release and test files stay in their source projects.

| Product | Source | Published captures |
| --- | --- | --- |
| Clutch Mac | [d04af2a native UI-test fixture](https://github.com/Simple-With-Us/Clutch/tree/d04af2a9cafdd1c3a16514359df5cf676b4cde91) | Coding thread with a tool permission request |
| Clutch iPhone | [Official UI-test run 47951428048](https://github.com/Simple-With-Us/Clutch/actions/runs/47951428048), artifact 16119723764, d04af2a | Threads and Project Usage with sample data |
| HogHunter iPhone | [Official screenshot run 47969959597](https://github.com/Simple-With-Us/HogHunter/actions/runs/47969959597), artifact 16131649324, 3fb9576ca | Overview, Server Activity and Upkeep with sample data |
| Congress.Trade iPhone | [Public App Store listing](https://apps.apple.com/us/app/id6798076688) for 1.1.2 | Trends and Trades |
| ContactLogo Web | [c31dc9c Playwright homepage fixture](https://github.com/Simple-With-Us/ContactLogo/blob/c31dc9cdd8c92e31d7bdb5af9f5ab2e26d55a00e/apps/web/tests/e2e/visual.spec.ts-snapshots/homepage-chromium-linux.png) | Import and review workflow, no contacts loaded |

The catalog stores optimized WebP copies and dimensions.  The old machine-local sources for these replaced shots are no longer used by the legacy preparation script.  Existing product galleries remain when the audit did not establish a newer usable source.  In particular, newer CodeCaps iPhone CI captures showed an operating-system permission prompt over the app; those captures were not used.

## CodeCaps iPhone follow-up

Added one seeded Fleet Status capture from the [CodeCaps marketing screenshot change](https://github.com/Simple-With-Us/CodeCaps/pull/595), source revision `fccfabb63af949f46d078de9db34f615a240bb3c`. The original simulator PNG was visually checked for the system prompt and private information before conversion to WebP. The December 8 CI captures with a permission overlay remain excluded. This image shows demo quota values, not an App Store or TestFlight release guarantee.
