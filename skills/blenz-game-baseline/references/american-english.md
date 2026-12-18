# American English swaps

Agents drift toward British English, and later writers copy whatever is already in the files.
Search new and old text for these. Change values, never keys, IDs or file names.

## Spelling

| British | American |
| --- | --- |
| colour, flavour, favourite, honour, neighbour, rumour, humour, behaviour, armour | color, flavor, favorite, honor, neighbor, rumor, humor, behavior, armor |
| centre, metre, theatre, litre | center, meter, theater, liter |
| grey | gray |
| cosy | cozy |
| realise, organise, recognise, apologise (and -ised, -ising, -isation) | realize, organize, recognize, apologize |
| travelled, travelling, jeweller | traveled, traveling, jeweler |
| mould, plough, tyre, cheque, pyjamas, catalogue, programme | mold, plow, tire, check, pajamas, catalog, program |
| learnt, spelt, dreamt, whilst, amongst | learned, spelled, dreamed, while, among |
| Mr, Mrs, Dr (no period) | Mr., Mrs., Dr. |

## Words

| British | American |
| --- | --- |
| biscuit | cookie |
| torch | flashlight |
| mum, mummy | mom, mommy |
| nan, nana | grandma |
| sledge | sled |
| bin | trash (a feed bin is fine) |
| pram | stroller |
| dummy (baby) | pacifier |
| plait | braid |
| pocket money | allowance |
| football | soccer |
| Miss (the teacher) | my teacher, Ms. Name |
| poorly | sick |
| shop (noun) | store |
| post (mail) | mail |
| rota | roster, schedule |
| tick (a box, a sack) | check, check off |
| queue | line |
| holiday | vacation |
| jumper | sweater |
| trainers | sneakers |
| lift | elevator |
| flat | apartment |
| rubbish | trash, garbage |
| cos | 'cause |
| Boxing Day | the day after Christmas |
| "Mind the X" | "Watch the X" |
| "Please can I have" | "Can I please have" |
| "half twelve" | "twelve-thirty" |
| "this bit" | "this part" |

## Dates and units

- Month first: `12/23`, `DEC 23`, `Dec 23`, "December 23rd". Never `23/12` or `23 DEC`.
- Feet, miles, pounds, Fahrenheit for the player, unless the setting is foreign on purpose.
- 24-hour times are fine on machine printouts; people say "eleven-forty" or "11:40 PM".

## Search tips

- Regex boundaries fail after an escaped `\n` in CSV cells (`\nMum` has no word boundary). Use
  `(?<![0-9A-Za-z])` lookbehinds, or search without `\b`.
- Check tests for asserted strings before changing text.
