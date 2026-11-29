"""
Calibre · Labo — générateur de faux CV annotés.

Chaque CV est inventé de toutes pièces (aucune donnée réelle) puis découpé en mots.
Chaque mot reçoit une étiquette au format BIO :
  B-POSTE = premier mot d'un poste, I-POSTE = mots suivants, O = rien de particulier.
Le modèle apprendra à retrouver ces morceaux dans un vrai CV importé.

Usage :
  python generer_cv.py --nombre 20000          # crée data/train.jsonl et data/val.jsonl
  python generer_cv.py --apercu 2              # affiche 2 CV générés avec leurs étiquettes
"""
import argparse, json, os, random

ETIQUETTES = ["NOM", "TITRE", "EMAIL", "TEL", "VILLE", "LIEN", "RESUME", "SECTION",
              "POSTE", "ENTREPRISE", "LIEU", "DATES", "MISSION",
              "DIPLOME", "ECOLE", "COMPETENCE", "LANGUE", "INTERET"]
LABELS = ["O"] + [f"{p}-{e}" for e in ETIQUETTES for p in ("B", "I")]
RETOUR = "⏎"  # marque un retour à la ligne : la mise en page compte beaucoup dans un CV

PRENOMS = "Camille Léa Inès Sarah Yasmine Manon Chloé Emma Lina Nour Amina Jade Lucie Clara Sofia Maëlys Fatima Salomé Mohamed Lucas Hugo Adam Yanis Nathan Théo Rayan Karim Louis Enzo Mehdi Ilyes Tom Samuel Bilal Antoine Kevin Julien Thomas Mathis Noah Ibrahim".split()
NOMS = "Martin Bernard Dubois Thomas Robert Richard Petit Durand Leroy Moreau Simon Laurent Lefebvre Michel Garcia Benali Haddad Nguyen Rossi Lopez Fontaine Chevalier Mercier Blanc Guerin Boyer Garnier Faure Rousseau Mansouri Zerouati Diallo Traoré Kaya Silva Costa Morel Girard Andre Roux".split()
VILLES = "Paris Lyon Marseille Toulouse Nice Nantes Montpellier Strasbourg Bordeaux Lille Rennes Reims Béziers Nîmes Perpignan Grenoble Dijon Angers Tours Limoges Clermont-Ferrand Metz Rouen Caen Orléans Toulon Sète Narbonne Avignon Pau".split()
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
MOIS_C = "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split()

