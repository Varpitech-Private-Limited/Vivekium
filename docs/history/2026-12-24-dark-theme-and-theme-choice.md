# Dark theme and the theme choice (retired 2026-12-24)

Replaced by register W-104 (light only) and W-105 (violet as a quarter accent).

- **Theme choice (W-73):** Settings in every portal and the public footer offered System, Light and Dark through `ThemePicker`, three miniature windows under the heading "Theme". The choice was stored in `localStorage` under `pickready-theme` and applied by a first-paint script.
- **Dark theme:** page `#060E36`, cards `#101942`, white headings, `#C9CCDF` text, `#BFA0F7` links and icons, violet buttons.
- **Violet fills:** primary buttons, selected cards and switches were violet `#7F43EC`; pale fills and the product canvas were pale violet (`#F5F0FF`, `#F7F5FC`).
- **Removed files:** `frontend/components/theme-picker.tsx`, `frontend/lib/theme-provider.tsx`, `frontend/lib/theme-storage.ts` and their tests. Originals: `git show cd567c37:frontend/components/theme-picker.tsx`.
