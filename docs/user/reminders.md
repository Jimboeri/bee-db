# Reminders

A reminder is a note to yourself about something to do with a colony or
an apiary by a certain date: add a super, check the brood again, requeen,
cut the grass around the hives. Bee-db shows
which reminders are overdue and emails you when one falls due.

## Adding a reminder

There are two ways to add a reminder:

- During an inspection: press **Add reminder** on the
  [inspection summary](inspections.md#after-saving-the-inspection-summary).
- At any other time: on the colony's page, choose
  **Other actions → Add reminder**.

![Adding a reminder](../img/reminders/add.png)

For a job that's about the site rather than one colony, add the reminder
to the apiary: on the apiary's page, choose **Actions → Add reminder**.
The form is the same, and says the reminder is for the whole apiary.

![Adding a reminder for an apiary](../img/reminders/add-apiary.png)

Enter a **Subject**, such as "Add a second super", and if you like a
**Description** with more detail. The **Due** date starts a week from
today; change it to when the job needs doing. Press **Add reminder**.

If you [track queens](queens.md), introducing a caged queen or a queen cell
can add a reminder for you: to check she was released, or to check for
eggs. See [Introducing or replacing a queen](queens.md#introducing-or-replacing-a-queen).

## Seeing your reminders

A colony's page lists its **Reminders** that aren't done yet, soonest
first. Once a reminder's due date has passed, it shows **Overdue**.

![A colony's reminders](../img/reminders/colony.png)

The colony also gets an **Overdue reminder** badge on its apiary's page.

![The Overdue reminder badge on the apiary page](../img/reminders/badge.png)

The apiary's page also lists every reminder that isn't done yet, soonest
first: the apiary's own reminders (marked *Apiary*) and those of its
current colonies (with the colony's name). So you can see everything to do
at a site in one place.

![The reminders on an apiary's page](../img/reminders/apiary.png)

The inspection summary lists the colony's reminders too, so you see them
while you are at the hive.

Click a reminder's date to open it.

![A reminder](../img/reminders/detail.png)

## Completing a reminder

When you've done the job, mark the reminder as done:

- On the inspection summary, press **Mark done** under the reminder.
- Otherwise, open the reminder and press **Mark completed**.

Bee-db shows the reminder and asks you to check it's the right one.

![Marking a reminder done](../img/reminders/complete.png)

Press **Mark completed**. The reminder drops off the colony's and the
apiary's lists, and its badges go.

## Editing a reminder

Open the reminder and press **Update**. You can change the subject,
description and due date, or tick **Completed**. Press **Save changes**.

![Editing a reminder](../img/reminders/edit.png)

To put off a reminder, edit it and move its due date.

## Reminder emails

Bee-db checks your reminders every hour. When a reminder's due date
arrives, it sends you an email headed **Reminders from Bee-db**:

![A reminder email](../img/reminders/email.png)

The email lists the reminders that have just fallen due, apiary by apiary
and colony by colony, with links to each one. If the apiary or colony has
earlier reminders still not done, it lists those as well under **Older
reminders**.

Each reminder is emailed once, when it falls due; bee-db doesn't keep
emailing you about it. It does stay on the colony's (or apiary's)
page, marked **Overdue**, until you mark it done. Reminders are only emailed for
current colonies, not for dead, sold or combined ones.

Open reminders are also listed in the
[weekly summary email](other.md#the-weekly-summary-email), if you have it
turned on.