# Secteurs : (postes, entreprises, missions, compétences, diplômes)
SECTEURS = {
    "data": (["Data Analyst", "Analyste de données", "Data Scientist", "Chargé de reporting", "Business Analyst", "Analyste BI"],
             ["Capgemini", "Orange", "Decathlon", "BNP Paribas", "Société Générale", "Airbus", "Ubisoft", "Doctolib", "Leboncoin", "Sopra Steria"],
             ["Analysé les ventes mensuelles de {n} magasins", "Construit des tableaux de bord Power BI pour la direction", "Automatisé le reporting hebdomadaire en Python",
              "Nettoyé et fusionné des bases de {n} 000 lignes", "Rédigé des requêtes SQL pour le suivi des KPI", "Présenté les résultats aux équipes métier",
              "Réduit de {p} % le temps de production des rapports", "Modélisé la prévision des ventes"],
             ["SQL", "Python", "Power BI", "Excel", "Tableau", "Statistiques", "Machine learning", "Pandas", "R", "DAX", "ETL", "Data visualisation"],
             ["Master Data Science", "Licence Mathématiques", "BUT Science des données", "Master MIASHS", "École d'ingénieur informatique"]),
    "marketing": (["Chargé de marketing digital", "Community manager", "Chargée de communication", "Assistant marketing", "Traffic manager", "Content manager"],
                  ["L'Oréal", "Fnac Darty", "Sephora", "Publicis", "Havas", "Sézane", "Back Market", "Michelin", "Danone", "Lacoste"],
                  ["Géré les réseaux sociaux de la marque ({n} 000 abonnés)", "Créé des contenus Instagram et TikTok", "Lancé {n} campagnes Google Ads",
                   "Augmenté le taux d'engagement de {p} %", "Rédigé la newsletter mensuelle", "Organisé un événement pour {n}0 invités", "Analysé les performances avec Google Analytics"],
                  ["SEO", "Google Ads", "Canva", "Meta Business Suite", "Google Analytics", "Rédaction web", "WordPress", "Suite Adobe", "Emailing", "HubSpot"],
                  ["Master Marketing digital", "BTS Communication", "Licence Information-Communication", "Bachelor Marketing", "École de commerce"]),
    "sante": (["Infirmier", "Infirmière diplômée d'État", "Aide-soignante", "Auxiliaire de puériculture", "Préparateur en pharmacie", "Secrétaire médicale"],
              ["CHU de Montpellier", "AP-HP", "Clinique du Parc", "EHPAD Les Oliviers", "Hôpital privé Saint-Martin", "Pharmacie centrale", "Centre de santé municipal"],
              ["Assuré les soins de {n} patients par jour", "Préparé et administré les traitements", "Participé aux transmissions avec l'équipe médicale",
               "Accompagné les patients dans les gestes du quotidien", "Géré l'accueil et la prise de rendez-vous", "Mis à jour les dossiers de soins informatisés"],
              ["Soins infirmiers", "Hygiène hospitalière", "Gestes d'urgence", "AFGSU", "Dossier patient informatisé", "Pansements", "Prise de constantes", "Écoute"],
              ["Diplôme d'État d'infirmier", "Diplôme d'État d'aide-soignant", "BTS Diététique", "Bac ST2S", "Brevet professionnel de préparateur en pharmacie"]),
    "commerce": (["Conseiller de vente", "Vendeuse", "Responsable de rayon", "Chargé de clientèle", "Business developer", "Commercial terrain"],
                 ["Carrefour", "Leclerc", "Decathlon", "Zara", "Boulanger", "Leroy Merlin", "SFR", "Bouygues Telecom", "Intermarché", "Action"],
                 ["Conseillé et accompagné {n}0 clients par jour", "Atteint {p}0 % de l'objectif de vente mensuel", "Géré les stocks et les commandes fournisseurs",
                  "Mis en place les opérations promotionnelles", "Encadré une équipe de {n} vendeurs", "Prospecté {n}0 nouveaux clients professionnels", "Assuré l'encaissement et la clôture de caisse"],
                 ["Négociation", "Relation client", "Prospection", "CRM", "Salesforce", "Merchandising", "Gestion des stocks", "Encaissement", "Techniques de vente"],
                 ["BTS NDRC", "BTS MCO", "Bac pro Commerce", "Licence pro Commerce", "Bachelor Business"]),
    "batiment": (["Électricien", "Plombier chauffagiste", "Chef de chantier", "Maçon", "Conducteur de travaux", "Technicien de maintenance"],
                 ["Vinci", "Bouygues Construction", "Eiffage", "Spie", "Engie", "Colas", "Artisan Durand", "Dalkia"],
                 ["Réalisé l'installation électrique de {n} logements neufs", "Lu et interprété les plans d'exécution", "Encadré une équipe de {n} ouvriers",
                  "Assuré la maintenance préventive des installations", "Respecté les règles de sécurité sur chantier", "Suivi le planning et le budget du chantier"],
                 ["Habilitation électrique", "Lecture de plans", "CACES", "AutoCAD", "Normes NF C 15-100", "Soudure", "Plomberie", "Sécurité chantier"],
                 ["CAP Électricien", "Bac pro MELEC", "BTS Bâtiment", "DUT Génie civil", "Titre professionnel Plombier"]),
    "admin": (["Assistante administrative", "Assistant RH", "Comptable", "Gestionnaire de paie", "Office manager", "Assistante de direction"],
              ["KPMG", "Mairie de Béziers", "Crédit Agricole", "La Poste", "Adecco", "Manpower", "Cabinet Fiducial", "SNCF"],
              ["Géré l'agenda et les déplacements de la direction", "Traité {n}0 factures fournisseurs par mois", "Préparé les éléments de paie de {n}0 salariés",
               "Rédigé les comptes rendus de réunion", "Organisé le recrutement de {n} stagiaires", "Classé et archivé les dossiers du personnel"],
              ["Pack Office", "Excel", "Sage", "Cegid", "Comptabilité", "Paie", "Gestion administrative", "Rédaction", "SIRH"],
              ["BTS Comptabilité et gestion", "BTS Support à l'action managériale", "Licence AES", "DCG", "Master RH"]),
    "hotellerie": (["Serveur", "Commis de cuisine", "Réceptionniste", "Barman", "Chef de rang", "Cuisinier"],
                   ["Accor", "Novotel", "Ibis", "Flunch", "Courtepaille", "Restaurant Le Lys", "Hôtel du Port", "Sodexo", "Elior"],
                   ["Assuré le service de {n}0 couverts par soir", "Préparé les entrées et desserts", "Accueilli les clients à la réception",
                    "Géré les réservations et les encaissements", "Respecté les normes HACCP", "Formé {n} nouveaux employés"],
                   ["HACCP", "Service en salle", "Accueil client", "Anglais", "Mise en place", "Cocktails", "Opera PMS", "Travail en équipe"],
                   ["CAP Cuisine", "Bac pro Commercialisation et services en restauration", "BTS Management en hôtellerie-restauration", "CAP Service"]),
    "bio": (["Technicien de laboratoire", "Assistante ingénieur en biologie", "Stagiaire en biologie moléculaire", "Technicienne qualité", "Chargé de recherche clinique"],
            ["Sanofi", "Institut Pasteur", "CNRS", "Inserm", "bioMérieux", "Servier", "Laboratoire Cerba", "Université de Montpellier"],
            ["Réalisé des extractions d'ADN et des PCR", "Entretenu des cultures cellulaires", "Analysé {n}0 échantillons par semaine",
             "Rédigé les protocoles selon les bonnes pratiques de laboratoire", "Participé à un projet de recherche sur la résistance aux antibiotiques", "Présenté les résultats en réunion d'équipe"],
            ["PCR", "qPCR", "Culture cellulaire", "Microbiologie", "Western blot", "ImageJ", "R", "BPL", "Biochimie", "Statistiques"],
            ["Licence Biologie", "Master Biologie-Santé", "BUT Génie biologique", "BTS Analyses de biologie médicale", "Licence Sciences de la vie"]),
}
ECOLES = ["Université de Montpellier", "Université Paris-Saclay", "Sorbonne Université", "Université de Lyon", "IUT de Béziers", "Lycée Jean Moulin",
          "IFSI de Nîmes", "Université de Toulouse", "Kedge Business School", "CFA de l'Hérault", "Lycée Henri IV", "École 42", "IAE de Bordeaux", "Université de Perpignan"]
