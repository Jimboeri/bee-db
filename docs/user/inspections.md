# Inspections

An inspection records what you found when you opened a hive: how many
bees, the brood, varroa, stores, disease and temper, plus notes and
photos. Over time, a colony's inspections show how it is doing.

## Adding an inspection

Open the colony's page and press **Inspect**. (Only current colonies can
be inspected; a dead or sold colony has no **Inspect** button.)

![The Add Inspection form](../img/inspections/add.png)

The date is filled in with today; change it if you are entering an older
inspection. Every other field starts as **Not recorded**: leave a field
like that if you didn't check it.

| Field | What to record |
|---|---|
| **Bee numbers** | How many bees there are: how many frames are covered |
| **Eggs & larvae** | From *Lots of eggs & larvae, good brood pattern*, through *spotty brood* and *A few larvae, no eggs seen*, to *None* |
| **Varroa** | From *No varroa seen*, through *1 - 2*, *3 - 6* and *7 - 15*, to *More than 15 varroa / 300 bees* |
| **Weight** | How much honey and nectar the hive has stored |
| **Disease** | *No disease present*, *Some disease* or *Heavy disease infection* |
| **Temper** | *Calm bees*, *Bees a bit defensive* or *Bees attack beekeeper* |
| **Brood frames** | The number of frames with brood on them |
| **Queen seen** | Tick it if you saw the queen |
| **Marked queen seen**, **Queen cells** | Only if you [track queens](queens.md#inspections) |
| **Notes** | Anything else: what you did, what to look for next time |

In each list the first choice is the best and the last the worst.

### Bee numbers and weight depend on the colony's size

What counts as "lots of bees" or "plenty of honey" depends on the size of
the hive, so the choices for **Bee numbers** and **Weight** change with
the colony's size (set when you
[add or edit the colony](colonies.md#adding-a-colony)). For example:

| Colony size | Best bee numbers choice | Best weight choice |
|---|---|---|
| Micro or Little (mini frames, nuc) | Bees on all frames | Good honey stores |
| Small (one brood box) | Bees on all frames | 10 kg or more |
| Large (two brood boxes) | Most frames with bees | 20kg or more honey |
| Huge (three or more boxes) | 20 or more frames with bees | 20kg or more honey |

If a colony grows, for example when you add a second brood box, edit the
colony and change its size so the choices fit.

### On your phone

The form works on a phone, so you can fill it in at the hive.

![The Add Inspection form on a phone](../img/inspections/add-phone.png){ width="300" }

## After saving: the inspection summary

Press **Save inspection** and bee-db shows a summary of what you
recorded, with the colony's health score.

![The inspection summary](../img/inspections/summary.png)

The summary also lists:

- **Photos** added to the inspection, each with **Edit** and **Delete**
- **Varroa treatments** still in the hive, with **Remove treatment** to
  record taking them out
- the colony's **Reminders** that aren't done yet, with **Mark done**

Under **What next?** you can:

| Button | What it does |
|---|---|
| **Add varroa treatment** | Record a treatment you put in during this inspection |
| **Add reminder** | Set a reminder for the colony, such as "add a super" |
| **Add photos** | Add photos to this inspection (see [below](#adding-photos)) |
| **Edit inspection** | Fix anything you got wrong |
| **Done** | Go back to the colony's page |

Each of these brings you back to the summary when you've finished, so you
can do several in turn before pressing **Done**.

## The health score

Each inspection gets a **colony health** score, from 0% to 100%. It is
shown on the summary, on the inspection's page, against each inspection
on the colony page, and as a chart in the
[colony report](reports.md#colony-report), so you can compare a colony
from one inspection to the next. An inspection where none of the scored
items was recorded shows **Not scored**.

Each item you record earns points; the best choice earns all of them,
and each step down the list earns fewer:

| Item | Points for the best choice |
|---|---|
| Bee numbers | 5 |
| Eggs & larvae | 5 |
| Varroa | 10 |
| Weight | 5 |
| Disease | 3 |
| Temper | 3 |

The score is the points earned as a percentage of the points possible.

- Varroa is worth double: it is the biggest threat to a colony's health.
  *No varroa seen* earns all 10 points, and each step down the list
  earns 2 fewer.
- Items left as **Not recorded** are left out, so they don't lower the
  score. The exception is varroa: an inspection without a varroa reading
  scores a little lower, as a nudge to check for mites.
- *Heavy disease infection* and *Bees attack beekeeper* take a point off
  the score rather than just scoring nothing.

!!! example
    Kahu's inspection above records the best choice for everything except
    varroa (*1 - 2 varroa / 300 bees*, the second choice). That earns 29 of
    the 31 possible points: 94%.

Brood frames, queen seen and notes don't affect the score.

## Viewing an inspection

A colony's page lists its **Inspections in the last year**. Click a date
to open that inspection.

![An inspection's page](../img/inspections/detail.png)

The **Colony** button goes back to the colony. **Edit** changes the
inspection, and the **Actions** menu has the rest:

![The inspection's Actions menu](../img/inspections/actions.png)

## Editing an inspection

Press **Edit** on the inspection's page (or **Edit inspection** on the
summary). The form is the same as for adding one; change what you need and
press **Save changes**.

![Editing an inspection](../img/inspections/edit.png)

## Deleting an inspection

Choose **Actions → Delete** on the inspection's page. Bee-db asks you to
check first. If the inspection has photos, it tells you how many: they are
deleted with it.

![The delete check](../img/inspections/delete.png)

Press **Confirm deletion** to delete it, or **Cancel** to keep it. A
deleted inspection can't be brought back.

## Adding photos

Press **Add photos** on the summary, or choose **Actions → Add photo** on
the inspection's page.

![Adding photos to an inspection](../img/inspections/photos.png)

Press **Choose Files**, or on a computer drag the photos onto the dashed
box. On a phone you can take a photo with the camera or pick up to 10 from
your gallery. Add a title if you like; left blank, the
photos are named after the colony and the date. Then press **Upload**.

Large photos are shrunk on your phone or computer before they are sent,
so uploading is quicker and uses less data.

An inspection with photos shows a small one next to its date on the
colony's page.

## How often to inspect

Bee-db can remind you when a colony is due for an inspection. You choose
how many days apart inspections should be in each season. The settings
start as:

| Season | Days between inspections |
|---|---|
| Spring | 7 |
| Summer | 14 |
| Autumn | 14 |
| Winter | 60 |

To change them, open the account menu (your initials at the right of the
menu bar) and choose **Inspection preferences** (see
[Inspection preferences](other.md#inspection-preferences)).

![Inspection preferences](../img/inspections/preferences.png)

The season is worked out from today's date and where your first apiary
is, so it is right in either hemisphere.

A colony that hasn't been inspected for longer than this is flagged in
your weekly summary email ("You are overdue for an inspection"), as is a
colony with no inspections at all. The weekly email is turned on and off
under **Communication preferences**.
