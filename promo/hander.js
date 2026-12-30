// The hands of the films: pictures of posed MakeHuman hands, made by promo/hander/gor.py.
// They take the place of the drawn hands in shapes.js, with the same origin: the point that touches.
const RminkHands = (group) => {
  // Whose hand is in which sleeve; the size of the pictures (mm) and where the origin lies in them, as in gor.py
  const WHO = { "#d8533f": "nils", "#1f4e8c": "erik", "#4f7a5a": "lars", "#3f5f7a": "lars", "#e8792b": "erik", "#2f7f86": "anna", "#2b4a78": "erik" };
  const SIZE = { penna: [560, .12, .25], peka: [560, .12, .25], telefon: [360, .5, .3], platta: [450, .62, .25] };
  // px per mm on the page: 3 is a little under life size on a tablet drawn 694 px wide (188 mm)
  const hand = (kind, k, behind = "") => (parent, sleeve) => {
    const s = sleeve.toLowerCase(), who = WHO[s], [mm, x, y] = SIZE[kind], w = mm * k;
    if (!who) throw new Error(`no hand in the sleeve ${sleeve}`);
    const g = group(parent), i = document.createElementNS("http://www.w3.org/2000/svg", "image"), href = `../out/hander/${who}-${kind}-${s.slice(1)}${behind}.png`;
    for (const [a, v] of Object.entries({ x: -x * w, y: -y * w, width: w, height: w, decoding: "sync", class: `hand-${kind}`, href })) i.setAttribute(a, v);
    g.appendChild(i);
    const pre = new Image(); pre.src = href; RminkHands.loading.push(pre.decode());
    return g;
  };
  return {
    penHand: hand("penna", 3), fingerHand: hand("peka", 3),
    /** The left hand round a phone drawn `width` px wide with its middle in (x, y). Put it over the phone, and the finger that taps over it. */
    holdPhone(parent, sleeve, width, x, y) { const g = hand("telefon", width / 73)(parent, sleeve); g.setAttribute("transform", `translate(${x} ${y})`); return g; },
    /** The left hand under the left edge of a tablet drawn from (-70, -24), 694 px wide.
     *  spans: [[from, to, fades in, fades out], …]. In a lying picture it holds low, and lower the closer the picture is, so that the arm leaves the caption free;
     *  in a standing one it is only there while the edge is well inside the picture. */
    holdTablet(tab, sleeve, spans, land) {
      const g = hand("platta", 694 / 188 * .78)(tab, sleeve), back = hand("platta", 694 / 188 * .78, "-bak")(tab, sleeve);
      // The palm lies between the tablet's shadow and the tablet, and shows where the hand reaches below the lower edge
      const body = tab.querySelector('rect[filter="url(#drop)"]'), top = body.cloneNode(); top.removeAttribute("filter"); body.after(back, top);
      return (t, pose) => {
        const on = Math.max(0, ...spans.map(([a, b, soft = true, away = true]) => t < a || t > b ? 0 : Math.min(soft ? (t - a) / .35 : 1, away ? (b - t) / .35 : 1, 1)));
        const edge = pose.x - 370 * pose.s, seen = on * Math.min(1, Math.max(0, (edge - 25) / 5));
        const low = 760 + 500 * Math.max(0, pose.s - 1.13), y = land ? Math.min(860, Math.max(340, 400 + (low - pose.y) / pose.s)) : 600;
        for (const e of [g, back]) { e.setAttribute("transform", `translate(-70 ${y})`); e.setAttribute("opacity", seen); e.setAttribute("display", seen > 0 ? "inline" : "none"); }
      };
    },
  };
};
RminkHands.loading = [];
/** All pictures are there: a film waits for this before it says that it is ready. */
RminkHands.ready = () => Promise.all(RminkHands.loading);
