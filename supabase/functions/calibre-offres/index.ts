// Calibre — recherche d'offres France Travail (API Offres d'emploi v2)
// Les identifiants restent ici, côté serveur : secrets FT_CLIENT_ID et FT_CLIENT_SECRET.
import "jsr:@supabase/functions-js/edge-runtime.d.ts";

// Nouveau serveur d'authentification (l'ancien, entreprise.francetravail.fr, est en incident) ; l'ancien reste en secours
const TOKEN_URLS = [
  "https://authentification-partenaire.francetravail.io/connexion/oauth2/access_token?realm=%2Fpartenaire",
  "https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=%2Fpartenaire",
];
const SEARCH_URL = "https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search";

const ORIGINES = [
  "https://zeynzer.github.io",
  "https://zeynzer.com",
  "https://www.zeynzer.com",
];
const autorise = (o: string | null) =>
  !!o && (ORIGINES.includes(o) || /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(o));

const cors = (o: string | null) => ({
  "Access-Control-Allow-Origin": autorise(o) ? o! : ORIGINES[0],
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "content-type, authorization, apikey, x-client-info",
  "Vary": "Origin",
});

// Jeton gardé en mémoire tant qu'il est valide
let jeton: { valeur: string; expire: number } | null = null;
async function getToken(): Promise<string> {
  if (jeton && Date.now() < jeton.expire) return jeton.valeur;
  // .trim() : un espace ou un retour à la ligne copié avec la clé suffit à faire échouer la connexion
  const id = (Deno.env.get("FT_CLIENT_ID") ?? "").trim(), secret = (Deno.env.get("FT_CLIENT_SECRET") ?? "").trim();
  if (!id || !secret) throw new Error("Secrets FT_CLIENT_ID / FT_CLIENT_SECRET manquants dans Supabase");
  // On essaie les formulations de « scope » utilisées par France Travail selon l'ancienneté de l'application
  const scopes = ["api_offresdemploiv2 o2dsoffre", "api_offresdemploiv2", `application_${id} api_offresdemploiv2 o2dsoffre`];
  let derniere = "";
  for (const TOKEN_URL of TOKEN_URLS) for (const scope of scopes) {
    const r = await fetch(TOKEN_URL, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ grant_type: "client_credentials", client_id: id, client_secret: secret, scope }),
    });
    const texte = await r.text();
    if (r.ok) {
      const j = JSON.parse(texte);
      jeton = { valeur: j.access_token, expire: Date.now() + ((j.expires_in ?? 1200) - 60) * 1000 };
      console.log(`Connexion France Travail OK (${new URL(TOKEN_URL).host}, scope « ${scope} »)`);
      return jeton.valeur;
    }
    let err = "";
    try { const j = JSON.parse(texte); err = [j.error, j.error_description].filter(Boolean).join(" : "); } catch { err = texte.slice(0, 200); }
    derniere = `${r.status} ${err}`;
    console.error(`Connexion France Travail refusée (${new URL(TOKEN_URL).host}, scope « ${scope} ») : ${derniere} (identifiant de ${id.length} caractères, clé de ${secret.length} caractères)`);
    if (/invalid_client/i.test(err)) break; // identifiants refusés par ce serveur : on passe au serveur suivant
  }
  const aide = /invalid_client/i.test(derniere) ? "identifiants refusés, ou aucune API souscrite pour l'application (l'API Offres d'emploi v2 est désormais sur demande)"
    : /scope/i.test(derniere) ? "l'application n'est pas abonnée à l'API Offres d'emploi v2"
    : "voir les journaux de la fonction";
  throw new Error(`Authentification France Travail refusée (${derniere}) : ${aide}`);
}

// Limite simple : 30 recherches par minute et par IP
const compteur = new Map<string, { n: number; t: number }>();
function tropDeRequetes(ip: string) {
  const now = Date.now(), c = compteur.get(ip);
  if (!c || now - c.t > 60_000) { compteur.set(ip, { n: 1, t: now }); return false; }
  c.n++; return c.n > 30;
}

