# Managing colonies

A colony is one hive of bees. Each colony belongs to an
[apiary](apiaries.md), and bee-db keeps its whole history: where it came
from, its inspections, treatments and reminders, and what happened to it
in the end.

## The colony page

Open a colony by clicking its name on the apiary page.

![A colony page](../img/colonies/detail.png)

The colony page shows:

- the apiary, the colony's name and description, and the
  [health score](inspections.md#the-health-score) and comment from its last
  inspection. **Health over the year** opens the colony report with a
  chart of the score
- **Reminders** that are still open, and **Treatments still in the
  colony**, each with a badge when it is overdue
- **Inspections in the last year**, newest first, with each one's health
  score and a small photo when the inspection has one. Click a date to
  open the inspection
- **Treatments in the last year**
- **Honey this season**, when the colony has been part of an
  [extraction](honey.md#honey-this-season)
- the colony's three newest photos, with a **Show all photos** link when
  there are more (photos added to an inspection show with the inspection
  instead)

The **Inspect** button starts a new inspection. Everything else is in the
**Other actions** menu:

![The colony page's Other actions menu](../img/colonies/actions.png)

| Action | What it does |
|---|---|
| Add reminder | Add a reminder for this colony |
| Add treatment | Record a varroa treatment |
| Record honey extraction | Record [honey extracted](honey.md#recording-honey-from-one-colony) from this colony |
| Edit colony details | Change the name, description and size |
| Add photo | Add a photo of the colony |
| Move colony | Move it to another of your apiaries |
| Split colony | Record a new colony made from this one |
| Combine colonies | Combine another colony into this one |
| Sell/give colony | Record that it was sold or given away |
| 6 month report | The colony's report for the last 6 months |
| Print QR label | A [label for the hive](#a-qr-label-for-the-hive) that opens this page on your phone |
| Colony swarmed | Record that it swarmed |
| Colony Dead | Record that it died or absconded |

## Adding a colony

Open the apiary the colony is in, click **Actions**, then **Add colony**.
Choose how the colony arrived:

![Choosing how the colony arrived](../img/colonies/add-choose.png)

- **Swarm**: a swarm you caught. Also asks where it was caught and when.
- **Purchase/gift**: bought or given to you. Also asks for the seller's
  details (name, registration, email, phone and address), the date and
  the price.
- **Initial setup**: a colony you already have, when you first start
  using bee-db.

Each form asks for the colony's name, a description, its size and any
notes. Choose the size from the list, from **Micro** (a few mini frames)
up to **Huge** (three or more brood boxes). You can change it later with
**Edit colony details**. The size also decides the choices offered for
bee numbers when you inspect the colony.

![Adding a swarm](../img/colonies/add-swarm.png)

Click **Submit**. You are taken back to the apiary page, which now lists
the new colony.

A colony made by splitting one of your own colonies is added from that
colony instead: see [Splitting a colony](#splitting-a-colony).

## Editing a colony

Click **Other actions**, then **Edit colony details** to change the
colony's name, description or size.

![Editing a colony](../img/colonies/edit.png)

## Moving a colony to another apiary

1. Click **Other actions**, then **Move colony**.
2. Click the apiary to move it to. Only your current apiaries are listed;
   a [retired apiary](apiaries.md#retiring-an-apiary) must be reinstated
   first.

    ![Choosing the apiary to move to](../img/colonies/move-choose.png)

3. Click **Confirm move**.

    ![Confirming the move](../img/colonies/move-confirm.png)

The colony keeps all its history. The move is recorded, so reports show
where it was and when.

## Splitting a colony

When you make a new colony from an existing one (a split or a nuc), open
the colony you took it from, click **Other actions**, then **Split
colony**. Enter the new colony's name, description, size and any notes,
then click **Split colony**.

![Splitting a colony](../img/colonies/split.png)

The new colony is added to the same apiary, and its history records the
colony it was split from. Move it afterwards if it goes to another site.

If you [track queens](queens.md), the split page also asks which colony
keeps the queen, and whether the other raises its own queen or gets one
now. See [When colonies change](queens.md#when-colonies-change).

## Combining colonies

When you unite two colonies, open the one that carries on (the main
colony), click **Other actions**, then **Combine colonies**. Click the
colony that was combined into it.

![Choosing the colony to combine](../img/colonies/combine.png)

Only colonies in the same apiary are listed. If the other colony is at a
different site, [move it](#moving-a-colony-to-another-apiary) first.

Click **Yes, combine** to confirm.

![Confirming the combine](../img/colonies/combine-confirm.png)

The main colony carries on as before. The other colony is marked
**Combined** and leaves your colony lists; its history is kept.

If you [track queens](queens.md) and both colonies have a queen, the
confirm page asks which queen stays and what happened to the other.

## Selling or giving away a colony

Click **Other actions**, then **Sell/give colony**. Enter the date, the new
owner's details and, if it was sold, the price. Click **Submit**.

![Recording a sale](../img/colonies/sell.png)

The colony is marked **Sold/given** and leaves your colony lists.

## A QR label for the hive

Click **Other actions**, then **Print QR label**. The page shows a label
165 mm tall (2 cm less than a ¾ honey box) with:

- your beekeeper registration number, large, at the top. It comes from
  your [profile](other.md); if you haven't set it, the page says so and the
  label leaves it out
- a QR code
- the colony's name and your name, smaller, at the bottom

![A colony's QR label](../img/colonies/qr-label.png)

Click **Print**, and print at 100% (actual size, not "fit to page"). Cut
along the dashed line and laminate the label, then fix it to the hive.

At the hive, scan the code with your phone's camera: it opens the colony's
page, ready for you to click **Inspect**. You need to be signed in to
bee-db on the phone. Anyone else who scans it only sees the sign-in page,
so the label doesn't show your records to anyone.

The code opens the colony, not the box, so if you move the colony to
another hive, take the label with it. A colony keeps the same code when
you rename it or move it to another apiary; print a new label if you
want the new name on it.

## When a colony swarms

Click **Other actions**, then **Colony swarmed**. Enter the date it
swarmed (today to start with), add any notes (where the swarm went, or
whether queen cells were left, for example), then click **Submit**.
The old queen usually leaves with the swarm.

![Recording a swarm](../img/colonies/swarmed.png)

The colony stays one of your colonies. The swarm shows on its
[colony report](reports.md#colony-report). If you caught the swarm, add it
as a new colony with **Swarm** (see [Adding a colony](#adding-a-colony)).

If you [track queens](queens.md) and the colony has a queen, the page also
asks what happened to her:

| Choice | What happens |
|---|---|
| She left with the swarm (the default) | Her status becomes *Missing*, and the colony has no queen until you introduce one or record a new one |
| She stayed in the colony | Nothing changes |
| Don't know yet | Nothing changes. You can change her status on her page later |

## When a colony dies or absconds

Click **Other actions**, then **Colony Dead**. Choose **Dead** or
**Absconded**, add any notes (what you found, for example), then click
**Submit**.

![Recording a dead colony](../img/colonies/dead.png)

If a queen is recorded for the colony, she is recorded as dead (or missing
if the colony absconded). A sold colony's queen is recorded as sold with
it.

## Colonies that are no longer current

A colony that has died, absconded, been sold or been combined no longer
appears on its apiary's page. Its page is marked with what happened and
when. It has no **Inspect** button, and its **Other actions** menu only
offers **Update colony** and the report:

![A dead colony's page](../img/colonies/dead-actions.png)

To find it again, use **Reports**, then [**Colony report**](reports.md#colony-report): colonies
that are no longer current are listed there, with their status, for six
months after the last change.
