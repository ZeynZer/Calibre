# Calibre

Plateforme gratuite pour adapter son CV aux logiciels de tri (ATS) : analyse des offres, score de compatibilité, mots-clés manquants, éditeur avec aperçu A4, export PDF, lettre de motivation et check-list pro.

- Site : GitHub Pages (`index.html`, aucune compilation).
- Offres réelles : fonction Supabase `supabase/functions/calibre-offres` (API Offres d'emploi v2 de France Travail).
  Secrets à définir dans Supabase → Edge Functions → Secrets : `FT_CLIENT_ID`, `FT_CLIENT_SECRET`.
- IA (Claude) : fonction Supabase `supabase/functions/calibre-ia`. Secrets : `ANTHROPIC_API_KEY` et `CALIBRE_CODE` (code d'accès à donner aux personnes autorisées). Sans code valide, le site reste en mode local.
- Labo : `labo/` contient le générateur de faux CV et l'entraînement d'un mini-modèle qui découpe les CV dans le navigateur.
- Aucune donnée de CV n'est envoyée à un serveur : tout est traité dans le navigateur (sauvegarde locale).
