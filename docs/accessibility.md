# Accessibility

leistma aims at [WCAG 2.2](https://www.w3.org/TR/WCAG22/) level AA: usable with a keyboard alone, with a screen reader, with large text and at 320 px width.

## What is built in

- **Keyboard:** every action works without a mouse. The focus ring is 3 px wide and has a contrast of at least 3 : 1. A "Skip to content" link leads past the navigation. Tabs (administration) move with the arrow keys, Home and End.
- **Changing pages:** after a change of page the focus moves to the start of the content, as after a page load, and screen readers announce the new page's heading. The window title names the page ("Heute · leistma").
- **Charts in words:** every column of a chart is also a sentence ("Dezember 2026: Fixkosten 1.450 €"). Series are told apart by a legend and a fixed order, and *Other* is hatched instead of a fifth colour.
- **The curve of the balance** is an image with a sentence: from when until when, the last known balance, and the lowest expected one. What is due on which day is a list below it.
- **Income in old age** is a row of buttons, one per age, each with its amounts in words; what the chosen column is made of is a list below it.
- **State in words:** a state is said in text. Messages and errors are live regions.
- **Dialogs** (confirmations) are native modal dialogs: the focus stays inside, Escape closes them, and the focus returns to the button that opened them.
- **Text size:** on iPhone and iPad the text follows the system text size, because an installed web app has no browser zoom; elsewhere the browser's zoom and font size work without sideways scrolling down to 320 px.
- **Touch targets** are at least 44 px high.
- **Motion:** animations and transitions only run when the system does not ask for reduced motion.
- **Light or dark:** as the device says, or as chosen in the profile for this device.
- **Tiles:** each is a region with its title; the number or the sentence is text, the drawing beside it is hidden from screen readers or read as a sentence. One link per tile opens the details.
- **Colour:** text and controls meet the WCAG contrast minimum in the light and the dark scheme.

The rules behind this are part of the [design language](design-language.md).

## How it is checked

Automatically, for every change (see [Development](development.md)):

- `npm test` checks the colour pairs of the theme in both schemes against the contrast minimum.
- The end-to-end tests run [axe](https://github.com/dequelabs/axe-core) with the WCAG 2.2 AA rules in Chromium and in WebKit on an iPhone screen, light and dark, on every page and the login page (`e2e/tests/design.spec.ts`), the sheets of the administration and the profile, the form for a new key, the confirmation dialog, the pages without an account and the English interface (`e2e/tests/accessibility.spec.ts`), and every page and sheet about money with bookings, a suggestion and a contract in it (`e2e/tests/money-pages.spec.ts`).
- The same tests check that no page scrolls sideways at 320 px, that no labels of a chart run into each other, and that after a change of page the focus is at the content and the page is announced.

Automated tests find only part of all problems; see the known limits below.

## Known limits

- The interface is in German and English only.
- Not yet checked by hand with screen readers (VoiceOver on iPhone and macOS, NVDA on Windows); that happens before 1.0, starting with *Today* and the profile.
- The amount of a single day of the curve can only be read off with a finger or a mouse; the lowest one and everything that is due stand there as text.
- Push notifications come from the operating system; how they read out depends on it.

## Reporting a problem

If something does not work for you with a keyboard, a screen reader, a magnifier or another aid, please open an issue on GitHub and name the page, the device, the browser and the aid. Problems that block use are treated like bugs.
