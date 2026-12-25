# Introduction

This guide shows you how to use bee database (bee-db) to keep your
beekeeping records. The screenshots come from a demonstration account
with made-up apiaries and colonies.

## What bee-db is for

Bee-db keeps all your beekeeping records in one place, so you can:

- see at a glance which colonies need attention: overdue reminders and
  varroa treatments due out are flagged on the apiary page
- look back over a colony's inspections to see how it is doing
- get an email when a reminder falls due
- keep a history of where each colony came from and what happened to it
- if you want to, keep track of your queens: their age, marking and which
  colonies they headed
- get a weekly summary email, if you want one, that warns you when a
  colony is overdue for an inspection. How often you want to inspect can
  differ by season, and bee-db works out the season from where your
  apiaries are, in either hemisphere

## How your records fit together

Everything belongs to an **apiary**. Each apiary holds **colonies**, and
each colony has its own inspections, reminders, treatments and photos.

```mermaid
flowchart LR
    A[Apiary] --> C[Colony]
    C --> I[Inspections]
    C --> R[Reminders]
    C --> T[Varroa treatments]
    A -. photos .- P[Photos]
    C -. photos .- P
    I -. photos .- P
```

So the usual order is: add an apiary, add its colonies, then record
inspections as you do them.

## Finding your way around

Every page has the same header. The round badge with your initials, at
the right of the menu bar, is your account menu: your profile and
preferences, and **Sign out**.

![The page header and menu](../img/intro/header.png)

The menu bar has these items:

| Menu | What it shows |
|---|---|
| **Apiaries** | Your home page: your apiaries and a map |
| **Reports** | Colony and apiary reports, purchases and sales |
| **Queens** | Your queens, if you [track them](queens.md) |
| **Feedback & Comments** | Report a problem or ask for an improvement |
| **Help** | This user guide, in a new tab |

Most of the work is done from an apiary or colony page. Their **Actions**
(or **Other actions**) button opens a menu of what you can do there, and
buttons at the bottom take you back up a level.

![The colony page's Other actions menu](../img/colonies/actions.png)

## On your phone

Bee-db works on a phone, so you can record an inspection at the hive. On a
narrow screen the menu folds away: tap the **☰** button to open it.

<div class="grid" markdown>

![A colony page on a phone](../img/intro/phone-colony.png){ width="260" }
![The menu opened on a phone](../img/intro/phone-menu.jpg){ width="260" }

</div>

## Who can see your records

Your records are private to you; other beekeepers can't see them. The
site's administrators can look at an account, without changing anything,
to help when you report a problem.

## Contents of this guide

1. **Introduction** (this page)
2. [Registering and signing in](register.md): creating an account, signing in and out, changing or resetting your password
3. [Managing apiaries](apiaries.md)
4. [Managing colonies](colonies.md): adding, moving, splitting, combining, selling and recording dead colonies
5. [Inspections](inspections.md): recording an inspection, the health score, photos and how often to inspect
6. [Varroa treatments](treatments.md): adding treatments, mite counts and recording their removal
7. [Honey extraction](honey.md): recording the honey you extract from an apiary or a colony
8. [Reminders](reminders.md): adding, completing and editing reminders, and reminder emails
9. [Queens](queens.md): optional queen tracking: your queens, introducing and replacing them, and queen reminders
10. [Reports](reports.md): colony, apiary and honey reports, purchases and sales
11. [Other features](other.md): your profile, preferences, the weekly summary email, photos and connecting other systems
12. [Asking for improvements](feedback.md): reporting a problem or asking for a feature
