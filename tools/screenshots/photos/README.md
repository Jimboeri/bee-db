# Demo photos

Real photos for the demo beekeeper's screenshots. `demo_data` uses a file
here in place of its drawn honeycomb picture when the name matches:

| File             | Shown as                                        |
| ---------------- | ----------------------------------------------- |
| `home.jpg`       | Home Orchard apiary: "Hives along the back fence" |
| `hill.jpg`       | Hilltop Farm apiary: "Painted hives on the stand" |
| `kahu.jpg`       | Kahu colony: "Kahu brood frame"                 |
| `tui.jpg`        | Tui colony: "Tui new queen"                     |
| `kahu-honey.jpg` | Kahu's latest inspection: "Capped honey"        |

Only use your own photos (or ones you have permission to publish): this
repo and the documentation site are public.

Commit prepared copies, not the camera originals. Phone photos hold the
GPS location where they were taken, which would show where your hives are.
Shrink each one to 1600 pixels on the longest side and save it without
EXIF data, for example:

```python
from PIL import Image, ImageOps

with Image.open("original.jpg") as src:
    im = ImageOps.exif_transpose(src).convert("RGB")
im.thumbnail((1600, 1600))
im.save("kahu.jpg", quality=85)  # no metadata is kept
```

Keep the originals in `.originals/` here: it is git-ignored. (`demo_data`
does the same shrinking and stripping when it builds the demo, but that
only protects the demo's copies, not the files committed here.)

A missing file is drawn as honeycomb instead. Then run
`tools/screenshots/take.sh` to rebuild the demo and retake the screenshots.
