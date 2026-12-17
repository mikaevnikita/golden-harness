# Rule pack: visual consistency

For every UI component (profiles `web`, `mobile`, `desktop`): the checkable part of "it looks
like one product" — icons, borders and dividers, themes and interaction states. It sits beside
`web/a11y` and the platform packs: rule 6 extends `web/a11y` rule 4 (non-text contrast) to
every theme, and the pack repeats nothing else they say (touch target sizes, motion,
performance budgets); where they differ, they win. The design system's tokens and the
approved prototype (`design.md`, `notes/prototype/` or Figma) are the reference; a choice of
taste they do not fix is not a finding. Non-text contrast follows WCAG 2.2 SC 1.4.11
(https://www.w3.org/TR/WCAG22/#non-text-contrast).

## Rules

### Icons
1. **One icon set** for the component, named in `design.md` (e.g. Lucide, Heroicons,
   Material Symbols). A cross-platform app may use one system set per platform (SF Symbols on
   Apple platforms, Material Symbols on Android) when `design.md` names the pair; no screen
   mixes sets.
2. **Vector icons only**: SVG, an icon font or the platform's symbol API. No emoji and no
   bitmap images used as icons (they change with the OS, the font and the theme).
3. **One style per level**: filled or outline is decided by role (e.g. outline in toolbars,
   filled for the selected tab), never mixed inside one group; one stroke width across the set.
4. **Sizes, spacing and colours from tokens**: icon sizes from a short token scale (e.g. 16, 20,
   24), the gap to their label from a spacing token, the colour from a semantic token (no
   literal colour on an icon).
5. **Brand logos are the official artwork** (the brand's own SVG or the set's brand subset),
   never redrawn or recoloured beyond what the brand's guidelines allow.

### Contrast and themes
6. **Non-text contrast 3:1**: an icon that carries meaning, an input border, a divider that
   separates content, a focus ring and the boundary of a control each reach at least 3:1
   against the surface next to them, in every theme (SC 1.4.11). Decorative icons next to a
   text label are exempt.
7. **Every theme is complete**: each semantic colour token has a value in every theme the
   design ships (light, dark, high contrast); no component falls back to a literal colour in
   one theme.
8. **State parity across themes**: hover, pressed, selected, focus, disabled and error look
   different from rest in every theme, not only in the one the prototype was drawn in.
9. **Disabled is clearly disabled**: lower emphasis than rest in every theme and not
   focusable or clickable; it is never shown by opacity on a colour that then fails to read
   as disabled against its background.
10. **Scrims are measured on the real background**: the text and controls on a dialog, sheet
    or image overlay keep their contrast measured over the content actually behind them (the
    busiest screen it opens on), not over a flat colour.

### Interaction states
11. **No layout shift on state**: hover, pressed, focus, selected and loading change colour,
    shadow, outline or a transform, never the size or position of the control or its
    neighbours (no border width, font weight or padding that changes the box).
12. **Every interactive element has its states**: rest, hover (pointer platforms), pressed,
    focus-visible and disabled where it applies, all from tokens.

## Required tests
- `RT:web/visual-consistency/no-layout-shift-on-state` — for each control type on the changed
  screens, the bounding box of the control and of its siblings is the same at rest, hover,
  pressed and focus (component or E2E test reading the boxes, e.g. Playwright `boundingBox()`).
- `RT:web/visual-consistency/non-text-contrast` — a test over the tokens: every icon, border,
  divider and focus-ring colour token against the surface tokens it is used on reaches 3:1, in
  every theme (axe checks text contrast only).
- `RT:web/visual-consistency/theme-tokens-complete` — every semantic colour token has a value
  in every theme the design ships.

## Tooling
- Rule 1: one icon package allowed by the linter (`no-restricted-imports` in ESLint,
  dependency-cruiser, or the platform's lint) — the other sets are refused.
- Rules 4, 7: `stylelint-declaration-strict-value` (or the platform's token lint) refuses
  literal colours and sizes; the token test of `theme-tokens-complete`.
- Rules 6, 8, 10–11: the required tests, visual baselines per state and theme, and
  `ui-reviewer` on screenshots.
- Rules 2–3, 5, 9, 12: `ui-reviewer` on screenshots; otherwise review only.

## Review checklist
- Icons of one set (or the named pair per platform), vector, one style per level, one stroke.
- No emoji or bitmap used as an icon; brand logos are the official artwork.
- Icons, borders, dividers and focus rings reach 3:1 in every theme.
- Each state differs from rest in every theme; disabled reads as disabled.
- Hover, pressed and focus change no box size or position.