const CONTRATS: Record<string, string> = { CDI: "CDI", CDD: "CDD", "Intérim": "MIS", Interim: "MIS", Freelance: "LIB" };

// deno-lint-ignore no-explicit-any
const lib = (a: any[] | undefined, k = "libelle") => (a ?? []).map((x) => x?.[k]).filter(Boolean);

async function chercher(params: URLSearchParams) {
  const r = await fetch(`${SEARCH_URL}?${params}`, {
    headers: { Authorization: `Bearer ${await getToken()}`, Accept: "application/json" },
  });
  if (r.status === 204) return { status: 200, resultats: [] };
  if (!r.ok) return { status: r.status, resultats: [] };
  const j = await r.json();
  return { status: 200, resultats: j.resultats ?? [] };
}

Deno.serve(async (req) => {
  const origin = req.headers.get("origin");
  const h = { ...cors(origin), "Content-Type": "application/json" };
  if (req.method === "OPTIONS") return new Response("ok", { headers: h });
  if (req.method !== "POST") return new Response(JSON.stringify({ erreur: "POST uniquement" }), { status: 405, headers: h });
  if (origin && !autorise(origin)) return new Response(JSON.stringify({ erreur: "Origine non autorisée" }), { status: 403, headers: h });
  const ip = req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ?? "?";
  if (tropDeRequetes(ip)) return new Response(JSON.stringify({ erreur: "Trop de recherches, réessaie dans une minute." }), { status: 429, headers: h });

  try {
    const b = await req.json().catch(() => ({}));
    const motsCles = String(b.motsCles ?? "").replace(/[^\p{L}\p{N} ,+#.-]/gu, " ").trim().slice(0, 80);
    if (!motsCles) return new Response(JSON.stringify({ erreur: "motsCles requis" }), { status: 400, headers: h });
    const n = Math.min(Math.max(parseInt(b.nombre) || 10, 1), 30);
    const p = new URLSearchParams({ motsCles, range: `0-${n - 1}` });
    const dep = String(b.departement ?? "").trim();
    if (/^(\d{2}|2A|2B|97\d)$/i.test(dep)) p.set("departement", dep.toUpperCase());
    const contrat = String(b.contrat ?? "");
    if (CONTRATS[contrat]) p.set("typeContrat", CONTRATS[contrat]);

    let res;
    if (contrat === "Alternance") {
      // Apprentissage (E2) et professionnalisation (FS) ; repli sur le mot-clé si le filtre est refusé
      const pa = new URLSearchParams(p); pa.set("natureContrat", "E2,FS");
      res = await chercher(pa);
      if (res.status !== 200) { p.set("motsCles", `${motsCles},alternance`); res = await chercher(p); }
    } else res = await chercher(p);
    if (res.status !== 200) throw new Error(`Recherche France Travail en erreur (${res.status})`);

    // deno-lint-ignore no-explicit-any
    const offres = res.resultats.map((o: any) => ({
      id: o.id,
      intitule: o.intitule ?? "",
      entreprise: o.entreprise?.nom ?? "",
      lieu: o.lieuTravail?.libelle ?? "",
      contrat: o.typeContratLibelle ?? o.typeContrat ?? "",
      experience: o.experienceLibelle ?? "",
      description: o.description ?? "",
      competences: lib(o.competences),
      qualites: lib(o.qualitesProfessionnelles),
      formations: (o.formations ?? []).map((f: { niveauLibelle?: string; domaineLibelle?: string }) =>
        [f.niveauLibelle, f.domaineLibelle].filter(Boolean).join(" – ")).filter(Boolean),
      langues: lib(o.langues),
      permis: lib(o.permis),
      date: o.dateCreation ?? "",
      url: o.origineOffre?.urlOrigine ?? `https://candidat.francetravail.fr/offres/recherche/detail/${o.id}`,
    }));
    return new Response(JSON.stringify({ offres }), { headers: h });
  } catch (e) {
    console.error(e);
    return new Response(JSON.stringify({ erreur: (e as Error).message }), { status: 502, headers: h });
  }
});
