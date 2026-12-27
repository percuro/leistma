# Sharing a booking in teilma

teilma is the household's app for shared expenses, by the same author. Someone who paid for several people sends the booking there from leistma; in teilma the others see what they owe.

## Setting it up

1. **The operator** sets `TEILMA_URL` and `SECRETS_KEY` ([configuration](configuration.md)). Without them nothing about teilma is shown. Only the operator decides which address leistma talks to; it cannot be entered in the app.
2. **Each person** creates a key in teilma (profile → *Keys for other apps*) with the purpose *Add expenses* for one group, and enters it in leistma (profile → *Sharing with teilma*). For another group, another key; up to 20.

## What goes there

*Share in teilma* stands at every booking with money spent. Sent are

- the words the others read: the payee to begin with, to be changed before sending,
- the amount and the day of the booking.

Nothing else: not the account, the bank's text, the category or the note. In teilma the owner of the key has then paid, and the expense is divided equally among everyone in the group. Dividing it differently, changing or deleting it happens in teilma; leistma does not follow what becomes of it.

In leistma the booking stays what it was: what was paid out for others counts as spent in full until the money comes back.

## No answer, or a second time

- If teilma cannot be reached or refuses, nothing has been shared, and leistma says why.
- If the connection breaks after sending, leistma cannot know whether it arrived and says so. *Send once more* sends exactly the same again, and teilma enters it only once.
- *Share again* enters it a second time, on purpose, and warns before it does.

## Who sees what

- The key can add expenses in its group. It cannot read, change or delete anything there. leistma stores it encrypted, never shows it again and does not write it into logs, exports or messages.
- Others who read a shared account see that a booking was shared, by whom and when. The words, the group, the share and the link are only for the person who shared it.
- Removing a group in leistma forgets the key here. Revoke it in teilma as well.
