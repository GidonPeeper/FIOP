/* The base and secondary colour chosen in Settings (prefs color_base and
 * color_secondary), turned into the CSS variables each theme needs.
 *
 * Any colour stays readable. From one chosen colour, derive() makes per theme:
 *   text  for links, active tabs, focus rings, chart lines: at least 4.5:1
 *         against every background it sits on (page, card, inset, tint). In the
 *         light theme the same hue is made darker until it gets there, in the
 *         dark theme lighter (and a little less saturated).
 *   fill  for filled buttons and selected chips: at least 3:1 against the page
 *         and the cards, so the button's edge shows.
 *   on    the text on a fill: white when that reaches 4.5:1, otherwise black
 *         (one of the two always does: max(contrast) >= 4.58 for any colour).
 *   tint  the soft background behind selected items (the colour, see-through).
 * Gain green and loss red are never touched.
 *
 * The page itself can take the base colour too (prefs color_tint: "soft" or "rich"):
 * surfaces() then gives backgrounds and lines the colour's hue, each exactly as light
 * as the grey it replaces, so all text keeps its contrast.
 *
 * Pages paint at once from a copy in localStorage ("so.colors": the choice and
 * its CSS), applied by a tiny inline script in <head>. This file is loaded
 * with `defer` and only runs when the choice changes or the server's copy
 * arrives. tests/test_colors.py runs it in node.
 */
