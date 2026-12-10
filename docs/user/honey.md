# Honey extraction

Bee-db keeps a record of the honey you extract: when, how much, what kind,
and which colonies it came from. You can weigh each colony's honey
separately, or mix the honey from several colonies and weigh it together.

## Recording honey from an apiary

Most beekeepers extract a whole apiary at once. Open the apiary and choose
**Actions → Record honey extraction**.

![Recording honey extracted from an apiary](../img/honey/apiary-add.png)

| Field | What to enter |
|---|---|
| **Date extracted** | The day you extracted the honey |
| **Honey type** | Optional, in your own words: *Manuka*, *clover*, *bush* and so on |
| **Weigh each colony separately** | Leave it off if the colonies' honey was mixed and weighed together. Turn it on if you weighed each colony's honey on its own |
| **Total honey (kg)** | The weight of the mixed honey (only when the honey was mixed) |
| **Colonies extracted from** | The apiary's current colonies, all ticked. Untick any you didn't take honey from |
| **Notes** | Anything else, such as how many supers or frames you spun |

With **Weigh each colony separately** turned on, the total box is replaced
by a kg box next to each colony. Fill in a weight for every colony that is
ticked; the total is added up for you.

![Weighing each colony separately](../img/honey/apiary-add-weighed.png)

Press **Save**. You are taken back to the apiary page.

## Recording honey from one colony

To record honey from a single colony, open the colony and choose
**Other actions → Record honey extraction**. Enter the date, the weight in
kg, the honey type if you like, and any notes.

![Recording honey from one colony](../img/honey/colony-add.png)

## Honey this season

The apiary page shows the honey extracted this season: the total, and
each extraction with its date, weight, honey type and colonies.

![Honey this season on the apiary page](../img/honey/apiary.png)

A colony's page shows the same for the extractions it was part of. Honey
weighed on its own counts towards the colony's total. Honey that was mixed
with other colonies shows as **Shared**, with the total for the whole
extraction, because there's no way to tell how much of it came from each
colony.

![Honey this season on the colony page](../img/honey/colony.png)

!!! note "What counts as a season"
    The honey season runs from spring to autumn. In the southern
    hemisphere it starts on 1 July and crosses New Year, so it is shown
    like **2026/27**. In the northern hemisphere it is the calendar year.
    The apiary's latitude decides which (see
    [adding an apiary](apiaries.md#adding-an-apiary)).

## Viewing, changing and deleting an extraction

Click an extraction's date on the apiary or colony page to open it.

![An extraction](../img/honey/detail.png)

- **Change** opens the same form, filled in. You can switch between mixed
  and weighed separately, and tick or untick colonies. A colony that has
  since died, moved or been sold stays on the list if it was part of the
  extraction.
- **Delete** asks you to confirm, then deletes the extraction.

## Honey in the reports

The [apiary and colony reports](reports.md) show the honey extracted
during the report's period, and the [honey report](reports.md#honey-report)
adds up the last 5 seasons across all your apiaries.
