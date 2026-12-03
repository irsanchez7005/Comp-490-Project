/* ---- Calendar picker ---- */
(function () {
  const slotsByDate = JSON.parse(document.getElementById("slots-data").textContent);
  const dialog  = document.getElementById("picker-dialog");
  const daysEl  = document.getElementById("cal-days");
  const labelEl = document.getElementById("cal-label");
  const timeEl  = document.getElementById("time-select");
  const confirm = document.getElementById("confirm-picker");

  const MONTHS = ["January","February","March","April","May","June",
                  "July","August","September","October","November","December"];

  let chosen = dialog.dataset.date;
  let view = chosen && slotsByDate[chosen] ? new Date(chosen + "T00:00:00") : new Date();
  view.setDate(1);

  function key(y, m, d) {
    return y + "-" + String(m + 1).padStart(2, "0") + "-" + String(d).padStart(2, "0");
  }

  function render() {
    labelEl.textContent = MONTHS[view.getMonth()] + " " + view.getFullYear();
    daysEl.innerHTML = "";

    const firstDay = new Date(view.getFullYear(), view.getMonth(), 1).getDay();
    const total = new Date(view.getFullYear(), view.getMonth() + 1, 0).getDate();

    for (let i = 0; i < firstDay; i++) {
      daysEl.insertAdjacentHTML("beforeend", '<span class="cal-cell pad"></span>');
    }

    for (let d = 1; d <= total; d++) {
      const k = key(view.getFullYear(), view.getMonth(), d);
      const has = slotsByDate[k] && slotsByDate[k].length > 0;

      if (has) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "cal-cell available" + (k === chosen ? " chosen" : "");
        btn.textContent = d;
        btn.setAttribute("aria-label", labelEl.textContent + " " + d);
        btn.setAttribute("aria-pressed", k === chosen);
        btn.onclick = () => {
          pickDate(k);
          timeEl.focus();
        };
        daysEl.appendChild(btn);
      } else {
        daysEl.insertAdjacentHTML("beforeend",
          '<span class="cal-cell muted">' + d + '</span>');
      }
    }
  }

  function pickDate(k) {
    chosen = k;
    render();

    const slots = slotsByDate[k] || [];
    timeEl.innerHTML = '<option value="">All times that day</option>';
    timeEl.disabled = false;

    slots.forEach(s => {
      const opt = document.createElement("option");
      opt.value = s.time;
      opt.textContent = s.label + " · $" + s.price + " · " +
                        (s.open > 0 ? s.open + " open" : "full");
      if (s.open <= 0) opt.disabled = true;
      timeEl.appendChild(opt);
    });

    confirm.disabled = false;
  }

  document.getElementById("prev-month").onclick = () => {
    view.setMonth(view.getMonth() - 1);
    render();
  };
  document.getElementById("next-month").onclick = () => {
    view.setMonth(view.getMonth() + 1);
    render();
  };

  confirm.onclick = () => {
    const params = new URLSearchParams();
    params.set("date", chosen);
    if (timeEl.value) params.set("time", timeEl.value);
    window.location.href = "?" + params.toString() + "#tee-times";
  };

  document.getElementById("open-picker").onclick = () => dialog.showModal();
  document.getElementById("close-picker").onclick = () => dialog.close();
  document.getElementById("cancel-picker").onclick = () => dialog.close();

  if (chosen && slotsByDate[chosen]) {
    pickDate(chosen);
    timeEl.value = dialog.dataset.time;
  }
  render();
})();

/* ---- Booking dialog ---- */
(function () {
  const dialog = document.getElementById("booking-dialog");

  document.querySelectorAll(".tee-card button[data-slot-id]").forEach(btn => {
    btn.onclick = () => {
      const card  = btn.closest(".tee-card");
      const time  = card.querySelector("time").textContent.trim();
      const date  = btn.dataset.date;
      const price = card.querySelector(".slot-price strong").textContent.trim();
      const spots = btn.dataset.openSpots;

      document.getElementById("booking-slot-id").value = btn.dataset.slotId;
      document.getElementById("booking-time-label").textContent = time;
      document.getElementById("booking-price").textContent = price;
      document.getElementById("booking-details-date").textContent = date;
      document.getElementById("booking-details-time").textContent = time;
      document.getElementById("booking-details-spots").textContent =
        spots + " spot" + (spots === "1" ? "" : "s") + " left";

      // Only let them pick as many golfers as there is room for.
      document.querySelectorAll("#golfer-options input").forEach(input => {
        input.disabled = Number(input.value) > Number(spots);
        if (input.disabled) input.checked = false;
      });
      const first = document.querySelector("#golfer-options input:not(:disabled)");
      if (first) first.checked = true;

      dialog.showModal();
    };
  });

  dialog.querySelectorAll("[data-close-booking]").forEach(b => {
    b.onclick = () => dialog.close();
  });
  dialog.onclick = e => { if (e.target === dialog) dialog.close(); };
})();

