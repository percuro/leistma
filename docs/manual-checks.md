# Manual checks

The automated tests (see [Development](development.md)) run in Chromium and in WebKit on an iPhone screen. What they cannot do is done by hand on a real iPhone, before every release that is not a release candidate. Note the date, the iOS version and what failed; a failure is fixed in another release candidate.

## Installed app

1. **Install:** open the address in Safari, Share → Add to Home Screen. The icon and the name are right; the app opens without Safari's bars and stays logged in after closing it.
2. **Light and dark:** switch the phone between them; the page and the bar behind the clock follow.
3. **Text size:** Settings → Display → Text Size to the largest step. *Today*, the other places and the profile stay usable, nothing is cut off, no numbers above the columns run into each other.
4. **Offline:** airplane mode: the last state shows with the banner above it; back online it is current again.

## Notifications

1. **Switch on:** Profile → Notifications → On this device, allow, then "Send a test". The message arrives with the app closed.

## Today

1. **Free until payday** agrees with the banking app: the balance to the cent, and nothing in the list that has already been charged.
2. **The curve:** a finger moved along it reads off each day; the page does not scroll sideways, and up and down it still does.

## Old age

1. **The letter:** type in a real *Renteninformation* with the promised pension. The check beside it says that both agree.
2. **The columns:** a tap anywhere on a column chooses it; the answer and the list below follow.

## Sharing in teilma

1. **Same words, same amount:** share a booking of a few cents, open it with *View in teilma*: title, amount and day are right, and it says that you paid. Delete it there again.
2. **From the home screen:** *View in teilma* opens teilma with you logged in, and the way back leads to leistma.

## VoiceOver

Settings → Accessibility → VoiceOver on. Swipe right and left to move, double-tap to act. A step passes when everything can be reached by swiping, every control says what it is and its state, and nothing is read twice or without meaning.

1. **Log in.** The name of the page is read after every change of page.
2. **Profile:** each row is read with its name and what is set; each sheet says what it is, and Escape or *Close* returns to the row.
3. **Today:** what is free is read with its reckoning, the curve as one sentence, every line of the list with payee, day and amount.
4. **Keys for other apps:** each key is read with its name, the fields say what they are for, and a new key is read by itself.
