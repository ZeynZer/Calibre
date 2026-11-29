# Calibre

Plateforme gratuite pour adapter son CV aux logiciels de tri (ATS) : analyse des offres, score de compatibilité, mots-clés manquants, éditeur avec aperçu A4, export PDF, lettre de motivation et check-list pro.

- Site : GitHub Pages (`index.html`, aucune compilation).
- Offres réelles : fonction Supabase `supabase/functions/calibre-offres` (API Offres d'emploi v2 de France Travail).
  Secrets à définir dans Supabase → Edge Functions → Secrets : `FT_CLIENT_ID`, `FT_CLIENT_SECRET`.
- Aucune donnée de CV n'est envoyée à un serveur : tout est traité dans le navigateur (sauvegarde locale).
