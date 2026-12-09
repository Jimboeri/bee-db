# Varroa treatments

Bee-db keeps track of the varroa treatments in each colony: what went in,
when, when it has to come out, and how many mites there were before and
after.

## Adding a treatment

There are two ways to add a treatment:

- During an inspection: press **Add varroa treatment** on the
  [inspection summary](inspections.md#after-saving-the-inspection-summary).
  The date put in and the varroa count before treating are filled in from
  the inspection.
- At any other time: on the colony's page, choose
  **Other actions → Add treatment**.

![Adding a varroa treatment](../img/treatments/add.png)

| Field | What to enter |
|---|---|
| **Treatment type** | The product you used, chosen from the list |
| **Date put in** | When the treatment went into the hive |
| **Date to remove** | When it has to come out (see below) |
| **Varroa per 300 bees before treating** | Your mite count before treating, if you did one |
| **Notes** | Anything else, such as how many strips and where |

Press **Add treatment** to save it.

### Treatment types

Once you choose the treatment type, its description and instructions
appear under it.

If the treatment stays in the hive for a set time, as strips do, bee-db
fills in **Date to remove** for you: the date put in plus the number of
days the product stays in. Change it if you need to. If you change the
date put in, the removal date moves with it.

Treatments that aren't removed, such as a single dose, have no removal
date. They are recorded as complete as soon as you save them.

The list of treatment types is kept by the site's administrators. If the
product you use isn't there,
[ask for it to be added](feedback.md).

## Treatments still in a colony

A colony's page lists the **Treatments still in the colony**, with the date
each one has to come out. Once that date has passed, it shows **Overdue for
removal**.

![Treatments still in the colony](../img/treatments/colony.png)

The colony also gets a **Treatment needs removal** badge on its apiary's
page, so you can see at a glance which hives need attention.

![The Treatment needs removal badge on the apiary page](../img/treatments/badge.png)

Further down the colony's page, **Treatments in the last year** lists
every treatment put in over the last year, whether it is still in or not.
Click a treatment to open it.

![A treatment's page](../img/treatments/detail.png)

## Removing a treatment

When you take a treatment out, record it:

- During an inspection: press **Remove treatment** next to it on the
  inspection summary. The date taken out and the varroa count after
  treating are filled in from the inspection.
- At any other time: open the treatment and press **Mark treatment
  removed**.

![Recording a treatment's removal](../img/treatments/remove.png)

Check the date it came out and enter your mite count after treating, if
you did one. **Treatment completed & removed** is already ticked. Press
**Save**.

The treatment then drops off the list of treatments still in the colony,
and its badges go. Its page shows both mite counts, so you can see how well
it worked.

![A completed treatment](../img/treatments/detail-done.png)

## Editing a treatment

Open the treatment and press **Update**. You can change any of its
details, including the mite count after treating, and tick or untick
**Treatment completed & removed**. Press **Save changes**.

![Editing a treatment](../img/treatments/edit.png)
