/**
 * Profile page (accounts/profile.html): the X-style "Edit profile" popup.
 *  - The Edit Profile button (and "Add one" under an empty bio) opens it. Those are real links to
 *    /profile/edit/, so without JavaScript they still reach the form.
 *  - ✕, Cancel, Escape, or a click on the dark backdrop closes it; if something was typed, it asks first.
 *  - Save submits the form normally (to edit_profile), which reloads the profile page.
 *  - The bio character counter.
 * Changing photos inside the popup is handled by profile_photos.js.
 */
(() => {
  const dialog = document.querySelector("[data-edit-dialog]");
  if (!dialog) return;
  const form = dialog.querySelector("[data-edit-form]");
  const profileUrl = dialog.querySelector("a[data-edit-close]").getAttribute("href");
  let opener = null;

  /* ---------- Bio character counter, e.g. "86 / 500" ---------- */
  const counters = [...dialog.querySelectorAll("[data-char-count]")].map((counter) => {
    const field = document.getElementById(counter.dataset.charCount);
    const max = Number(field.getAttribute("maxlength")) || 500;
    const update = () => {
      counter.textContent = `${field.value.length} / ${max}`;
      counter.classList.toggle("is-near-limit", field.value.length > max * 0.9); // turns amber near the limit
    };
    field.addEventListener("input", update);
    update();
    return update;
  });

  /* ---------- Golf skill level: a styled suggestion list ----------
   * The field is a text box with suggestions (<input list="golf-skill-levels">). The browser's own suggestion
   * popup can't be styled, so this swaps in our list: it opens on click, typing or ↓, filters as you type,
   * and you can still type your own level. ↑/↓ move, Enter picks, Escape closes the list (not the popup).
   */
  const setUpSuggestions = (input) => {
    const datalist = document.getElementById(input.getAttribute("list"));
    if (!datalist) return;
    input.removeAttribute("list"); // turn off the browser's popup; the datalist stays as our source of choices
    const choices = [...datalist.options].map((option) => option.value);

    const wrap = document.createElement("div");
    wrap.className = "combo-field";
    input.before(wrap);
    wrap.append(input);

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "combo-toggle";
    toggle.tabIndex = -1; // keyboard users open the list with ↓ in the text box
    toggle.setAttribute("aria-label", "Show suggestions");
    toggle.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m6 9 6 6 6-6"/></svg>';

    const list = document.createElement("ul");
    list.className = "combo-menu";
    list.id = `${input.id}-suggestions`;
    list.setAttribute("role", "listbox");
    list.hidden = true;
    const options = choices.map((choice, index) => {
      const item = document.createElement("li");
      item.id = `${list.id}-${index}`;
      item.setAttribute("role", "option");
      item.dataset.value = choice;
      // Little level bars (1 of 3, 2 of 3, ...) before the name, e.g. Beginner ▮▯▯
      const bars = document.createElement("span");
      bars.className = "combo-bars";
      bars.setAttribute("aria-hidden", "true");
      choices.forEach((_, bar) => {
        const piece = document.createElement("i");
        if (bar <= index) piece.className = "is-on";
        bars.append(piece);
      });
      const label = document.createElement("span");
      label.textContent = choice;
      item.append(bars, label);
      list.append(item);
      return item;
    });
    wrap.append(toggle, list);

    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-controls", list.id);
    input.setAttribute("aria-expanded", "false");

    let visible = [];
    let active = -1;

    const filterOptions = () => {
      const typed = input.value.trim().toLowerCase();
      // Empty, or exactly one of the choices: show them all (so it's easy to switch); otherwise filter.
      const showAll = !typed || choices.some((choice) => choice.toLowerCase() === typed);
      visible = options.filter((item) => showAll || item.dataset.value.toLowerCase().includes(typed));
      options.forEach((item) => {
        item.hidden = !visible.includes(item);
        item.setAttribute("aria-selected", String(item.dataset.value.toLowerCase() === typed));
      });
    };
    const setActive = (index) => {
      active = index;
      options.forEach((item) => item.classList.remove("is-active"));
      const item = visible[index];
      if (item) {
        item.classList.add("is-active");
        input.setAttribute("aria-activedescendant", item.id);
        item.scrollIntoView({ block: "nearest" });
      } else {
        input.removeAttribute("aria-activedescendant");
      }
    };
    const closeList = () => {
      list.hidden = true;
      wrap.classList.remove("is-open");
      input.setAttribute("aria-expanded", "false");
      setActive(-1);
    };
    const openList = () => {
      filterOptions();
      if (!visible.length) return closeList();
      list.hidden = false;
      wrap.classList.add("is-open");
      input.setAttribute("aria-expanded", "true");
      // The popup's middle part scrolls; if there isn't room below the field, open the list upward.
      const area = input.closest(".edit-dialog-body")?.getBoundingClientRect();
      const box = wrap.getBoundingClientRect();
      const spaceBelow = area ? area.bottom - box.bottom : Infinity;
      const spaceAbove = area ? box.top - area.top : 0;
      list.classList.toggle("opens-up", spaceBelow < list.offsetHeight + 12 && spaceAbove > spaceBelow);
    };
    const choose = (item) => {
      input.value = item.dataset.value;
      closeList();
      input.dispatchEvent(new Event("change", { bubbles: true }));
    };

    input.addEventListener("input", openList);
    input.addEventListener("click", () => (list.hidden ? openList() : closeList()));
    input.addEventListener("blur", closeList);
    input.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        if (list.hidden) {
          openList();
          setActive(event.key === "ArrowDown" ? 0 : visible.length - 1);
        } else {
          const step = event.key === "ArrowDown" ? 1 : -1;
          setActive((active + step + visible.length) % visible.length);
        }
      } else if (event.key === "Enter" && !list.hidden && visible[active]) {
        event.preventDefault(); // pick the suggestion instead of submitting the form
        choose(visible[active]);
      } else if (event.key === "Escape" && !list.hidden) {
        event.preventDefault(); // close just the list, not the whole Edit profile popup
        event.stopPropagation();
        closeList();
      } else if (event.key === "Tab") {
        closeList();
      }
    });
    // Keep focus in the text box while clicking the arrow or an option.
    toggle.addEventListener("mousedown", (event) => event.preventDefault());
    toggle.addEventListener("click", () => {
      input.focus();
      if (list.hidden) openList();
      else closeList();
    });
    list.addEventListener("mousedown", (event) => event.preventDefault());
    list.addEventListener("click", (event) => {
      const item = event.target.closest('[role="option"]');
      if (item) choose(item);
    });
  };
  dialog.querySelectorAll("input[list]").forEach(setUpSuggestions);

  /* ---------- Open / close ---------- */
  const snapshot = () => new URLSearchParams(new FormData(form)).toString();
  let openedWith = snapshot(); // the field values when the popup opened, to spot unsaved typing

  const openEditor = (trigger = null) => {
    opener = trigger;
    if (!dialog.open) dialog.showModal();
    openedWith = snapshot();
  };

  const closeEditor = () => {
    if (snapshot() !== openedWith && !window.confirm("Discard your changes?")) return;
    form.reset(); // next time it opens with the saved values again
    counters.forEach((update) => update());
    dialog.close();
  };

  document.querySelectorAll("[data-edit-open]").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      openEditor(link);
    });
  });
  dialog.querySelectorAll("[data-edit-close]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.preventDefault();
      closeEditor();
    });
  });
  dialog.addEventListener("cancel", (event) => { // Escape key
    event.preventDefault();
    closeEditor();
  });
  // A click on the dark backdrop closes it. Both the press and the release must be on the backdrop, so
  // dragging to select text in a field and letting go outside doesn't close it.
  let pressedBackdrop = false;
  dialog.addEventListener("pointerdown", (event) => { pressedBackdrop = event.target === dialog; });
  dialog.addEventListener("click", (event) => {
    if (pressedBackdrop && event.target === dialog) closeEditor();
    pressedBackdrop = false;
  });
  dialog.addEventListener("close", () => opener?.focus());

  // Saving: stop double submits.
  const saveButton = form.querySelector('button[type="submit"]');
  form.addEventListener("submit", () => { saveButton.disabled = true; });
  // If the browser restores this page from its back/forward cache, the button would still be disabled.
  window.addEventListener("pageshow", (event) => { if (event.persisted) saveButton.disabled = false; });

  // The server renders the popup already open for ?edit=1, or after a save with errors. Re-open it as a
  // proper modal, and tidy the address so reloading the page doesn't re-open it.
  if (dialog.hasAttribute("data-open-on-load")) {
    dialog.close();
    openEditor();
    window.history.replaceState(window.history.state, "", profileUrl);
    // After a save with errors, jump to the first field with a problem so its message is on screen.
    const firstError = dialog.querySelector(".has-error :is(input, textarea)");
    if (firstError) {
      firstError.focus();
      firstError.closest(".profile-form-field").scrollIntoView({ block: "center" });
    }
  }
})();
