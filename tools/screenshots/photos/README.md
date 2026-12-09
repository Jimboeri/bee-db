# Demo photos

Real photos for the demo beekeeper's screenshots. `demo_data` uses a file
here in place of its drawn honeycomb picture when the name matches:

| File | Shown as |
|---|---|
| `home.jpg` | Home Orchard apiary: "Hives behind the hedge" |
| `hill.jpg` | Hilltop Farm apiary: "Track to the top paddock" |
| `kahu.jpg` | Kahu colony: "Kahu brood frame" |
| `tui.jpg` | Tui colony: "Tui new queen" |
| `kahu-honey.jpg` | Kahu's latest inspection: "Capped honey" |

Any format Pillow opens will do, but keep the `.jpg` name. Photos are
turned upright, shrunk to 1600 pixels on the longest side and saved
without EXIF data (so no camera GPS location) when the demo is built.
These files are committed, so use photos you're happy to publish.

Then run `tools/screenshots/take.sh` to rebuild the demo and retake the
screenshots.
