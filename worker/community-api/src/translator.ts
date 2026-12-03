export type LangCode = "vi" | "fr" | "en";

export interface TranslatorEnv {
  DB: D1Database;
  AI: Ai;
  PRIMARY_AI_MODEL?: string;
  FALLBACK_AI_MODEL?: string;
  NMT_FALLBACK_MODEL?: string;
  LOCAL_TRANSLATE_URL?: string;
  LOCAL_TRANSLATE_MODEL?: string;
  LOCAL_TRANSLATE_TOKEN?: string;
  DAILY_NEURON_SOFT_CAP?: string;
}

export interface TranslationResult {
  translations: Partial<Record<LangCode, string>>;
  provider: string;
  capReached: boolean;
}

const VI_DIACRITICS_RE =
  /[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]/i;


export function detectLang(text: string, hintLang: LangCode = "vi"): LangCode {
  const s = (text || "").trim();
  if (!s) return hintLang;
  if (VI_DIACRITICS_RE.test(s)) return "vi";
  if (hintLang === "vi" || hintLang === "fr" || hintLang === "en") return hintLang;
  return "en";
}

const CULINARY_SYSTEM_PROMPT = `You are a trilingual French culinary translator for a cookbook community ("Bếp Pháp").
Translate user chat messages accurately, warmly, and naturally across Vietnamese (vi), French (fr), and English (en).

Culinary glossary & conventions:
- Preserve French dish, sauce, & pantry names cleanly (e.g. "Bœuf Bourguignon", "Bouillabaisse", "Ratatouille", "Crème Brûlée", "Croissant", "Quiche Lorraine", "Béchamel", "Velouté", "Hollandaise", "Bouquet Garni", "Crème Fraîche", "Beurre Blanc").
- Keep casual cooking warmth, practical substitution advice, and clarity intact.
- Output ONLY a valid JSON object mapping each requested language code (e.g. {"fr": "...", "en": "..."}) to its translated string. No markdown fences, no commentary, no thinking tags.`;

function extractContentText(raw: unknown): string {
  if (!raw || typeof raw !== "object") return typeof raw === "string" ? raw : "";
  const obj = raw as Record<string, unknown>;
  if (Array.isArray(obj.choices) && obj.choices.length > 0) {
    const msg = (obj.choices[0] as Record<string, unknown>)?.message as Record<string, unknown> | undefined;
    if (msg) {
      if (typeof msg.content === "string") return msg.content;
      if (Array.isArray(msg.content)) {
        return msg.content
          .map((part) => (typeof part === "string" ? part : String((part as Record<string, unknown>)?.text || "")))
          .join("\n");
      }
    }
  }
  if (typeof obj.response === "string") return obj.response;
  if (typeof obj.result === "string") return obj.result;
  if (typeof obj.text === "string") return obj.text;
  if (obj.message && typeof (obj.message as Record<string, unknown>).content === "string") {
    return (obj.message as Record<string, unknown>).content as string;
  }
  return "";
}

function parseTranslationJson(rawText: string, targets: LangCode[]): Partial<Record<LangCode, string>> | null {
  let cleaned = (rawText || "").trim();
  cleaned = cleaned.replace(/<thought>[\s\S]*?<\/thought>/gi, "").trim();
  cleaned = cleaned.replace(/```(?:json)?/gi, "").replace(/```/g, "").trim();
  const start = cleaned.indexOf("{");
  const end = cleaned.lastIndexOf("}");
  if (start === -1 || end <= start) return null;
  try {
    const parsed = JSON.parse(cleaned.slice(start, end + 1)) as Record<string, unknown>;
    const out: Partial<Record<LangCode, string>> = {};
    let count = 0;
    for (const lang of targets) {
      const val = parsed[lang];
      if (typeof val === "string" && val.trim().length > 0) {
        out[lang] = val.trim();
        count++;
      }
    }
    return count === targets.length ? out : count > 0 ? out : null;
  } catch {
    return null;
  }
}

async function getTodayNeuronUsage(db: D1Database): Promise<{ key: string; neurons: number }> {
  const day = new Date().toISOString().slice(0, 10);
  const key = `ai_usage_${day}`;
  try {
    const row = await db
      .prepare("SELECT value_json FROM site_settings WHERE key = ?")
      .bind(key)
      .first<{ value_json: string }>();
    if (!row) return { key, neurons: 0 };
    const parsed = JSON.parse(row.value_json) as { neurons?: number };
    return { key, neurons: Number(parsed.neurons || 0) };
  } catch {
    return { key, neurons: 0 };
  }
}

