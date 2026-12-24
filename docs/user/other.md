# Other features

This section covers your profile and preferences, the weekly summary
email, photos, and connecting other systems to bee-db.

## Your profile

Your account menu is the round badge with your initials at the right of
the menu bar. Click it to open any part of your profile, or to sign out.

![The account menu](../img/other/account-menu.png)

Each part of your profile also has links down the left to the others.

![Your profile](../img/other/profile.png)

| Link | What it's for |
|---|---|
| **Personal details** | Your name, phone number, beekeeper registration number, address and email |
| **Change password** | Change your password (see [Changing your password](register.md#changing-your-password)) |
| **Inspection preferences** | How often you want to inspect, by season |
| **Communication preferences** | Whether you get the weekly summary email |
| **API access** | A key so other systems can read your records (see [Connecting other systems](#connecting-other-systems)) |

### Personal details

Press **Update details** to change them, then **Save changes**.

![Editing your personal details](../img/other/profile-edit.png)

Your **registration number** is your beekeeper or apiarist registration
number, if you have one: it is up to 10 characters.

### Changing your email address

Your email address is also your **sign-in name**, the name you sign in
with. Your profile shows both.

To change it, enter the new address under **Update details** and press
**Save changes**. Nothing changes straight away:

1. Bee-db emails a link to the new address, and tells your current address
   that a change was asked for.
2. Click the link within 3 days. You don't need to be signed in.
3. Your email address and sign-in name both change to the new address.
   Sign in with it from then on.

If your sign-in name isn't an email address (some admin accounts have a
plain name), it stays the same: only your email address changes.

An address that another account already uses can't be chosen. If the link
has expired, change the address on your profile again to get a new one.

!!! note
    If you changed your email address before December 2026, you may still
    sign in with the address you registered with: your profile shows your
    sign-in name. To sign in with your current address instead, press
    **Update details**, then **Save changes** without changing anything,
    and click the link bee-db emails you.

## Queen preferences

**Queen preferences** turns queen tracking on or off, and sets when queens
are due for replacing. See [Queens](queens.md#turning-queen-tracking-on).

## Inspection preferences

Bee-db can warn you when a colony is due for an inspection. You choose how
many days apart you want to inspect in each season:

| Season | Starts as |
|---|---|
| Spring | 7 days |
| Summer | 14 days |
| Autumn | 14 days |
| Winter | 60 days |

Choose **Inspection preferences**, enter the number of days for each
season and press **Save changes**. Bee-db shows **Inspection preferences
saved.**

![Your inspection preferences](../img/other/inspect-prefs.png)

### How bee-db works out the season

The season depends on the date and on which hemisphere your apiaries are
in. Bee-db uses your first current apiary, in alphabetical order (a retired
apiary is only used if you have no current ones). An apiary south of the
equator has summer from December to March; one north of it, from June to
September.

The seasons change at the solstices and equinoxes, around the 21st of
March, June, September and December, not on the 1st of the month. So in
New Zealand, early December is still spring.

A colony is overdue when its last inspection is more than the current
season's number of days ago. Overdue colonies are flagged in the weekly
summary email.

## The weekly summary email

The weekly summary email lists each apiary with current colonies (or with
reminders of its own), with the apiary's own reminders that aren't done
yet under **Apiary reminders**. Then, for each colony:

- its last inspection, with the date and your notes
- **You are overdue for an inspection** if it is overdue (or a note that
  it has no inspections)
- its reminders that aren't done yet

If you [track queens](queens.md#the-weekly-summary-email), a **Queens**
section lists colonies that are not queen-right and queens due for
replacing.

![The weekly summary email](../img/other/weekly-email.png)

The links open the apiary, colony, inspection or reminder in bee-db.

### Turning it on or off

The weekly summary email is off unless you turn it on. Choose
**Communication preferences**, tick **Send me the weekly summary email**
and press **Save changes**. The page also says which day and time the
summary is sent, and when you last got one.

![Turning on the weekly summary email](../img/other/comms-prefs.png)

[Reminder emails](reminders.md#reminder-emails) are separate: they are
always sent when a reminder falls due.

## Photos

You can add photos to an apiary, a colony or an inspection.

| To add a photo to | Do this |
|---|---|
| An apiary | On the apiary's page, choose **Actions → Add photo** |
| A colony | On the colony's page, choose **Other actions → Add photo** |
| An inspection | See [Adding photos](inspections.md#adding-photos) (you can add several at once) |

For an apiary or a colony, give the photo a **Title**, then press
**Choose File** and pick the photo, or drag the photo from your computer
onto the dashed box. On a phone you can take one with the camera. Press
**Upload**.

![Adding a photo to a colony](../img/other/photo-add-colony.png)

Photos can be JPEG, PNG, WebP or GIF, up to 10 MB each. Large photos are
shrunk on your phone or computer before they are sent, so uploading is
quicker and uses less data.

### Where photos show

The three newest photos appear at the bottom of the apiary's or colony's
page, each with **Edit** and **Delete** buttons. Pages show a smaller copy
of each photo, so they load quickly; click a photo to see it full size.

If there are more than three, a **Show all photos** link under them shows
how many there are. It opens a page with every photo, newest first, where
you can edit or delete older ones too.

![A colony's photos](../img/other/colony-photos.png)

A colony's newest photo, including photos from its inspections, also
shows as a small picture next to it on the apiary's page.

### Editing a photo

Press **Edit** under the photo. You can change its title, or choose a new
image to replace it. Leave **Replace image** empty to keep the current one.
Press **Save**.

![Editing a photo](../img/other/photo-edit.png)

### Deleting a photo

Press **Delete** under the photo. Bee-db shows the photo and asks you to
check. Press **Confirm deletion** to delete it for good, or **Cancel**.

![Deleting a photo](../img/other/photo-delete.png)

## Connecting other systems

Other systems, such as Home Assistant, Node-RED or a spreadsheet, can read
your apiaries, colonies, inspections, treatments, reminders and honey
extractions from bee-db, for example to show which colonies are due for an
inspection or how much honey you have taken this season. They
can only read; they can't change anything.

They need an API key. Open the account menu (your initials at the right
of the menu bar), choose **API access**, then **Make an API key**.

![The API access page](../img/other/api-access.png)

Treat the key like a password. If someone else may have seen it, press
**Replace key**: the old key stops working straight away. **Remove key**
turns API access off.

The page shows a command to try the key. The
[API guide](https://jimboeri.github.io/bee-db/dev/api-guide/) lists everything the API returns.
