// Card 360: drag and drop photos onto the photo upload forms.
//
// Every file box in a form marked data-shrink-photos (the add/replace photo
// forms) is wrapped in a drop zone. Dropping photos on it puts them in the
// file box, exactly as if they had been chosen with "Choose File", so the
// form, photoShrink.js and the server checks all work as before. Without
// JavaScript, or in a browser that can't set a file box's files, the plain
// file box is still there.
(function () {
  "use strict";

  if (typeof DataTransfer === "undefined") return;

  function hasFiles(ev) {
    return ev.dataTransfer && Array.from(ev.dataTransfer.types).includes("Files");
  }

  function showChosen(zone, input) {
    const list = zone.querySelector(".photo-drop-files");
    const names = Array.from(input.files).map(function (f) {
      return f.name;
    });
    list.textContent = names.length ? "Chosen: " + names.join(", ") : "";
  }

  function makeZone(input) {
    const zone = document.createElement("div");
    zone.className = "photo-drop";
    const hint = document.createElement("div");
    hint.className = "photo-drop-hint";
    hint.textContent = input.multiple
      ? "Drag photos here, or choose them below"
      : "Drag a photo here, or choose one below";
    const list = document.createElement("div");
    list.className = "photo-drop-files";
    input.parentNode.insertBefore(zone, input);
    zone.appendChild(hint);
    zone.appendChild(input);
    zone.appendChild(list);

    zone.addEventListener("dragenter", function (ev) {
      if (!hasFiles(ev)) return;
      ev.preventDefault();
      zone.classList.add("photo-drop-over");
    });
    zone.addEventListener("dragover", function (ev) {
      if (!hasFiles(ev)) return;
      ev.preventDefault();
      ev.dataTransfer.dropEffect = "copy";
      zone.classList.add("photo-drop-over");
    });
    zone.addEventListener("dragleave", function (ev) {
      if (!zone.contains(ev.relatedTarget)) zone.classList.remove("photo-drop-over");
    });
    zone.addEventListener("drop", function (ev) {
      if (!hasFiles(ev)) return;
      ev.preventDefault();
      zone.classList.remove("photo-drop-over");
      const dropped = Array.from(ev.dataTransfer.files).filter(function (f) {
        return f.type.startsWith("image/") || f.type === "";
      });
      if (!dropped.length) return;
      const chosen = new DataTransfer();
      (input.multiple ? dropped : dropped.slice(0, 1)).forEach(function (f) {
        chosen.items.add(f);
      });
      input.files = chosen.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    });
    input.addEventListener("change", function () {
      showChosen(zone, input);
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    const inputs = document.querySelectorAll(
      "form[data-shrink-photos] input[type=file]"
    );
    if (!inputs.length) return;
    inputs.forEach(makeZone);
    // A photo dropped just outside the box must not make the browser leave
    // the form to show the photo instead.
    ["dragover", "drop"].forEach(function (name) {
      window.addEventListener(name, function (ev) {
        if (hasFiles(ev) && !ev.target.closest(".photo-drop")) ev.preventDefault();
      });
    });
  });
})();
