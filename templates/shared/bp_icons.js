/* ============================================================================
 * Bếp Pháp Design System — Custom Hand-Crafted SVG Icon & Country Badge Library
 * Bistro-ink linework + Paris-Provence watercolor wash (Bordeaux, Navy, Butter Gold, Provence Herb)
 * Zero OS emojis / zero external icon font dependencies.
 * ============================================================================ */
(function (global) {
  "use strict";

  const ICONS = {
    globe:
      '<circle cx="12" cy="12" r="9" fill="#233D5E" fill-opacity="0.16" stroke="none"/>' +
      '<circle cx="12" cy="12" r="9"/>' +
      '<ellipse cx="12" cy="12" rx="4.2" ry="9" stroke-width="1.5"/>' +
      '<path d="M3.6 9h16.8M3.6 15h16.8" stroke-width="1.4"/>',

    menu:
      '<path d="M4 7h16M4 12h12M4 17h16"/>',

    search:
      '<circle cx="10.5" cy="10.5" r="6.5" fill="#C99936" fill-opacity="0.2" stroke="none"/>' +
      '<circle cx="10.5" cy="10.5" r="6.5"/>' +
      '<path d="M15.4 15.4L20.5 20.5"/>',

    close:
      '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',

    expand:
      '<path d="M15 4h5v5M9 20H4v-5M20 4l-6 6M4 20l6-6"/>',

    play:
      '<polygon points="7,5 19,12 7,19" fill="#4A6B54" fill-opacity="0.22"/>',

    pause:
      '<rect x="6.5" y="5" width="3.8" height="14" rx="1" fill="currentColor" fill-opacity="0.22"/>' +
      '<rect x="13.7" y="5" width="3.8" height="14" rx="1" fill="currentColor" fill-opacity="0.22"/>',

    speed:
      '<circle cx="12" cy="13" r="8" fill="#C99936" fill-opacity="0.16" stroke="none"/>' +
      '<path d="M5.2 17.5a8.5 8.5 0 1 1 13.6 0"/>' +
      '<path d="M12 13l3.8-3.8"/>' +
      '<circle cx="12" cy="13" r="1.3" fill="currentColor"/>',

    map:
      '<polygon points="3,6 9,4 15,6 21,4 21,18 15,20 9,18 3,20" fill="#233D5E" fill-opacity="0.16"/>' +
      '<path d="M9 4v14M15 6v14" stroke-width="1.4"/>',

    city:
      '<path d="M4 20h16V10l-4-2V4H8v7l-4 2z" fill="#C99936" fill-opacity="0.16"/>' +
      '<path d="M3 20h18M5 20v-7l4-2M9 20V4h6v16M15 9l4 2v9M11 8h2M11 12h2M11 16h2"/>',

    road:
      '<path d="M7 20L9.8 4h4.4L17 20z" fill="#5A504B" fill-opacity="0.14"/>' +
      '<path d="M6.5 20L9.5 4M17.5 20l-3-16"/>' +
      '<path d="M12 6.5v2.2M12 11.2v2.2M12 15.8v2.2" stroke-width="1.6"/>',

    pin:
      '<path d="M12 21s6-5.6 6-10.8a6 6 0 1 0-12 0C6 15.4 12 21 12 21z" fill="#7F2232" fill-opacity="0.22"/>' +
      '<circle cx="12" cy="10.2" r="2.1"/>',

    chat:
      '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3h11A2.5 2.5 0 0 1 20 5.5v8A2.5 2.5 0 0 1 17.5 16H10l-4.5 4v-4A2.5 2.5 0 0 1 4 13.5z" fill="#C99936" fill-opacity="0.16"/>' +
      '<path d="M8.5 8.5h7M8.5 11.8h4.5" stroke-width="1.6"/>',

    book:
      '<path d="M12 6c-2-1.5-5-2-8-1.5v13.5c3-.5 6 0 8 1.5 2-1.5 5-2 8-1.5V4.5c-3-.5-6 0-8 1.5z" fill="#C99936" fill-opacity="0.16"/>' +
      '<path d="M12 6v13.5"/>',

    translate:
      '<path d="M4 6h8M8 4v2c0 4.2-2 7-4 8.5M5.5 9.5c1 2 2.5 3.6 4.5 4.8" stroke-width="1.7"/>' +
      '<path d="M13 19l3.5-9 3.5 9M14.3 16h4.4" stroke-width="1.7"/>',

    "star-filled":
      '<polygon points="12,2.4 14.9,8.4 21.5,9.3 16.7,13.9 17.9,20.5 12,17.3 6.1,20.5 7.3,13.9 2.5,9.3 9.1,8.4" fill="#C99936" stroke="#8C6718" stroke-width="1.6"/>',

    "star-empty":
      '<polygon points="12,2.4 14.9,8.4 21.5,9.3 16.7,13.9 17.9,20.5 12,17.3 6.1,20.5 7.3,13.9 2.5,9.3 9.1,8.4" fill="none" stroke="#B8AA96" stroke-width="1.6"/>',

    check:
      '<path d="M5 12.5l4.5 4.5L19 7" stroke-width="2.1"/>',

    sparkles:
      '<path d="M12 3l1.6 4.4L18 9l-4.4 1.6L12 15l-1.6-4.4L6 9l4.4-1.6z" fill="#C99936" fill-opacity="0.24"/>' +
      '<path d="M18.5 15l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z" stroke-width="1.4"/>',

    filter:
      '<path d="M4 5h16l-6.2 7.2v5.3l-3.6 1.8v-7.1z" fill="#233D5E" fill-opacity="0.16"/>',

    "arrow-right":
      '<path d="M5 12h14M13.5 6.5L19 12l-5.5 5.5"/>',

    "chevron-down":
      '<path d="M6.5 9.5L12 15l5.5-5.5"/>',

    bowl:
      '<path d="M3.5 11.5h17a8.5 8.5 0 0 1-17 0z" fill="#C99936" fill-opacity="0.18"/>' +
      '<path d="M8.5 20h7M8 7c0-1.3.9-1.9.9-3M12 6.8c0-1.3.9-1.9.9-3M16 7c0-1.3.9-1.9.9-3" stroke-width="1.6"/>',

    cocotte:
      '<path d="M5.5 11.5h13v5a4 4 0 0 1-4 4h-5a4 4 0 0 1-4-4z" fill="#7F2232" fill-opacity="0.22"/>' +
      '<path d="M6 11.5c.8-2.5 3.2-3.5 6-3.5s5.2 1 6 3.5" fill="#7F2232" fill-opacity="0.16"/>' +
      '<path d="M3.5 12h2M18.5 12h2M12 6.2a1.2 1.2 0 1 0 0 1.8"/>',

    sauce:
      '<path d="M4.5 13h11.5a5.5 5.5 0 0 1-5.5 5.5H9.5A5 5 0 0 1 4.5 13z" fill="#7F2232" fill-opacity="0.22"/>' +
      '<path d="M16 13.2l4.5-3.2M9.5 18.5h3M8.5 9.2c0-1.1.8-1.6.8-2.6M12.2 9.2c0-1.1.8-1.6.8-2.6" stroke-width="1.6"/>',

    croissant:
      '<path d="M4.5 15.5c.5-4.5 3.8-7.5 7.5-7.5s7 3 7.5 7.5c-1.8 1.4-4 1.8-7.5 1.8s-5.7-.4-7.5-1.8z" fill="#C99936" fill-opacity="0.26"/>' +
      '<path d="M8.6 9.3l1.2 7.6M15.4 9.3l-1.2 7.6" stroke-width="1.5"/>',

    wine:
      '<path d="M8 4h8l-.8 5.2a3.8 3.8 0 0 1-3.2 3.2 3.8 3.8 0 0 1-3.2-3.2z" fill="#7F2232" fill-opacity="0.22"/>' +
      '<path d="M12 12.4V20M8.8 20h6.4M8.4 8.2h7.2" stroke-width="1.6"/>',

    cheese:
      '<polygon points="3.5,14.5 15.5,5.5 20.5,11.5 20.5,18.5 3.5,18.5" fill="#C99936" fill-opacity="0.24"/>' +
      '<path d="M3.5 14.5h17" stroke-width="1.5"/>' +
      '<circle cx="9.2" cy="16.5" r="1.1" fill="#C99936" fill-opacity="0.5"/>' +
      '<circle cx="15" cy="16.3" r="1.2" fill="#C99936" fill-opacity="0.5"/>',

    leaf:
      '<path d="M19 5C12.5 5.2 7.2 9.2 6 16.5c5.2 1 10.2-1.2 12.2-5.4 1.1-2.2 1.2-4.2.8-6.1z" fill="#4A6B54" fill-opacity="0.22"/>' +
      '<path d="M5.5 19.2c3.2-4.2 6.8-7.2 11-9.5"/>',

    pot:
      '<path d="M5 10.5h14v5.5a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z" fill="#233D5E" fill-opacity="0.18"/>' +
      '<path d="M3.5 10.5h17M9 7.5h6M12 5.5v2" stroke-width="1.65"/>',

    flame:
      '<path d="M12.2 3.2c1.6 3.2 5.3 5.2 5.3 9.8a5.5 5.5 0 1 1-11 0c0-2.5 1.3-4.6 3.1-6.2-.2 1.8.8 3.2 2.1 3.2 0-2.6-.4-4.7.5-6.8z" fill="#7F2232" fill-opacity="0.2"/>',

    home:
      '<path d="M4.5 11.2L12 4.5l7.5 6.7V19a1.5 1.5 0 0 1-1.5 1.5h-12A1.5 1.5 0 0 1 4.5 19z" fill="#4A6B54" fill-opacity="0.16"/>' +
      '<path d="M9.8 20.5v-5.2h4.4v5.2"/>',

    droplet:
      '<path d="M12 3.5C9 7.8 6.5 10.8 6.5 14a5.5 5.5 0 0 0 11 0c0-3.2-2.5-6.2-5.5-10.5z" fill="#C99936" fill-opacity="0.24"/>',

    salt:
      '<path d="M8 9h8l1.2 10a1.5 1.5 0 0 1-1.5 1.7H8.3A1.5 1.5 0 0 1 6.8 19z" fill="#C99936" fill-opacity="0.18"/>' +
      '<path d="M9 9V6.5a3 3 0 0 1 6 0V9M10.5 6.5h3"/>',

    "shield-check":
      '<path d="M12 3l7 3v5.5c0 4.6-3 7.9-7 9.5-4-1.6-7-4.9-7-9.5V6z" fill="#4A6B54" fill-opacity="0.2"/>' +
      '<path d="M9 12l2.2 2.2L15.5 9.8" stroke-width="2"/>',

    camera:
      '<rect x="3.5" y="7" width="17" height="12" rx="2.5" fill="#233D5E" fill-opacity="0.16"/>' +
      '<path d="M8.5 7l1.3-2h4.4l1.3 2"/>' +
      '<circle cx="12" cy="13" r="3"/>',

    send:
      '<path d="M20.5 4.2L10.2 14.5M20.5 4.2l-6.3 15.8-3.8-5.5-5.8-3.5z" fill="#C99936" fill-opacity="0.22"/>',

    "chevron-left":
      '<path d="M14.5 6.5L9 12l5.5 5.5"/>',

    "chevron-right":
      '<path d="M9.5 6.5L15 12l-5.5 5.5"/>',

    "chevrons-left":
      '<path d="M11.5 6.5L6 12l5.5 5.5M17.5 6.5L12 12l5.5 5.5"/>',

    "chevrons-right":
      '<path d="M6.5 6.5L12 12l-5.5 5.5M12.5 6.5L18 12l-5.5 5.5"/>',

    key:
      '<circle cx="8.2" cy="12" r="3.6" fill="#C99936" fill-opacity="0.22"/>' +
      '<path d="M11.8 12H20.5M17.2 12v3M19.8 12v2.4"/>',

    chef:
      '<path d="M6.5 14.5h11v4.2a1.3 1.3 0 0 1-1.3 1.3H7.8a1.3 1.3 0 0 1-1.3-1.3z" fill="#C99936" fill-opacity="0.2"/>' +
      '<path d="M6.5 14.5a3.4 3.4 0 0 1-.8-6.6 4.4 4.4 0 0 1 8.4-1.5A3.8 3.8 0 0 1 19 10.2a3.3 3.3 0 0 1-1.5 4.3"/>',

    hearth:
      '<path d="M4.5 19.5h15M6 19.5V11a6 6 0 0 1 12 0v8.5" fill="#7F2232" fill-opacity="0.16"/>' +
      '<path d="M12 19.5c-1.8 0-2.8-1.3-2.8-2.8 0-1.6 1.2-2.7 2.8-4.2 1.6 1.5 2.8 2.6 2.8 4.2 0 1.5-1 2.8-2.8 2.8z" fill="#C99936" fill-opacity="0.45"/>',

    "book-open":
      '<path d="M12 6c-2-1.5-5-2-8-1.5v13.5c3-.5 6 0 8 1.5 2-1.5 5-2 8-1.5V4.5c-3-.5-6 0-8 1.5z" fill="#233D5E" fill-opacity="0.16"/>' +
      '<path d="M12 6v13.5"/>',

    "file-text":
      '<path d="M6.5 3.5h7.8L18.5 7.7V20a1.5 1.5 0 0 1-1.5 1.5H6.5A1.5 1.5 0 0 1 5 20V5A1.5 1.5 0 0 1 6.5 3.5z" fill="#C99936" fill-opacity="0.15"/>' +
      '<path d="M14 3.5V8h4.5M8.5 12h7M8.5 15.5h5"/>',

    type:
      '<path d="M5 6.5V5h14v1.5M12 5v14M9 19h6" stroke-width="1.9"/>',

    volume:
      '<polygon points="4.5,9.5 9,9.5 14,5.5 14,18.5 9,14.5 4.5,14.5" fill="#233D5E" fill-opacity="0.18"/>' +
      '<path d="M17.2 8.8a4.8 4.8 0 0 1 0 6.4M19.5 6.5a8 8 0 0 1 0 11"/>',

    "volume-off":
      '<polygon points="4.5,9.5 9,9.5 14,5.5 14,18.5 9,14.5 4.5,14.5" fill="#5A504B" fill-opacity="0.14"/>' +
      '<path d="M17 9.5l4 5M21 9.5l-4 5"/>',

    clock:
      '<circle cx="12" cy="12" r="8.5" fill="#C99936" fill-opacity="0.16"/>' +
      '<path d="M12 7.5v4.8l3.2 2"/>',

    "heart-fill":
      '<path d="M12 20.2S4.5 15.2 4.5 9.6A4.3 4.3 0 0 1 12 6.8a4.3 4.3 0 0 1 7.5 2.8c0 5.6-7.5 10.6-7.5 10.6z" fill="#7F2232" stroke="#7F2232"/>',

    "heart-outline":
      '<path d="M12 20.2S4.5 15.2 4.5 9.6A4.3 4.3 0 0 1 12 6.8a4.3 4.3 0 0 1 7.5 2.8c0 5.6-7.5 10.6-7.5 10.6z"/>',

    utensils:
      '<path d="M7.5 4v6.5a2.5 2.5 0 0 0 5 0V4M10 4v16M16.5 4v16M16.5 4c2.2 1 3 3.4 3 6.2h-3" stroke-width="1.65"/>',

    thumbs:
      '<path d="M7 11v9H4.5A1.5 1.5 0 0 1 3 18.5v-6A1.5 1.5 0 0 1 4.5 11zm0 0l3.2-6.5a1.8 1.8 0 0 1 3.3 1.1L12.8 10h5.4a2 2 0 0 1 2 2.3l-1 6.2A2 2 0 0 1 17.2 20H7z" fill="#4A6B54" fill-opacity="0.18"/>',

    coffee:
      '<path d="M4.5 9.5h11.5v5.5a4.5 4.5 0 0 1-4.5 4.5H9a4.5 4.5 0 0 1-4.5-4.5z" fill="#7F2232" fill-opacity="0.18"/>' +
      '<path d="M16 10.5h2a2.2 2.2 0 0 1 0 4.4h-2M8.2 6.5c0-1 .7-1.6.7-2.5M12 6.5c0-1 .7-1.6.7-2.5"/>',

    lantern:
      '<rect x="7" y="6.5" width="10" height="11" rx="4.5" fill="#C99936" fill-opacity="0.24"/>' +
      '<path d="M9.5 4.2h5M9.5 19.5h5M12 4.2v2.3M12 17.5v2M7.5 12h9" stroke-width="1.5"/>',

    basket:
      '<path d="M4.5 10.5h15l-1.5 8.5a1.5 1.5 0 0 1-1.5 1.3h-9A1.5 1.5 0 0 1 6 19z" fill="#C99936" fill-opacity="0.2"/>' +
      '<path d="M8.5 10.5L11 5.5M15.5 10.5L13 5.5M9.5 14v3M14.5 14v3" stroke-width="1.6"/>',

    lifebuoy:
      '<circle cx="12" cy="12" r="8.5" fill="#7F2232" fill-opacity="0.16"/>' +
      '<circle cx="12" cy="12" r="3.6" fill="#FFFDF9"/>' +
      '<path d="M6.2 6.2l3.1 3.1M17.8 6.2l-3.1 3.1M6.2 17.8l3.1-3.1M17.8 17.8l-3.1-3.1" stroke-width="1.6"/>',

    bulb:
      '<path d="M9 18h6M10 21h4M12 3.2a5.8 5.8 0 0 0-3.4 10.5c.7.5 1 1.2 1.1 2.1h4.6c.1-.9.4-1.6 1.1-2.1A5.8 5.8 0 0 0 12 3.2z" fill="#C99936" fill-opacity="0.22"/>',

    crown:
      '<path d="M4 17.5L5.8 8.5L10 12.2L12 6.5L14 12.2L18.2 8.5L20 17.5z" fill="#C99936" fill-opacity="0.28"/>' +
      '<path d="M5 19.5h14" stroke-width="1.7"/>',

    clap:
      '<path d="M11 4.5v2.2M6.2 6.5l1.5 1.5M15.8 6.5l-1.5 1.5" stroke-width="1.6"/>' +
      '<path d="M7.5 14.5l4.2-4.2a1.4 1.4 0 0 1 2 2l-2.6 2.6 4.4-4.4a1.4 1.4 0 0 1 2 2L12.8 18a4.2 4.2 0 0 1-5.8-.5z" fill="#C99936" fill-opacity="0.22"/>',

    "heart-yummy":
      '<path d="M12 20.2S4.5 15.2 4.5 9.6A4.3 4.3 0 0 1 12 6.8a4.3 4.3 0 0 1 7.5 2.8c0 5.6-7.5 10.6-7.5 10.6z" fill="#7F2232" fill-opacity="0.28" stroke="#7F2232"/>',

    megaphone:
      '<path d="M4.5 10.5h3.5l8.5-4.5v12L8 13.5H4.5a1.5 1.5 0 0 1-1.5-1.5v0a1.5 1.5 0 0 1 1.5-1.5z" fill="#7F2232" fill-opacity="0.2"/>' +
      '<path d="M8 13.5l1.2 5a1.2 1.2 0 0 0 2.3-.4l-.7-3.8M19 9.5a3.8 3.8 0 0 1 0 5"/>',
  };

  function svg(name, opts) {
    const o = opts || {};
    const size = o.size || 16;
    const cls = o.cls ? "bv-ico " + o.cls : "bv-ico";
    const body = ICONS[name] || ICONS.sparkles;
    return (
      '<svg class="' + cls + '" viewBox="0 0 24 24" width="' + size + '" height="' + size + '" ' +
      'fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" ' +
      'aria-hidden="true">' + body + "</svg>"
    );
  }

  function flagSvg(code, opts) {
    const c = String(code || "").toUpperCase();
    const h = typeof opts === "number" ? opts : ((opts && opts.width) ? Math.round(opts.width / 1.45) : 13);
    const w = (opts && opts.width) ? opts.width : Math.round(h * 1.45);
    if (c === "VN") {
      return (
        '<svg class="bv-flag" viewBox="0 0 24 16" width="' + w + '" height="' + h + '" aria-hidden="true">' +
        '<rect x="0.5" y="0.5" width="23" height="15" rx="2.2" fill="#B5332A" stroke="#7A1D18" stroke-width="0.9"/>' +
        '<polygon points="12,3.4 13.1,6.8 16.7,6.8 13.8,8.9 14.9,12.3 12,10.2 9.1,12.3 10.2,8.9 7.3,6.8 10.9,6.8" fill="#F6C84C"/>' +
        "</svg>"
      );
    }
    if (c === "FR") {
      return (
        '<svg class="bv-flag" viewBox="0 0 24 16" width="' + w + '" height="' + h + '" aria-hidden="true">' +
        '<rect x="0.5" y="0.5" width="23" height="15" rx="2.2" fill="#FFFDF9" stroke="#C8B69A" stroke-width="0.9"/>' +
        '<path d="M2.5 0.9H8.3V15.1H2.5A1.6 1.6 0 0 1 0.9 13.5V2.5A1.6 1.6 0 0 1 2.5 0.9Z" fill="#233D5E"/>' +
        '<path d="M15.7 0.9H21.5A1.6 1.6 0 0 1 23.1 2.5V13.5A1.6 1.6 0 0 1 21.5 15.1H15.7Z" fill="#9E2A3B"/>' +
        "</svg>"
      );
    }
    const clean = c.replace(/[^A-Z0-9]/g, "").slice(0, 3) || "GL";
    return '<span class="bv-iso-badge">' + clean + "</span>";
  }

  function flagText(code) {
    const clean = String(code || "GL").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 3) || "GL";
    return "[" + clean + "]";
  }

  function stars(filled, total, size) {
    const f = Math.max(0, Math.min(total || 3, Number(filled) || 1));
    const t = total || 3;
    const s = size || 12;
    let out = '<span class="bv-stars" aria-hidden="true">';
    for (let i = 0; i < t; i++) {
      out += svg(i < f ? "star-filled" : "star-empty", { size: s });
    }
    return out + "</span>";
  }

  const api = { svg: svg, flag: flagSvg, flagText: flagText, stars: stars, list: Object.keys(ICONS) };
  global.BVIcons = api;
  global.BPIcons = api;
  global.BP_ICONS = api;
})(window);
