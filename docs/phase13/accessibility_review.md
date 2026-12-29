# Accessibility review

[WCAG 2.2](https://www.w3.org/TR/WCAG22/) informed reflow, text resizing, focus, target size and color decisions. The [minimum contrast methodology](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) uses linearized sRGB relative luminance. Calculated ratios for solid scheme pairs follow.

| Pair | Light | Dark |
|---|---:|---:|
| Primary text on card | 12.00:1 | 12.87:1 |
| Secondary text on card | 6.20:1 | 9.04:1 |
| On-accent text on primary fill | 5.71:1 | 8.65:1 |

These samples do not cover transparency, every interaction state, chart boundaries or system overrides. A visible two-unit focus side is shared by keys, primary controls, selectors and navigation. Fields use the accent focus border. Backspace and clear have tooltips. Progress provides the current step and total in text. Status messages, icons and poses accompany color changes. A green completion state refers to storage only. Buttons generally target at least 48 logical units. Some secondary Material controls can vary by platform.

The review text control cycles 100%, 125%, 200%, then standard. Existing boolean large preferences still work. The double option shares the existing storage key. This scales preference-aware text on review, report and dialogue surfaces. Brand, footer, key labels, some gauge values, native controls, onboarding and authentication are not uniformly doubled. Extremely long values remain subject to field scrolling. Double-size selectors stack vertically. At 320 × 680 the expanded chart required vertical scrolling. The chart list provides a text alternative. Reduced motion removes the robot loop and minimizes transitions. Indeterminate progress still communicates ongoing work.

## Viewport evidence

- [320 × 680](screenshots/entry_320.png) and [bottom](screenshots/entry_320_bottom.png). Lower actions reached by scrolling.
- [360 × 760](screenshots/entry_360.png). Greeting wraps above the keypad.
- [390 × 844](screenshots/keypad.png) and [430 × 900](screenshots/entry_430.png). Portrait entry.
- [768 × 1024](screenshots/entry_768.png). Tablet single-column view.
- [1024 × 768](screenshots/entry_1024.png) and [1440 × 900](screenshots/entry_1440.png). Side-by-side entry.
- [844 × 390](screenshots/entry_844.png). Compact landscape, scroll to complete.
- [Double text](screenshots/double.png) and [chart](screenshots/double_chart.png).

Primary flows were rendered in both modes using local headless Chrome and Flet CanvasKit. Captures used controller calls and Flet callbacks. They demonstrate viewport rendering, without establishing physical touch accuracy. No physical device, operating-system keyboard, screen-reader, keyboard-only traversal, full onboarding/theme permutation or participant study was completed. No full WCAG compliance claim is made.