(function () {
  const gallery = document.querySelector(".course-gallery");
  const photos = Array.from(gallery.querySelectorAll("img"));
  const cover = gallery.querySelector("[data-cover]");
  const controls = gallery.querySelector(".gallery-controls");
  const buttons = controls.querySelectorAll("button");
  const dots = controls.querySelector(".homepage-hero-dots");
  const status = gallery.querySelector(".gallery-status");
  const indicators = photos.filter(photo => photo !== cover).map(photo => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-label", "Show photo: " + photo.alt);
    dots.appendChild(button);
    return button;
  });
  let current = 0;
  let timer;
  let hovering = gallery.matches(":hover");
  let focused = gallery.contains(document.activeElement);
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  function restartAutoplay() {
    window.clearTimeout(timer);
    if (controls.hidden || hovering || focused || document.hidden || reducedMotion.matches) return;
    timer = window.setTimeout(() => show(current + 1, false), 5500);
  }

  function show(index, announce = true) {
    let available = photos.filter(photo => photo !== cover && !photo.dataset.failed);
    if (!available.length && cover && !cover.dataset.failed) available = [cover];
    current = available.length ? (index + available.length) % available.length : 0;
    const active = available[current];
    const changed = active?.hidden;
    photos.forEach(photo => { photo.hidden = photo !== active; });
    if (changed && !reducedMotion.matches) {
      active.animate({ opacity: [0, 1] }, { duration: 700, easing: "ease" });
      active.animate({ transform: ["scale(1.035)", "scale(1)"] }, { duration: 6000, easing: "ease" });
    }
    indicators.forEach((button, i) => {
      const index = available.indexOf(photos[i]);
      button.hidden = index < 0;
      button.classList.toggle("active", index === current);
      button.setAttribute("aria-current", index === current);
      button.onclick = () => show(index);
    });
    controls.hidden = available.length < 2;
    const credit = gallery.querySelector(".photo-credit");
    if (credit) {
      const source = available[current]?.dataset.source;
      credit.hidden = !source;
      if (source) credit.href = source;
    }
    if (announce) {
      status.textContent = available.length > 1 ? "Photo " + (current + 1) + " of " + available.length : "";
    }
    gallery.querySelector(".gallery-empty").hidden = available.length > 0;
    restartAutoplay();
  }

  photos.forEach(photo => {
    photo.style.animation = "none";
    photo.addEventListener("error", () => {
      photo.dataset.failed = "1";
      show(current);
    });
    if (photo.complete && !photo.naturalWidth) photo.dataset.failed = "1";
  });
  buttons[0].onclick = () => show(current - 1);
  buttons[1].onclick = () => show(current + 1);
  gallery.addEventListener("mouseenter", () => {
    hovering = true;
    restartAutoplay();
  });
  gallery.addEventListener("mouseleave", () => {
    hovering = false;
    restartAutoplay();
  });
  gallery.addEventListener("focusin", () => {
    focused = true;
    restartAutoplay();
  });
  gallery.addEventListener("focusout", event => {
    focused = gallery.contains(event.relatedTarget);
    restartAutoplay();
  });
  document.addEventListener("visibilitychange", restartAutoplay);
  reducedMotion.addEventListener("change", () => {
    if (reducedMotion.matches) {
      photos.forEach(photo => photo.getAnimations().forEach(animation => animation.cancel()));
    }
    restartAutoplay();
  });
  controls.addEventListener("keydown", event => {
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      show(current + (event.key === "ArrowLeft" ? -1 : 1));
    }
  });
  show(0);
})();
