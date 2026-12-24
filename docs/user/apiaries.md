# Managing apiaries

An apiary is a place where you keep bees. Every colony (hive) belongs to an
apiary. Your home page lists your apiaries and shows them on a map.

![The home page: the apiary list and map](../img/apiaries/list.jpg)

Click an apiary's name in the list, or its pin or name on the map, to open it.

## Adding an apiary

On the home page, click **Add Apiary**.

![The Add Apiary form](../img/apiaries/add.png)

Only the **Apiary name** is required, but it is worth filling in:

- **Latitude and longitude**: puts the apiary on the map. Bee-db also uses
  your first current apiary's latitude to work out whether it is spring,
  summer, autumn or winter where you are, which sets how often your
  colonies are due for an inspection. Left at 0, the apiary sits on the
  equator, so do fill these in. The easiest way is the satellite map
  under the form: click where the hives are and the numbers are filled
  in for you. Drag the pin to move it, or zoom in with **+** to place it
  more exactly. If you are standing at the apiary with your phone, click
  **Use my location** instead (your browser asks first whether bee-db may
  use your location). You can also type the numbers in, and the pin
  moves to them.
- **Name of owner / occupier and phone**: who to contact about the site.
- **Address, location and hazards**: how to get there, where the hives
  are, and anything to watch out for.

Click **Submit** to save. You are taken to the new apiary's page.

## The apiary page

The apiary page shows the apiary's name and description, its current
colonies (with badges for overdue reminders or treatments that need
removing, and the colony's newest photo), the [reminders](reminders.md)
still to do for the apiary and its colonies, the
[honey extracted this season](honey.md#honey-this-season), the apiary's three newest
photos (with a **Show all photos** link when there are more) and a map.

![An apiary page](../img/apiaries/detail.jpg)

Click a colony's name to open it.

The **Actions** button lets you:

![The apiary page's Actions menu](../img/apiaries/actions.png)

| Action | What it does |
|---|---|
| Update apiary details | Change the name, location and other details (the same form as adding an apiary, with the map showing where it is now) |
| Add colony | Add a colony: a swarm, a purchase, or a new colony |
| Add reminder | Add a [reminder](reminders.md) for the whole apiary, not one colony. Not shown for a retired apiary |
| Record honey extraction | Record [honey extracted](honey.md) from the apiary's colonies. Not shown for a retired apiary |
| Add photo | Add a photo of the apiary |
| Retire apiary | Hide an apiary you no longer use (see below). Only shown once the apiary has no current colonies |

## Retiring an apiary

When you stop using a site, retire the apiary rather than leave it on your
list. A retired apiary:

- no longer appears in your apiary list or on the map
- can't have colonies added or moved to it
- keeps all its history: past colonies, inspections and photos
- stays in the **Reports** lists for 12 months after it was retired,
  marked as retired with the date

An apiary can only be retired once it has **no current colonies**. Move
each colony to another apiary, or record what happened to it (dead,
absconded, sold or combined), first. Until then, **Retire apiary** does
not appear in the Actions menu, and if you do reach the retire page it
lists the colonies still there:

![An apiary that still has colonies can't be retired](../img/apiaries/retire-blocked.png)

To retire an apiary:

1. Open the apiary's page.
2. Click **Actions**, then **Retire apiary**.

    ![Retire apiary in the Actions menu](../img/apiaries/actions-retire.png)

3. Click **Retire apiary** to confirm.

    ![Confirming that the apiary should be retired](../img/apiaries/retire.png)

### Finding and reinstating a retired apiary

If you have retired apiaries, a **Show retired apiaries** button appears
under your apiary list, with the number of retired apiaries. Click it to
see them, then click one to open it.

![The list of retired apiaries](../img/apiaries/retired-list.png)

Its page is marked **Retired** with the date.

![A retired apiary's page](../img/apiaries/retired-detail.jpg)

To use the apiary again, open it, click **Actions**, then **Reinstate
apiary**. It goes back on your list and map straight away.

![Reinstate apiary in a retired apiary's Actions menu](../img/apiaries/reinstate.png)