LANGUES = ["Anglais", "Espagnol", "Allemand", "Italien", "Arabe", "Portugais", "Chinois"]
NIVEAUX = ["A2", "B1", "B2", "C1", "C2", "courant", "notions", "bilingue", "langue maternelle", "intermédiaire", "TOEIC 850"]
INTERETS = ["Football", "Course à pied", "Lecture", "Photographie", "Bénévolat aux Restos du Cœur", "Jeux vidéo", "Musique", "Voyages", "Cuisine",
            "Natation", "Musculation", "Dessin", "Théâtre", "Échecs", "Randonnée", "Basket-ball", "Création de contenu YouTube"]
TITRES_SECTION = {
    "exp": ["EXPÉRIENCES PROFESSIONNELLES", "Expériences professionnelles", "EXPÉRIENCE", "Expérience", "Expérience professionnelle",
            "Parcours professionnel", "EXPERIENCES", "Expériences", "EXPÉRIENCE PROFESSIONNELLE", "Mon parcours"],
    "form": ["FORMATION", "Formation", "Formations", "DIPLÔMES", "Études et diplômes", "PARCOURS ACADÉMIQUE", "Formation et diplômes", "DIPLÔMES ET FORMATIONS"],
    "comp": ["COMPÉTENCES", "Compétences", "Compétences techniques", "SAVOIR-FAIRE", "Outils et compétences", "COMPETENCES", "Compétences clés", "ATOUTS"],
    "qual": ["QUALITÉS", "Qualités", "Savoir-être", "SAVOIR-ÊTRE", "Points forts"],
    "lang": ["LANGUES", "Langues"],
    "int": ["CENTRES D'INTÉRÊT", "Centres d'intérêt", "Loisirs", "INTÉRÊTS", "Activités", "Passions"],
    "prof": ["PROFIL", "Profil", "À propos", "Objectif professionnel", "À PROPOS DE MOI", "Présentation"],
    "contact": ["CONTACT", "Contact", "COORDONNÉES", "Coordonnées", "INFORMATIONS"],
}
PUCES = ["- ", "• ", "* ", "– ", "▪ ", "", "", "●", "✓", "➢"]
QUALITES = ["Rigueur", "Autonomie", "Organisation", "Écoute", "Esprit d'équipe", "Sens des responsabilités", "Adaptabilité", "Ponctualité",
            "Dynamisme", "Curiosité", "Patience", "Discrétion", "Respect de la confidentialité", "Gestion du stress", "Polyvalence"]
