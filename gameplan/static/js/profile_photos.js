/**
 * Profile page (accounts/profile.html): change the cover photo and profile picture from the Edit profile popup.
 *  - Clicking a photo in the popup opens a menu: Upload photo / Remove current photo / Cancel.
 *  - The photos on the page itself are display-only, but are updated along with the popup's copies.
 *  - A new profile picture goes through an Instagram-style cropper (round frame, drag to move, zoom)
 *    and is saved as a square JPEG of at most 512x512.
 *  - Each change is saved right away to the profile_photo view with fetch; the page, and the avatar in
 *    the header, update without reloading.
 */
(() => {
  const hero = document.querySelector("[data-profile-photos]");
  if (!hero) return;

  const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/gif", "image/webp"];
  const MAX_BYTES = 5 * 1024 * 1024;
  const AVATAR_SIZE = 512;
  const MAX_ZOOM = 4;
  const PHOTO_NAMES = { avatar: "Profile photo", cover_image: "Cover photo" };

  const uploadForm = document.querySelector("[data-photo-form]");
  const toast = document.querySelector("[data-photo-toast]");
  const navAvatar = document.querySelector("[data-nav-avatar]");
  // First-letter avatars shown when there's no photo: the page's (found by position, its markup is fixed by a
  // test) and the Edit profile popup's.
  const avatarInitials = [hero.querySelector(".profile-avatar-wrap > div.profile-avatar-xl"),
                          ...document.querySelectorAll("[data-photo-initial]")].filter(Boolean);

  // Each photo appears on the page and in the Edit profile popup, so keep every copy in sync.
  const photos = {};
  ["avatar", "cover_image"].forEach((name) => {
    photos[name] = {
      name,
      imgs: [...document.querySelectorAll(`[data-photo-img="${name}"]`)],
      targets: [...document.querySelectorAll(`[data-photo-target="${name}"]`)],
      input: uploadForm.querySelector(`[data-photo-input="${name}"]`),
    };
  });
  const hasPhoto = (photo) => !photo.imgs[0].hidden;

  /* =================== Status message =================== */

  // A popover sits in the browser's top layer, so the message shows above the Edit profile popup as well.
  const usePopover = typeof toast.showPopover === "function";
  if (usePopover) toast.hidden = false; // the popover attribute hides it until shown
  let toastTimer = null;
  const hideToast = () => {
    if (usePopover) { if (toast.matches(":popover-open")) toast.hidePopover(); } else toast.hidden = true;
  };
  const showToast = (message, kind = "ok") => {
    window.clearTimeout(toastTimer);
    toast.textContent = message;
    toast.dataset.kind = kind; // "busy", "ok" or "error" (colours in dashboard.css)
    if (usePopover) {
      hideToast(); // re-opening puts it back on top of any popup opened since
      toast.showPopover();
    } else {
      toast.hidden = false;
    }
    if (kind !== "busy") toastTimer = window.setTimeout(hideToast, kind === "error" ? 6000 : 3500);
  };

  /* =================== Showing photos =================== */

  /** Update the header avatar: the photo if there is one, else the first letter. */
  const updateNavAvatar = (url) => {
    if (!navAvatar) return;
    if (url) {
      const img = document.createElement("img");
      img.src = url;
      img.alt = "";
      navAvatar.replaceChildren(img);
    } else {
      navAvatar.replaceChildren(document.createTextNode(navAvatar.dataset.initial || ""));
    }
  };

  /** Show a saved photo everywhere it appears (or the default look when url is null). */
  const showPhoto = (photo, url) => {
    photo.imgs.forEach((img) => {
      if (url) img.src = url;
      else img.removeAttribute("src");
      img.hidden = !url;
    });
    if (photo.name === "avatar") {
      avatarInitials.forEach((initial) => { initial.hidden = Boolean(url); }); // the letter shows when there's no photo
      updateNavAvatar(url);
    }
  };

  /* =================== Saving =================== */

  /** Upload a new photo (file) or remove the current one (file = null). Saves immediately. */
  const savePhoto = async (photo, file) => {
    const body = new FormData();
    body.append("csrfmiddlewaretoken", uploadForm.querySelector("[name=csrfmiddlewaretoken]").value);
    if (file) body.append(photo.name, file, file.name);
    else body.append(`${photo.name}-clear`, "on"); // Django's "remove this photo" checkbox name

    const setBusy = (busy) => photo.targets.forEach((target) => {
      target.classList.toggle("is-busy", busy);
      target.disabled = busy;
    });
    setBusy(true);
    showToast(file ? "Saving…" : "Removing…", "busy");
    try {
      const response = await fetch(uploadForm.action, {
        method: "POST",
        body,
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
      let data = null;
      try { data = await response.json(); } catch { /* not JSON, e.g. the login page after the session expired */ }
      if (response.status === 403) throw new Error("Please reload the page and try again.");
      if (!response.ok) throw new Error(data?.error || "The photo couldn't be saved. Please try again.");
      if (!data || !("avatar_url" in data)) throw new Error("Your session has expired. Please reload the page and log in again.");
      showPhoto(photos.avatar, data.avatar_url);
      showPhoto(photos.cover_image, data.cover_url);
      showToast(`${PHOTO_NAMES[photo.name]} ${file ? "updated" : "removed"}.`);
    } catch (error) {
      showToast(error.message || "The photo couldn't be saved. Please try again.", "error");
    } finally {
      setBusy(false);
      photo.input.value = "";
    }
  };

  /* =================== Photo menu =================== */

  const menu = document.querySelector("[data-photo-menu]");
  const menuTitle = menu.querySelector("[data-photo-menu-title]");
  const menuRemove = menu.querySelector("[data-photo-menu-remove]");
  let menuPhoto = null;
  let menuTrigger = null; // the photo button that opened the menu, to put focus back on it

  Object.values(photos).forEach((photo) => {
    photo.targets.forEach((target) => target.addEventListener("click", () => {
      menuPhoto = photo;
      menuTrigger = target;
      menuTitle.textContent = photo.name === "avatar" ? "Change profile photo" : "Change cover photo";
      menuRemove.hidden = !hasPhoto(photo); // nothing to remove → no Remove option
      menu.showModal();
    }));
  });
  menu.querySelector("[data-photo-menu-upload]").addEventListener("click", () => {
    const photo = menuPhoto;
    menu.close();
    photo.input.click(); // opens the file picker
  });
  menuRemove.addEventListener("click", () => {
    const photo = menuPhoto;
    menu.close();
    savePhoto(photo, null);
  });
  menu.querySelector("[data-photo-menu-cancel]").addEventListener("click", () => menu.close());
  menu.addEventListener("click", (event) => { if (event.target === menu) menu.close(); }); // click on the dark backdrop
  menu.addEventListener("close", () => menuTrigger?.focus());

  /* =================== Picking a file =================== */

  Object.values(photos).forEach((photo) => {
    photo.input.addEventListener("change", () => {
      const file = photo.input.files[0];
      if (!file) return; // the file picker was closed without choosing
      if (!ALLOWED_TYPES.includes(file.type)) {
        photo.input.value = "";
        showToast("Choose a JPEG, PNG, GIF, or WebP image.", "error");
        return;
      }
      if (photo.name === "avatar") {
        openCropper(photo, file); // the cropped result is what gets uploaded, so the original's size doesn't matter
        return;
      }
      if (file.size > MAX_BYTES) {
        photo.input.value = "";
        showToast("Choose an image no larger than 5 MB.", "error");
        return;
      }
      savePhoto(photo, file);
    });
  });

  /* =================== Cropper =================== */

  const cropDialog = document.querySelector("[data-crop-dialog]");
  const stage = cropDialog.querySelector("[data-crop-stage]");
  const cropImage = cropDialog.querySelector("[data-crop-image]");
  const zoomInput = cropDialog.querySelector("[data-crop-zoom]");
  zoomInput.max = String(MAX_ZOOM);

  // size: the square stage in CSS px. base: the scale where the photo just covers the stage.
  // x, y: where the photo's top-left corner sits inside the stage. w, h: the photo's real size.
  const view = { size: 0, base: 1, zoom: 1, x: 0, y: 0, w: 0, h: 0 };
  let cropPhoto = null;
  let cropUrl = null;

  const currentScale = () => view.base * view.zoom;

  /** Keep the photo covering the whole stage: no empty gaps at the edges. */
  const clampPosition = () => {
    const scale = currentScale();
    view.x = Math.min(0, Math.max(view.size - view.w * scale, view.x));
    view.y = Math.min(0, Math.max(view.size - view.h * scale, view.y));
  };

  const drawCrop = () => {
    clampPosition();
    const scale = currentScale();
    cropImage.style.width = `${view.w * scale}px`;
    cropImage.style.height = `${view.h * scale}px`;
    cropImage.style.transform = `translate(${view.x}px, ${view.y}px)`;
    zoomInput.value = String(view.zoom);
  };

  /** Zoom, keeping the point under (cx, cy) in place (the stage centre by default). */
  const setZoom = (zoom, cx = view.size / 2, cy = view.size / 2) => {
    const before = currentScale();
    const pointX = (cx - view.x) / before;
    const pointY = (cy - view.y) / before;
    view.zoom = Math.min(MAX_ZOOM, Math.max(1, zoom));
    view.x = cx - pointX * currentScale();
    view.y = cy - pointY * currentScale();
    drawCrop();
  };

  /** Start with the whole stage covered and the photo centred. */
  const fitToStage = () => {
    view.size = stage.clientWidth;
    view.base = view.size / Math.min(view.w, view.h);
    view.zoom = 1;
    view.x = (view.size - view.w * view.base) / 2;
    view.y = (view.size - view.h * view.base) / 2;
    drawCrop();
  };

  const closeCropper = () => {
    if (cropDialog.open) cropDialog.close();
    if (cropUrl) URL.revokeObjectURL(cropUrl);
    cropUrl = null;
    cropImage.removeAttribute("src");
    stage.classList.remove("is-dragging");
    if (cropPhoto) cropPhoto.input.value = "";
  };

  const openCropper = async (photo, file) => {
    cropPhoto = photo;
    cropUrl = URL.createObjectURL(file);
    cropImage.src = cropUrl;
    try {
      await cropImage.decode();
    } catch {
      closeCropper();
      showToast("That image couldn't be opened. Try a different photo.", "error");
      return;
    }
    view.w = cropImage.naturalWidth;
    view.h = cropImage.naturalHeight;
    cropDialog.showModal();
    fitToStage(); // after showModal, so the stage has a size
    stage.focus();
  };

  const applyCrop = () => {
    const scale = currentScale();
    const sourceSize = view.size / scale; // the square inside the frame, in the photo's real pixels
    const sourceX = -view.x / scale;
    const sourceY = -view.y / scale;
    const outputSize = Math.max(1, Math.round(Math.min(AVATAR_SIZE, sourceSize))); // never upscale small photos
    const canvas = document.createElement("canvas");
    canvas.width = outputSize;
    canvas.height = outputSize;
    const context = canvas.getContext("2d");
    context.fillStyle = "#fff"; // transparent PNGs get a white background, since the result is a JPEG
    context.fillRect(0, 0, outputSize, outputSize);
    context.imageSmoothingQuality = "high";
    context.drawImage(cropImage, sourceX, sourceY, sourceSize, sourceSize, 0, 0, outputSize, outputSize);

    const photo = cropPhoto;
    canvas.toBlob((blob) => {
      closeCropper();
      if (!blob) {
        showToast("That photo couldn't be cropped. Try a different one.", "error");
        return;
      }
      savePhoto(photo, new File([blob], "profile-photo.jpg", { type: "image/jpeg" }));
    }, "image/jpeg", 0.9);
  };

  cropDialog.querySelector("[data-crop-cancel]").addEventListener("click", closeCropper);
  cropDialog.querySelector("[data-crop-apply]").addEventListener("click", applyCrop);
  cropDialog.addEventListener("cancel", (event) => { // Escape key
    event.preventDefault();
    closeCropper();
  });
  zoomInput.addEventListener("input", () => setZoom(Number(zoomInput.value)));

  // Drag with one finger or the mouse; pinch with two fingers.
  const pointers = new Map();
  let pinch = null;
  const pointerDistance = () => {
    const [a, b] = [...pointers.values()];
    return Math.hypot(a.x - b.x, a.y - b.y) || 1;
  };
  stage.addEventListener("pointerdown", (event) => {
    stage.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    stage.classList.add("is-dragging"); // shows the grid lines while moving
    if (pointers.size === 2) pinch = { distance: pointerDistance(), zoom: view.zoom };
  });
  stage.addEventListener("pointermove", (event) => {
    const previous = pointers.get(event.pointerId);
    if (!previous) return;
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.size === 1) {
      view.x += event.clientX - previous.x;
      view.y += event.clientY - previous.y;
      drawCrop();
    } else if (pinch) {
      const rect = stage.getBoundingClientRect();
      const [a, b] = [...pointers.values()];
      setZoom(pinch.zoom * (pointerDistance() / pinch.distance), (a.x + b.x) / 2 - rect.left, (a.y + b.y) / 2 - rect.top);
    }
  });
  const endPointer = (event) => {
    pointers.delete(event.pointerId);
    if (pointers.size < 2) pinch = null;
    if (pointers.size === 0) stage.classList.remove("is-dragging");
  };
  stage.addEventListener("pointerup", endPointer);
  stage.addEventListener("pointercancel", endPointer);

  // Mouse wheel / trackpad zooms toward the cursor.
  stage.addEventListener("wheel", (event) => {
    event.preventDefault();
    const rect = stage.getBoundingClientRect();
    setZoom(view.zoom * Math.exp(-event.deltaY * 0.0015), event.clientX - rect.left, event.clientY - rect.top);
  }, { passive: false });

  // Keyboard: arrows move, + / - zoom, Enter applies.
  stage.addEventListener("keydown", (event) => {
    const step = event.shiftKey ? 40 : 10;
    const moves = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
    if (moves[event.key]) {
      view.x += moves[event.key][0];
      view.y += moves[event.key][1];
      drawCrop();
    } else if (event.key === "+" || event.key === "=") {
      setZoom(view.zoom + 0.1);
    } else if (event.key === "-") {
      setZoom(view.zoom - 0.1);
    } else if (event.key === "Enter") {
      applyCrop();
    } else {
      return;
    }
    event.preventDefault();
  });

  // If the window is resized while cropping, scale the current crop with the stage.
  window.addEventListener("resize", () => {
    if (!cropDialog.open || !view.size) return;
    const ratio = stage.clientWidth / view.size;
    view.size = stage.clientWidth;
    view.base *= ratio;
    view.x *= ratio;
    view.y *= ratio;
    drawCrop();
  });
})();
