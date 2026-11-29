// Calibre — accès à Claude (API Anthropic) pour l'analyse et la réécriture des CV.
// Secrets : ANTHROPIC_API_KEY (obligatoire), CALIBRE_CODE (code d'accès conseillé).
import "jsr:@supabase/functions-js/edge-runtime.d.ts";

const ORIGINES = ["https://zeynzer.github.io", "https://zeynzer.com", "https://www.zeynzer.com"];
const autorise = (o: string | null) =>
  !!o && (ORIGINES.includes(o) || /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(o));
const cors = (o: string | null) => ({
  "Access-Control-Allow-Origin": autorise(o) ? o! : ORIGINES[0],
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "content-type, authorization, apikey, x-client-info",
  "Vary": "Origin",
});

const MODELES: Record<string, string> = {
  quick: "claude-haiku-5-5",
  default: "claude-sonnet-5-5",
  complex: "claude-sonnet-5-5",
};

// Limites en mémoire : 15 requêtes / 10 min par IP, 300 / jour pour l'instance
const parIp = new Map<string, number[]>();
let jour = { date: "", n: 0 };
function limite(ip: string): string | null {
  const now = Date.now(), d = new Date().toISOString().slice(0, 10);
  if (jour.date !== d) jour = { date: d, n: 0 };
  if (jour.n >= 300) return "Limite quotidienne atteinte, réessaie demain.";
  const t = (parIp.get(ip) ?? []).filter((x) => now - x < 600_000);
  if (t.length >= 15) return "Trop de demandes, attends quelques minutes.";
  t.push(now); parIp.set(ip, t); jour.n++;
  return null;
}

Deno.serve(async (req) => {
  const origin = req.headers.get("origin");
  const h = { ...cors(origin), "Content-Type": "application/json" };
  const rep = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: h });
  if (req.method === "OPTIONS") return new Response("ok", { headers: h });
  if (req.method !== "POST") return rep({ erreur: "POST uniquement" }, 405);
  if (origin && !autorise(origin)) return rep({ erreur: "Origine non autorisée" }, 403);

  const cle = Deno.env.get("ANTHROPIC_API_KEY");
  const CODE = Deno.env.get("CALIBRE_CODE") ?? "";
  const b = await req.json().catch(() => ({}));
  const codeOk = !CODE || String(b.code ?? "") === CODE;

  if (b.ping) return rep({ ia: !!cle, codeRequis: !!CODE, codeOk });
  if (!cle) return rep({ erreur: "IA non configurée", code: "unavailable" }, 503);
  if (!codeOk) return rep({ erreur: "Code d'accès incorrect", code: "bad_code" }, 401);

  const ip = req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ?? "?";
  const stop = limite(ip);
  if (stop) return rep({ erreur: stop, code: "rate_limited" }, 429);

  const prompt = String(b.prompt ?? "");
  if (!prompt || prompt.length > 40_000) return rep({ erreur: "Demande vide ou trop longue" }, 400);
  const model = MODELES[String(b.tier)] ?? MODELES.default;

  try {
    const r = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: { "x-api-key": cle, "anthropic-version": "2023-06-01", "content-type": "application/json" },
      body: JSON.stringify({
        model,
        max_tokens: 4096,
        system: "Tu es l'assistant de Calibre, un outil français d'aide à la rédaction de CV et de candidatures. Tu ne traites que des demandes liées aux CV, offres d'emploi et lettres de motivation. Tu n'inventes jamais de faits sur le candidat.",
        messages: [{ role: "user", content: prompt }],
      }),
    });
    const j = await r.json();
    if (!r.ok) {
      console.error(j);
      return rep({ erreur: j?.error?.message ?? "Erreur de l'API", code: r.status === 429 ? "rate_limited" : "unavailable" }, 502);
    }
    const text = (j.content ?? []).filter((c: { type: string }) => c.type === "text").map((c: { text: string }) => c.text).join("");
    return rep({ text, modele: model, usage: j.usage });
  } catch (e) {
    console.error(e);
    return rep({ erreur: "IA injoignable", code: "unavailable" }, 502);
  }
});
