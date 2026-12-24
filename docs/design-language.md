# Design language

leistma shares its design language with fahrma (shared cars), pomale (habits), kochma (kitchen), machma (chores), rennma (training) and vorzimma (the household's overview): the same anatomy, a different character.

The apps follow the ergonomic rules of iOS and Android (target sizes, navigation at the bottom, safe areas, the system font) but imitate neither system's look.

## Principles

1. **Entered in seconds.** The most frequent action is the largest area within reach of the thumb. One primary button per view.
2. **Calm and honest.** Colour stands for meaning (a state, the primary action). A state is always a word or a symbol; colour only supports it.
3. **Numbers are exact.** Digits of equal width, right-aligned in lists, and one large figure per view (`.figure`, `.stat.hero`).
4. **Content before frame.** Panes of glass with an edge of light and a soft shadow (since v8); inside them, hairlines. A strong shadow is reserved for what lies on top of the page: the navigation, a sheet, a dialog, a toast.
5. **At home everywhere.** One layout for the tab, the home-screen app and a desktop window, driven by the window's width and the safe areas.
6. **One system, two characters.** The same anatomy, a different colour world, shape and signature.

## Foundation

| Topic | Rule |
|---|---|
| Spacing | 4 px steps, `--space-1` to `--space-7` (4 to 48 px) |
| Type | The system font, no web font. Sizes 12 / 14 / 16 / 18 / 24 px and a 32 px figure; nothing below 12 px. On iPhone and iPad the base size follows the system text size |
| Touch targets | At least 44 × 44 px (`--tap`), 8 px apart |
| Window classes | Compact below 600 px, medium up to 839 px, wide from 840 px. The navigation sits at the bottom up to 839 px and in the top bar from 840 px; content may use columns from 600 px |
| Content width | 46 rem, wide pages 64 rem |
| App frame | Top bar with the name and the account, opaque up to the edges (browsers take the colour of their own bars from it). Navigation with three to five places, each an icon and a short word, the active one with a pill. Safe areas on every side |
| Icons | One set (`components/Icons.tsx`, with what only this app needs in `MoneyIcons.tsx`): 24 px grid, 2 px stroke, round ends, colour from the text. No Unicode characters as icons |
| Contrast | Text 4.5 : 1, edges of controls and the focus ring 3 : 1, in the light and the dark scheme |
| Motion | 120 / 200 / 320 ms, one curve, feedback only, behind `prefers-reduced-motion` |

### Colour roles

Every colour in the interface is a role. Both apps define the same roles in their `styles/theme.css`, once for the light and once for the dark scheme:

- Surfaces: `--bg`, `--surface`, `--surface-2`, `--border` (hairline), `--border-strong` (edge of fields and buttons, at least 3 : 1)
- Text: `--text`, `--muted`
- Brand: `--accent` (links), `--accent-fill` / `--on-accent-fill` (primary button), `--accent-soft` / `--on-accent-soft`, `--highlight` / `--on-highlight` (the active place, "now")
- Frame: `--chrome`, `--on-chrome`, `--chrome-muted`, `--chrome-brand`, `--chrome-border`, `--chrome-focus`
- The featured card: `--feature-*` (at most one per view)
- Meaning: `--plus`, `--minus`, `--danger` / `--on-danger`, `--danger-text` / `--danger-bg`, `--warn-*`, `--info-*`, `--ok-*`
- Other: `--focus`, `--shadow`, the radii `--radius-s/m/l`, `--radius-button`, `--radius-field`, `--radius-pill`, and `--font-display`

`styles/tokens.test.ts` checks 40 pairs of these roles against the contrast minimum in both schemes, and that the theme defines exactly this set.

### Glass, light and dark (since v8)

`styles/glass.css` dresses the shared components as warm panes of glass and adds tiles, instruments, grouped rows, ticks and sheets. Its colours are roles of the theme as well: `--lit-1/2` (the primary button, what is chosen), `--mark-1/2` (lines of instruments), `--glass-1/2` (the panes), `--sun` (the light on them). `styles/glass.test.ts` checks text and marks on every surface made from them, in both schemes.

- A tile starts with its number or its sentence; the instrument stands beside it, never instead. At most four tiles in a view, and one primary button.
- The light and the dark scheme are equals. Which one shows follows the device, or the choice in the profile (*Darstellung*), which is kept in this browser only (`lib/appearance.ts`).
- Movement answers a finger and is never needed to understand anything; with reduced motion nothing moves.
- The sky that changes with the hour belongs to vorzimma alone.

### Settings (since v9)

Profile and administration are groups of rows (`components/SettingRow.tsx`): an icon, the name, below it in words what is set, an arrow. Nothing is edited on the overview; a row opens a sheet.

- The arrow means "leads on". What happens at once, such as logging out, is a row without one.
- A choice of a few saves at once (`components/Options.tsx`); there is a *Save* button only where fields belong together.
- Deleting is never in a list: it is the last row in the sheet of the thing, and the question names the thing and what follows.
- A link or a key that is shown once stands in a `components/CopyField.tsx`.
- Every sheet has an address (`?open=keys`, `hooks/useOpenSheet.ts`), so that another page can lead there and a reload keeps it.

### Components

App frame (`.topbar`, `.brand`, `.appnav`, `.content`), button (`.button` with `.primary`, `.quiet`, `.danger`, `.small`, `.icon`), `.icon-button`, `.link-button`, field (`.field`, `.hint`, `.error`), `.chips` / `.chip`, `.stepper`, `.card` (and `.card.feature`), `.list` / `.row`, `.badge`, `.stats` / `.stat`, `.notice`, `.dialog` (a sheet from the bottom on a phone), `.toast`, `.banner`, tables.

## The character of leistma: leather and brass

| | |
|---|---|
| Idea | The household's wallet: what is there, what still goes out, what is left. No judgement on spending |
| Colour world | Violet on a paper with a breath of lilac, and the light of a brass button. Red, yellow and green keep their meaning and are never used for spending or income |
| Frame | A light top bar with the name in violet; on a phone a bar of glass with the places at the bottom |
| Headings | Instrument Sans |
| Featured card | Deep violet with brass: what is free until payday |
| App icon | A violet tile with a light wallet, its flap and snap button |

**Charts:** columns from one baseline, 2 px of surface between the parts, the running month or year in bold. What is known is solid, what is expected dotted, what is possible hatched. A missing value is said, never shown as 0.

## Files

```
frontend/src/index.css               the five layers, in order
frontend/src/styles/tokens.css       spacing, type, sizes, motion     shared
frontend/src/styles/base.css         element defaults                 shared
frontend/src/styles/components.css   components                       shared
frontend/src/styles/utilities.css    helper classes, topmost layer    shared
frontend/src/styles/glass.css        the look since v8               shared
frontend/src/styles/tokens.test.ts   contrast test of the theme       shared
frontend/src/components/Icons.tsx    the icon set                     shared
frontend/src/components/MoneyIcons.tsx  the icons only leistma has
frontend/src/hooks/useSheet.ts       a sheet a finger pulls down     shared
frontend/src/hooks/useOpenSheet.ts   which sheet is open, in the address  shared
frontend/src/components/SettingRow.tsx, Options.tsx, CopyField.tsx    the parts of the settings  shared
frontend/src/lib/appearance.ts       light or dark by choice         shared
frontend/scripts/design-pull.sh      takes the shared files in        shared
frontend/design-language.lock        the version they come from
frontend/src/styles/theme.css        colour roles, radii of leistma
frontend/src/styles/app.css          what only leistma has
frontend/src/app/icon.svg            app icon; `node scripts/icons.mjs` writes public/
```

The files marked *shared* are identical in fahrma, pomale, kochma, machma, vorzimma, rennma and leistma; `theme.css` is the theme of leistma there. They come from the maintainer's design language, a private repository: `frontend/scripts/design-pull.sh` takes a tagged version of it, `frontend/design-language.lock` names that version, and `frontend/scripts/design-pull.sh --check` shows whether the copies still match it. The copies are checked in, so building never needs that repository. If a change to them is needed, make it here and say so in the pull request; the maintainer carries it into the design language and on to the other projects.

Checks: `npm test` (contrast of the theme), and in `e2e/tests/design.spec.ts` an automatic WCAG 2.2 AA scan of every page in both schemes, no sideways scrolling and no colliding chart labels at 320 px, the window title and the position of the navigation.

## Sources

- Apple Human Interface Guidelines: [Tab bars](https://developer.apple.com/design/human-interface-guidelines/tab-bars), [Layout](https://developer.apple.com/design/human-interface-guidelines/layout), [Typography](https://developer.apple.com/design/human-interface-guidelines/typography), [Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility), [Color](https://developer.apple.com/design/human-interface-guidelines/color), [Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons)
- Material 3 and Android: [Window size classes](https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes), [Navigation bar](https://developer.android.com/develop/ui/compose/components/navigation-bar), [Touch target size](https://support.google.com/accessibility/android/answer/7101858)
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
- web.dev: [PWA app design](https://web.dev/learn/pwa/app-design)
- [GOV.UK Design System: Layout](https://design-system.service.gov.uk/styles/layout/), [Nielsen Norman Group: 10 usability heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/)
