// Card 775: shrink photos in the browser before they are uploaded.
//
// Phone photos are often 3-6 MB. Out in the field over mobile data that is
// slow, costs data, and a few at once can run past the server's time limit.
// Any form marked data-shrink-photos has its JPEG/WebP/HEIC photos scaled
// down to PHOTO_MAX_SIDE pixels on the long side and saved as JPEG before
// the form is sent. If anything goes wrong, or the browser can't do it, the
// photo is sent exactly as chosen, so nothing is ever lost.
//
// Browsers apply the photo's EXIF orientation when they decode it, so the
// canvas copy is already the right way up.
(function () {
  "use strict";

  const PHOTO_MAX_SIDE = 2000;
  const PHOTO_QUALITY = 0.85;
  const PHOTO_MIN_BYTES = 500 * 1024; // smaller files are sent as they are
  // PNG and GIF are left alone: they may be screenshots, diagrams or
  // animations that JPEG would spoil.
  const SHRINK_TYPES = ["image/jpeg", "image/webp", "image/heic", "image/heif"];

  function loadImage(file) {
    return new Promise(function (resolve, reject) {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = function () {
        resolve({ img: img, url: url });
      };
      img.onerror = function () {
        URL.revokeObjectURL(url);
        reject(new Error("Could not read " + file.name));
      };
      img.src = url;
    });
  }

  async function shrinkPhoto(file) {
    if (!SHRINK_TYPES.includes(file.type) || file.size < PHOTO_MIN_BYTES) {
      return file;
    }
    const loaded = await loadImage(file);
    try {
      const img = loaded.img;
      const w = img.naturalWidth;
      const h = img.naturalHeight;
      const scale = Math.min(1, PHOTO_MAX_SIDE / Math.max(w, h));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(w * scale);
      canvas.height = Math.round(h * scale);
      canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise(function (resolve) {
        canvas.toBlob(resolve, "image/jpeg", PHOTO_QUALITY);
      });
      if (!blob || blob.size >= file.size) {
        return file; // no smaller: keep the original
      }
      const name = file.name.replace(/\.[^.]*$/, "") + ".jpg";
      return new File([blob], name, {
        type: "image/jpeg",
        lastModified: file.lastModified,
      });
    } finally {
      URL.revokeObjectURL(loaded.url);
    }
  }

  function setButton(form, text, disabled) {
    const button = form.querySelector("[type=submit]");
    if (!button) return;
    if (!button.dataset.label) button.dataset.label = button.value;
    button.value = text || button.dataset.label;
    button.disabled = disabled;
  }

  document.addEventListener("submit", async function (ev) {
    const form = ev.target;
    if (!form.matches("form[data-shrink-photos]")) return;
    const inputs = Array.from(form.querySelectorAll("input[type=file]")).filter(
      function (input) {
        return input.files && input.files.length;
      }
    );
    if (!inputs.length || typeof DataTransfer === "undefined") return;

    ev.preventDefault();
    setButton(form, "Preparing photos…", true);
    for (const input of inputs) {
      try {
        const chosen = new DataTransfer();
        for (const file of input.files) {
          let out = file;
          try {
            out = await shrinkPhoto(file);
          } catch (e) {
            out = file;
          }
          chosen.items.add(out);
        }
        input.files = chosen.files;
      } catch (e) {
        // Leave this input's files as chosen.
      }
    }
    setButton(form, "Uploading…", true);
    form.submit(); // does not fire "submit" again
  });

  // Coming back to the page (browser Back) re-enables the button.
  window.addEventListener("pageshow", function () {
    document.querySelectorAll("form[data-shrink-photos]").forEach(function (form) {
      setButton(form, null, false);
    });
  });
})();