CONTRATS = ["CDI", "CDD", "Stage", "Alternance", "Intérim", "Saisonnier", "Mission d'intérim", "Contrat d'apprentissage", "Temps partiel", "Exercice libéral", "Freelance", "Bénévolat"]

# Une mission écrite avec un verbe peut aussi s'écrire avec un nom (« Géré » -> « Gestion de »)
NOMINAL = {"Géré": "Gestion de", "Analysé": "Analyse de", "Construit": "Construction de", "Automatisé": "Automatisation de",
           "Nettoyé": "Nettoyage de", "Rédigé": "Rédaction de", "Présenté": "Présentation de", "Réduit": "Réduction de",
           "Modélisé": "Modélisation de", "Créé": "Création de", "Lancé": "Lancement de", "Augmenté": "Augmentation de",
           "Organisé": "Organisation de", "Assuré": "Prise en charge de", "Préparé": "Préparation de", "Participé": "Participation",
           "Accompagné": "Accompagnement de", "Mis à jour": "Mise à jour de", "Conseillé et accompagné": "Conseil et accompagnement de",
           "Atteint": "Atteinte de", "Mis en place": "Mise en place de", "Encadré": "Encadrement de", "Prospecté": "Prospection de",
           "Réalisé": "Réalisation de", "Lu et interprété": "Lecture et interprétation de", "Respecté": "Respect de", "Suivi": "Suivi de",
           "Traité": "Traitement de", "Classé et archivé": "Classement et archivage de", "Accueilli": "Accueil de", "Formé": "Formation de",
           "Entretenu": "Entretien de", "Préparé et administré": "Préparation et administration de", "Géré l'accueil": "Gestion de l'accueil",
           "Assuré l'encaissement": "Encaissement"}
INFINITIF = {"Géré": "Gérer", "Analysé": "Analyser", "Créé": "Créer", "Rédigé": "Rédiger", "Organisé": "Organiser", "Assuré": "Assurer",
             "Préparé": "Préparer", "Réalisé": "Réaliser", "Accompagné": "Accompagner", "Participé": "Participer", "Suivi": "Suivre",
             "Traité": "Traiter", "Accueilli": "Accueillir", "Formé": "Former", "Encadré": "Encadrer", "Présenté": "Présenter"}
EXTRA_MISSIONS = {  # formulations libres, plus longues, comme dans de vrais CV
    "sante": ["Repérage des signes d'aggravation et alerte du médecin", "Réalisation des soins techniques : injections, perfusions et pansements",
              "Éducation thérapeutique du patient diabétique et de son entourage", "Tenue du dossier de soins et des transmissions écrites",
              "Gestion du stock de médicaments et du matériel médical", "Soutien psychologique des patients et de leurs proches",
              "Aide aux gestes de la vie quotidienne : repas, toilette, mobilité", "Encadrement des étudiants infirmiers en stage"],
    "commerce": ["Accueil, conseil et fidélisation d'une clientèle exigeante", "Tenue de caisse et gestion des retours", "Réception des livraisons et mise en rayon"],
    "admin": ["Saisie et suivi des commandes dans l'ERP", "Standard téléphonique et accueil physique des visiteurs", "Préparation des déclarations sociales mensuelles"],
    "bio": ["Préparation des milieux de culture et des solutions tampons", "Maintenance des appareils de laboratoire", "Saisie des résultats dans le LIMS"],
}