(function (root) {
  "use strict";
  const HEX = /^#[0-9a-f]{6}$/i;
  const DEFAULTS = {base: "#2446a8", secondary: "#c2570c"};
  // The surfaces coloured text and buttons sit on (the same tokens as the pages' CSS).
  const SURFACES = {
    light: {bg: "#ffffff", panel: "#ffffff", panel2: "#f3f5f8", panel3: "#e4e9f0", border: "#e5e8ee", borderStrong: "#cdd4de"},
    dark: {bg: "#0a0d10", panel: "#12171e", panel2: "#1a212b", panel3: "#243040", border: "#222b36", borderStrong: "#344050"},
  };
  // "Background" in Settings: the page takes a little of the base colour (soft) or more of it (rich).
  // Each tinted surface is exactly as light as the grey it replaces (the same luminance), so
  // every text colour keeps the contrast it has on that grey. For each surface: the grey whose
  // lightness it takes, how strong the colour is, and (light theme) the most its red, green and
  // blue may differ, so a hue that is bright by nature (green, cyan) does not turn the page minty.
  const TINTS = {
    soft: {
      light: {bg: ["#f8f9fb", 0.55, 9], panel2: ["#eff2f6", 0.42, 12], panel3: ["#e1e7ef", 0.36, 16], border: ["#e2e7ee", 0.30, 14], borderStrong: ["#c9d1dc", 0.26, 24]},
      dark: {bg: ["#0a0d10", 0.34], panel: ["#12171e", 0.30], panel2: ["#1a212b", 0.28], panel3: ["#243040", 0.28], border: ["#222b36", 0.26], borderStrong: ["#344050", 0.24]},
    },
    rich: {
      light: {bg: ["#f4f6f9", 0.90, 16], panel2: ["#edf1f5", 0.62, 20], panel3: ["#dbe2eb", 0.52, 26], border: ["#dde3ea", 0.44, 22], borderStrong: ["#c3ccd8", 0.36, 34]},
      dark: {bg: ["#0a0d10", 0.62], panel: ["#12171e", 0.52], panel2: ["#1a212b", 0.46], panel3: ["#243040", 0.42], border: ["#222b36", 0.40], borderStrong: ["#344050", 0.36]},
    },
  };
  const TINT = {light: 0.10, dark: 0.15};   // opacity of the soft background
  const PRESETS = [
    {name: "Standard", base: "#2446a8", secondary: "#c2570c"},
    {name: "Ocean", base: "#0369a1", secondary: "#0d9488"},
    {name: "Graphite", base: "#334155", secondary: "#0ea5e9"},
    {name: "Indigo and gold", base: "#4338ca", secondary: "#ca8a04"},
    {name: "Teal", base: "#0f766e", secondary: "#6366f1"},
    {name: "Copper", base: "#c2410c", secondary: "#0f766e"},
    {name: "Forest", base: "#1f6b4f", secondary: "#b7791f"},
    {name: "Plum", base: "#7b2d6b", secondary: "#0f766e"},
  ];

  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const hex = c => "#" + c.map(v => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, "0")).join("");
  const lin = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  function luminance(h) { const [r, g, b] = rgb(h).map(lin); return 0.2126 * r + 0.7152 * g + 0.0722 * b; }
  function contrast(a, b) {
    const x = luminance(a), y = luminance(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  }
  const mix = (a, b, t) => { const p = rgb(a), q = rgb(b); return hex(p.map((v, i) => v + (q[i] - v) * t)); };
  // `color` seen through at `alpha` over `under`
  const over = (color, alpha, under) => mix(under, color, alpha);
  const minContrast = (c, grounds) => Math.min(...grounds.map(g => contrast(c, g)));

  function toHsl(h) {
    const [r, g, b] = rgb(h).map(v => v / 255), mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2;
    if (mx === mn) return [0, 0, l];
    const d = mx - mn, s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn);
    const hh = mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return [hh * 60, s, l];
  }
  function fromHsl(h, s, l) {
    const k = n => (n + h / 30) % 12, a = s * Math.min(l, 1 - l);
    return hex([0, 8, 4].map(n => 255 * (l - a * Math.max(-1, Math.min(k(n) - 3, 9 - k(n), 1)))));
  }

  // The same hue, made darker (towards "black") or lighter (towards "white"), by
  // the least amount that reaches `ratio` on every ground. Every RGB channel
  // moves one way with the lightness, so the search always ends: black and
  // white reach any ratio asked here.
  function reach(color, to, ratio, grounds) {
    if (minContrast(color, grounds) >= ratio) return color;
    const dark = to === "#000000";
    let [h, s, l] = toHsl(color);
    if (!dark) s = Math.min(s, 0.9);              // lighter for dark screens: a little less saturated
    let lo = l, hi = dark ? 0 : 1;                // lo fails, hi passes
    for (let i = 0; i < 24; i++) {
      const mid = (lo + hi) / 2;
      if (minContrast(fromHsl(h, s, mid), grounds) >= ratio) hi = mid; else lo = mid;
    }
    let out = fromHsl(h, s, hi);
    for (let i = 0; i < 64 && minContrast(out, grounds) < ratio; i++) out = mix(out, to, 0.02);   // rounding to whole bytes
    return out;
  }

  // The colour with this hue and strength that is exactly as light as `grey` (same luminance).
  function tinted(grey, hue, sat, cap) {
    const want = luminance(grey);
    for (let n = 0; ; n++) {
      let lo = 0, hi = 1;
      for (let i = 0; i < 30; i++) { const mid = (lo + hi) / 2; if (luminance(fromHsl(hue, sat, mid)) < want) lo = mid; else hi = mid; }
      const out = fromHsl(hue, sat, (lo + hi) / 2), c = rgb(out);
      if (!cap || n > 40 || Math.max(...c) - Math.min(...c) <= cap) return out;
      sat *= 0.9;
    }
  }
  // The surfaces of one theme: the standard greys, or tinted with the base colour's hue.
  // A base colour that is (almost) grey itself leaves them as they are.
  function surfaces(theme, base, tint) {
    const plain = SURFACES[theme], plan = TINTS[tint] && TINTS[tint][theme];
    if (!plan) return plain;
    const [hue, s] = toHsl(HEX.test(base || "") ? base : DEFAULTS.base);
    if (s < 0.08) return plain;
    const out = {...plain};
    for (const k in plan) out[k] = tinted(plan[k][0], hue, plan[k][1] * Math.min(1, s / 0.5), plan[k][2]);
    return out;
  }

  function onColor(fill) {
    if (contrast(fill, "#ffffff") >= 4.5) return "#ffffff";
    return contrast(fill, "#0a0d10") >= 4.5 ? "#0a0d10" : "#000000";
  }

  // {light: {text, fill, on, tint}, dark: {...}} for one "#rrggbb" colour.
  // `on` = the surfaces it sits on, per theme (the standard ones when left out).
  function derive(color, on) {
    if (!HEX.test(color || "")) throw new Error("A colour is written as #rrggbb");
    color = color.toLowerCase();
    const out = {};
    for (const theme of ["light", "dark"]) {
      const s = (on && on[theme]) || SURFACES[theme], to = theme === "light" ? "#000000" : "#ffffff";
      const plain = [s.bg, s.panel, s.panel2];      // coloured text never sits on panel3
      // text on the tint as well: the tint is made from the text colour, so settle both together
      // (aims a hair above 4.5 and 3, so blending and rounding in the browser never drop below)
      let text = reach(color, to, 4.55, plain);
      for (let i = 0; i < 40; i++) {
        const tinted = plain.map(g => over(text, TINT[theme], g));
        const next = reach(text, to, 4.55, plain.concat(tinted));
        if (next === text) break;
        text = next;
      }
      const fill = reach(color, to, 3.05, [s.bg, s.panel, s.panel2]);
      const [r, g, b] = rgb(text);
      out[theme] = {text, fill, on: onColor(fill), tint: `rgba(${r},${g},${b},${TINT[theme]})`};
    }
    return out;
  }

  // The CSS that overrides the pages' standard colours; "" when nothing is chosen.
  function css(base, secondary, tint) {
    tint = TINTS[tint] ? tint : "";
    const surf = {light: surfaces("light", base, tint), dark: surfaces("dark", base, tint)};
    const moved = tint && surf.light !== SURFACES.light;      // the surfaces really changed
    const parts = {dark: [], light: []};
    const add = (prefix, color) => {
      if (!HEX.test(color || "")) return;
      const d = derive(color, surf);
      for (const t of ["dark", "light"]) {
        const v = d[t];
        parts[t].push(`--${prefix}:${v.text};--${prefix}-bg:${v.tint};--${prefix}-fill:${v.fill};--on-${prefix}:${v.on};`);
      }
    };
    // on tinted surfaces the standard colours are worked out again too, so they stay readable there
    add("accent", HEX.test(base || "") ? base : (moved ? DEFAULTS.base : ""));
    add("accent2", HEX.test(secondary || "") ? secondary : (moved ? DEFAULTS.secondary : ""));
    if (moved) for (const t of ["dark", "light"]) {
      const s = surf[t];
      parts[t].push(`--bg:${s.bg};--panel:${s.panel};--panel2:${s.panel2};--panel3:${s.panel3};--border:${s.border};--border-strong:${s.borderStrong};`);
    }
    if (!parts.dark.length) return "";
    return `:root{${parts.dark.join("")}}:root[data-theme="light"]{${parts.light.join("")}}`;
  }

  const clean = c => (HEX.test(c || "") ? c.toLowerCase() : "");

  const cleanTint = t => (TINTS[t] ? t : "");

  // Use a choice on this page now, and keep it for the next first paint.
  // Returns true when what the page shows changed.
  function apply(base, secondary, keep, tint) {
    base = clean(base); secondary = clean(secondary); tint = cleanTint(tint);
    const text = css(base, secondary, tint);
    let el = document.getElementById("so-colors");
    const before = el ? el.textContent : "";
    if (text) {
      if (!el) { el = document.createElement("style"); el.id = "so-colors"; document.head.appendChild(el); }
      el.textContent = text;
    } else if (el) el.remove();
    if (keep !== false) {
      try {
        if (text) localStorage.setItem("so.colors", JSON.stringify({base, secondary, tint, css: text}));
        else localStorage.removeItem("so.colors");
      } catch (e) {}
    }
    return before !== text;
  }

  // What this device last used: {base, secondary, tint} ("" = standard).
  function saved() {
    try { const c = JSON.parse(localStorage.getItem("so.colors") || "null"); if (c) return {base: clean(c.base), secondary: clean(c.secondary), tint: cleanTint(c.tint)}; }
    catch (e) {}
    return {base: "", secondary: "", tint: ""};
  }

  root.SOColors = {DEFAULTS, PRESETS, SURFACES, TINTS, surfaces, derive, css, apply, saved, contrast, luminance, mix};
})(typeof window !== "undefined" ? window : globalThis);
