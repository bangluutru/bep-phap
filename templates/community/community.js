(function () {
  "use strict";

  const API_BASE = "https://bep-phap-community-api.bangluutru.workers.dev";
  const WS_BASE = API_BASE.replace(/^http/i, "ws");

  const TOKEN_KEY = "bepphap_comm_token_v1";
  const PROFILE_KEY = "bepphap_comm_profile_v1";
  const RECOVERY_KEY = "bepphap_comm_recovery_v1";
  const ADMIN_TOKEN_KEY = "bepphap_comm_admin_token_v1";
  const SPEED_STORAGE_KEY = "bp_globe_spin_speed";

  function ico(name, size = 14) {
    const api = window.BP_ICONS;
    return api ? api.svg(name, { size }) : "";
  }
  function flagHtml(countryCode, width = 16) {
    const api = window.BP_ICONS;
    return api ? api.flag(countryCode, { width }) : esc(countryCode || "");
  }
  function flagTxt(countryCode) {
    const api = window.BP_ICONS;
    return api ? api.flagText(countryCode) : `[${String(countryCode || "GL")}]`;
  }
  function loadSavedSpinSpeed() {
    try {
      const raw = localStorage.getItem(SPEED_STORAGE_KEY);
      if (raw === null) return 25;
      const n = Math.round(Number(raw));
      return Number.isFinite(n) ? Math.max(0, Math.min(100, n)) : 25;
    } catch {
      return 25;
    }
  }

  const AVATARS = [
    { id: "minh", img: "assets/shared/minh_smile.webp", vi: "Minh Bếp Pháp", fr: "Minh · Bistro", en: "Minh" },
    { id: "chef_henri_paris", img: "assets/shared/chef_henri_paris.webp", vi: "Bếp Trưởng Henri", fr: "Chef Henri Paris", en: "Chef Henri" },
    { id: "madame_claire_normandie", img: "assets/shared/madame_claire_normandie.webp", vi: "Bà Claire Normandie", fr: "Mme Claire", en: "Mme Claire" },
    { id: "monsieur_paul_lyon", img: "assets/shared/monsieur_paul_lyon.webp", vi: "Ông Paul Lyon", fr: "M. Paul Lyon", en: "M. Paul" },
    { id: "tante_margaux_bordeaux", img: "assets/shared/tante_margaux_bordeaux.webp", vi: "Cô Margaux Bordeaux", fr: "Tante Margaux", en: "Aunt Margaux" },
    { id: "mamie_solange_provence", img: "assets/shared/mamie_solange_provence.webp", vi: "Bà Solange Provence", fr: "Mamie Solange", en: "Grandma Solange" },
  ];
  const AVATAR_MAP = new Map(AVATARS.map((a) => [a.id, a]));

  const QUICK_REGION_IDS = [
    "fr-paris",
    "fr-lyon",
    "fr-marseille",
    "fr-bordeaux",
    "fr-toulouse",
    "vn-hanoi",
    "vn-hcm",
    "vn-danang",
    "fr-nice",
    "us-ca",
  ];

  const BADGE_META = {
    first_fire: { iconName: "flame", vi: "Người Thắp Bếp", fr: "Première Flamme", en: "First Spark" },
    home_chef: { iconName: "pot", vi: "Đã Vào Bếp", fr: "Cordon Bleu Maison", en: "Home Chef" },
    master_hearth: { iconName: "crown", vi: "Bếp Trưởng Cộng Đồng", fr: "Chef de la Table", en: "Community Master" },
    spice_scout: { iconName: "leaf", vi: "Săn Gia Vị Pháp", fr: "Chasseur de Terroir", en: "Pantry Scout" },
  };

  const ZOOM_STAGE_ICONS = {
    globe: "globe",
    region: "map",
    city: "city",
    street: "road",
  };

  const TEXT = {
    vi: {
      onlineLbl: (n) => `${n} người đang thắp bếp`,
      joinBtn: "Thắp Đèn Bếp (Tham gia)",
      editBtn: "Sửa",
      logoutBtn: "Rời bếp",
      globeTitle: "Địa Cầu Bếp Pháp Bốn Phương",
      globeSub: "Mỗi đầu bếp tham gia sẽ thắp sáng một ngọn đèn nơi bạn sống trên địa cầu.",
      jumpVn: "Việt Nam",
      jumpFr: "Nước Pháp",
      jumpGlobal: "Toàn Cầu",
      pauseSpin: "Tạm dừng",
      playSpin: "Xoay chậm",
      spinSpeedLabel: "Tốc độ xoay",
      spinOff: "Dừng",
      expandMap: "Phóng to",
      collapseMap: "Thu nhỏ",
      zoomIntoCity: "Phóng sát",
      zoomStages: { globe: "Toàn cầu", region: "Khu vực", city: "Thành phố", street: "Đường phố" },
      legendLive: "Đang online ngay lúc này",
      legendRecent: "Hoạt động 30 ngày qua",
      promptKicker: "Gợi ý bếp hôm nay",
      promptReply: "Trả lời gợi ý",
      channels: [
        { id: "lobby", iconName: "lantern", label: "Bếp Chung" },
        { id: "pantry", iconName: "basket", label: "Tìm Gia Vị Pháp Ở VN" },
        { id: "sos", iconName: "lifebuoy", label: "Hỏi Đáp Xốt Mẹ & Bánh" },
        { id: "regional", iconName: "cocotte", label: "Hương Vị 13 Vùng Pháp" },
      ],
      filterRegionLbl: (lbl) => `Đang lọc khu vực: ${lbl}`,
      clearFilter: "Xem tất cả",
      filterBtn: "Lọc vùng này",
      noMsgs: "Chưa có chia sẻ nào ở phòng này. Hãy là người đầu tiên thắp lửa!",
      translatedFrom: (src) => `Dịch tự động từ ${src.toUpperCase()}`,
      viewOrig: "Xem nguyên bản",
      hideOrig: "Ẩn bản gốc",
      report: "Báo cáo",
      reportedOk: "Đã gửi báo cáo tới quản trị viên.",
      composerPh: "Chia sẻ nồi Bœuf Bourguignon, mẹo đánh xốt Béarnaise hay chỗ mua bơ Pháp ở VN (tự dịch VI / FR / EN)...",
      composerGuestPh: "Nhập khu vực sinh sống (Thẻ Bếp) trong 10 giây để trò chuyện và thắp đèn trên địa cầu...",
      sendBtn: "Gửi & Dịch",
      sending: "Đang dịch...",
      dishPickerNone: "— Gắn thẻ món ăn (tuỳ chọn) —",
      topicOptions: [
        { id: "", iconName: "", label: "Chủ đề chung" },
        { id: "cooked", iconName: "pot", label: "Thành quả vừa nấu" },
        { id: "tip", iconName: "bulb", label: "Bí quyết & Mẹo hay" },
        { id: "swap", iconName: "leaf", label: "Mẹo thay thế nguyên liệu" },
        { id: "memory", iconName: "home", label: "Ký ức Bistro & Việt–Pháp" },
      ],
      ageLabels: { "": "Tuổi: Ẩn", u20: "<20 tuổi", "20s": "20s", "30s": "30s", "40s": "40s", "50p": "50+" },
      genderLabels: { "": "Giới tính: Ẩn", female: "Nữ", male: "Nam", other: "Khác", private: "Riêng tư" },
      passportTitleNew: "Tạo Thẻ Bếp & Thắp Đèn Địa Cầu",
      passportTitleEdit: "Cập Nhật Thẻ Bếp",
      tabCreate: "Tạo mới / Sửa",
      tabRecover: "Khôi phục bằng mã",
      regionLabel: "Khu vực bạn đang sinh sống (Bắt buộc — sẽ thắp đèn trên địa cầu) *",
      regionSearchPh: "Gõ tên vùng Pháp, tỉnh VN hoặc thành phố quốc tế: Paris, Lyon, Hà Nội...",
      nameLabel: "Tên hiển thị (tuỳ chọn — bỏ trống sẽ tự đặt theo vùng)",
      namePh: "Ví dụ: Minh ở Paris, Lan Hà Nội...",
      ageLabel: "Độ tuổi (tuỳ chọn)",
      genderLabel: "Giới tính (tuỳ chọn)",
      avatarLabel: "Chọn nhân vật bếp vẽ tay",
      savePassport: "Lưu & Thắp Đèn Bếp →",
      recoverLbl: "Nhập Mã Khôi Phục (BP-XXXX-XXXX)",
      recoverBtn: "Khôi phục Thẻ Bếp",
      recoveryTitle: "Lưu Mã Khôi Phục Thẻ Bếp của bạn",
      recoveryNote: "Không cần email hay mật khẩu! Hãy lưu mã này nếu bạn muốn mở lại đúng Thẻ Bếp trên thiết bị khác.",
      copyCode: "Sao chép mã",
      copied: "Đã sao chép!",
      doneBtn: "Bắt đầu giao lưu ngay →",
      cookedToggle: (n, mine) => (mine ? `Đã nấu món này (${n})` : `Tôi đã nấu món này! (${n})`),
      discussBtn: (n) => `Thảo luận món (${n})`,
      drawerTitle: "Góc Bếp Theo Món Ăn",
      drawerSub: "Hỏi đáp kỹ pháp nấu, mẹo thay nguyên liệu & thành quả thực tế",
      footerNote: "Dịch tự động ngoài Trung Quốc (Cloudflare Google Gemma 4 + Meta Llama 4 / M2M100 fallback) · Không lưu dữ liệu cá nhân nhạy cảm.",
      adminLink: "Quản trị viên",
      adminTitle: "Bảng Điều Hành Cộng Đồng (RBAC Admin)",
      needPassport: "Vui lòng chọn khu vực sinh sống (tạo Thẻ Bếp) trước khi đăng hoặc đánh dấu đã nấu.",
      inspectorSub: (live, recent) => `${live} online · ${recent} đã thắp trong 30 ngày`,
      archHoangSa: "Hoàng Sa",
      archTruongSa: "Trường Sa",
      archHoangSaFull: "Quần đảo Hoàng Sa",
      archTruongSaFull: "Quần đảo Trường Sa",
    },
    fr: {
      onlineLbl: (n) => `${n} cuisiniers en ligne`,
      joinBtn: "Allumer Ma Cuisine (Rejoindre)",
      editBtn: "Modifier",
      logoutBtn: "Quitter",
      globeTitle: "Globe Culinaire Bếp Pháp",
      globeSub: "Indiquez votre ville pour allumer votre flamme de cuisine sur le globe interactif.",
      jumpVn: "Vietnam",
      jumpFr: "France",
      jumpGlobal: "Monde",
      pauseSpin: "Pause",
      playSpin: "Tourner",
      spinSpeedLabel: "Vitesse",
      spinOff: "Arrêt",
      expandMap: "Agrandir",
      collapseMap: "Réduire",
      zoomIntoCity: "Zoom ville",
      zoomStages: { globe: "Globe", region: "Région", city: "Ville", street: "Rues" },
      legendLive: "En ligne maintenant",
      legendRecent: "Actifs ces 30 jours",
      promptKicker: "Question cuisine du jour",
      promptReply: "Répondre",
      channels: [
        { id: "lobby", iconName: "lantern", label: "Table Commune" },
        { id: "pantry", iconName: "basket", label: "Garde-Manger & Astuces VN" },
        { id: "sos", iconName: "lifebuoy", label: "SOS Sauces & Pâtisserie" },
        { id: "regional", iconName: "cocotte", label: "Saveurs des 13 Régions" },
      ],
      filterRegionLbl: (lbl) => `Filtre zone : ${lbl}`,
      clearFilter: "Tout voir",
      filterBtn: "Filtrer ici",
      noMsgs: "Aucun message dans ce salon : allumez la première flamme au fourneau !",
      translatedFrom: (src) => `Traduit automatiquement de ${src.toUpperCase()}`,
      viewOrig: "Voir l'original",
      hideOrig: "Masquer l'original",
      report: "Signaler",
      reportedOk: "Signalement envoyé aux modérateurs.",
      composerPh: "Partagez votre plat mijoté, un secret de sauce ou une adresse d'ingrédients (traduction VI / FR / EN)...",
      composerGuestPh: "Choisissez votre ville en 10 secondes pour éclairer le globe et rejoindre la discussion...",
      sendBtn: "Envoyer & Traduire",
      sending: "Traduction...",
      dishPickerNone: "— Associer une recette (optionnel) —",
      topicOptions: [
        { id: "", iconName: "", label: "Discussion libre" },
        { id: "cooked", iconName: "pot", label: "Cuisiné à l'instant" },
        { id: "tip", iconName: "bulb", label: "Astuce de chef" },
        { id: "swap", iconName: "leaf", label: "Équivalence ingrédients" },
        { id: "memory", iconName: "home", label: "Souvenir de table" },
      ],
      ageLabels: { "": "Âge : Masqué", u20: "<20 ans", "20s": "20s", "30s": "30s", "40s": "40s", "50p": "50+" },
      genderLabels: { "": "Genre : Masqué", female: "Femme", male: "Homme", other: "Autre", private: "Privé" },
      passportTitleNew: "Créer son Passeport Cuisine",
      passportTitleEdit: "Mettre à jour le Passeport",
      tabCreate: "Créer / Modifier",
      tabRecover: "Restaurer par code",
      regionLabel: "Où vivez-vous (Requis — illumine votre ville sur le globe) *",
      regionSearchPh: "Chercher une région française, province VN ou ville : Paris, Lyon, Hanoï...",
      nameLabel: "Nom affiché (optionnel)",
      namePh: "Ex : Claire à Lyon, Minh à Hanoï...",
      ageLabel: "Tranche d'âge (optionnel)",
      genderLabel: "Genre (optionnel)",
      avatarLabel: "Choisissez votre portrait aquarelle",
      savePassport: "Enregistrer & Allumer la Flamme →",
      recoverLbl: "Saisir le code de récupération (BP-XXXX-XXXX)",
      recoverBtn: "Restaurer le Passeport",
      recoveryTitle: "Conservez votre Code de Récupération",
      recoveryNote: "Aucun e-mail ni mot de passe requis ! Gardez ce code pour retrouver votre passeport ailleurs.",
      copyCode: "Copier le code",
      copied: "Copié !",
      doneBtn: "Commencer à échanger →",
      cookedToggle: (n, mine) => (mine ? `Déjà cuisiné (${n})` : `Je l'ai cuisiné ! (${n})`),
      discussBtn: (n) => `Commentaires recette (${n})`,
      drawerTitle: "Coin Recette",
      drawerSub: "Questions techniques, équivalences d'ingrédients et réussites maison",
      footerNote: "Traduction IA automatique hors Chine (Cloudflare Gemma 4 + Llama 4 / M2M100) · Aucun pistage intrusif.",
      adminLink: "Admin",
      adminTitle: "Panneau de Modération (RBAC Admin)",
      needPassport: "Choisissez d'abord votre ville pour publier ou marquer un plat comme cuisiné.",
      inspectorSub: (live, recent) => `${live} en ligne · ${recent} lumières ces 30 jours`,
      archHoangSa: "Hoàng Sa",
      archTruongSa: "Trường Sa",
      archHoangSaFull: "Îles Hoàng Sa",
      archTruongSaFull: "Îles Trường Sa",
    },
    en: {
      onlineLbl: (n) => `${n} cooks online`,
      joinBtn: "Light Your Kitchen Pin",
      editBtn: "Edit",
      logoutBtn: "Leave",
      globeTitle: "Global Bếp Pháp Culinary Globe",
      globeSub: "Enter your living city to light a lantern on the spinning Franco-Vietnamese kitchen globe.",
      jumpVn: "Vietnam",
      jumpFr: "France",
      jumpGlobal: "Global",
      pauseSpin: "Pause",
      playSpin: "Rotate",
      spinSpeedLabel: "Spin speed",
      spinOff: "Off",
      expandMap: "Expand",
      collapseMap: "Collapse",
      zoomIntoCity: "Street view",
      zoomStages: { globe: "Globe", region: "Region", city: "City", street: "Street" },
      legendLive: "Online right now",
      legendRecent: "Active in last 30 days",
      promptKicker: "Daily Kitchen Prompt",
      promptReply: "Reply to Prompt",
      channels: [
        { id: "lobby", iconName: "lantern", label: "Global Hearth" },
        { id: "pantry", iconName: "basket", label: "French Pantry & VN Swaps" },
        { id: "sos", iconName: "lifebuoy", label: "Mother Sauces & Pastry SOS" },
        { id: "regional", iconName: "cocotte", label: "13 Regional Flavors" },
      ],
      filterRegionLbl: (lbl) => `Filtered by region: ${lbl}`,
      clearFilter: "Show all",
      filterBtn: "Filter feed here",
      noMsgs: "No messages in this room yet—be the first cook to spark the conversation!",
      translatedFrom: (src) => `Auto-translated from ${src.toUpperCase()}`,
      viewOrig: "Show original",
      hideOrig: "Hide original",
      report: "Report",
      reportedOk: "Report sent to moderators.",
      composerPh: "Share a dish you cooked, Mother Sauce tip, or French butter find in VN (auto-translated VI / FR / EN)...",
      composerGuestPh: "Pick your living region in 10 seconds to light up the globe and join the chat...",
      sendBtn: "Send & Translate",
      sending: "Translating...",
      dishPickerNone: "— Tag a recipe (optional) —",
      topicOptions: [
        { id: "", iconName: "", label: "General chat" },
        { id: "cooked", iconName: "pot", label: "Just cooked this" },
        { id: "tip", iconName: "bulb", label: "Kitchen secret" },
        { id: "swap", iconName: "leaf", label: "Ingredient swap" },
        { id: "memory", iconName: "home", label: "Bistro & Table memory" },
      ],
      ageLabels: { "": "Age: Hidden", u20: "Under 20", "20s": "20s", "30s": "30s", "40s": "40s", "50p": "50+" },
      genderLabels: { "": "Gender: Hidden", female: "Female", male: "Male", other: "Other", private: "Private" },
      passportTitleNew: "Create Kitchen Passport & Light the Globe",
      passportTitleEdit: "Update Kitchen Passport",
      tabCreate: "Create / Edit",
      tabRecover: "Restore by Code",
      regionLabel: "Where you live (Required — lights up the globe) *",
      regionSearchPh: "Search French Region, Vietnam province, or city: Paris, Lyon, Hanoi...",
      nameLabel: "Display name (optional — auto-named if left blank)",
      namePh: "Example: Claire in Lyon, Minh in Hanoi...",
      ageLabel: "Age bracket (optional)",
      genderLabel: "Gender (optional)",
      avatarLabel: "Pick your watercolor avatar",
      savePassport: "Save & Light Kitchen Pin →",
      recoverLbl: "Enter Recovery Code (BP-XXXX-XXXX)",
      recoverBtn: "Restore Passport",
      recoveryTitle: "Save Your Kitchen Recovery Code",
      recoveryNote: "No email or password needed! Keep this code to reopen your Kitchen Passport elsewhere.",
      copyCode: "Copy Code",
      copied: "Copied!",
      doneBtn: "Start Sharing Now →",
      cookedToggle: (n, mine) => (mine ? `Cooked this (${n})` : `I cooked this! (${n})`),
      discussBtn: (n) => `Recipe chat (${n})`,
      drawerTitle: "Recipe Discussion",
      drawerSub: "Ask technique questions, ingredient swaps, and share kitchen wins",
      footerNote: "Non-Chinese auto-translation (Cloudflare Google Gemma 4 + Meta Llama 4 / M2M100 fallback) · Privacy-first.",
      adminLink: "Admin",
      adminTitle: "Community Moderation Panel (RBAC Admin)",
      needPassport: "Please set your living region (Kitchen Passport) before posting or marking cooked.",
      inspectorSub: (live, recent) => `${live} online · ${recent} lights in last 30 days`,
      archHoangSa: "Hoàng Sa",
      archTruongSa: "Trường Sa",
      archHoangSaFull: "Hoàng Sa Islands",
      archTruongSaFull: "Trường Sa Islands",
    },
  };

  function getApp() {
    return window.BEP_PHAP_APP || null;
  }

  function getLang() {
    const app = getApp();
    return app ? app.getLang() : document.documentElement.lang || "vi";
  }

  function T() {
    return TEXT[getLang()] || TEXT.vi;
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function relTime(iso) {
    if (!iso) return "";
    const diff = Math.max(0, Math.floor((Date.now() - Date.parse(iso)) / 1000));
    const l = getLang();
    if (diff < 60) return l === "fr" ? "adesso" : l === "en" ? "just now" : "vừa xong";
    const m = Math.floor(diff / 60);
    if (m < 60) return l === "fr" ? `${m}m fa` : l === "en" ? `${m}m` : `${m}p trước`;
    const h = Math.floor(m / 60);
    if (h < 24) return l === "fr" ? `${h}h fa` : l === "en" ? `${h}h` : `${h}g trước`;
    const d = Math.floor(h / 24);
    return l === "fr" ? `${d}g fa` : l === "en" ? `${d}d` : `${d} ngày`;
  }

  // Application State
  const state = {
    initialized: false,
    assetsPromise: null,
    worldFeatures: null,
    vnOverlay: null,
    catalog: null,
    locationMap: new Map(),
    token: localStorage.getItem(TOKEN_KEY) || "",
    profile: (() => {
      try {
        return JSON.parse(localStorage.getItem(PROFILE_KEY) || "null");
      } catch {
        return null;
      }
    })(),
    recoveryCode: localStorage.getItem(RECOVERY_KEY) || "",
    adminToken: sessionStorage.getItem(ADMIN_TOKEN_KEY) || "",
    presence: { totalOnline: 0, countries: [], liveLights: [], activeLangs: [] },
    recentLights30d: [],
    pinnedAnnouncement: null,
    dailyPrompt: null,
    channelCounts: { lobby: 0, pantry: 0, sos: 0, regional: 0, recipe: 0 },
    activeChannel: "lobby",
    filterRegionId: "",
    messages: [],
    recipeStats: { cookedCounts: {}, commentCounts: {}, myCookedIds: [] },
    drawerRecipeId: null,
    drawerMessages: [],
    pendingAction: null,
    ws: null,
    wsTimer: null,
    wsPingTimer: null,
    globe: null,
    bootstrapped: false,
    translatingIds: new Set(),
    expandedOrigIds: new Set(),
    lastLoadedCtxKey: "",
    spinSpeedPct: loadSavedSpinSpeed(),
    lastNonZeroSpeedPct: Math.max(15, loadSavedSpinSpeed() || 25),
  };

  function saveAuth(token, profile, recoveryCode) {
    state.token = token || "";
    state.profile = profile || null;
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
    if (profile) localStorage.setItem(PROFILE_KEY, JSON.stringify(profile));
    else localStorage.removeItem(PROFILE_KEY);
    if (recoveryCode) {
      state.recoveryCode = recoveryCode;
      localStorage.setItem(RECOVERY_KEY, recoveryCode);
    }
  }

  async function apiFetch(path, opts = {}) {
    const headers = { ...(opts.headers || {}) };
    if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
    if (opts.useAdmin && state.adminToken) {
      headers["X-Admin-Token"] = state.adminToken;
    } else if (state.token && !headers["Authorization"]) {
      headers["Authorization"] = `Bearer ${state.token}`;
    }
    const resp = await fetch(`${API_BASE}${path}`, { ...opts, headers });
    let data = {};
    try {
      data = await resp.json();
    } catch {
      data = {};
    }
    if (!resp.ok) {
      const err = new Error(data.message || data.error || `HTTP ${resp.status}`);
      err.status = resp.status;
      err.code = data.error;
      throw err;
    }
    return data;
  }

  function loadScriptOnce(src) {
    return new Promise((resolve, reject) => {
      const existing = document.querySelector(`script[data-comm-src="${src}"]`);
      if (existing) {
        if (existing.dataset.loaded === "1") return resolve();
        existing.addEventListener("load", () => resolve(), { once: true });
        existing.addEventListener("error", reject, { once: true });
        return;
      }
      const s = document.createElement("script");
      s.src = src;
      s.dataset.commSrc = src;
      s.onload = () => {
        s.dataset.loaded = "1";
        resolve();
      };
      s.onerror = reject;
      document.head.appendChild(s);
    });
  }

  function loadStyleOnce(href) {
    if (document.querySelector(`link[data-comm-href="${href}"]`)) return;
    const l = document.createElement("link");
    l.rel = "stylesheet";
    l.href = href;
    l.dataset.commHref = href;
    document.head.appendChild(l);
  }

  async function ensureCanvasFallbackAssets() {
    if (!state.worldFeatures || !window.d3 || !window.topojson) {
      await loadScriptOnce("community/vendor/d3-array.min.js");
      await loadScriptOnce("community/vendor/d3-geo.min.js");
      await loadScriptOnce("community/vendor/topojson-client.min.js");
      const topo = await fetch("community/world_110m.topo.json").then((r) => r.json());
      state.worldFeatures = window.topojson.feature(topo, topo.objects.countries);
    }
  }

  async function ensureCommunityAssets(withGlobe = true) {
    if (!state.catalog) {
      const locPromise = fetch("community/locations_catalog.json")
        .then((r) => r.json())
        .then((data) => {
          state.catalog = data;
          state.locationMap = new Map((data.locations || []).map((l) => [l.id, l]));
        });
      await locPromise;
    }
    if (withGlobe && !window.maplibregl) {
      if (!state.assetsPromise) {
        state.assetsPromise = (async () => {
          loadStyleOnce("community/vendor/maplibre-gl.css");
          await loadScriptOnce("community/vendor/maplibre-gl.js");
        })();
      }
      await state.assetsPromise;
    }
  }

  // ===== WebSocket Realtime Sync =====
  function connectWebSocket() {
    if (state.wsTimer) {
      clearTimeout(state.wsTimer);
      state.wsTimer = null;
    }
    if (state.ws) {
      try {
        state.ws.onclose = null;
        state.ws.close();
      } catch {
        // ignore
      }
      state.ws = null;
    }
    if (state.wsPingTimer) {
      clearInterval(state.wsPingTimer);
      state.wsPingTimer = null;
    }

    const q = new URLSearchParams({ lang: getLang() });
    if (state.token) q.set("token", state.token);
    let ws;
    try {
      ws = new WebSocket(`${WS_BASE}/ws?${q.toString()}`);
    } catch {
      return;
    }
    state.ws = ws;

    ws.onopen = () => {
      state.wsPingTimer = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "ping" }));
        }
      }, 25000);
    };

    ws.onmessage = (ev) => {
      let pkt;
      try {
        pkt = JSON.parse(ev.data);
      } catch {
        return;
      }
      handleRealtimeEvent(pkt);
    };

    ws.onclose = () => {
      if (state.wsPingTimer) {
        clearInterval(state.wsPingTimer);
        state.wsPingTimer = null;
      }
      if (document.getElementById("community-stage") && !document.getElementById("community-stage").classList.contains("hidden")) {
        state.wsTimer = setTimeout(connectWebSocket, 3500);
      }
    };
  }

  function handleRealtimeEvent(pkt) {
    if (!pkt || !pkt.type) return;
    if (pkt.type === "hello" && pkt.data?.presence) {
      state.presence = pkt.data.presence;
      renderTicker();
      if (state.globe) state.globe.setLights(state.presence.liveLights, state.recentLights30d);
      return;
    }
    if (pkt.type === "presence_update" && pkt.data) {
      state.presence = pkt.data;
      renderTicker();
      if (state.globe) state.globe.setLights(state.presence.liveLights, state.recentLights30d);
      return;
    }
    if (pkt.type === "new_message" && pkt.data?.message) {
      const m = pkt.data.message;
      state.channelCounts[m.channel] = (state.channelCounts[m.channel] || 0) + 1;
      if (m.recipeId) {
        state.recipeStats.commentCounts[m.recipeId] = (state.recipeStats.commentCounts[m.recipeId] || 0) + 1;
        syncRecipeSocialUI();
      }
      if (m.channel === state.activeChannel && (!state.filterRegionId || m.regionId === state.filterRegionId)) {
        if (!state.messages.some((x) => x.id === m.id)) {
          state.messages.push(m);
          renderFeed(true);
        }
      }
      renderChannelTabs();
      if (state.drawerRecipeId && m.recipeId === state.drawerRecipeId) {
        if (!state.drawerMessages.some((x) => x.id === m.id)) {
          state.drawerMessages.push(m);
          renderDrawerBody();
        }
      }
      if (state.globe && m.regionId) state.globe.pulseBeacon(m.regionId);
      return;
    }
    if (pkt.type === "message_translated" && pkt.data?.id) {
      for (const arr of [state.messages, state.drawerMessages]) {
        const hit = arr.find((x) => x.id === pkt.data.id);
        if (hit) hit.translations = { ...hit.translations, ...pkt.data.translations };
      }
      renderFeed(false);
      if (state.drawerRecipeId) renderDrawerBody();
      return;
    }
    if (pkt.type === "reaction_update" && pkt.data?.id) {
      for (const arr of [state.messages, state.drawerMessages]) {
        const hit = arr.find((x) => x.id === pkt.data.id);
        if (hit) hit.reactions = { ...hit.reactions, counts: pkt.data.counts };
      }
      renderFeed(false);
      if (state.drawerRecipeId) renderDrawerBody();
      return;
    }
    if (pkt.type === "message_deleted" && pkt.data?.id) {
      const targetMsg = state.messages.find((x) => x.id === pkt.data.id);
      if (targetMsg && state.channelCounts[targetMsg.channel] > 0) {
        state.channelCounts[targetMsg.channel] -= 1;
        renderChannelTabs();
      }
      state.messages = state.messages.filter((x) => x.id !== pkt.data.id);
      state.drawerMessages = state.drawerMessages.filter((x) => x.id !== pkt.data.id);
      renderFeed(false);
      if (state.drawerRecipeId) renderDrawerBody();
      return;
    }
    if (pkt.type === "message_restored") {
      loadMessages(state.activeChannel, state.filterRegionId);
      if (state.drawerRecipeId) loadDrawerMessages(state.drawerRecipeId);
      return;
    }
    if (pkt.type === "cooked_update" && pkt.data?.recipeId) {
      state.recipeStats.cookedCounts[pkt.data.recipeId] = pkt.data.cookedCount;
      syncRecipeSocialUI();
      if (state.drawerRecipeId === pkt.data.recipeId) renderDrawerHeader();
      return;
    }
    if (pkt.type === "announcement_update") {
      state.pinnedAnnouncement = pkt.data?.announcement || null;
      renderAnnouncement();
    }
  }

  // ===== MapLibre GL v5 3D WebGL Globe Engine (Street-Level Vector Zoom) =====
  const ML_LABEL_LAYERS = [
    "label_country_1",
    "label_country_2",
    "label_country_3",
    "label_state",
    "label_city_capital",
    "label_city",
    "label_town",
    "label_village",
    "label_other",
    "water_name_point_label",
    "water_name_line_label",
  ];

  // Tight open-sea exclusion masks strictly enclosing Hoàng Sa & Trường Sa
  // so foreign/disputed OSM place names & dotted maritime rings never overlap
  // Vietnam's authoritative archipelago rendering (leaves mainland, Hainan,
  // Palawan, and Borneo 100% untouched).
  const HS_MASK_POLY = {
    type: "Polygon",
    coordinates: [[[110.85, 15.5], [113.15, 15.5], [113.15, 17.35], [110.85, 17.35], [110.85, 15.5]]],
  };
  const TS_MASK_POLY = {
    type: "Polygon",
    coordinates: [[[108.9, 6.75], [115.6, 6.75], [116.98, 7.85], [117.08, 12.25], [113.5, 12.25], [108.9, 9.2], [108.9, 6.75]]],
  };
  const ML_EAST_SEA_SANITIZE_LAYERS = [
    "label_city",
    "label_town",
    "label_village",
    "label_other",
    "label_state",
    "boundary_disputed",
    "boundary_2",
    "boundary_3",
  ];

  class MapLibreGlobe {
    constructor(hostEl, badgeEl, inspectorEl, callbacks) {
      this.hostEl = hostEl;
      this.badgeEl = badgeEl;
      this.inspectorEl = inspectorEl;
      this.callbacks = callbacks || {};

      this.spinSpeedPct = loadSavedSpinSpeed();
      this.autoSpin = this.spinSpeedPct > 0;
      this.lastSpinTs = 0;
      this.userInteracting = false;
      this.flying = false;
      this.styleReady = false;
      this.liveLights = [];
      this.recentLights = [];
      this.selectedLight = null;
      this.spinRaf = null;
      this.pulseRaf = null;

      this.map = new window.maplibregl.Map({
        container: hostEl,
        style: "https://tiles.openfreemap.org/styles/liberty",
        center: [12.5, 42.5],
        zoom: 3.1,
        minZoom: 0.85,
        maxZoom: 18,
        pitch: 0,
        attributionControl: { compact: true },
      });

      this.map.on("style.load", () => this.onStyleLoad());
      this.map.on("zoom", () => this.updateZoomBadge());
      this.map.on("moveend", () => {
        this.flying = false;
        this.updateZoomBadge();
      });
      this.map.on("dragstart", () => {
        this.userInteracting = true;
      });
      this.map.on("dragend", () => {
        this.userInteracting = false;
      });
      this.map.on("wheel", () => {
        this.userInteracting = true;
        clearTimeout(this._wheelT);
        this._wheelT = setTimeout(() => {
          this.userInteracting = false;
        }, 1200);
      });

      this.updateZoomBadge();
      this.startLoops();
    }

    onStyleLoad() {
      this.styleReady = true;
      try {
        this.map.setProjection({ type: "globe" });
      } catch {
        // Fallback flat mercator if older GL context
      }
      try {
        this.map.setPaintProperty("water", "fill-color", "#C5DDE6");
        this.map.setPaintProperty("background", "background-color", "#F6EFE2");
      } catch {
        // ignore
      }
      try {
        if (typeof this.map.setSky === "function") {
          this.map.setSky({
            "sky-color": "#DDEBF0",
            "horizon-color": "#F7F1E5",
            "fog-color": "#EFE8DA",
            "sky-horizon-blend": 0.45,
          });
        }
      } catch {
        // ignore
      }

      this.applyMapLanguage(getLang());
      this.sanitizeEastSeaBaseLayers();
      this.ensureVietnamOverlay();
      this.ensureLightsLayers();
      this.syncLightsSource();
    }

    sanitizeEastSeaBaseLayers() {
      if (!this.styleReady) return;
      const outsideArch = ["all", ["!", ["within", HS_MASK_POLY]], ["!", ["within", TS_MASK_POLY]]];
      for (const lid of ML_EAST_SEA_SANITIZE_LAYERS) {
        try {
          if (!this.map.getLayer(lid)) continue;
          const prev = this.map.getFilter(lid);
          const next = prev ? ["all", prev, outsideArch] : outsideArch;
          this.map.setFilter(lid, next);
        } catch {
          // ignore if style layer doesn't accept filter
        }
      }
    }

    applyMapLanguage(lang) {
      if (!this.styleReady) return;
      const expr =
        lang === "fr"
          ? ["coalesce", ["get", "name:ja"], ["get", "name:latin"], ["get", "name"]]
          : lang === "en"
            ? ["coalesce", ["get", "name:en"], ["get", "name:latin"], ["get", "name"]]
            : ["coalesce", ["get", "name:vi"], ["get", "name:latin"], ["get", "name"]];
      for (const lid of ML_LABEL_LAYERS) {
        try {
          if (this.map.getLayer(lid)) {
            this.map.setLayoutProperty(lid, "text-field", expr);
          }
        } catch {
          // ignore missing layer
        }
      }
    }

    ensureVietnamOverlay() {
      if (!this.styleReady || !state.vnOverlay) return;
      const allFeats = state.vnOverlay.features || [];
      if (!this.map.getSource("vn-overlay")) {
        this.map.addSource("vn-overlay", { type: "geojson", data: state.vnOverlay });
      }
      const mainlandFeats = {
        type: "FeatureCollection",
        features: allFeats.filter((f) => f.id === "VN-MAINLAND"),
      };
      if (!this.map.getSource("vn-mainland")) {
        this.map.addSource("vn-mainland", { type: "geojson", data: mainlandFeats });
      }
      const archPolyFeats = {
        type: "FeatureCollection",
        features: allFeats.filter((f) => f.id === "VN-HOANG-SA-POLYS" || f.id === "VN-TRUONG-SA-POLYS"),
      };
      if (!this.map.getSource("vn-arch-polys")) {
        this.map.addSource("vn-arch-polys", { type: "geojson", data: archPolyFeats });
      }
      const archPtFeats = {
        type: "FeatureCollection",
        features: allFeats.filter((f) => f.id === "VN-HOANG-SA" || f.id === "VN-TRUONG-SA"),
      };
      if (!this.map.getSource("vn-arch-pts")) {
        this.map.addSource("vn-arch-pts", { type: "geojson", data: archPtFeats });
      }
      const archSmallPtFeats = {
        type: "FeatureCollection",
        features: allFeats.filter((f) => f.id === "VN-ARCH-SMALL-PTS"),
      };
      if (!this.map.getSource("vn-arch-small-pts")) {
        this.map.addSource("vn-arch-small-pts", { type: "geojson", data: archSmallPtFeats });
      }
      if (!this.map.getSource("vn-arch-sea-mask")) {
        this.map.addSource("vn-arch-sea-mask", {
          type: "geojson",
          data: {
            type: "FeatureCollection",
            features: [
              { type: "Feature", geometry: HS_MASK_POLY, properties: {} },
              { type: "Feature", geometry: TS_MASK_POLY, properties: {} },
            ],
          },
        });
      }

      const t = T();
      const lang = getLang();
      const hsFeat = allFeats.find((f) => f.id === "VN-HOANG-SA");
      const tsFeat = allFeats.find((f) => f.id === "VN-TRUONG-SA");
      const hsLabelCoord = (hsFeat && hsFeat.properties && hsFeat.properties.label_coord) || [112.2, 15.58];
      const tsLabelCoord = (tsFeat && tsFeat.properties && tsFeat.properties.label_coord) || [113.65, 9.55];
      const hsAnchor = (hsFeat && hsFeat.properties && hsFeat.properties.label_anchor) || "top";
      const tsAnchor = (tsFeat && tsFeat.properties && tsFeat.properties.label_anchor) || "center";

      const archLabels = {
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            id: "lbl-hs",
            properties: {
              shortTitle: t.archHoangSa,
              fullTitle: t.archHoangSaFull || t.archHoangSa,
              anchor: hsAnchor,
              offsetY: hsAnchor === "center" ? 0 : 0.35,
            },
            geometry: { type: "Point", coordinates: hsLabelCoord },
          },
          {
            type: "Feature",
            id: "lbl-ts",
            properties: {
              shortTitle: t.archTruongSa,
              fullTitle: t.archTruongSaFull || t.archTruongSa,
              anchor: tsAnchor,
              offsetY: tsAnchor === "center" ? 0 : 0.35,
            },
            geometry: { type: "Point", coordinates: tsLabelCoord },
          },
        ],
      };
      if (!this.map.getSource("vn-arch-labels")) {
        this.map.addSource("vn-arch-labels", { type: "geojson", data: archLabels });
      } else {
        this.map.getSource("vn-arch-labels").setData(archLabels);
      }

      const islandLabels = {
        type: "FeatureCollection",
        features: allFeats
          .filter((f) => f.properties && f.properties.kind === "island_label")
          .map((f) => ({
            type: "Feature",
            id: f.id,
            properties: {
              title: f.properties[lang] || f.properties.vi || "",
            },
            geometry: f.geometry,
          })),
      };
      if (!this.map.getSource("vn-arch-islands")) {
        this.map.addSource("vn-arch-islands", { type: "geojson", data: islandLabels });
      } else {
        this.map.getSource("vn-arch-islands").setData(islandLabels);
      }

      if (!this.map.getLayer("bv-vn-arch-sea-clean")) {
        const beforeLabel = this.map.getLayer("water_name_point_label") ? "water_name_point_label" : undefined;
        this.map.addLayer(
          {
            id: "bv-vn-arch-sea-clean",
            type: "fill",
            source: "vn-arch-sea-mask",
            minzoom: 4.4,
            paint: { "fill-color": "#C5DDE6", "fill-opacity": 1 },
          },
          beforeLabel
        );
      }
      if (!this.map.getLayer("bv-vn-outline")) {
        this.map.addLayer({
          id: "bv-vn-outline",
          type: "line",
          source: "vn-mainland",
          maxzoom: 5.5,
          paint: { "line-color": "#235A46", "line-width": 0.9, "line-opacity": 0.38 },
        });
      }
      if (!this.map.getLayer("bv-vn-arch-fill")) {
        this.map.addLayer({
          id: "bv-vn-arch-fill",
          type: "fill",
          source: "vn-arch-polys",
          minzoom: 3.0,
          paint: {
            "fill-color": "#2E6D56",
            "fill-opacity": ["interpolate", ["linear"], ["zoom"], 3.0, 0.28, 5.2, 0.5, 8.5, 0.6],
          },
        });
      }
      if (!this.map.getLayer("bv-vn-arch-line")) {
        this.map.addLayer({
          id: "bv-vn-arch-line",
          type: "line",
          source: "vn-arch-polys",
          minzoom: 3.0,
          paint: {
            "line-color": "#1E4B3A",
            "line-width": ["interpolate", ["linear"], ["zoom"], 3.0, 0.6, 7.0, 1.35],
            "line-opacity": ["interpolate", ["linear"], ["zoom"], 3.0, 0.48, 6.0, 0.88],
          },
        });
      }
      if (!this.map.getLayer("bv-vn-arch-dots")) {
        this.map.addLayer({
          id: "bv-vn-arch-dots",
          type: "circle",
          source: "vn-arch-pts",
          maxzoom: 5.4,
          paint: {
            "circle-color": "#235A46",
            "circle-opacity": ["interpolate", ["linear"], ["zoom"], 1.0, 0.92, 4.4, 0.9, 5.4, 0.0],
            "circle-radius": ["interpolate", ["linear"], ["zoom"], 1.0, 0.85, 1.65, 1.05, 3.8, 2.0, 5.2, 2.2],
            "circle-stroke-color": "#FFFDF8",
            "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 1.0, 0.25, 3.8, 0.65, 5.2, 0.65],
          },
        });
      }
      if (!this.map.getLayer("bv-vn-arch-small-dots")) {
        this.map.addLayer({
          id: "bv-vn-arch-small-dots",
          type: "circle",
          source: "vn-arch-small-pts",
          minzoom: 4.8,
          paint: {
            "circle-color": "#235A46",
            "circle-opacity": ["interpolate", ["linear"], ["zoom"], 4.8, 0.3, 5.4, 0.92, 8.5, 0.72],
            "circle-radius": ["interpolate", ["linear"], ["zoom"], 4.8, 2.0, 6.5, 2.4, 9.5, 2.8],
            "circle-stroke-color": "#FFFDF8",
            "circle-stroke-width": 0.75,
          },
        });
      }
      if (!this.map.getLayer("bv-vn-arch-lbl-short")) {
        this.map.addLayer({
          id: "bv-vn-arch-lbl-short",
          type: "symbol",
          source: "vn-arch-labels",
          minzoom: 1.4,
          maxzoom: 3.3,
          layout: {
            "text-field": ["get", "shortTitle"],
            "text-font": ["Noto Sans Bold"],
            "text-size": ["interpolate", ["linear"], ["zoom"], 1.6, 10, 3.3, 11.2],
            "text-offset": ["literal", [0, 0]],
            "text-anchor": ["get", "anchor"],
            "text-allow-overlap": true,
          },
          paint: {
            "text-color": "#1E4B3A",
            "text-halo-color": "rgba(255, 253, 248, 0.96)",
            "text-halo-width": 2.1,
          },
        });
      }
      if (!this.map.getLayer("bv-vn-arch-lbl-full")) {
        this.map.addLayer({
          id: "bv-vn-arch-lbl-full",
          type: "symbol",
          source: "vn-arch-labels",
          minzoom: 3.3,
          layout: {
            "text-field": ["get", "fullTitle"],
            "text-font": ["Noto Sans Bold"],
            "text-size": ["interpolate", ["linear"], ["zoom"], 3.3, 11.5, 7.0, 13.5],
            "text-offset": ["literal", [0, 0]],
            "text-anchor": ["get", "anchor"],
            "text-allow-overlap": true,
          },
          paint: {
            "text-color": "#1E4B3A",
            "text-halo-color": "rgba(255, 253, 248, 0.96)",
            "text-halo-width": 2.1,
          },
        });
      }
      if (!this.map.getLayer("bv-vn-arch-island-lbl")) {
        this.map.addLayer({
          id: "bv-vn-arch-island-lbl",
          type: "symbol",
          source: "vn-arch-islands",
          minzoom: 6.2,
          layout: {
            "text-field": ["get", "title"],
            "text-font": ["Noto Sans Regular"],
            "text-size": ["interpolate", ["linear"], ["zoom"], 6.2, 9.5, 9.0, 11.5],
            "text-offset": [0, 0.65],
            "text-anchor": "top",
            "text-optional": true,
          },
          paint: {
            "text-color": "#1E4B3A",
            "text-halo-color": "rgba(255, 253, 248, 0.92)",
            "text-halo-width": 1.5,
          },
        });
      }
    }

    ensureLightsLayers() {
      if (!this.styleReady) return;
      if (!this.map.getSource("community-lights")) {
        this.map.addSource("community-lights", {
          type: "geojson",
          data: { type: "FeatureCollection", features: [] },
        });
      }
      if (!this.map.getLayer("bv-lights-recent")) {
        this.map.addLayer({
          id: "bv-lights-recent",
          type: "circle",
          source: "community-lights",
          paint: {
            "circle-color": ["case", ["==", ["get", "isLive"], 1], "#FFAE22", "#D98A2B"],
            "circle-opacity": ["case", ["==", ["get", "isLive"], 1], 0.42, 0.34],
            "circle-blur": 0.72,
            "circle-radius": [
              "interpolate",
              ["linear"],
              ["zoom"],
              1,
              ["case", ["==", ["get", "isLive"], 1], 14, 8],
              8,
              ["case", ["==", ["get", "isLive"], 1], 22, 12],
              16,
              28,
            ],
          },
        });
      }
      if (!this.map.getLayer("bv-lights-pulse")) {
        this.map.addLayer({
          id: "bv-lights-pulse",
          type: "circle",
          source: "community-lights",
          filter: ["==", ["get", "isLive"], 1],
          paint: {
            "circle-color": "rgba(255, 167, 38, 0)",
            "circle-stroke-color": "#FF9800",
            "circle-stroke-width": 1.8,
            "circle-radius": 10,
            "circle-stroke-opacity": 0.7,
          },
        });
      }
      if (!this.map.getLayer("bv-lights-core")) {
        this.map.addLayer({
          id: "bv-lights-core",
          type: "circle",
          source: "community-lights",
          paint: {
            "circle-color": [
              "case",
              ["==", ["get", "isMine"], 1],
              "#FFD54F",
              ["==", ["get", "isLive"], 1],
              "#FFA726",
              "#D98A2B",
            ],
            "circle-stroke-color": ["case", ["==", ["get", "isMine"], 1], "#A62B2B", "#7D4806"],
            "circle-stroke-width": ["case", ["==", ["get", "isLive"], 1], 1.8, 1],
            "circle-radius": [
              "interpolate",
              ["linear"],
              ["zoom"],
              1,
              ["case", ["==", ["get", "isMine"], 1], 6, ["==", ["get", "isLive"], 1], 4.8, 3.2],
              10,
              ["case", ["==", ["get", "isMine"], 1], 9, ["==", ["get", "isLive"], 1], 7.5, 4.8],
            ],
          },
        });
      }
      if (!this.map.getLayer("bv-lights-label")) {
        this.map.addLayer({
          id: "bv-lights-label",
          type: "symbol",
          source: "community-lights",
          filter: ["==", ["get", "isLive"], 1],
          layout: {
            "text-field": ["get", "labelDisplay"],
            "text-font": ["Noto Sans Bold"],
            "text-size": ["interpolate", ["linear"], ["zoom"], 1, 11, 12, 13],
            "text-offset": [0, 1.35],
            "text-anchor": "top",
            "text-optional": true,
          },
          paint: {
            "text-color": "#2E231D",
            "text-halo-color": "#FFFDF8",
            "text-halo-width": 1.8,
          },
        });
      }

      const handleClick = (e) => {
        if (!e.features || !e.features.length) return;
        const props = e.features[0].properties;
        const coords = e.features[0].geometry.coordinates;
        this.selectedLight = {
          regionId: props.regionId,
          countryCode: props.countryCode,
          labelVi: props.labelVi,
          labelIt: props.labelIt,
          labelEn: props.labelEn,
          lat: Number(coords[1]),
          lng: Number(coords[0]),
          onlineCount: Number(props.onlineCount || 0),
          activityCount: Number(props.activityCount || 0),
        };
        this.renderInspector();
      };
      for (const layerId of ["bv-lights-core", "bv-lights-recent"]) {
        this.map.on("click", layerId, handleClick);
        this.map.on("mouseenter", layerId, () => {
          this.map.getCanvas().style.cursor = "pointer";
        });
        this.map.on("mouseleave", layerId, () => {
          this.map.getCanvas().style.cursor = "";
        });
      }
    }

    syncLightsSource() {
      if (!this.styleReady || !this.map.getSource("community-lights")) return;
      const mergedMap = new Map();
      for (const r of this.recentLights) {
        mergedMap.set(r.regionId, { ...r, onlineCount: 0 });
      }
      for (const l of this.liveLights) {
        const prev = mergedMap.get(l.regionId) || {};
        mergedMap.set(l.regionId, { ...prev, ...l });
      }
      if (state.profile && state.profile.regionId) {
        const rid = state.profile.regionId;
        if (!mergedMap.has(rid)) {
          mergedMap.set(rid, {
            regionId: rid,
            countryCode: state.profile.countryCode,
            labelVi: state.profile.regionLabel.vi,
            labelIt: state.profile.regionLabel.it,
            labelEn: state.profile.regionLabel.en,
            lat: state.profile.lat,
            lng: state.profile.lng,
            onlineCount: 1,
            activityCount: 1,
          });
        }
      }

      const lang = getLang();
      const features = [];
      for (const item of mergedMap.values()) {
        if (typeof item.lat !== "number" || typeof item.lng !== "number") continue;
        const isLive = Number(item.onlineCount || 0) > 0 ? 1 : 0;
        const isMine = state.profile && state.profile.regionId === item.regionId ? 1 : 0;
        const shortName = (item[`label${lang[0].toUpperCase()}${lang.slice(1)}`] || item.labelVi || item.regionId).split(" (")[0];
        const labelDisplay = item.onlineCount > 1 ? `${shortName} (${item.onlineCount})` : shortName;
        features.push({
          type: "Feature",
          properties: {
            regionId: item.regionId,
            countryCode: item.countryCode || "GL",
            labelVi: item.labelVi || item.regionId,
            labelIt: item.labelIt || item.regionId,
            labelEn: item.labelEn || item.regionId,
            labelDisplay,
            onlineCount: Number(item.onlineCount || 0),
            activityCount: Number(item.activityCount || item.onlineCount || 0),
            isLive,
            isMine,
          },
          geometry: { type: "Point", coordinates: [item.lng, item.lat] },
        });
      }
      this.map.getSource("community-lights").setData({ type: "FeatureCollection", features });
    }

    setLights(liveLights, recentLights) {
      this.liveLights = Array.isArray(liveLights) ? liveLights : [];
      this.recentLights = Array.isArray(recentLights) ? recentLights : [];
      this.syncLightsSource();
    }

    pulseBeacon() {
      this.syncLightsSource();
    }

    flyTo(lat, lng, targetZoom = 5.0, pitch = 0) {
      this.flying = true;
      this.map.flyTo({
        center: [lng, lat],
        zoom: targetZoom,
        pitch,
        duration: 1050,
        essential: true,
      });
    }

    zoomIn() {
      this.map.zoomIn({ duration: 300 });
    }

    zoomOut() {
      this.map.zoomOut({ duration: 300 });
    }

    setAutoSpin(on) {
      this.autoSpin = Boolean(on);
      this.lastSpinTs = 0;
    }

    setSpinSpeed(pct) {
      const clamped = Math.max(0, Math.min(100, Math.round(Number(pct) || 0)));
      this.spinSpeedPct = clamped;
      this.autoSpin = clamped > 0;
      this.lastSpinTs = 0;
    }

    getZoom() {
      return this.map.getZoom();
    }

    resize() {
      try {
        this.map.resize();
      } catch {
        // ignore
      }
    }

    updateLanguage(lang) {
      this.applyMapLanguage(lang);
      this.ensureVietnamOverlay();
      this.syncLightsSource();
      this.updateZoomBadge();
      if (this.selectedLight) this.renderInspector();
    }

    updateZoomBadge() {
      if (!this.badgeEl) return;
      const z = this.map.getZoom();
      const s = T().zoomStages;
      let stageKey = "globe";
      if (z >= 13) stageKey = "street";
      else if (z >= 8) stageKey = "city";
      else if (z >= 3.5) stageKey = "region";
      this.badgeEl.innerHTML = `${ico(ZOOM_STAGE_ICONS[stageKey], 13)} <span>${esc(s[stageKey])} · z${z.toFixed(1)}</span>`;
    }

    renderInspector() {
      const l = this.selectedLight;
      if (!l) {
        this.inspectorEl.classList.add("hidden");
        return;
      }
      const lang = getLang();
      const t = T();
      const name = l[`label${lang[0].toUpperCase()}${lang.slice(1)}`] || l.labelVi || l.regionId;
      this.inspectorEl.innerHTML = `
        <div>
          <strong class="inspector-title-row">${flagHtml(l.countryCode)} <span>${esc(name)}</span></strong>
          <div style="color:#6B5749;font-size:11px;">${esc(t.inspectorSub(l.onlineCount || 0, l.activityCount || l.onlineCount || 0))}</div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <button type="button" class="globe-btn" id="btn-globe-zoom-city">${ico("search", 13)} ${esc(t.zoomIntoCity)}</button>
          <button type="button" class="globe-btn active" id="btn-globe-filter-region">${esc(t.filterBtn)}</button>
        </div>
      `;
      this.inspectorEl.classList.remove("hidden");
      document.getElementById("btn-globe-zoom-city").addEventListener("click", () => {
        this.flyTo(l.lat, l.lng, 13.0, 30);
      });
      const fBtn = document.getElementById("btn-globe-filter-region");
      if (fBtn && this.callbacks.onSelectRegion) {
        fBtn.addEventListener("click", () => this.callbacks.onSelectRegion(l));
      }
    }

    startLoops() {
      const spinStep = (now) => {
        this.spinRaf = requestAnimationFrame(spinStep);
        const dt = this.lastSpinTs ? Math.min(0.05, Math.max(0, (now - this.lastSpinTs) / 1000)) : 0.016;
        this.lastSpinTs = now;
        const stageEl = document.getElementById("community-stage");
        if (!stageEl || stageEl.classList.contains("hidden")) return;

        if (this.styleReady && this.map.getLayer("bv-lights-pulse") && this.liveLights.length > 0) {
          const p = (performance.now() % 1800) / 1800;
          try {
            this.map.setPaintProperty("bv-lights-pulse", "circle-radius", 6 + p * 18);
            this.map.setPaintProperty("bv-lights-pulse", "circle-stroke-opacity", Number(((1 - p) * 0.72).toFixed(2)));
          } catch {
            // ignore
          }
        }

        if (this.autoSpin && this.spinSpeedPct > 0 && !this.userInteracting && !this.flying && this.map.getZoom() < 4.2) {
          const degPerSec = (this.spinSpeedPct / 100) * 3.6;
          const c = this.map.getCenter();
          c.lng += degPerSec * dt;
          this.map.jumpTo({ center: [c.lng, c.lat] });
        }
      };
      this.spinRaf = requestAnimationFrame(spinStep);
    }
  }

  // ===== Vector 3D Orthographic Watercolor Globe Engine (2D Canvas Fallback) =====
  class GlobeCanvas {
    constructor(canvas, inspectorEl, callbacks) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.inspectorEl = inspectorEl;
      this.callbacks = callbacks;

      this.rot = [-137.5, -36.2, 0]; // Focus Japan first
      this.zoom = 1.05;
      this.spinSpeedPct = loadSavedSpinSpeed();
      this.autoSpin = this.spinSpeedPct > 0;
      this.lastTickTs = 0;
      this.dragging = false;
      this.lastPt = null;
      this.flyAnim = null;
      this.hoveredLight = null;
      this.selectedLight = null;
      this.flares = new Map();
      this.liveLights = [];
      this.recentLights = [];
      this.screenPoints = [];
      this.raf = null;

      this.proj = window.d3.geoOrthographic().clipAngle(90).precision(0.4);
      this.pathGen = window.d3.geoPath(this.proj, this.ctx);
      this.graticule = window.d3.geoGraticule10();

      this.bindEvents();
      this.resize();
      this.startLoop();
    }

    setLights(liveLights, recentLights) {
      this.liveLights = Array.isArray(liveLights) ? liveLights : [];
      this.recentLights = Array.isArray(recentLights) ? recentLights : [];
    }

    pulseBeacon(regionId) {
      this.flares.set(regionId, performance.now());
    }

    flyTo(lat, lng, targetZoom = null) {
      const targetRot = [-lng, -Math.max(-68, Math.min(68, lat)), 0];
      const startRot = [...this.rot];
      let dLon = ((targetRot[0] - startRot[0] + 540) % 360) - 180;
      const dLat = targetRot[1] - startRot[1];
      const startZ = this.zoom;
      const mapped = targetZoom && targetZoom > 3 ? Math.min(2.2, 1.0 + (targetZoom - 1) * 0.1) : targetZoom;
      const endZ = mapped || Math.max(this.zoom, 1.25);
      this.flyAnim = {
        start: performance.now(),
        duration: 850,
        startRot,
        dLon,
        dLat,
        startZ,
        endZ,
      };
    }

    zoomIn() {
      this.zoom = Math.min(2.4, this.zoom * 1.18);
    }

    zoomOut() {
      this.zoom = Math.max(0.88, this.zoom * 0.85);
    }

    setAutoSpin(on) {
      this.autoSpin = Boolean(on);
      this.lastTickTs = 0;
    }

    setSpinSpeed(pct) {
      const clamped = Math.max(0, Math.min(100, Math.round(Number(pct) || 0)));
      this.spinSpeedPct = clamped;
      this.autoSpin = clamped > 0;
      this.lastTickTs = 0;
    }

    getZoom() {
      return this.zoom;
    }

    updateLanguage() {
      if (this.selectedLight) this.renderInspector();
    }

    resize() {
      const rect = this.canvas.parentElement.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(240, Math.round(rect.width));
      const h = Math.max(240, Math.round(rect.height));
      if (this.canvas.width !== w * dpr || this.canvas.height !== h * dpr) {
        this.canvas.width = w * dpr;
        this.canvas.height = h * dpr;
      }
      this.w = w;
      this.h = h;
      this.dpr = dpr;
    }

    bindEvents() {
      const canvas = this.canvas;
      let dragDist = 0;

      canvas.addEventListener("pointerdown", (e) => {
        this.dragging = true;
        this.flyAnim = null;
        this.lastPt = [e.clientX, e.clientY];
        dragDist = 0;
        try {
          canvas.setPointerCapture(e.pointerId);
        } catch {
          // ignore
        }
      });

      window.addEventListener("pointermove", (e) => {
        if (this.dragging && this.lastPt) {
          const dx = e.clientX - this.lastPt[0];
          const dy = e.clientY - this.lastPt[1];
          dragDist += Math.hypot(dx, dy);
          this.lastPt = [e.clientX, e.clientY];
          const sens = 0.28 / this.zoom;
          this.rot[0] += dx * sens;
          this.rot[1] = Math.max(-75, Math.min(75, this.rot[1] - dy * sens));
          return;
        }
        if (e.target === canvas) {
          const rect = canvas.getBoundingClientRect();
          const mx = e.clientX - rect.left;
          const my = e.clientY - rect.top;
          this.hoveredLight = this.findNearestLight(mx, my);
          canvas.style.cursor = this.hoveredLight ? "pointer" : "grab";
        }
      });

      window.addEventListener("pointerup", (e) => {
        if (!this.dragging) return;
        this.dragging = false;
        if (dragDist < 6) {
          const rect = canvas.getBoundingClientRect();
          const mx = e.clientX - rect.left;
          const my = e.clientY - rect.top;
          const hit = this.findNearestLight(mx, my);
          this.selectedLight = hit || null;
          this.renderInspector();
        }
      });

      canvas.addEventListener(
        "wheel",
        (e) => {
          e.preventDefault();
          const factor = e.deltaY < 0 ? 1.08 : 0.92;
          this.zoom = Math.max(0.88, Math.min(2.4, this.zoom * factor));
        },
        { passive: false }
      );
    }

    findNearestLight(mx, my) {
      let best = null;
      let bestDist = 18;
      for (const pt of this.screenPoints) {
        const d = Math.hypot(pt.x - mx, pt.y - my);
        if (d < bestDist) {
          bestDist = d;
          best = pt.light;
        }
      }
      return best;
    }

    renderInspector() {
      const l = this.selectedLight;
      if (!l) {
        this.inspectorEl.classList.add("hidden");
        return;
      }
      const lang = getLang();
      const t = T();
      const name = l[`label${lang[0].toUpperCase()}${lang.slice(1)}`] || l.labelVi || l.regionId;
      this.inspectorEl.innerHTML = `
        <div>
          <strong class="inspector-title-row">${flagHtml(l.countryCode)} <span>${esc(name)}</span></strong>
          <div style="color:#6B5749;font-size:11px;">${esc(t.inspectorSub(l.onlineCount || 0, l.activityCount || l.onlineCount || 0))}</div>
        </div>
        <button type="button" class="globe-btn active" id="btn-globe-filter-region">${esc(t.filterBtn)}</button>
      `;
      this.inspectorEl.classList.remove("hidden");
      const fBtn = document.getElementById("btn-globe-filter-region");
      if (fBtn && this.callbacks.onSelectRegion) {
        fBtn.addEventListener("click", () => this.callbacks.onSelectRegion(l));
      }
    }

    startLoop() {
      const tick = (now) => {
        this.raf = requestAnimationFrame(tick);
        const dt = this.lastTickTs ? Math.min(0.05, Math.max(0, (now - this.lastTickTs) / 1000)) : 0.016;
        this.lastTickTs = now;
        const stageEl = document.getElementById("community-stage");
        if (!stageEl || stageEl.classList.contains("hidden")) return;

        if (this.flyAnim) {
          const t = Math.min(1, (now - this.flyAnim.start) / this.flyAnim.duration);
          const ease = 1 - Math.pow(1 - t, 3);
          this.rot[0] = this.flyAnim.startRot[0] + this.flyAnim.dLon * ease;
          this.rot[1] = this.flyAnim.startRot[1] + this.flyAnim.dLat * ease;
          this.zoom = this.flyAnim.startZ + (this.flyAnim.endZ - this.flyAnim.startZ) * ease;
          if (t >= 1) this.flyAnim = null;
        } else if (this.autoSpin && this.spinSpeedPct > 0 && !this.dragging && !this.hoveredLight) {
          const degPerSec = (this.spinSpeedPct / 100) * 3.6;
          this.rot[0] = (this.rot[0] - degPerSec * dt) % 360;
        }

        this.draw(now);
      };
      this.raf = requestAnimationFrame(tick);
    }

    draw(now) {
      this.resize();
      const ctx = this.ctx;
      const w = this.w;
      const h = this.h;
      const dpr = this.dpr;
      const R = Math.min(w, h) * 0.44 * this.zoom;

      ctx.save();
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);

      this.proj.translate([w / 2, h / 2]).scale(R).rotate(this.rot);

      // Sphere Ocean
      ctx.beginPath();
      this.pathGen({ type: "Sphere" });
      const oceanGrad = ctx.createRadialGradient(w * 0.42, h * 0.38, R * 0.12, w / 2, h / 2, R);
      oceanGrad.addColorStop(0, "#EAF4F7");
      oceanGrad.addColorStop(0.65, "#CFE2EA");
      oceanGrad.addColorStop(1, "#B0C8D4");
      ctx.fillStyle = oceanGrad;
      ctx.fill();
      ctx.lineWidth = 1.2;
      ctx.strokeStyle = "#8D7963";
      ctx.stroke();

      // Graticule
      ctx.beginPath();
      this.pathGen(this.graticule);
      ctx.lineWidth = 0.45;
      ctx.strokeStyle = "rgba(110, 92, 72, 0.22)";
      ctx.stroke();

      // Collect active country ISO numeric codes for soft glow highlight
      const activeCountries = new Set();
      for (const l of this.recentLights) activeCountries.add(l.countryCode);
      for (const l of this.liveLights) activeCountries.add(l.countryCode);

      const isoMap = { VN: "704", JP: "392", US: "840", CA: "124", AU: "036", KR: "410", TW: "158", SG: "702", FR: "250", DE: "276", GB: "826" };
      const activeIsoSet = new Set(Array.from(activeCountries).map((c) => isoMap[c]).filter(Boolean));

      // World Countries
      if (state.worldFeatures) {
        for (const feat of state.worldFeatures.features) {
          const fid = String(feat.id || "").padStart(3, "0");
          ctx.beginPath();
          this.pathGen(feat);
          if (fid === "704") {
            ctx.fillStyle = "#D4E5D2"; // Vietnam base
            ctx.strokeStyle = "#2F6D56";
            ctx.lineWidth = 1.0;
          } else if (fid === "392") {
            ctx.fillStyle = "#FBE9CC"; // Japan base
            ctx.strokeStyle = "#B87228";
            ctx.lineWidth = 0.9;
          } else if (activeIsoSet.has(fid)) {
            ctx.fillStyle = "#FAF0D3";
            ctx.strokeStyle = "#B99A6B";
            ctx.lineWidth = 0.7;
          } else {
            ctx.fillStyle = "#F2E9D6";
            ctx.strokeStyle = "#B7A68F";
            ctx.lineWidth = 0.55;
          }
          ctx.fill();
          ctx.stroke();
        }
      }

      // High-Detail Vietnam Mainland + Hoàng Sa & Trường Sa Archipelagos
      if (state.vnOverlay) {
        const mainland = state.vnOverlay.features.find((f) => f.id === "VN-MAINLAND");
        if (mainland) {
          ctx.beginPath();
          this.pathGen(mainland);
          ctx.fillStyle = "rgba(47, 109, 86, 0.28)";
          ctx.fill();
          ctx.strokeStyle = "#235A46";
          ctx.lineWidth = 1.15;
          ctx.stroke();
        }

        const t = T();
        const drawArch = (featId, labelText) => {
          const feat = state.vnOverlay.features.find((f) => f.id === featId);
          if (!feat) return;
          const pts = feat.geometry.coordinates || [];
          let sumX = 0;
          let sumY = 0;
          let visCount = 0;
          const dotR = Math.max(0.95, 0.95 * Math.min(1.4, this.zoom));
          for (const coord of pts) {
            if (window.d3.geoDistance(coord, [-this.rot[0], -this.rot[1]]) < Math.PI / 2 - 0.04) {
              const p = this.proj(coord);
              if (p) {
                sumX += p[0];
                sumY += p[1];
                visCount++;
                ctx.beginPath();
                ctx.arc(p[0], p[1], dotR, 0, Math.PI * 2);
                ctx.fillStyle = "#235A46";
                ctx.fill();
              }
            }
          }
          if (visCount > 0 && this.zoom >= 1.0) {
            const labelCoord = feat.properties && feat.properties.label_coord;
            const labelAnchor = (feat.properties && feat.properties.label_anchor) || "top";
            const lp = labelCoord ? this.proj(labelCoord) : null;
            const lx = lp ? lp[0] : sumX / visCount;
            const ly = lp ? lp[1] + (labelAnchor === "center" ? 3 : 8) : sumY / visCount + 10;
            ctx.save();
            ctx.textAlign = "center";
            ctx.font = `700 ${Math.round(9.5 * Math.min(1.2, this.zoom))}px sans-serif`;
            ctx.lineJoin = "round";
            ctx.lineWidth = 2.6;
            ctx.strokeStyle = "rgba(220, 236, 242, 0.92)";
            ctx.strokeText(labelText, lx, ly);
            ctx.fillStyle = "#1E4B3A";
            ctx.fillText(labelText, lx, ly);
            ctx.restore();
          }
        };
        drawArch("VN-HOANG-SA", t.archHoangSa);
        drawArch("VN-TRUONG-SA", t.archTruongSa);
      }

      // Merge 30-day glow and Live beacons
      const mergedMap = new Map();
      for (const r of this.recentLights) {
        mergedMap.set(r.regionId, { ...r, onlineCount: 0 });
      }
      for (const l of this.liveLights) {
        const prev = mergedMap.get(l.regionId) || {};
        mergedMap.set(l.regionId, { ...prev, ...l });
      }
      if (state.profile && state.profile.regionId) {
        const rid = state.profile.regionId;
        if (!mergedMap.has(rid)) {
          mergedMap.set(rid, {
            regionId: rid,
            countryCode: state.profile.countryCode,
            labelVi: state.profile.regionLabel.vi,
            labelIt: state.profile.regionLabel.it,
            labelEn: state.profile.regionLabel.en,
            lat: state.profile.lat,
            lng: state.profile.lng,
            onlineCount: 1,
            activityCount: 1,
          });
        }
      }

      const centerGeo = [-this.rot[0], -this.rot[1]];
      const screenPts = [];
      const pulsePhase = (now % 1800) / 1800;

      for (const item of mergedMap.values()) {
        if (typeof item.lat !== "number" || typeof item.lng !== "number") continue;
        const dist = window.d3.geoDistance([item.lng, item.lat], centerGeo);
        if (dist > Math.PI / 2 - 0.03) continue; // Behind horizon
        const pt = this.proj([item.lng, item.lat]);
        if (!pt) continue;

        screenPts.push({ x: pt[0], y: pt[1], light: item });
        const isLive = Number(item.onlineCount || 0) > 0;
        const isMine = state.profile && state.profile.regionId === item.regionId;

        // Soft 30-day glow halo
        const baseR = isLive ? 14 : 9;
        const halo = ctx.createRadialGradient(pt[0], pt[1], 1, pt[0], pt[1], baseR * 1.4);
        halo.addColorStop(0, isLive ? "rgba(255, 174, 34, 0.85)" : "rgba(217, 138, 43, 0.52)");
        halo.addColorStop(1, "rgba(255, 174, 34, 0)");
        ctx.beginPath();
        ctx.arc(pt[0], pt[1], baseR * 1.4, 0, Math.PI * 2);
        ctx.fillStyle = halo;
        ctx.fill();

        if (isLive) {
          // Animated pulsing wave
          const ringR = 5 + pulsePhase * 15;
          ctx.beginPath();
          ctx.arc(pt[0], pt[1], ringR, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(255, 152, 0, ${(1 - pulsePhase) * 0.72})`;
          ctx.lineWidth = 1.6;
          ctx.stroke();

          // Bright lantern core
          ctx.beginPath();
          ctx.arc(pt[0], pt[1], isMine ? 5.2 : 4.2, 0, Math.PI * 2);
          ctx.fillStyle = isMine ? "#FFD54F" : "#FFA726";
          ctx.fill();
          ctx.lineWidth = 1.3;
          ctx.strokeStyle = isMine ? "#A62B2B" : "#7D4806";
          ctx.stroke();

          if (item.onlineCount > 1 || this.zoom >= 1.15) {
            const lang = getLang();
            const shortName = (item[`label${lang[0].toUpperCase()}${lang.slice(1)}`] || item.labelVi || "").split(" (")[0];
            ctx.font = "700 10.5px sans-serif";
            ctx.fillStyle = "#2E231D";
            ctx.fillText(`${shortName}${item.onlineCount > 1 ? ` (${item.onlineCount})` : ""}`, pt[0] + 7, pt[1] + 3.5);
          }
        } else {
          ctx.beginPath();
          ctx.arc(pt[0], pt[1], 2.8, 0, Math.PI * 2);
          ctx.fillStyle = "#D98A2B";
          ctx.fill();
        }

        // Beacon flare on new message / passport light-up
        const flareStart = this.flares.get(item.regionId);
        if (flareStart) {
          const ft = (now - flareStart) / 1400;
          if (ft < 1) {
            ctx.beginPath();
            ctx.arc(pt[0], pt[1], 6 + ft * 28, 0, Math.PI * 2);
            ctx.strokeStyle = `rgba(255, 193, 7, ${1 - ft})`;
            ctx.lineWidth = 2.4;
            ctx.stroke();
          } else {
            this.flares.delete(item.regionId);
          }
        }
      }

      this.screenPoints = screenPts;
      ctx.restore();
    }
  }

  // ===== Renderers & UI Builders =====
  function renderShellSkeleton() {
    const host = document.getElementById("community-shell");
    if (!host || host.dataset.built === "1") return;
    host.dataset.built = "1";
    const t = T();

    host.innerHTML = `
      <div class="presence-ticker" id="comm-ticker">
        <div class="ticker-left">
          <div class="live-badge"><span class="live-dot"></span><span id="comm-online-count">${esc(t.onlineLbl(0))}</span></div>
          <div class="country-pills" id="comm-country-pills"></div>
        </div>
        <div class="ticker-right" id="comm-passport-slot"></div>
      </div>

      <div class="community-grid">
        <div class="globe-card" id="comm-globe-card">
          <div class="globe-header">
            <div>
              <h2 class="globe-title" id="comm-globe-title">${esc(t.globeTitle)}</h2>
              <div class="globe-sub" id="comm-globe-sub">${esc(t.globeSub)}</div>
            </div>
          </div>
          <div class="globe-canvas-wrap">
            <div id="comm-globe-map" class="globe-map-host"></div>
            <canvas id="comm-globe-canvas" class="hidden" aria-label="Global Culinary Community Map"></canvas>
            <div class="zoom-level-badge" id="comm-zoom-badge"></div>
            <div class="globe-inspector hidden" id="comm-globe-inspector"></div>
          </div>
          <div class="globe-controls">
            <div class="globe-jump-group">
              <button type="button" class="globe-btn active" id="btn-jump-it">${flagHtml("FR", 15)} <span>${esc(t.jumpFr)}</span></button>
              <button type="button" class="globe-btn" id="btn-jump-vn">${flagHtml("VN", 15)} <span>${esc(t.jumpVn)}</span></button>
              <button type="button" class="globe-btn" id="btn-jump-global">${ico("globe", 13)} <span>${esc(t.jumpGlobal)}</span></button>
            </div>
            <div class="globe-jump-group">
              <button type="button" class="globe-btn" id="btn-globe-zoom-in" title="Zoom In">+</button>
              <button type="button" class="globe-btn" id="btn-globe-zoom-out" title="Zoom Out">−</button>
              <button type="button" class="globe-btn" id="btn-globe-spin">${ico(state.spinSpeedPct > 0 ? "pause" : "play", 12)} <span>${esc(state.spinSpeedPct > 0 ? t.pauseSpin : t.playSpin)}</span></button>
              <button type="button" class="globe-btn" id="btn-globe-fullscreen">${ico("expand", 12)} <span>${esc(t.expandMap)}</span></button>
            </div>
          </div>
          <div class="globe-speed-control">
            <label class="globe-speed-lbl" for="rng-globe-speed">${ico("speed", 13)} <span id="lbl-globe-speed-title">${esc(t.spinSpeedLabel)}</span></label>
            <input type="range" class="globe-speed-slider" id="rng-globe-speed" min="0" max="100" step="5" value="${state.spinSpeedPct}" aria-label="${esc(t.spinSpeedLabel)}">
            <span class="globe-speed-val" id="lbl-globe-speed">${state.spinSpeedPct > 0 ? `${state.spinSpeedPct}%` : esc(t.spinOff)}</span>
          </div>
          <div class="globe-legend">
            <span class="legend-swatch"><span class="swatch-dot live"></span><span id="lbl-legend-live">${esc(t.legendLive)}</span></span>
            <span class="legend-swatch"><span class="swatch-dot recent"></span><span id="lbl-legend-recent">${esc(t.legendRecent)}</span></span>
          </div>
        </div>

        <div class="feed-column">
          <div id="comm-announcement-slot"></div>
          <div class="daily-prompt-card" id="comm-prompt-card"></div>

          <div class="chat-panel">
            <div class="channel-tabs" id="comm-channel-tabs"></div>
            <div class="region-filter-bar hidden" id="comm-region-filter-bar"></div>
            <div class="message-list" id="comm-message-list"></div>
            <div class="composer-box" id="comm-composer-box"></div>
          </div>
        </div>
      </div>

      <div class="community-footer-bar">
        <span id="comm-footer-note">${esc(t.footerNote)}</span>
        <button type="button" class="admin-entry-link" id="btn-open-admin-login">${esc(t.adminLink)}</button>
      </div>
    `;

    document.getElementById("btn-jump-vn").addEventListener("click", () => state.globe && state.globe.flyTo(14.5, 109.7, 3.65));
    document.getElementById("btn-jump-it").addEventListener("click", () => state.globe && state.globe.flyTo(42.5, 12.5, 4.7));
    document.getElementById("btn-jump-global").addEventListener("click", () => state.globe && state.globe.flyTo(26.0, 46.0, 1.65));
    document.getElementById("btn-globe-zoom-in").addEventListener("click", () => {
      if (state.globe && state.globe.zoomIn) state.globe.zoomIn();
    });
    document.getElementById("btn-globe-zoom-out").addEventListener("click", () => {
      if (state.globe && state.globe.zoomOut) state.globe.zoomOut();
    });
    document.getElementById("btn-globe-spin").addEventListener("click", () => {
      if (!state.globe) return;
      const isCurrentlySpinning = Boolean(state.globe.autoSpin && state.spinSpeedPct > 0);
      if (isCurrentlySpinning) {
        state.globe.setAutoSpin(false);
      } else {
        if (state.spinSpeedPct <= 0) {
          state.spinSpeedPct = state.lastNonZeroSpeedPct || 25;
          try {
            localStorage.setItem(SPEED_STORAGE_KEY, String(state.spinSpeedPct));
          } catch {}
        }
        if (state.globe.setSpinSpeed) state.globe.setSpinSpeed(state.spinSpeedPct);
        else state.globe.setAutoSpin(true);
      }
      syncGlobeControlsUI();
    });
    const speedSlider = document.getElementById("rng-globe-speed");
    if (speedSlider) {
      speedSlider.addEventListener("input", () => {
        const pct = Math.max(0, Math.min(100, Math.round(Number(speedSlider.value) || 0)));
        state.spinSpeedPct = pct;
        if (pct > 0) state.lastNonZeroSpeedPct = pct;
        try {
          localStorage.setItem(SPEED_STORAGE_KEY, String(pct));
        } catch {}
        if (state.globe && state.globe.setSpinSpeed) {
          state.globe.setSpinSpeed(pct);
        } else if (state.globe) {
          state.globe.setAutoSpin(pct > 0);
        }
        syncGlobeControlsUI();
      });
    }
    document.getElementById("btn-globe-fullscreen").addEventListener("click", () => {
      const card = document.getElementById("comm-globe-card");
      if (!card) return;
      card.classList.toggle("is-fullscreen");
      syncGlobeControlsUI();
      if (state.globe && state.globe.resize) {
        state.globe.resize();
        setTimeout(() => state.globe && state.globe.resize(), 120);
      }
    });
    document.getElementById("btn-open-admin-login").addEventListener("click", openAdminFlow);

    renderModalsContainer();
  }

  function renderModalsContainer() {
    if (document.getElementById("bv-comm-modals")) return;
    const div = document.createElement("div");
    div.id = "bv-comm-modals";
    div.innerHTML = `
      <div class="bv-modal-backdrop hidden" id="bv-passport-modal">
        <div class="bv-modal-card" id="bv-passport-card"></div>
      </div>
      <div class="bv-modal-backdrop hidden" id="bv-admin-login-modal">
        <div class="bv-modal-card" id="bv-admin-login-card" style="max-width:410px;"></div>
      </div>
      <div class="bv-drawer-backdrop hidden" id="bv-admin-drawer">
        <div class="bv-drawer-panel" style="max-width:560px;" id="bv-admin-panel"></div>
      </div>
    `;
    document.body.appendChild(div);

    ["bv-passport-modal", "bv-admin-login-modal"].forEach((id) => {
      const el = document.getElementById(id);
      el.addEventListener("click", (e) => {
        if (e.target === el) el.classList.add("hidden");
      });
    });
    const admDrawer = document.getElementById("bv-admin-drawer");
    admDrawer.addEventListener("click", (e) => {
      if (e.target === admDrawer) closeDrawer("bv-admin-drawer");
    });

    if (!window._bvEscBound) {
      window._bvEscBound = true;
      window.addEventListener("keydown", (e) => {
        if (e.key !== "Escape") return;
        const card = document.getElementById("comm-globe-card");
        if (card && card.classList.contains("is-fullscreen")) {
          card.classList.remove("is-fullscreen");
          syncGlobeControlsUI();
          if (state.globe && state.globe.resize) state.globe.resize();
        }
        const sidebar = document.getElementById("bv-dish-sidebar");
        if (sidebar && !sidebar.classList.contains("hidden")) {
          closeDishSidebar();
        }
      });
    }
  }

  function closeDishSidebar() {
    const el = document.getElementById("bv-dish-sidebar");
    if (el) el.classList.add("hidden");
    document.body.classList.remove("dish-sidebar-open");
    state.drawerRecipeId = null;
    const app = getApp();
    if (app && app.refreshLayout) {
      app.refreshLayout();
      requestAnimationFrame(() => app.refreshLayout());
    }
  }

  function closeDrawer(id) {
    if (id === "bv-dish-drawer" || id === "bv-dish-sidebar") {
      closeDishSidebar();
      return;
    }
    const el = document.getElementById(id);
    if (el) el.classList.add("hidden");
  }

  function renderTicker() {
    const cntEl = document.getElementById("comm-online-count");
    const pillsEl = document.getElementById("comm-country-pills");
    const slotEl = document.getElementById("comm-passport-slot");
    if (!cntEl || !pillsEl || !slotEl) return;

    const t = T();
    const lang = getLang();
    cntEl.textContent = t.onlineLbl(state.presence.totalOnline || 0);

    const countries = state.presence.countries || [];
    pillsEl.innerHTML = countries
      .map((c) => {
        const label = c[lang] || c.vi || c.code;
        return `<button type="button" class="country-pill" data-fly-lat="${c.lat}" data-fly-lng="${c.lng}">
          ${flagHtml(c.code, 15)}<span>${esc(label)}</span><strong>${c.onlineCount}</strong>
        </button>`;
      })
      .join("");

    pillsEl.querySelectorAll("[data-fly-lat]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (state.globe) {
          state.globe.flyTo(Number(btn.dataset.flyLat), Number(btn.dataset.flyLng), 4.8);
        }
      });
    });

    if (state.profile) {
      const av = AVATAR_MAP.get(state.profile.avatarId) || AVATARS[0];
      const regName = (state.profile.regionLabel && (state.profile.regionLabel[lang] || state.profile.regionLabel.vi)) || state.profile.regionId;
      slotEl.innerHTML = `
        <div class="passport-pill">
          <img src="${esc(av.img)}" alt="${esc(state.profile.displayName)}">
          <div class="passport-meta">
            <span class="passport-name">${esc(state.profile.displayName)}</span>
            <span class="passport-loc">${ico("pin", 12)} ${esc(regName)}</span>
          </div>
          <button type="button" class="pill-mini-btn" id="btn-edit-passport">${esc(t.editBtn)}</button>
          <button type="button" class="pill-mini-btn danger" id="btn-logout-passport">${esc(t.logoutBtn)}</button>
        </div>
      `;
      document.getElementById("btn-edit-passport").addEventListener("click", () => openPassportModal("edit"));
      document.getElementById("btn-logout-passport").addEventListener("click", handleLogout);
    } else {
      slotEl.innerHTML = `<button type="button" class="btn-primary-gold" id="btn-join-passport">${esc(t.joinBtn)}</button>`;
      document.getElementById("btn-join-passport").addEventListener("click", () => openPassportModal("create"));
    }
  }

  function syncGlobeControlsUI() {
    const t = T();
    const card = document.getElementById("comm-globe-card");
    const expanded = Boolean(card && card.classList.contains("is-fullscreen"));
    const isSpinning = state.globe ? Boolean(state.globe.autoSpin && state.spinSpeedPct > 0) : state.spinSpeedPct > 0;

    const btnVn = document.getElementById("btn-jump-vn");
    if (btnVn) btnVn.innerHTML = `${flagHtml("VN", 15)} <span>${esc(t.jumpVn)}</span>`;
    const btnIt = document.getElementById("btn-jump-it");
    if (btnIt) btnIt.innerHTML = `${flagHtml("FR", 15)} <span>${esc(t.jumpFr)}</span>`;
    const btnGl = document.getElementById("btn-jump-global");
    if (btnGl) btnGl.innerHTML = `${ico("globe", 13)} <span>${esc(t.jumpGlobal)}</span>`;

    const btnSpin = document.getElementById("btn-globe-spin");
    if (btnSpin) btnSpin.innerHTML = `${ico(isSpinning ? "pause" : "play", 12)} <span>${esc(isSpinning ? t.pauseSpin : t.playSpin)}</span>`;

    const btnFull = document.getElementById("btn-globe-fullscreen");
    if (btnFull) btnFull.innerHTML = `${ico(expanded ? "close" : "expand", 12)} <span>${esc(expanded ? t.collapseMap : t.expandMap)}</span>`;

    const rng = document.getElementById("rng-globe-speed");
    if (rng) {
      rng.value = String(state.spinSpeedPct);
      rng.setAttribute("aria-label", t.spinSpeedLabel);
    }
    const lblTitle = document.getElementById("lbl-globe-speed-title");
    if (lblTitle) lblTitle.textContent = t.spinSpeedLabel;
    const lblVal = document.getElementById("lbl-globe-speed");
    if (lblVal) {
      if (state.spinSpeedPct <= 0) lblVal.textContent = t.spinOff;
      else if (!isSpinning) lblVal.textContent = `${state.spinSpeedPct}% (${t.spinOff})`;
      else lblVal.textContent = `${state.spinSpeedPct}%`;
    }
  }

  function renderStaticTexts() {
    const t = T();
    const map = [
      ["comm-globe-title", t.globeTitle],
      ["comm-globe-sub", t.globeSub],
      ["lbl-legend-live", t.legendLive],
      ["lbl-legend-recent", t.legendRecent],
      ["comm-footer-note", t.footerNote],
      ["btn-open-admin-login", t.adminLink],
    ];
    for (const [id, val] of map) {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    }
    syncGlobeControlsUI();
  }

  function renderAnnouncement() {
    const slot = document.getElementById("comm-announcement-slot");
    if (!slot) return;
    const ann = state.pinnedAnnouncement;
    if (!ann || !ann.originalText) {
      slot.innerHTML = "";
      return;
    }
    const lang = getLang();
    const text = (ann.translations && ann.translations[lang]) || ann.originalText;
    slot.innerHTML = `
      <div class="announcement-banner">
        <div class="ann-inner">${ico("megaphone", 15)} <span>${esc(text)}</span></div>
      </div>
    `;
  }

  function renderPrompt() {
    const card = document.getElementById("comm-prompt-card");
    if (!card) return;
    const t = T();
    const lang = getLang();
    const p = state.dailyPrompt || {
      vi: "Hôm nay bếp nhà bạn đang thơm mùi món gì?",
      ja: "Cosa bolle oggi nella tua cucina italiana?",
      en: "What aroma is drifting from your kitchen today?",
    };
    const qText = p[lang] || p.vi;
    card.innerHTML = `
      <div>
        <div class="prompt-kicker">${esc(t.promptKicker)}</div>
        <div class="prompt-text">“${esc(qText)}”</div>
      </div>
      <button type="button" class="btn-secondary-cream" id="btn-reply-prompt">${esc(t.promptReply)}</button>
    `;
    document.getElementById("btn-reply-prompt").addEventListener("click", () => {
      if (!state.profile) {
        openPassportModal("create");
        return;
      }
      const ta = document.getElementById("comm-composer-text");
      if (ta) {
        ta.focus();
        if (!ta.value.trim()) ta.value = "";
      }
    });
  }

  function renderChannelTabs() {
    const el = document.getElementById("comm-channel-tabs");
    if (!el) return;
    const t = T();
    el.innerHTML = t.channels
      .map((ch) => {
        const cnt = state.channelCounts[ch.id] || 0;
        return `<button type="button" class="channel-tab ${state.activeChannel === ch.id ? "active" : ""}" data-ch="${ch.id}">
          ${ico(ch.iconName, 14)}<span>${esc(ch.label)}</span>
          <span class="channel-count">(${cnt})</span>
        </button>`;
      })
      .join("");

    el.querySelectorAll("[data-ch]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeChannel = btn.dataset.ch;
        renderChannelTabs();
        loadMessages(state.activeChannel, state.filterRegionId);
      });
    });

    const fbar = document.getElementById("comm-region-filter-bar");
    if (fbar) {
      if (state.filterRegionId) {
        const loc = state.locationMap.get(state.filterRegionId);
        const lang = getLang();
        const label = loc ? loc[lang] || loc.vi : state.filterRegionId;
        fbar.innerHTML = `
          <span class="fbar-lbl">${ico("pin", 13)} ${esc(t.filterRegionLbl(label))}</span>
          <button type="button" class="pill-mini-btn" id="btn-clear-reg-filter">${esc(t.clearFilter)}</button>
        `;
        fbar.classList.remove("hidden");
        document.getElementById("btn-clear-reg-filter").addEventListener("click", () => {
          state.filterRegionId = "";
          loadMessages(state.activeChannel, "");
        });
      } else {
        fbar.classList.add("hidden");
      }
    }
  }

  function getRecipeTitle(recipeId) {
    const app = getApp();
    if (!app || !recipeId) return recipeId || "";
    const rec = app.getAllRecipes().find((r) => r.id === recipeId);
    const lang = getLang();
    return rec ? rec.title[lang] || rec.title.vi : recipeId;
  }

  async function requestMissingTranslation(msg) {
    const targetLang = getLang();
    if (!msg || msg.sourceLang === targetLang || (msg.translations && msg.translations[targetLang])) return;
    const key = `${msg.id}:${targetLang}`;
    if (state.translatingIds.has(key)) return;
    state.translatingIds.add(key);
    try {
      const res = await apiFetch(`/api/messages/${encodeURIComponent(msg.id)}/translate`, {
        method: "POST",
        body: JSON.stringify({ targetLang }),
      });
      if (res.translations) {
        msg.translations = { ...msg.translations, ...res.translations };
      }
    } catch {
      // Optional Chrome Built-in NMT fallback if user's desktop Chrome supports window.Translator
      try {
        if (window.Translator && typeof window.Translator.create === "function") {
          const translator = await window.Translator.create({
            sourceLanguage: msg.sourceLang || "vi",
            targetLanguage: targetLang,
          });
          const localOut = await translator.translate(msg.originalText);
          if (localOut) {
            msg.translations = { ...msg.translations, [targetLang]: localOut };
          }
        }
      } catch {
        // Leave original text gracefully
      }
    } finally {
      state.translatingIds.delete(key);
      renderFeed(false);
      if (state.drawerRecipeId) renderDrawerBody();
    }
  }

  function renderMessageCardHtml(m) {
    const t = T();
    const lang = getLang();
    const av = AVATAR_MAP.get(m.authorAvatar) || AVATARS[0];
    const regName = (m.regionLabel && (m.regionLabel[lang] || m.regionLabel.vi)) || m.regionId;
    const locMeta = state.locationMap.get(m.regionId);
    const countryCode = m.countryCode || (locMeta && locMeta.countryCode) || "GL";
    const meta = m.authorMeta || {};
    const demoParts = [];
    if (meta.ageGroup && t.ageLabels[meta.ageGroup]) demoParts.push(t.ageLabels[meta.ageGroup]);
    if (meta.gender && t.genderLabels[meta.gender]) demoParts.push(t.genderLabels[meta.gender]);

    const badgesHtml = (meta.badges || [])
      .map((b) => {
        const bm = BADGE_META[b];
        if (!bm) return "";
        return `<span class="msg-badge" title="${esc(bm[lang] || bm.vi)}">${ico(bm.iconName, 13)}</span>`;
      })
      .join("");

    const translatedText = m.translations && m.translations[lang] ? m.translations[lang] : null;
    const isTranslated = Boolean(translatedText && m.sourceLang !== lang && translatedText !== m.originalText);
    const displayText = translatedText || m.originalText;
    const isOrigOpen = state.expandedOrigIds.has(m.id);

    const topicObj = t.topicOptions.find((x) => x.id === m.topicTag);
    const topicPill = m.topicTag && topicObj
      ? `<span class="msg-topic-pill">${topicObj.iconName ? ico(topicObj.iconName, 12) + " " : ""}${esc(topicObj.label)}</span>`
      : "";
    const dishPill = m.recipeId
      ? `<button type="button" class="msg-dish-link" data-jump-rec="${esc(m.recipeId)}">${ico("bowl", 13)} ${esc(getRecipeTitle(m.recipeId))}</button>`
      : "";

    const rCounts = (m.reactions && m.reactions.counts) || {};
    const myReacts = new Set((m.reactions && m.reactions.myReactions) || []);
    const reactDefs = [
      { id: "yummy", iconName: "heart-yummy" },
      { id: "fire", iconName: "flame" },
      { id: "home", iconName: "home" },
      { id: "clap", iconName: "clap" },
    ];

    if (!translatedText && m.sourceLang !== lang) {
      setTimeout(() => requestMissingTranslation(m), 30);
    }

    return `
      <article class="msg-card ${state.profile && m.profileId === state.profile.id ? "is-mine" : ""}" data-msg-id="${esc(m.id)}">
        <div class="msg-head">
          <div class="msg-author-wrap">
            <img class="msg-avatar" src="${esc(av.img)}" alt="${esc(m.authorName)}">
            <div class="msg-author-info">
              <span class="msg-author-name">${esc(m.authorName)}</span>
              ${badgesHtml}
              <button type="button" class="msg-loc-btn" data-fly-lat="${m.lat}" data-fly-lng="${m.lng}">${flagHtml(countryCode, 14)} ${esc(regName)}</button>
              ${demoParts.length ? `<span class="msg-demo-tag">${esc(demoParts.join(" · "))}</span>` : ""}
            </div>
          </div>
          <span class="msg-time">${esc(relTime(m.createdAt))}</span>
        </div>
        ${topicPill || dishPill ? `<div class="msg-tags-row">${topicPill}${dishPill}</div>` : ""}
        <div class="msg-body">${esc(displayText)}</div>
        ${
          isTranslated
            ? `<div class="msg-tr-meta">
                <span class="msg-tr-lbl">${ico("translate", 13)} ${esc(t.translatedFrom(m.sourceLang || "vi"))}</span>
                <button type="button" class="msg-orig-toggle" data-toggle-orig="${esc(m.id)}">${esc(isOrigOpen ? t.hideOrig : t.viewOrig)}</button>
              </div>
              <div class="msg-orig-box ${isOrigOpen ? "" : "hidden"}">${esc(m.originalText)}</div>`
            : ""
        }
        <div class="msg-foot">
          <div class="reaction-row">
            ${reactDefs
              .map(
                (r) => `<button type="button" class="react-btn ${myReacts.has(r.id) ? "active" : ""}" data-react-msg="${esc(m.id)}" data-react-key="${r.id}">
                  ${ico(r.iconName, 14)}<span>${rCounts[r.id] || 0}</span>
                </button>`
              )
              .join("")}
          </div>
          <button type="button" class="report-btn" data-report-msg="${esc(m.id)}">${esc(t.report)}</button>
        </div>
      </article>
    `;
  }

  function bindMessageEvents(container) {
    container.querySelectorAll("[data-fly-lat]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (state.globe) state.globe.flyTo(Number(btn.dataset.flyLat), Number(btn.dataset.flyLng), 12.2);
      });
    });
    container.querySelectorAll("[data-jump-rec]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const app = getApp();
        if (app) app.openRecipe(btn.dataset.jumpRec);
      });
    });
    container.querySelectorAll("[data-toggle-orig]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.toggleOrig;
        if (state.expandedOrigIds.has(id)) state.expandedOrigIds.delete(id);
        else state.expandedOrigIds.add(id);
        renderFeed(false);
        if (state.drawerRecipeId) renderDrawerBody();
      });
    });
    container.querySelectorAll("[data-react-msg]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!state.profile) {
          state.pendingAction = null;
          openPassportModal("create");
          return;
        }
        const msgId = btn.dataset.reactMsg;
        const reaction = btn.dataset.reactKey;
        try {
          const res = await apiFetch(`/api/messages/${encodeURIComponent(msgId)}/react`, {
            method: "POST",
            body: JSON.stringify({ reaction }),
          });
          for (const arr of [state.messages, state.drawerMessages]) {
            const hit = arr.find((x) => x.id === msgId);
            if (hit && res.reactions) hit.reactions = res.reactions;
          }
          renderFeed(false);
          if (state.drawerRecipeId) renderDrawerBody();
        } catch (err) {
          alert(err.message);
        }
      });
    });
    container.querySelectorAll("[data-report-msg]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const msgId = btn.dataset.reportMsg;
        try {
          await apiFetch(`/api/messages/${encodeURIComponent(msgId)}/report`, {
            method: "POST",
            body: JSON.stringify({ reason: "Reported by community reader" }),
          });
          btn.innerHTML = ico("check", 13);
          btn.disabled = true;
        } catch {
          // ignore
        }
      });
    });
  }

  function renderFeed(scrollBottom = true) {
    const list = document.getElementById("comm-message-list");
    if (!list) return;
    const t = T();
    if (!state.messages || state.messages.length === 0) {
      list.innerHTML = `<div class="msg-empty">${esc(t.noMsgs)}</div>`;
      return;
    }
    list.innerHTML = state.messages.map(renderMessageCardHtml).join("");
    bindMessageEvents(list);
    if (scrollBottom) {
      list.scrollTop = list.scrollHeight;
    }
  }

  function renderComposer() {
    const box = document.getElementById("comm-composer-box");
    if (!box) return;
    const t = T();
    const lang = getLang();
    const app = getApp();
    const recipes = app ? app.getAllRecipes() : [];

    if (!state.profile) {
      box.innerHTML = `
        <div class="composer-main">
          <input type="text" class="composer-input" readonly style="flex:1;cursor:pointer;" value="${esc(t.composerGuestPh)}" id="comm-guest-prompt">
          <button type="button" class="btn-primary-gold" id="comm-guest-join">${esc(t.joinBtn)}</button>
        </div>
      `;
      document.getElementById("comm-guest-prompt").addEventListener("click", () => openPassportModal("create"));
      document.getElementById("comm-guest-join").addEventListener("click", () => openPassportModal("create"));
      return;
    }

    const recipeOpts = recipes
      .map((r) => `<option value="${esc(r.id)}">${esc(r.title[lang] || r.title.vi)}</option>`)
      .join("");
    const topicOpts = t.topicOptions.map((o) => `<option value="${esc(o.id)}">${esc(o.label)}</option>`).join("");

    box.innerHTML = `
      <div class="composer-meta-row">
        <select class="composer-select" id="comm-topic-select" aria-label="Topic">${topicOpts}</select>
        <select class="composer-select" id="comm-dish-select" aria-label="Tag Recipe" style="max-width:250px;">
          <option value="">${esc(t.dishPickerNone)}</option>
          ${recipeOpts}
        </select>
      </div>
      <div class="composer-main">
        <textarea class="composer-textarea" id="comm-composer-text" maxlength="800" rows="2" placeholder="${esc(t.composerPh)}"></textarea>
        <button type="button" class="btn-primary-gold" id="comm-send-btn">${esc(t.sendBtn)}</button>
      </div>
      <div class="composer-status">
        <span id="comm-send-hint"></span>
        <span><span id="comm-char-cnt">0</span> / 800</span>
      </div>
    `;

    const ta = document.getElementById("comm-composer-text");
    const cntEl = document.getElementById("comm-char-cnt");
    const sendBtn = document.getElementById("comm-send-btn");
    const hintEl = document.getElementById("comm-send-hint");

    ta.addEventListener("input", () => {
      cntEl.textContent = String(ta.value.length);
    });
    ta.addEventListener("keydown", (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
        e.preventDefault();
        submitChatMessage();
      }
    });

    async function submitChatMessage() {
      const txt = ta.value.trim();
      if (!txt || sendBtn.disabled) return;
      sendBtn.disabled = true;
      sendBtn.textContent = t.sending;
      hintEl.textContent = "";
      try {
        const res = await apiFetch("/api/messages", {
          method: "POST",
          body: JSON.stringify({
            channel: state.activeChannel,
            text: txt,
            topicTag: document.getElementById("comm-topic-select").value,
            recipeId: document.getElementById("comm-dish-select").value || null,
            uiLang: getLang(),
          }),
        });
        ta.value = "";
        cntEl.textContent = "0";
        if (res.message && !state.messages.some((x) => x.id === res.message.id)) {
          state.channelCounts[state.activeChannel] = (state.channelCounts[state.activeChannel] || 0) + 1;
          renderChannelTabs();
          state.messages.push(res.message);
          renderFeed(true);
        }
        if (state.globe && state.profile.regionId) state.globe.pulseBeacon(state.profile.regionId);
      } catch (err) {
        hintEl.textContent = err.message;
        hintEl.style.color = "#A62B2B";
      } finally {
        sendBtn.disabled = false;
        sendBtn.textContent = T().sendBtn;
      }
    }

    sendBtn.addEventListener("click", submitChatMessage);
  }

  // ===== Kitchen Passport Modal =====
  async function openPassportModal(mode = "create") {
    renderModalsContainer();
    await ensureCommunityAssets(false);
    const modal = document.getElementById("bv-passport-modal");
    const card = document.getElementById("bv-passport-card");
    const t = T();
    const lang = getLang();

    const p = state.profile || {};
    let selectedAvatar = p.avatarId || "an";
    let selectedRegionId = p.regionId || "vn-hanoi";

    const renderModalContent = (activeTab) => {
      card.innerHTML = `
        <div class="bv-modal-head">
          <h3 class="bv-modal-title">${esc(mode === "edit" ? t.passportTitleEdit : t.passportTitleNew)}</h3>
          <button type="button" class="bv-close-btn" id="btn-close-passport">&times;</button>
        </div>
        ${
          mode === "create"
            ? `<div class="admin-tab-row">
                <button type="button" class="globe-btn ${activeTab === "form" ? "active" : ""}" id="tab-pass-form">${esc(t.tabCreate)}</button>
                <button type="button" class="globe-btn ${activeTab === "recover" ? "active" : ""}" id="tab-pass-recover">${esc(t.tabRecover)}</button>
              </div>`
            : ""
        }
        <div id="bv-pass-body"></div>
      `;
      document.getElementById("btn-close-passport").addEventListener("click", () => modal.classList.add("hidden"));
      const fTab = document.getElementById("tab-pass-form");
      const rTab = document.getElementById("tab-pass-recover");
      if (fTab) fTab.addEventListener("click", () => renderModalContent("form"));
      if (rTab) rTab.addEventListener("click", () => renderModalContent("recover"));

      const body = document.getElementById("bv-pass-body");
      if (activeTab === "recover") {
        body.innerHTML = `
          <div class="bv-field">
            <label class="bv-label">${esc(t.recoverLbl)}</label>
            <input type="text" class="bv-input" id="pass-recover-input" placeholder="BP-XXXX-XXXX">
          </div>
          <div id="pass-recover-err" style="color:#A62B2B;font-size:12.5px;margin-bottom:8px;"></div>
          <button type="button" class="btn-primary-gold" id="btn-do-recover" style="width:100%;">${esc(t.recoverBtn)}</button>
        `;
        document.getElementById("btn-do-recover").addEventListener("click", async () => {
          const code = document.getElementById("pass-recover-input").value.trim();
          const errEl = document.getElementById("pass-recover-err");
          try {
            const res = await apiFetch("/api/passport/recover", {
              method: "POST",
              body: JSON.stringify({ recoveryCode: code }),
            });
            saveAuth(res.token, res.profile, code.toUpperCase());
            modal.classList.add("hidden");
            onPassportChanged();
          } catch (err) {
            errEl.textContent = err.message;
          }
        });
        return;
      }

      const locs = (state.catalog && state.catalog.locations) || [];
      const quickChipsHtml = QUICK_REGION_IDS.map((rid) => state.locationMap.get(rid))
        .filter(Boolean)
        .map(
          (loc) =>
            `<button type="button" class="quick-loc-chip ${loc.id === selectedRegionId ? "active" : ""}" data-quick-rid="${esc(loc.id)}">${flagHtml(loc.countryCode, 14)} <span>${esc(loc[lang] || loc.vi)}</span></button>`
        )
        .join("");

      const groupLabel = (g) => {
        if (g === "vn") return lang === "fr" ? "Vietnam (63 Province)" : lang === "en" ? "Vietnam (63 Provinces)" : "Việt Nam (63 tỉnh thành)";
        if (g === "fr") return lang === "fr" ? "Italia (20 Regioni)" : lang === "en" ? "Italy (20 Regions)" : "Nước Ý (20 Vùng Regioni)";
        return lang === "fr" ? "Nel Mondo" : lang === "en" ? "Worldwide" : "Các nước khác trên thế giới";
      };

      const renderLocOptions = (q) => {
        const term = (q || "").trim().toLowerCase();
        const groups = ["vn", "it", "world"];
        let html = "";
        for (const g of groups) {
          const items = locs.filter((l) => {
            if (l.group !== g) return false;
            if (!term) return true;
            const hay = `${l.vi} ${l.it} ${l.en} ${l.keywords || ""}`.toLowerCase();
            return hay.includes(term);
          });
          if (!items.length) continue;
          html += `<optgroup label="${esc(groupLabel(g))}">`;
          for (const l of items) {
            html += `<option value="${esc(l.id)}" ${l.id === selectedRegionId ? "selected" : ""}>${esc(flagTxt(l.countryCode))} ${esc(l[lang] || l.vi)}</option>`;
          }
          html += "</optgroup>";
        }
        return html;
      };

      body.innerHTML = `
        <div class="bv-field">
          <label class="bv-label">${esc(t.regionLabel)}</label>
          <div class="quick-loc-chips" id="pass-quick-chips">${quickChipsHtml}</div>
          <input type="text" class="bv-input" id="pass-loc-search" placeholder="${esc(t.regionSearchPh)}" style="margin-bottom:6px;">
          <select class="bv-select" id="pass-loc-select" size="4" style="height:105px;">${renderLocOptions("")}</select>
        </div>

        <div class="bv-field">
          <label class="bv-label">${esc(t.nameLabel)}</label>
          <input type="text" class="bv-input" id="pass-name" maxlength="32" value="${esc(p.displayName || "")}" placeholder="${esc(t.namePh)}">
        </div>

        <div class="bv-two-col">
          <div class="bv-field">
            <label class="bv-label">${esc(t.ageLabel)}</label>
            <select class="bv-select" id="pass-age">
              ${Object.entries(t.ageLabels)
                .map(([k, lbl]) => `<option value="${k}" ${(p.ageGroup || "") === k ? "selected" : ""}>${esc(lbl)}</option>`)
                .join("")}
            </select>
          </div>
          <div class="bv-field">
            <label class="bv-label">${esc(t.genderLabel)}</label>
            <select class="bv-select" id="pass-gender">
              ${Object.entries(t.genderLabels)
                .map(([k, lbl]) => `<option value="${k}" ${(p.gender || "") === k ? "selected" : ""}>${esc(lbl)}</option>`)
                .join("")}
            </select>
          </div>
        </div>

        <div class="bv-field">
          <label class="bv-label">${esc(t.avatarLabel)}</label>
          <div class="avatar-picker-grid" id="pass-avatar-grid">
            ${AVATARS.map(
              (a) => `<button type="button" class="avatar-opt ${a.id === selectedAvatar ? "selected" : ""}" data-av="${a.id}">
                <img src="${esc(a.img)}" alt="${esc(a[lang] || a.vi)}">
                <span>${esc(a[lang] || a.vi)}</span>
              </button>`
            ).join("")}
          </div>
        </div>

        ${
          state.recoveryCode && mode === "edit"
            ? `<div class="recovery-box">
                <div style="font-size:12px;font-weight:700;">${esc(t.recoveryTitle)}</div>
                <div class="recovery-code-display">${esc(state.recoveryCode)}</div>
              </div>`
            : ""
        }

        <div id="pass-form-err" style="color:#A62B2B;font-size:12.5px;margin-bottom:8px;"></div>
        <button type="button" class="btn-primary-gold" id="btn-save-passport" style="width:100%;">${esc(t.savePassport)}</button>
      `;

      const locSearch = document.getElementById("pass-loc-search");
      const locSelect = document.getElementById("pass-loc-select");

      body.querySelectorAll("[data-quick-rid]").forEach((chip) => {
        chip.addEventListener("click", () => {
          selectedRegionId = chip.dataset.quickRid;
          locSearch.value = "";
          locSelect.innerHTML = renderLocOptions("");
          locSelect.value = selectedRegionId;
          body.querySelectorAll("[data-quick-rid]").forEach((c) => c.classList.toggle("active", c.dataset.quickRid === selectedRegionId));
        });
      });

      locSearch.addEventListener("input", () => {
        locSelect.innerHTML = renderLocOptions(locSearch.value);
        if (locSelect.options.length > 0) {
          selectedRegionId = locSelect.options[0].value;
          locSelect.value = selectedRegionId;
        }
      });

      locSelect.addEventListener("change", () => {
        selectedRegionId = locSelect.value;
      });

      body.querySelectorAll("[data-av]").forEach((btn) => {
        btn.addEventListener("click", () => {
          selectedAvatar = btn.dataset.av;
          body.querySelectorAll("[data-av]").forEach((b) => b.classList.toggle("selected", b.dataset.av === selectedAvatar));
        });
      });

      document.getElementById("btn-save-passport").addEventListener("click", async () => {
        const rid = locSelect.value || selectedRegionId;
        const payload = {
          regionId: rid,
          displayName: document.getElementById("pass-name").value.trim(),
          ageGroup: document.getElementById("pass-age").value,
          gender: document.getElementById("pass-gender").value,
          avatarId: selectedAvatar,
          uiLang: getLang(),
        };
        const btn = document.getElementById("btn-save-passport");
        const errEl = document.getElementById("pass-form-err");
        btn.disabled = true;
        try {
          if (mode === "edit" && state.token) {
            const res = await apiFetch("/api/passport", { method: "PATCH", body: JSON.stringify(payload) });
            saveAuth(state.token, res.profile);
            modal.classList.add("hidden");
            onPassportChanged(true);
          } else {
            const res = await apiFetch("/api/passport", { method: "POST", body: JSON.stringify(payload) });
            saveAuth(res.token, res.profile, res.recoveryCode);
            // Display saved recovery code before closing
            card.innerHTML = `
              <div class="bv-modal-head">
                <h3 class="bv-modal-title">${esc(t.recoveryTitle)}</h3>
                <button type="button" class="bv-close-btn" id="btn-close-rec">&times;</button>
              </div>
              <p style="font-size:13.5px;line-height:1.5;margin-top:0;">${esc(t.recoveryNote)}</p>
              <div class="recovery-box">
                <div class="recovery-code-display" id="issued-recovery-code">${esc(res.recoveryCode)}</div>
                <button type="button" class="btn-secondary-cream" id="btn-copy-rec">${esc(t.copyCode)}</button>
              </div>
              <button type="button" class="btn-primary-gold" id="btn-done-rec" style="width:100%;margin-top:8px;">${esc(t.doneBtn)}</button>
            `;
            document.getElementById("btn-copy-rec").addEventListener("click", async (e) => {
              try {
                await navigator.clipboard.writeText(res.recoveryCode);
                e.currentTarget.textContent = T().copied;
              } catch {
                // fallback
              }
            });
            const finish = () => {
              modal.classList.add("hidden");
              onPassportChanged(true);
            };
            document.getElementById("btn-close-rec").addEventListener("click", finish);
            document.getElementById("btn-done-rec").addEventListener("click", finish);
          }
        } catch (err) {
          errEl.textContent = err.message;
          btn.disabled = false;
        }
      });
    };

    renderModalContent("form");
    modal.classList.remove("hidden");
  }

  async function onPassportChanged(flyToUser = false) {
    renderTicker();
    renderComposer();
    connectWebSocket();
    syncRecipeSocialUI();
    if (flyToUser && state.globe && state.profile) {
      state.globe.flyTo(state.profile.lat, state.profile.lng, 10.5);
      state.globe.pulseBeacon(state.profile.regionId);
    }
    if (state.pendingAction) {
      const fn = state.pendingAction;
      state.pendingAction = null;
      fn();
    }
  }

  async function handleLogout() {
    try {
      if (state.token) {
        await apiFetch("/api/passport/logout", { method: "POST" });
      }
    } catch {
      // non-fatal
    }
    saveAuth("", null);
    renderTicker();
    renderComposer();
    connectWebSocket();
    syncRecipeSocialUI();
  }

  // ===== Recipe Integration ("Tôi đã nấu!" & Dish Drawer) =====
  async function ensureStatsLoaded() {
    try {
      const data = await apiFetch("/api/recipes/stats");
      state.recipeStats = data;
      syncRecipeSocialUI();
    } catch {
      // silent
    }
  }

  async function toggleCooked(recipeId) {
    if (!state.profile) {
      state.pendingAction = () => toggleCooked(recipeId);
      openPassportModal("create");
      return;
    }
    try {
      const res = await apiFetch(`/api/recipes/${encodeURIComponent(recipeId)}/cooked`, { method: "POST" });
      state.recipeStats.cookedCounts[recipeId] = res.cookedCount;
      const set = new Set(state.recipeStats.myCookedIds || []);
      if (res.cooked) set.add(recipeId);
      else set.delete(recipeId);
      state.recipeStats.myCookedIds = Array.from(set);
      if (res.profile) saveAuth(state.token, res.profile);
      syncRecipeSocialUI();
      if (state.drawerRecipeId === recipeId) renderDrawerHeader();
    } catch (err) {
      alert(err.message);
    }
  }

  async function loadDrawerMessages(recipeId) {
    try {
      const res = await apiFetch(`/api/messages?recipeId=${encodeURIComponent(recipeId)}&limit=50`);
      state.drawerMessages = res.messages || [];
      renderDrawerBody();
    } catch {
      state.drawerMessages = [];
      renderDrawerBody();
    }
  }

  function renderDrawerHeader() {
    const head = document.getElementById("bv-dish-head");
    const actBar = document.getElementById("bv-dish-actions");
    if (!head || !actBar || !state.drawerRecipeId) return;
    const t = T();
    const rid = state.drawerRecipeId;
    const cnt = state.recipeStats.cookedCounts[rid] || 0;
    const mine = (state.recipeStats.myCookedIds || []).includes(rid);
    head.innerHTML = `
      <div>
        <div style="font-size:11px;font-weight:800;color:#2F6D56;text-transform:uppercase;">${esc(t.drawerTitle)}</div>
        <h3 class="bv-drawer-dish-title" style="margin:2px 0 0;font-size:16.5px;">${ico("bowl", 16)} <span>${esc(getRecipeTitle(rid))}</span></h3>
      </div>
      <button type="button" class="bv-close-btn" id="btn-close-dish-drawer">&times;</button>
    `;
    document.getElementById("btn-close-dish-drawer").addEventListener("click", () => closeDrawer("bv-dish-drawer"));

    actBar.innerHTML = `
      <div class="bv-dish-actions-bar">
        <button type="button" class="r-comm-btn ${mine ? "is-cooked" : ""}" id="btn-drawer-cooked">${ico(mine ? "check" : "pot", 14)} <span>${esc(t.cookedToggle(cnt, mine))}</span></button>
        <span style="font-size:12px;color:#6B5749;">${esc(t.drawerSub)}</span>
      </div>
    `;
    document.getElementById("btn-drawer-cooked").addEventListener("click", () => toggleCooked(rid));
  }

  function renderDrawerBody() {
    const list = document.getElementById("bv-drawer-msg-list");
    if (!list) return;
    const t = T();
    if (!state.drawerMessages.length) {
      list.innerHTML = `<div class="msg-empty">${esc(t.noMsgs)}</div>`;
      return;
    }
    list.innerHTML = state.drawerMessages.map(renderMessageCardHtml).join("");
    bindMessageEvents(list);
    list.scrollTop = list.scrollHeight;
  }

  async function openDishDrawer(recipeId) {
    renderModalsContainer();
    const sidebar = document.getElementById("bv-dish-sidebar");
    if (!sidebar) return;
    const wasHidden = sidebar.classList.contains("hidden");
    state.drawerRecipeId = recipeId;
    const t = T();

    sidebar.innerHTML = `
      <div class="bv-drawer-head" id="bv-dish-head"></div>
      <div id="bv-dish-actions"></div>
      <div class="bv-drawer-body" id="bv-drawer-msg-list"></div>
      <div class="composer-box" id="bv-drawer-composer"></div>
    `;
    renderDrawerHeader();

    const comp = document.getElementById("bv-drawer-composer");
    if (!state.profile) {
      comp.innerHTML = `<button type="button" class="btn-primary-gold" id="btn-drawer-join" style="width:100%;">${esc(t.joinBtn)}</button>`;
      document.getElementById("btn-drawer-join").addEventListener("click", () => {
        state.pendingAction = () => openDishDrawer(recipeId);
        openPassportModal("create");
      });
    } else {
      comp.innerHTML = `
        <div class="composer-main">
          <textarea class="composer-textarea" id="bv-drawer-ta" rows="2" maxlength="800" placeholder="${esc(t.composerPh)}"></textarea>
          <button type="button" class="btn-primary-gold" id="btn-drawer-send">${esc(t.sendBtn)}</button>
        </div>
      `;
      const btn = document.getElementById("btn-drawer-send");
      const ta = document.getElementById("bv-drawer-ta");
      btn.addEventListener("click", async () => {
        const text = ta.value.trim();
        if (!text || btn.disabled) return;
        btn.disabled = true;
        btn.textContent = t.sending;
        try {
          const res = await apiFetch("/api/messages", {
            method: "POST",
            body: JSON.stringify({ channel: "recipe", recipeId, text, topicTag: "tip", uiLang: getLang() }),
          });
          ta.value = "";
          if (res.message && !state.drawerMessages.some((x) => x.id === res.message.id)) {
            state.drawerMessages.push(res.message);
            renderDrawerBody();
          }
        } catch (err) {
          alert(err.message);
        } finally {
          btn.disabled = false;
          btn.textContent = T().sendBtn;
        }
      });
    }

    sidebar.classList.remove("hidden");
    document.body.classList.add("dish-sidebar-open");
    if (wasHidden) {
      const app = getApp();
      if (app && app.refreshLayout) {
        app.refreshLayout();
        requestAnimationFrame(() => app.refreshLayout());
      }
    }
    await loadDrawerMessages(recipeId);
  }

  function syncRecipeSocialUI() {
    const app = getApp();
    if (!app) return;
    const ctx = app.getActiveRecipeContext();
    const dockSlot = document.getElementById("community-dock-slot");
    const readerShell = document.getElementById("reader-shell");
    const t = T();

    // Update bottom dock slot when inside Spread / Single view
    if (dockSlot) {
      if (ctx && ctx.recipeId && (ctx.viewMode === "spread" || ctx.viewMode === "single")) {
        const cnt = state.recipeStats.cookedCounts[ctx.recipeId] || 0;
        const cmts = state.recipeStats.commentCounts[ctx.recipeId] || 0;
        const mine = (state.recipeStats.myCookedIds || []).includes(ctx.recipeId);
        dockSlot.innerHTML = `
          <div class="dock-comm-wrap">
            <button type="button" class="dock-comm-pill ${mine ? "is-cooked" : ""}" id="btn-dock-cooked">${ico(mine ? "check" : "pot", 12)} <span>${cnt}</span></button>
            <button type="button" class="dock-comm-pill" id="btn-dock-discuss">${ico("chat", 12)} <span>${cmts}</span></button>
          </div>
        `;
        document.getElementById("btn-dock-cooked").addEventListener("click", () => toggleCooked(ctx.recipeId));
        document.getElementById("btn-dock-discuss").addEventListener("click", () => openDishDrawer(ctx.recipeId));
      } else {
        dockSlot.innerHTML = "";
      }
    }

    // Inject contextual card in Reader view when viewing a recipe
    if (readerShell && ctx && ctx.viewMode === "reader" && ctx.recipeId) {
      let card = document.getElementById("reader-community-card");
      if (!card) {
        card = document.createElement("div");
        card.id = "reader-community-card";
        card.className = "r-community-card";
        readerShell.appendChild(card);
      }
      const cnt = state.recipeStats.cookedCounts[ctx.recipeId] || 0;
      const cmts = state.recipeStats.commentCounts[ctx.recipeId] || 0;
      const mine = (state.recipeStats.myCookedIds || []).includes(ctx.recipeId);
      card.innerHTML = `
        <div>
          <strong class="r-comm-dish-heading" style="font-size:14.5px;color:#2E231D;">${ico("bowl", 15)} <span>${esc(getRecipeTitle(ctx.recipeId))}</span></strong>
          <div style="font-size:12.5px;color:#6B5749;">${esc(t.drawerSub)}</div>
        </div>
        <div style="display:flex;flex-wrap:wrap;gap:8px;">
          <button type="button" class="r-comm-btn ${mine ? "is-cooked" : ""}" id="btn-reader-cooked">${ico(mine ? "check" : "pot", 14)} <span>${esc(t.cookedToggle(cnt, mine))}</span></button>
          <button type="button" class="r-comm-btn discussion" id="btn-reader-discuss">${ico("chat", 14)} <span>${esc(t.discussBtn(cmts))}</span></button>
        </div>
      `;
      document.getElementById("btn-reader-cooked").addEventListener("click", () => toggleCooked(ctx.recipeId));
      document.getElementById("btn-reader-discuss").addEventListener("click", () => openDishDrawer(ctx.recipeId));
    }
  }

  // ===== Hidden RBAC Admin Panel =====
  function openAdminFlow() {
    renderModalsContainer();
    if (state.adminToken) {
      openAdminDrawer();
      return;
    }
    const modal = document.getElementById("bv-admin-login-modal");
    const card = document.getElementById("bv-admin-login-card");
    const t = T();
    card.innerHTML = `
      <div class="bv-modal-head">
        <h3 class="bv-modal-title">${esc(t.adminTitle)}</h3>
        <button type="button" class="bv-close-btn" id="btn-close-adm-login">&times;</button>
      </div>
      <div class="bv-field">
        <label class="bv-label">Admin Secret</label>
        <input type="password" class="bv-input" id="adm-secret-input" placeholder="ADMIN_SECRET...">
      </div>
      <div id="adm-login-err" style="color:#A62B2B;font-size:12.5px;margin-bottom:8px;"></div>
      <button type="button" class="btn-primary-gold" id="btn-do-adm-login" style="width:100%;">Đăng nhập / Login</button>
    `;
    document.getElementById("btn-close-adm-login").addEventListener("click", () => modal.classList.add("hidden"));
    document.getElementById("btn-do-adm-login").addEventListener("click", async () => {
      const secret = document.getElementById("adm-secret-input").value.trim();
      const errEl = document.getElementById("adm-login-err");
      try {
        const res = await apiFetch("/api/admin/login", { method: "POST", body: JSON.stringify({ secret }) });
        state.adminToken = res.token;
        sessionStorage.setItem(ADMIN_TOKEN_KEY, res.token);
        modal.classList.add("hidden");
        openAdminDrawer();
      } catch (err) {
        errEl.textContent = err.message;
      }
    });
    modal.classList.remove("hidden");
  }

  async function openAdminDrawer(activeTab = "reports") {
    const drawer = document.getElementById("bv-admin-drawer");
    const panel = document.getElementById("bv-admin-panel");
    const t = T();

    let overview;
    let securityData = null;
    try {
      [overview, securityData] = await Promise.all([
        apiFetch("/api/admin/overview", { useAdmin: true }),
        apiFetch("/api/admin/security", { useAdmin: true }).catch(() => null),
      ]);
    } catch (err) {
      if (err.status === 403 || err.status === 401) {
        state.adminToken = "";
        sessionStorage.removeItem(ADMIN_TOKEN_KEY);
        openAdminFlow();
      }
      return;
    }

    const renderAdminTab = (tab) => {
      const banCount = (securityData && securityData.guardStats && securityData.guardStats.activeBans ? securityData.guardStats.activeBans.length : 0);
      panel.innerHTML = `
        <div class="bv-drawer-head">
          <div>
            <strong>${esc(t.adminTitle)}</strong>
            <div style="font-size:11.5px;color:#6B5749;">
              Users: ${overview.stats.profiles_count} · Messages: ${overview.stats.messages_count} · Cooked: ${overview.stats.cooked_total} · Neurons today: ${overview.aiUsageToday?.neurons || 0}
            </div>
          </div>
          <div style="display:flex;gap:6px;align-items:center;">
            <button type="button" class="pill-mini-btn danger" id="btn-adm-logout">Lock</button>
            <button type="button" class="bv-close-btn" id="btn-close-adm-drawer">&times;</button>
          </div>
        </div>
        <div class="bv-drawer-body">
          <div class="admin-tab-row">
            <button type="button" class="globe-btn ${tab === "reports" ? "active" : ""}" data-atab="reports">Reports (${overview.reports.length})</button>
            <button type="button" class="globe-btn ${tab === "messages" ? "active" : ""}" data-atab="messages">Messages</button>
            <button type="button" class="globe-btn ${tab === "announce" ? "active" : ""}" data-atab="announce">Announcement</button>
            <button type="button" class="globe-btn ${tab === "security" ? "active" : ""}" data-atab="security">Security${banCount ? ` (${banCount})` : ""}</button>
            <button type="button" class="globe-btn ${tab === "audit" ? "active" : ""}" data-atab="audit">Audit Log</button>
          </div>
          <div id="adm-tab-body"></div>
        </div>
      `;

      document.getElementById("btn-close-adm-drawer").addEventListener("click", () => closeDrawer("bv-admin-drawer"));
      document.getElementById("btn-adm-logout").addEventListener("click", () => {
        state.adminToken = "";
        sessionStorage.removeItem(ADMIN_TOKEN_KEY);
        closeDrawer("bv-admin-drawer");
      });
      panel.querySelectorAll("[data-atab]").forEach((btn) => {
        btn.addEventListener("click", () => renderAdminTab(btn.dataset.atab));
      });

      const body = document.getElementById("adm-tab-body");
      if (tab === "reports") {
        body.innerHTML = overview.reports.length
          ? overview.reports
              .map(
                (r) => `<div class="admin-row-card">
                  <div><strong>${esc(r.status)}</strong> · ${esc(r.reason)} · msg <code>${esc(r.message_id)}</code></div>
                  <div>"${esc(r.original_text || "")}"</div>
                  <div style="display:flex;gap:6px;">
                    <button type="button" class="pill-mini-btn danger" data-mod-msg="${esc(r.message_id)}" data-act="delete">Delete Msg</button>
                    <button type="button" class="pill-mini-btn" data-res-rep="${esc(r.id)}">Resolve</button>
                  </div>
                </div>`
              )
              .join("")
          : `<div class="msg-empty">No reports.</div>`;
      } else if (tab === "messages") {
        body.innerHTML = overview.recentMessages
          .map(
            (m) => `<div class="admin-row-card">
              <div><strong>${esc(m.authorName)}</strong> (${esc(m.regionId)}) · <code>${esc(m.id)}</code> ${m.isDeleted ? "<span style='color:#A62B2B'>[DELETED]</span>" : ""}</div>
              <div>${esc(m.originalText)}</div>
              <div style="display:flex;gap:6px;">
                ${
                  m.isDeleted
                    ? `<button type="button" class="pill-mini-btn" data-mod-msg="${esc(m.id)}" data-act="restore">Restore</button>`
                    : `<button type="button" class="pill-mini-btn danger" data-mod-msg="${esc(m.id)}" data-act="delete">Delete</button>`
                }
                <button type="button" class="pill-mini-btn danger" data-mute-prof="${esc(m.profileId)}">Mute User</button>
              </div>
            </div>`
          )
          .join("");
      } else if (tab === "announce") {
        const curText = overview.announcement ? overview.announcement.originalText : "";
        body.innerHTML = `
          <div class="admin-row-card">
            <label class="bv-label">Pinned Banner (auto-translated VI / JA / EN)</label>
            <textarea class="composer-textarea" id="adm-ann-text" rows="3">${esc(curText)}</textarea>
            <div style="display:flex;gap:8px;margin-top:6px;">
              <button type="button" class="btn-primary-gold" id="btn-adm-save-ann">Save Banner</button>
              <button type="button" class="btn-secondary-cream" id="btn-adm-clear-ann">Clear Banner</button>
            </div>
          </div>
        `;
        document.getElementById("btn-adm-save-ann").addEventListener("click", async () => {
          const text = document.getElementById("adm-ann-text").value.trim();
          await apiFetch("/api/admin/announcement", { useAdmin: true, method: "POST", body: JSON.stringify({ text }) });
          openAdminDrawer("announce");
        });
        document.getElementById("btn-adm-clear-ann").addEventListener("click", async () => {
          await apiFetch("/api/admin/announcement", { useAdmin: true, method: "POST", body: JSON.stringify({ text: "" }) });
          openAdminDrawer("announce");
        });
      } else if (tab === "security") {
        const gs = (securityData && securityData.guardStats) || { counters: {}, activeBans: [] };
        const c = gs.counters || {};
        const wm = (securityData && securityData.watermark) || { enabled: true, text: "Bếp Việt", subtext: "BẢN QUYỀN", opacity: 0.16, color: "#9E2A2B" };
        const tsMode = securityData && securityData.turnstileConfigured ? "Cloudflare Turnstile + PoW" : "Built-in Crypto PoW (Turnstile ready)";
        const bansHtml = (gs.activeBans || []).length
          ? gs.activeBans
              .map(
                (b) => `<div class="admin-row-card">
                  <div><strong>${esc(b.reason)}</strong> · IP <code>${esc(b.ipHash)}</code></div>
                  <div style="font-size:11.5px;color:#6B5749;">${esc(b.detail || "")} · Until ${esc(b.until)}</div>
                  <div><button type="button" class="pill-mini-btn" data-unban-ip="${esc(b.ipHash)}">Unban IP</button></div>
                </div>`
              )
              .join("")
          : `<div class="msg-empty">No active IP bans.</div>`;
        const evHtml = ((securityData && securityData.recentEvents) || []).slice(0, 20)
          .map(
            (ev) => `<div class="admin-row-card">
              <div><strong>${esc(ev.event_type)}</strong> · <code>${esc(ev.ip_hash)}</code> ${ev.country ? `(${esc(ev.country)})` : ""}</div>
              <div style="font-size:11.5px;color:#6B5749;">${esc(ev.path)} · ${esc(ev.detail)} · ${esc(ev.created_at)}</div>
            </div>`
          )
          .join("") || `<div class="msg-empty">No recent bot alerts.</div>`;

        body.innerHTML = `
          <div class="admin-row-card">
            <div><strong>Anti-Scraping Gate</strong> · <span style="color:#2F6D56;">${esc(tsMode)}</span></div>
            <div style="font-size:12px;color:#56483E;margin-top:4px;">
              Spreads served: <b>${c.spreadsServed || 0}</b> · Auto-bans: <b>${c.autoBansTotal || 0}</b> · Edge blocks: <b>${c.edgeBlocked || 0}</b> · Bot UA: <b>${c.blockedBotUa || 0}</b> · Seq/Vol sweeps: <b>${(c.sequentialSweep || 0) + (c.volumeSweep || 0)}</b> · Rate limited: <b>${c.rateLimited || 0}</b> · Honeypot: <b>${c.honeypotHits || 0}</b>
            </div>
          </div>
          <div class="admin-row-card">
            <strong>Dynamic Non-Destructive Watermark Seal (Web Overlay Only)</strong>
            <div style="display:flex;flex-direction:column;gap:8px;margin-top:8px;">
              <label style="display:flex;align-items:center;gap:8px;font-size:12.5px;">
                <input type="checkbox" id="adm-wm-enabled" ${wm.enabled ? "checked" : ""}> Enable subtle seal overlay on web artwork
              </label>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
                <input type="text" class="bv-input" id="adm-wm-text" value="${esc(wm.text)}" maxlength="28" placeholder="Seal text (e.g. Bếp Pháp)">
                <input type="text" class="bv-input" id="adm-wm-subtext" value="${esc(wm.subtext || "")}" maxlength="28" placeholder="Subtext (optional)">
              </div>
              <div style="display:flex;align-items:center;gap:10px;font-size:12px;">
                <label>Opacity: <b id="adm-wm-op-val">${Math.round((wm.opacity || 0.16) * 100)}%</b></label>
                <input type="range" id="adm-wm-opacity" min="0.06" max="0.35" step="0.02" value="${wm.opacity || 0.16}" style="flex:1;">
                <input type="color" id="adm-wm-color" value="${esc(wm.color || "#9E2A2B")}" title="Seal ink color">
              </div>
              <div>
                <button type="button" class="btn-primary-gold" id="btn-adm-save-wm">Save Seal Live</button>
              </div>
            </div>
          </div>
          <div style="font-weight:700;font-size:12.5px;margin:10px 0 4px;">Active IP Bans (${(gs.activeBans || []).length})</div>
          ${bansHtml}
          <div style="font-weight:700;font-size:12.5px;margin:10px 0 4px;">Recent Security Events</div>
          ${evHtml}
        `;

        const opInp = document.getElementById("adm-wm-opacity");
        const opLbl = document.getElementById("adm-wm-op-val");
        if (opInp && opLbl) {
          opInp.addEventListener("input", () => {
            opLbl.textContent = `${Math.round(Number(opInp.value) * 100)}%`;
          });
        }
        const saveWmBtn = document.getElementById("btn-adm-save-wm");
        if (saveWmBtn) {
          saveWmBtn.addEventListener("click", async () => {
            const payload = {
              enabled: document.getElementById("adm-wm-enabled").checked,
              text: document.getElementById("adm-wm-text").value.trim() || "Bếp Pháp",
              subtext: document.getElementById("adm-wm-subtext").value.trim(),
              opacity: Number(document.getElementById("adm-wm-opacity").value) || 0.16,
              color: document.getElementById("adm-wm-color").value || "#B83B2A",
            };
            const res = await apiFetch("/api/admin/watermark", {
              useAdmin: true,
              method: "POST",
              body: JSON.stringify(payload),
            });
            const appApi = getApp();
            if (res && res.watermark && appApi && appApi.applyWatermarkConfig) {
              appApi.applyWatermarkConfig(res.watermark);
            }
            openAdminDrawer("security");
          });
        }
        body.querySelectorAll("[data-unban-ip]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            await apiFetch("/api/admin/security/unban", {
              useAdmin: true,
              method: "POST",
              body: JSON.stringify({ ipHash: btn.dataset.unbanIp }),
            });
            openAdminDrawer("security");
          });
        });
      } else if (tab === "audit") {
        body.innerHTML = overview.auditLogs
          .map(
            (l) => `<div class="admin-row-card">
              <div><strong>${esc(l.action)}</strong> · ${esc(l.target_type)} <code>${esc(l.target_id)}</code></div>
              <div style="color:#6B5749;">${esc(l.detail)} · ${esc(l.created_at)}</div>
            </div>`
          )
          .join("");
      }

      body.querySelectorAll("[data-mod-msg]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await apiFetch(`/api/admin/messages/${encodeURIComponent(btn.dataset.modMsg)}/moderate`, {
            useAdmin: true,
            method: "POST",
            body: JSON.stringify({ action: btn.dataset.act, reason: "Admin review" }),
          });
          openAdminDrawer(tab);
        });
      });
      body.querySelectorAll("[data-res-rep]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await apiFetch(`/api/admin/reports/${encodeURIComponent(btn.dataset.resRep)}/resolve`, {
            useAdmin: true,
            method: "POST",
          });
          openAdminDrawer("reports");
        });
      });
      body.querySelectorAll("[data-mute-prof]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await apiFetch(`/api/admin/profiles/${encodeURIComponent(btn.dataset.muteProf)}/mute`, {
            useAdmin: true,
            method: "POST",
            body: JSON.stringify({ muted: true, reason: "Moderator mute" }),
          });
          openAdminDrawer(tab);
        });
      });
    };

    renderAdminTab(activeTab);
    drawer.classList.remove("hidden");
  }

  // ===== Data Loading =====
  async function loadMessages(channel, regionId = "") {
    state.activeChannel = channel;
    state.filterRegionId = regionId || "";
    renderChannelTabs();
    try {
      const q = new URLSearchParams({ channel, limit: "40" });
      if (state.filterRegionId) q.set("regionId", state.filterRegionId);
      const data = await apiFetch(`/api/messages?${q.toString()}`);
      state.messages = data.messages || [];
      renderFeed(true);
    } catch {
      renderFeed(false);
    }
  }

  async function initCommunityStage(hashParams) {
    renderShellSkeleton();
    await ensureCommunityAssets(true);

    if (!state.globe) {
      const mapHost = document.getElementById("comm-globe-map");
      const canvas = document.getElementById("comm-globe-canvas");
      const badge = document.getElementById("comm-zoom-badge");
      const inspector = document.getElementById("comm-globe-inspector");
      const opts = {
        onSelectRegion: (light) => {
          loadMessages(state.activeChannel, light.regionId);
        },
      };
      if (window.maplibregl && mapHost) {
        try {
          state.globe = new MapLibreGlobe(mapHost, badge, inspector, opts);
        } catch {
          state.globe = null;
        }
      }
      if (!state.globe) {
        if (mapHost) mapHost.classList.add("hidden");
        if (badge) badge.classList.add("hidden");
        if (canvas) canvas.classList.remove("hidden");
        await ensureCanvasFallbackAssets();
        state.globe = new GlobeCanvas(canvas, inspector, opts);
      }
    }

    if (!state.bootstrapped) {
      state.bootstrapped = true;
      try {
        const boot = await apiFetch(`/api/bootstrap?channel=${encodeURIComponent(state.activeChannel)}&lang=${getLang()}`);
        state.presence = boot.presence || state.presence;
        state.recentLights30d = boot.recentLights30d || [];
        state.pinnedAnnouncement = boot.pinnedAnnouncement || null;
        state.dailyPrompt = boot.dailyPrompt || null;
        state.channelCounts = boot.channelCounts || state.channelCounts;
        state.messages = boot.messages || [];
        state.recipeStats = boot.recipeStats || state.recipeStats;
        if (boot.me) saveAuth(state.token, boot.me);
        else if (state.token && !boot.me) saveAuth("", null);
      } catch {
        // Offline / retry resilient
      }
      connectWebSocket();
    }

    if (state.globe) {
      state.globe.setLights(state.presence.liveLights, state.recentLights30d);
      if (state.globe.updateLanguage) state.globe.updateLanguage(getLang());
      if (state.globe.resize) setTimeout(() => state.globe && state.globe.resize(), 80);
    }
    renderStaticTexts();
    renderTicker();
    renderAnnouncement();
    renderPrompt();
    renderChannelTabs();
    renderFeed(true);
    renderComposer();
    if (state.drawerRecipeId) {
      renderDrawerHeader();
      renderDrawerBody();
    }

    if (hashParams && hashParams.get("admin") === "1") {
      openAdminFlow();
    }
  }

  // ===== Global Event Hooks from Webbook Core =====
  let statsFetched = false;
  function handleContextChange(e) {
    const detail = (e && e.detail) || {};
    if (!statsFetched) {
      statsFetched = true;
      ensureStatsLoaded();
    }
    if (detail.viewMode === "community") {
      closeDishSidebar();
      const rawHash = (location.hash || "").replace(/^#/, "");
      const params = new URLSearchParams(rawHash);
      initCommunityStage(params);
    } else if (["library", "atlas", "pasta", "sauces", "pantry"].includes(detail.viewMode)) {
      closeDishSidebar();
      renderModalsContainer();
      syncRecipeSocialUI();
    } else {
      renderModalsContainer();
      syncRecipeSocialUI();
      if (state.drawerRecipeId) {
        if (detail.recipeId && detail.recipeId !== state.drawerRecipeId) {
          openDishDrawer(detail.recipeId);
        } else {
          renderDrawerHeader();
          renderDrawerBody();
        }
      }
    }
    if (state.ws && state.ws.readyState === WebSocket.OPEN && detail.lang) {
      try {
        state.ws.send(JSON.stringify({ type: "set_lang", uiLang: detail.lang }));
      } catch {
        // ignore
      }
    }
  }
  window.addEventListener("bepphap:contextchange", handleContextChange);

  window.BEP_PHAP_COMMUNITY = {
    getMapInfo: () => (state.globe ? { kind: state.globe.map ? "maplibre" : "canvas", zoom: state.globe.getZoom ? state.globe.getZoom() : null } : null),
    flyTo: (lat, lng, z = 14, pitch = 0) => state.globe && state.globe.flyTo(lat, lng, z, pitch),
    getSpinSpeed: () => state.spinSpeedPct,
    setSpinSpeed: (pct) => {
      const val = Math.max(0, Math.min(100, Math.round(Number(pct) || 0)));
      state.spinSpeedPct = val;
      if (val > 0) state.lastNonZeroSpeedPct = val;
      try { localStorage.setItem(SPEED_STORAGE_KEY, String(val)); } catch {}
      if (state.globe && state.globe.setSpinSpeed) state.globe.setSpinSpeed(val);
      syncGlobeControlsUI();
      return val;
    },
  };

  // Run immediately if already mounted in DOM when script loads
  setTimeout(() => {
    const app = getApp();
    if (app) {
      const ctx = app.getActiveRecipeContext();
      window.dispatchEvent(new CustomEvent("bepphap:contextchange", { detail: ctx }));
    }
  }, 60);
})();