def nominaliser(m, r):
    for v in sorted(NOMINAL, key=len, reverse=True):
        if m.startswith(v + " ") and r.random() < .5:
            reste = m[len(v) + 1:]
            n = NOMINAL[v]
            if n.endswith(" de"):
                for a, b in (("les ", "des "), ("le ", "du "), ("la ", "de la "), ("l'", "de l'"), ("des ", "de "), ("un ", "d'un "), ("une ", "d'une ")):
                    if reste.startswith(a):
                        return n[:-3] + " " + b + reste[len(a):]
                return n + " " + reste
            return n + " " + reste
        if m.startswith(v + " ") and v in INFINITIF and r.random() < .3:
            return INFINITIF[v] + m[len(v):]
    return m


def date(r):
    a = r.randint(2005, 2025)
    m1 = r.randint(1, 12); a2 = a + r.randint(0, 3); m2 = r.randint(m1, 12) if a2 == a else r.randint(1, 12)
    style = r.randint(0, 6)
    if style == 0: return f"{a}", f"{a2}"
    if style == 1: return f"{MOIS[m1-1].capitalize()} {a}", f"{MOIS[m2-1].capitalize()} {a2}"
    if style == 2: return f"{m1:02d}/{a}", f"{m2:02d}/{a2}"
    if style == 3: return f"{MOIS_C[m1-1]} {a}", r.choice(["aujourd'hui", "Aujourd'hui", "en cours", "présent", f"{MOIS_C[m2-1]} {a2}"])
    if style == 4: return f"{MOIS[m1-1]}", f"{MOIS[m2-1]} {a}"
    if style == 5: return f"{MOIS[m1-1]} {a}", f"{MOIS[m2-1]} {a2}"
    return f"Depuis {MOIS[m1-1]} {a}", None


def plage(r):
    d, f = date(r)
    if f is None: return d
    return r.choice([f"{d} – {f}", f"{d} - {f}", f"{d} à {f}", f"De {d} à {f}", f"{d} / {f}", f"{d} — {f}", f"{d} > {f}"])


def duree(r):
    a, m = r.randint(0, 9), r.randint(1, 11)
    return r.choice([f"({a} ans et {m} mois)", f"({m} mois)", f"· {a} ans", f"({a} an{'s' if a > 1 else ''})"]) if a else f"({m} mois)"


def tel(r):
    n = [r.choice(["06", "07"])] + [f"{r.randint(0, 99):02d}" for _ in range(4)]
    return r.choice([" ".join(n), ".".join(n), "".join(n), "-".join(n), "+33 " + n[0][1] + " " + " ".join(n[1:]), "+33" + "".join(n)[1:]])


L = list  # une ligne = liste de (texte, étiquette)


def couper(ligne, r, largeur):
    """Coupe une ligne trop longue en plusieurs, comme un vrai PDF : la suite garde l'étiquette (I-)."""
    mots = [(w, e, i == 0) for t, e in ligne for i, w in enumerate(t.split())]
    if len(mots) <= largeur or r.random() < .35: return [ligne_mots(mots)]
    out, cour = [], []
    for m in mots:
        cour.append(m)
        if len(cour) >= largeur and r.random() < .7:
            out.append(cour); cour = []
    if cour: out.append(cour)
    return [ligne_mots(x) for x in out]


def ligne_mots(mots):
    # garde l'info « premier mot du morceau » pour reconstruire B-/I- après coupure
    return [(("\x00" if premier else "\x03") + w, e) for w, e, premier in mots]


def entete_lignes(r, prenom, nom, titre, s):
    lignes = []
    if r.random() < .25:
        lignes.append(L([(prenom.upper() if r.random() < .5 else prenom, "NOM")]))
        lignes.append(L([("\x01" + nom.upper(), "NOM")]))  # \x01 : suite du même nom sur la ligne suivante
    else:
        lignes.append(L([(r.choice([f"{prenom} {nom}", f"{prenom} {nom.upper()}", f"{prenom.upper()} {nom.upper()}", f"{nom.upper()} {prenom}"]), "NOM")]))
    if titre:
        lignes.append(L([(r.choice(["", "", "Recherche alternance –", "Candidature :", "Objectif :"]), None), (titre, "TITRE")]))
        if r.random() < .3:
            lignes.append(L([(f"{r.randint(1, 20)} ans d'expérience", None)]))
    return lignes