async function recordNeuronUsage(db: D1Database, key: string, deltaNeurons: number, model: string): Promise<void> {
  const now = new Date().toISOString();
  try {
    const row = await db
      .prepare("SELECT value_json FROM site_settings WHERE key = ?")
      .bind(key)
      .first<{ value_json: string }>();
    let cur = { neurons: 0, calls: 0, byModel: {} as Record<string, number> };
    if (row) {
      const parsed = JSON.parse(row.value_json);
      cur = {
        neurons: Number(parsed.neurons || 0),
        calls: Number(parsed.calls || 0),
        byModel: typeof parsed.byModel === "object" && parsed.byModel ? parsed.byModel : {},
      };
    }
    cur.neurons = Math.round((cur.neurons + deltaNeurons) * 100) / 100;
    cur.calls += 1;
    cur.byModel[model] = Math.round(((cur.byModel[model] || 0) + deltaNeurons) * 100) / 100;
    await db
      .prepare(
        "INSERT INTO site_settings (key, value_json, updated_at) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at"
      )
      .bind(key, JSON.stringify(cur), now)
      .run();
  } catch {
    // Non-fatal metric error
  }
}

async function tryLocalTranslateGemma(
  env: TranslatorEnv,
  text: string,
  sourceLang: LangCode,
  targets: LangCode[]
): Promise<Partial<Record<LangCode, string>> | null> {
  const baseUrl = (env.LOCAL_TRANSLATE_URL || "").trim().replace(/\/+$/, "");
  if (!baseUrl) return null;
  const model = (env.LOCAL_TRANSLATE_MODEL || "translategemma:4b").trim();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (env.LOCAL_TRANSLATE_TOKEN) {
    headers["Authorization"] = `Bearer ${env.LOCAL_TRANSLATE_TOKEN}`;
  }
  const userPrompt = `Source language: ${sourceLang}\nTarget languages: ${targets.join(", ")}\nText:\n${text}\n\nReturn JSON object with keys ${targets.join(", ")} only.`;
  try {
    const resp = await fetch(`${baseUrl}/api/chat`, {
      method: "POST",
      headers,
      signal: AbortSignal.timeout(4500),
      body: JSON.stringify({
        model,
        stream: false,
        format: "json",
        options: { temperature: 0.1 },
        messages: [
          { role: "system", content: CULINARY_SYSTEM_PROMPT },
          { role: "user", content: userPrompt },
        ],
      }),
    });
    if (!resp.ok) return null;
    const data = await resp.json();
    const content = extractContentText(data);
    return parseTranslationJson(content, targets);
  } catch {
    return null;
  }
}

async function runWorkersAiChatJson(
  ai: Ai,
  model: string,
  text: string,
  sourceLang: LangCode,
  targets: LangCode[]
): Promise<{ parsed: Partial<Record<LangCode, string>> | null; estNeurons: number }> {
  const userPrompt = `Translate from "${sourceLang}" into ${targets.map((t) => `"${t}"`).join(" and ")}.\nMessage:\n"""\n${text}\n"""\nReturn ONLY a JSON object with keys ${targets.map((t) => `"${t}"`).join(", ")}.`;
  const payload: Record<string, unknown> = {
    messages: [
      { role: "system", content: CULINARY_SYSTEM_PROMPT },
      { role: "user", content: userPrompt },
    ],
    max_tokens: 900,
    temperature: 0.2,
  };
  if (model.includes("gemma-4")) {
    payload.chat_template_kwargs = { enable_thinking: false };
  }
  const res = await ai.run(model as keyof AiModels, payload);
  const outText = extractContentText(res);
  const parsed = parseTranslationJson(outText, targets);
  const usageObj = (res && typeof res === "object" ? (res as Record<string, unknown>).usage : null) as
    | { neurons?: number }
    | null;
  const inTokens = Math.max(80, Math.ceil((CULINARY_SYSTEM_PROMPT.length + userPrompt.length) / 3.2));
  const outTokens = Math.max(30, Math.ceil(outText.length / 3.0));
  const isLlama = model.includes("llama");
  const estNeurons =
    usageObj && typeof usageObj.neurons === "number"
      ? usageObj.neurons
      : isLlama
        ? inTokens * 0.024545 + outTokens * 0.077273
        : inTokens * 0.009091 + outTokens * 0.027273;
  return { parsed, estNeurons };
}

