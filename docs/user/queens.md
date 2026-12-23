# Queens

Queen tracking lets you keep a record of each queen: how old she is, her
marking colour, where she came from, and which colonies she has headed.
Bee-db uses it to tell you which colonies have no laying queen and which
queens are due for replacing.

Queen tracking is **optional** and starts turned off. If you don't want it,
nothing about queens appears anywhere except the **Queen seen** tick box on
an inspection.

## Turning queen tracking on

Open your account menu (the badge with your initials) and choose **Queen
preferences**. Tick **Track my queens** and press **Save changes**.

![The Queen preferences page](../img/queens/preferences.png)

**Replace queens after this many years** is how old a queen can get before bee-db
lists her as due for replacing. It starts at 2 years; choose from 1 to 10.

If you turn queen tracking off later, your queen records are kept. They come
back when you turn it on again.

## Your queens

With queen tracking on, the menu bar has a **Queens** item. It lists your
current queens: laying queens, virgins and queen cells, and queens in a cage
or a queen bank. Choose **All** to see past queens too.

![The list of queens](../img/queens/list.png)

Each queen shows her year, age, marking colour, the colony she's in and her
status. Click her name to open her page.

### Adding a queen

Press **Add a queen** to record a queen who isn't in a colony yet, such as a
queen you have bought or have in a bank. To put a queen into a colony, use
[Introducing a queen](#introducing-or-replacing-a-queen) instead: you can
enter a new queen there too.

![Adding a queen](../img/queens/add.png)

| Box | What to enter |
|---|---|
| **Name or tag** | Anything that identifies her. If you leave it empty, bee-db names her for you (see below) |
| **Year she emerged** | The year she hatched. If you enter the **Date she emerged**, the year comes from it |
| **Marking colour** | Bee-db suggests the international colour for her year: white for years ending 1 or 6, yellow 2 or 7, red 3 or 8, green 4 or 9, blue 5 or 0. Change it if she's marked differently, or choose *Not marked* |
| **Wing clipped** | Tick it if her wing is clipped |
| **Source** | Where she came from: bought, your own rearing, a swarm, supersedure, emergency cells, a walk-away split, or unknown |
| **Supplier**, **Line or breed** | If you know them |
| **Mother** | One of your queens, if she's this queen's mother |
| **Status** | For a new queen not in a colony, usually *Caged or banked* |
| **Notes** | Anything else |

Not everyone names their queens. If you don't, bee-db gives her a name made
of `#`, her year and a number, such as **#2026-3**. The name box shows the
name it will use: press **Tab** in the box to accept it.

### A queen's page

A queen's page shows everything recorded about her, her mother and
daughters, and **Colonies she has headed**: each colony she was in, from
when to when, how many inspections there were and the colony's average
[health score](inspections.md) while she headed it. It helps you compare
queens.

![A queen's page](../img/queens/detail.png)

Press **Change** to edit her details or change her status, for example to
*Dead*, *Missing*, *Superseded* or *Replaced*. A queen who is no longer
current leaves her colony.

## Queens in colonies

The colony page has a **Queen** row: the colony's queen and her status, or
*No queen recorded*. A colony is **queen-right** only when it has a laying
queen; otherwise the row shows **Not queen-right**.

![The queen row on a colony page](../img/queens/colony.png)

### Introducing or replacing a queen

On the colony page, press **Introduce queen** (or **Replace queen** if the
colony has one).

![Introducing a queen](../img/queens/introduce.png)

1. Choose one of your queens who isn't in a colony, or leave **Queen** on
   *A new queen* and enter her details.
2. Choose how **She's going in**: *Mated and laying*, *In a cage, to be
   released*, or *Virgin queen or queen cell*. Only a laying queen makes the
   colony queen-right.
3. Enter the **Date introduced**.
4. If the colony already has a queen, choose **What happened to the queen
   there now**: replaced, dead, or caged or banked. A caged or banked queen
   stays in your list of queens, ready to go into another colony.
5. Press **Save**.

When a queen goes in caged, or as a virgin or queen cell, bee-db offers to
**Add a reminder**:

- for a caged queen, to check she was released, 5 days later;
- for a virgin or queen cell, to check for eggs, 21 days later.

The box is ticked; untick it if you don't want the reminder. The reminder
shows with the colony's other [reminders](reminders.md) and is emailed when
it falls due.

When a virgin starts laying, open her page, press **Change** and set her
**Status** to *Laying*. The colony becomes queen-right.

### When colonies change

Bee-db keeps the queen in step when you [manage a colony](colonies.md):

| You | What happens to the queen |
|---|---|
| **Split** a colony | You choose which colony keeps the queen: the original or the new one. The other either raises its own queen (a walk-away split) or gets a queen or queen cell now, which takes you to the Introduce queen page for it |
| **Combine** two colonies | If both have a queen, you choose which one stays and what happened to the other. If only the colony being combined in has one, she moves across |
| Record a colony as **dead** or **absconded** | Her status becomes *Dead*, or *Missing* if it absconded |
| **Sell or give away** a colony | Her status becomes *Sold or given away* |
| Record that a colony **swarmed** | You choose: she left with the swarm (the default; her status becomes *Missing*), she stayed, or you don't know yet (nothing changes) |

## Inspections

With queen tracking on, the inspection form has two more boxes after
**Queen seen**:

- **Marked queen seen**: tick it if you saw the colony's marked queen.
- **Queen cells**: *None*, *Swarm cells*, *Supersedure cells* or
  *Emergency cells*. Leave it on *Not recorded* if you didn't look.

They show on the inspection's page and summary too. See
[Inspections](inspections.md).

## The weekly summary email

If you get the [weekly summary email](other.md#the-weekly-summary-email),
it has a **Queens** section with:

- the colonies that are not queen-right, and any caged or virgin queen in
  them;
- the queens due for replacing: those as old as your **Replace queens
  after this many years** setting, or older.

The section is left out when there's nothing to list.

## Reports

The [colony report](reports.md#colony-report) has a **Queens** section: the
queens that headed the colony in the report's period, with their dates.
Queen events, such as a queen introduced or replaced, are in the report's
list of events.

![The queens on a colony report](../img/queens/report.png)

Your queens are also in the read-only API, for
[connecting other systems](other.md#connecting-other-systems).