def contact_lignes(r, prenom, nom, ville, une_ligne):
    email = f"{prenom.lower()}{r.choice(['.', '', '_'])}{nom.lower()}{r.choice(['', '', str(r.randint(1, 99))])}@{r.choice(['gmail.com', 'outlook.fr', 'hotmail.fr', 'yahoo.fr', 'icloud.com', 'orange.fr', 'free.fr'])}"
    for a, b in (("ë", "e"), ("é", "e"), ("ï", "i"), ("è", "e")): email = email.replace(a, b)
    items = [(email, "EMAIL"), (tel(r), "TEL"),
             (r.choice([ville, f"{ville} ({r.randint(10, 95)})", f"{r.randint(10, 95)}{r.randint(0, 9)}00 {ville}", f"{r.randint(1, 120)} rue {r.choice(['Victor Hugo', 'de la Paix', 'Jean Jaurès', 'des Lilas'])}, {r.randint(10, 95)}{r.randint(0, 9)}00 {ville}"]), "VILLE")]
    if r.random() < .4: items.append((f"linkedin.com/in/{prenom.lower()}-{nom.lower()}", "LIEN"))
    bruit = []
    if r.random() < .35: bruit.append((f"{r.randint(18, 58)} ans", None))
    if r.random() < .35: bruit.append((r.choice(["Permis B", "Permis B, véhiculé", "Véhiculée", "Permis B – véhicule personnel"]), None))
    if r.random() < .1: bruit.append(("Nationalité française", None))
    tout = items + bruit
    r.shuffle(tout)
    if une_ligne:
        sep = r.choice(["|", "·", "–", "/", "•"]); morceaux = []
        for i, c in enumerate(tout):
            if i: morceaux.append((sep, None))
            morceaux.append(c)
        return [L(morceaux)]
    pref = {"EMAIL": ["E-mail :", "Mail :"], "TEL": ["Tél :", "Téléphone :"], "VILLE": ["Adresse :", "Ville :"], "LIEN": ["LinkedIn :"]}
    return [L([(r.choice(pref[e]) if e in pref and r.random() < .3 else "", None), (t, e)]) for t, e in tout]


def exp_lignes(r, s):
    postes, entreprises, missions, comps, diplomes = SECTEURS[s]
    lignes = []
    pool = missions + EXTRA_MISSIONS.get(s, [])
    for _ in range(r.randint(1, 4)):
        p, e, d, lieu = r.choice(postes), r.choice(entreprises), plage(r), r.choice(VILLES)
        extra = []
        if r.random() < .35: extra.append((r.choice(CONTRATS), None))
        if r.random() < .3: extra.append((duree(r), None))
        f = r.randint(0, 6)
        if f == 0: lignes.append(L([(d, "DATES"), (p, "POSTE"), (",", None), (e, "ENTREPRISE")] + extra))
        elif f == 1: lignes.append(L([(p, "POSTE"), ("–", None), (e, "ENTREPRISE"), ("(", None), (lieu, "LIEU"), (")", None), ("|", None), (d, "DATES")] + extra))
        elif f == 2: lignes += [L([(p, "POSTE")]), L([(e, "ENTREPRISE"), (",", None), (lieu, "LIEU")]), L([(d, "DATES")] + extra)]
        elif f == 3: lignes += [L([(e.upper(), "ENTREPRISE"), ("–", None), (lieu, "LIEU")]), L([(p, "POSTE"), (d, "DATES")])]
        elif f == 4: lignes += [L([(d, "DATES")]), L([(p, "POSTE"), ("chez", None), (e, "ENTREPRISE")])]
        elif f == 5: lignes += [L([(p, "POSTE")]), L([(e, "ENTREPRISE"), (r.choice(["·", "-", ","]), None), (lieu, "LIEU"), (r.choice(["—", "|", ""]), None), (d, "DATES")] + extra)]
        else: lignes += [L([(p, "POSTE"), (r.choice(["", "–"]), None)] + [(c, None) for c, _ in extra[:1]]), L([(e, "ENTREPRISE"), (",", None), (lieu, "LIEU")]), L([(d, "DATES")] + extra[1:])]
        puce = r.choice(PUCES)
        for m in r.sample(pool, min(len(pool), r.randint(1, 6))):
            m = nominaliser(m.format(n=r.randint(2, 9), p=r.randint(10, 45)), r)
            if r.random() < .25: m += r.choice([" et suivi régulier des résultats", " en lien avec l'équipe pluridisciplinaire", " dans le respect des procédures", " pour une prise en charge optimale"])
            lignes += couper(L([(puce.strip(), None) if puce.strip() else ("", None), (m, "MISSION")]), r, r.randint(6, 11))
    return lignes