export async function translateText(
  env: TranslatorEnv,
  text: string,
  sourceLang: LangCode,
  targetLangs: LangCode[]
): Promise<TranslationResult> {
  const cleanText = (text || "").trim();
  const base: Partial<Record<LangCode, string>> = { [sourceLang]: cleanText };
  const targets = Array.from(new Set(targetLangs)).filter((l) => l !== sourceLang);
  if (!cleanText || targets.length === 0) {
    return { translations: base, provider: "none", capReached: false };
  }

  // Hook 0: Optional iMac local TranslateGemma 4B via Cloudflare Tunnel
  const localOut = await tryLocalTranslateGemma(env, cleanText, sourceLang, targets);
  if (localOut && targets.every((t) => !!localOut[t])) {
    return { translations: { ...base, ...localOut }, provider: `local:${env.LOCAL_TRANSLATE_MODEL || "translategemma:4b"}`, capReached: false };
  }

  // Soft-cap guard for free tier 10,000 Neurons/day
  const softCap = Number(env.DAILY_NEURON_SOFT_CAP || "9000");
  const { key: usageKey, neurons } = await getTodayNeuronUsage(env.DB);
  if (neurons >= softCap) {
    return { translations: base, provider: "soft-cap", capReached: true };
  }

  // Tier 1: Google Gemma 4 (Non-Chinese)
  const primaryModel = env.PRIMARY_AI_MODEL || "@cf/google/gemma-4-26b-a4b-it";
  try {
    const r1 = await runWorkersAiChatJson(env.AI, primaryModel, cleanText, sourceLang, targets);
    await recordNeuronUsage(env.DB, usageKey, r1.estNeurons, primaryModel);
    if (r1.parsed && targets.every((t) => !!r1.parsed![t])) {
      return { translations: { ...base, ...r1.parsed }, provider: primaryModel, capReached: false };
    }
    if (r1.parsed && Object.keys(r1.parsed).length > 0) {
      Object.assign(base, r1.parsed);
    }
  } catch (err) {
    console.warn("Primary translation error:", primaryModel, String(err));
  }

  const remainingAfterT1 = targets.filter((t) => !base[t]);
  if (remainingAfterT1.length === 0) {
    return { translations: base, provider: primaryModel, capReached: false };
  }

  // Tier 2: Meta Llama 4 Scout (Non-Chinese)
  const fallbackModel = env.FALLBACK_AI_MODEL || "@cf/meta/llama-4-scout-17b-16e-instruct";
  try {
    const r2 = await runWorkersAiChatJson(env.AI, fallbackModel, cleanText, sourceLang, remainingAfterT1);
    await recordNeuronUsage(env.DB, usageKey, r2.estNeurons, fallbackModel);
    if (r2.parsed) {
      Object.assign(base, r2.parsed);
      if (targets.every((t) => !!base[t])) {
        return { translations: base, provider: fallbackModel, capReached: false };
      }
    }
  } catch (err) {
    console.warn("Fallback1 translation error:", fallbackModel, String(err));
  }

  // Tier 3: Meta M2M100 1.2B NMT (Non-Chinese)
  const nmtModel = env.NMT_FALLBACK_MODEL || "@cf/meta/m2m100-1.2b";
  const remainingAfterT2 = targets.filter((t) => !base[t]);
  for (const tgt of remainingAfterT2) {
    try {
      const nmtRes = (await env.AI.run(nmtModel as keyof AiModels, {
        text: cleanText,
        source_lang: sourceLang,
        target_lang: tgt,
      } as Record<string, unknown>)) as { translated_text?: string };
      const est = Math.max(20, Math.ceil(cleanText.length / 3)) * 0.0621;
      await recordNeuronUsage(env.DB, usageKey, est, nmtModel);
      if (nmtRes?.translated_text?.trim()) {
        base[tgt] = nmtRes.translated_text.trim();
      }
    } catch (err) {
      console.warn("Fallback2 M2M100 error:", tgt, String(err));
    }
  }

  const usedProvider = targets.some((t) => !!base[t]) ? nmtModel : "failed";
  return { translations: base, provider: usedProvider, capReached: false };
}
