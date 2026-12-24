// Shared by the home page, /skola, /bygg and /filmer. ?demo opens the page's video,
// which is what the links in posts rely on (/video sends people on to /?demo=sv).
// On /filmer, ?film=<id> opens that film.
(() => {
  const dialog = document.querySelector("#video-dialog");
  if (dialog) {
    const video = dialog.querySelector("video");
    // A film on YouTube plays in a frame, which is empty until someone asks for the film:
    // nothing is fetched from YouTube before that.
    const frame = dialog.querySelector("iframe");
    const youtube = (src) => (/^https:\/\/youtu\.be\/([\w-]+)$/.exec(src) || [])[1];
    const params = new URLSearchParams(location.search);
    // The dialog takes the film's own format: 4:5 unless the button says otherwise,
    // and the film's real size once it is known.
    const shape = (ratio) => {
      const [w, h] = String(ratio || "4/5").split("/").map(Number);
      if (w > 0 && h > 0) dialog.style.setProperty("--ratio", w / h);
    };
    video.addEventListener("loadedmetadata", () => {
      if (video.videoWidth) shape(`${video.videoWidth}/${video.videoHeight}`);
    });
    const open = (src, poster, ratio) => {
      const id = youtube(src);
      video.hidden = Boolean(id);
      frame.hidden = !id;
      if (id) {
        shape(ratio);
        if (!dialog.open) dialog.showModal();
        frame.src = `https://www.youtube-nocookie.com/embed/${id}?autoplay=1&playsinline=1&rel=0&hl=sv`;
        return;
      }
      if (video.getAttribute("src") !== src) {
        shape(ratio);
        video.src = src;
        video.poster = poster || "";
      }
      if (!dialog.open) dialog.showModal();
      video.play().catch((err) => {
        // Only a blocked autoplay gets a muted retry: closing the dialog also
        // rejects this promise, and a retry would keep playing behind the page.
        if (err.name !== "NotAllowedError" || !dialog.open) return;
        video.muted = true;
        video.play().catch(() => {});
      });
    };
    const body = document.body.dataset;
    const openDefault = () => open(body.video, body.poster, body.ratio);
    const film = (id) => document.querySelector(`[data-film="${CSS.escape(id)}"]`);

    for (const el of document.querySelectorAll("[data-video]")) {
      if (el === document.body) continue;
      el.addEventListener("click", () => el.dataset.video === "default"
        ? openDefault()
        : open(el.dataset.video, el.dataset.poster, el.dataset.ratio));
    }
    dialog.querySelector(".close").addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });
    dialog.addEventListener("close", () => {
      video.pause();
      frame.removeAttribute("src");
      if (params.has("demo") || params.has("film")) {
        history.replaceState(null, "", location.pathname + location.hash);
      }
    });
    if (params.has("film") && film(params.get("film"))) {
      const el = film(params.get("film"));
      el.scrollIntoView({ block: "center" });
      open(el.dataset.video, el.dataset.poster, el.dataset.ratio);
    } else if (params.has("demo")) openDefault();
  }

  for (const button of document.querySelectorAll("[data-copy]")) {
    button.addEventListener("click", async () => {
      const label = button.textContent;
      try {
        await navigator.clipboard.writeText(button.dataset.copy);
        button.textContent = button.dataset.done;
        setTimeout(() => { button.textContent = label; }, 1600);
      } catch {
        // No clipboard access: the command is still there to select by hand.
      }
    });
  }
})();