def form_lignes(r, s):
    diplomes = SECTEURS[s][4]; lignes = []
    for _ in range(r.randint(1, 3)):
        dip, eco = r.choice(diplomes), r.choice(ECOLES)
        d = plage(r) if r.random() < .6 else str(r.randint(2004, 2027))
        f = r.randint(0, 3)
        if f == 0: lignes.append(L([(d, "DATES"), (dip, "DIPLOME"), (",", None), (eco, "ECOLE")]))
        elif f == 1: lignes += [L([(dip, "DIPLOME"), ("–", None), (eco, "ECOLE")]), L([(d, "DATES")])]
        elif f == 2: lignes += [L([(eco, "ECOLE")]), L([(dip, "DIPLOME"), (r.choice(["", "– mention Bien", "(en cours)"]), None), (d, "DATES")])]
        else: lignes.append(L([(dip, "DIPLOME"), ("—", None), (eco, "ECOLE"), (",", None), (r.choice(VILLES), "LIEU"), (f"({d})", "DATES")]))
    return lignes


def liste_lignes(r, items, etiq, une_ligne):
    if une_ligne:
        m = []
        for i, c in enumerate(items):
            if i: m.append((r.choice([",", "·", "|", "/"]), None))
            m.append((c, etiq))
        return couper(L(m), r, r.randint(5, 10))
    puce = r.choice(PUCES).strip()
    return [l for c in items for l in couper(L([(puce, None), (c, etiq)]), r, r.randint(3, 5))]


def faux_cv(r):
    s = r.choice(list(SECTEURS))
    postes, entreprises, missions, comps, diplomes = SECTEURS[s]
    prenom, nom, ville = r.choice(PRENOMS), r.choice(NOMS), r.choice(VILLES)
    titre = r.choice(postes) + r.choice(["", "", " junior", " en alternance", " (H/F)", " diplômée d'État" if s == "sante" else ""]) if r.random() < .85 else ""
    deux_colonnes = r.random() < .45
    sec = lambda k: L([(r.choice(TITRES_SECTION[k]), "SECTION")])

    profil = []
    if r.random() < .55:
        texte = (f"{r.choice(['Motivée', 'Rigoureux', 'Dynamique', 'Curieuse', 'Passionné'])} et {r.choice(['autonome', 'organisée', 'polyvalent', 'à l écoute'])}, "
                 f"{r.choice(['je recherche', 'je souhaite rejoindre', 'je mets à profit mon expérience pour'])} un poste de {r.choice(postes).lower()} "
                 f"afin de {r.choice(['développer mes compétences en', 'mettre à profit ma maîtrise de', 'contribuer grâce à mon expertise en'])} {r.choice(comps).lower()}.")
        profil = [sec("prof")] + couper(L([(texte, "RESUME")]), r, r.randint(7, 13))
    comp_items = r.sample(comps, r.randint(3, min(8, len(comps))))
    qual_items = r.sample(QUALITES, r.randint(2, 5)) if r.random() < .5 else []
    langues = [f"{l} {r.choice([':', '–', '-', '·', ''])} {r.choice(NIVEAUX)}" for l in r.sample(LANGUES + ["Français"], r.randint(1, 3))]
    interets = r.sample(INTERETS, r.randint(1, 4))

    blocs_principaux = {"exp": [sec("exp")] + exp_lignes(r, s), "form": [sec("form")] + form_lignes(r, s)}
    blocs_listes = {"comp": [sec("comp")] + liste_lignes(r, comp_items, "COMPETENCE", not deux_colonnes and r.random() < .5),
                    "lang": [sec("lang")] + [L([(x, "LANGUE")]) for x in langues],
                    "int": [sec("int")] + liste_lignes(r, interets, "INTERET", r.random() < .6)}
    if qual_items: blocs_listes["qual"] = [sec("qual")] + liste_lignes(r, qual_items, "COMPETENCE", r.random() < .4)

    if not deux_colonnes:
        lignes = entete_lignes(r, prenom, nom, titre, s) + contact_lignes(r, prenom, nom, ville, r.random() < .5) + profil
        ordre = list(blocs_principaux) + list(blocs_listes); r.shuffle(ordre)
        for k in ordre: lignes += blocs_principaux.get(k) or blocs_listes[k]
    else:
        # Colonne latérale (contact, compétences, langues…) + colonne principale, puis mélange comme une extraction PDF
        cote = ([sec("contact")] if r.random() < .7 else []) + contact_lignes(r, prenom, nom, ville, False)
        ks = list(blocs_listes); r.shuffle(ks)
        for k in ks: cote += blocs_listes[k]
        princ = entete_lignes(r, prenom, nom, titre, s) + profil
        ks = list(blocs_principaux); r.shuffle(ks)
        for k in ks: princ += blocs_principaux[k]
        mode = r.random()
        if mode < .3: lignes = cote + princ
        elif mode < .55: lignes = princ + cote
        elif mode < .85:  # entrelacement ligne à ligne
            lignes, i, j = [], 0, 0
            while i < len(cote) or j < len(princ):
                if j >= len(princ) or (i < len(cote) and r.random() < len(cote) / (len(cote) + len(princ))): lignes.append(cote[i]); i += 1
                else: lignes.append(princ[j]); j += 1
        else:  # les deux colonnes collées sur une même ligne
            lignes = [a + b for a, b in zip(cote, princ)] + cote[len(princ):] + princ[len(cote):]
    return aplatir(lignes)


def aplatir(lignes):
    """Transforme les lignes en mots + étiquettes B-/I-. Une ligne venue de couper() marque ses débuts de morceau avec \\x00."""
    tokens, labels = [], []
    for ligne in lignes:
        coupe = any(t.startswith(("\x00", "\x03")) for t, _ in ligne)
        for texte, etiq in ligne:
            suite = texte.startswith("\x01")
            for i, mot in enumerate(texte.lstrip("\x01").split()):
                premier = mot.startswith("\x00")
                mot = mot.lstrip("\x00\x03")
                if not mot: continue
                tokens.append(mot)
                if etiq is None:
                    labels.append("O"); continue
                debut = premier if coupe else (i == 0 and not suite)
                labels.append(f"{'B' if debut else 'I'}-{etiq}")
        tokens.append(RETOUR); labels.append("O")
    texte = " ".join(tokens).replace(f" {RETOUR} ", "\n").replace(RETOUR, "\n")
    return {"tokens": tokens, "labels": labels, "texte": texte}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nombre", type=int, default=20000)
    ap.add_argument("--graine", type=int, default=42)
    ap.add_argument("--apercu", type=int, default=0)
    a = ap.parse_args()
    r = random.Random(a.graine)
    if a.apercu:
        for _ in range(a.apercu):
            cv = faux_cv(r)
            print(cv["texte"], "\n" + "-" * 60)
            print(" ".join(f"{t}/{l}" for t, l in zip(cv["tokens"], cv["labels"]) if l != "O")[:600], "\n" + "=" * 60)
        return
    os.makedirs("data", exist_ok=True)
    n_val = max(200, a.nombre // 10)
    for fichier, n in (("data/train.jsonl", a.nombre), ("data/val.jsonl", n_val)):
        with open(fichier, "w", encoding="utf-8") as f:
            for _ in range(n):
                cv = faux_cv(r)
                f.write(json.dumps({"tokens": cv["tokens"], "labels": cv["labels"]}, ensure_ascii=False) + "\n")
        print(f"{fichier} : {n} CV")
    with open("data/labels.json", "w") as f:
        json.dump(LABELS, f)


if __name__ == "__main__":
    main()
