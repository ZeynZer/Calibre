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
    "exp": ["EXPÉRIENCES PROFESSIONNELLES", "Expériences professionnelles", "EXPÉRIENCE", "Expérience", "Parcours professionnel", "EXPERIENCES", "Expériences"],
    "form": ["FORMATION", "Formation", "Formations", "DIPLÔMES", "Études et diplômes", "PARCOURS ACADÉMIQUE", "Formation et diplômes"],
    "comp": ["COMPÉTENCES", "Compétences", "Compétences techniques", "SAVOIR-FAIRE", "Outils et compétences", "COMPETENCES"],
    "lang": ["LANGUES", "Langues"],
    "int": ["CENTRES D'INTÉRÊT", "Centres d'intérêt", "Loisirs", "INTÉRÊTS", "Activités"],
    "prof": ["PROFIL", "Profil", "À propos", "Objectif professionnel"],
}
PUCES = ["- ", "• ", "* ", "– ", "▪ ", ""]


def date(r):
    a = r.randint(2015, 2025)
    m1 = r.randint(1, 12); a2 = a + r.randint(0, 2); m2 = r.randint(m1, 12) if a2 == a else r.randint(1, 12)
    style = r.randint(0, 5)
    if style == 0: return f"{a}", f"{a2}"
    if style == 1: return f"{MOIS[m1-1].capitalize()} {a}", f"{MOIS[m2-1].capitalize()} {a2}"
    if style == 2: return f"{m1:02d}/{a}", f"{m2:02d}/{a2}"
    if style == 3: return f"{MOIS_C[m1-1]} {a}", r.choice(["aujourd'hui", "Aujourd'hui", "en cours", f"{MOIS_C[m2-1]} {a2}"])
    if style == 4: return f"{MOIS[m1-1].capitalize()}", f"{MOIS[m2-1]} {a}"
    return f"Depuis {MOIS[m1-1]} {a}", None


def plage(r):
    d, f = date(r)
    if f is None: return d
    return r.choice([f"{d} – {f}", f"{d} - {f}", f"{d} à {f}", f"De {d} à {f}", f"{d} / {f}"])


class CV:
    """Construit un CV morceau par morceau en gardant l'étiquette de chaque mot."""
    def __init__(self):
        self.tokens, self.labels = [], []

    def ajout(self, texte, etiquette=None):
        for i, mot in enumerate(texte.split()):
            self.tokens.append(mot)
            self.labels.append("O" if etiquette is None else f"{'B' if i == 0 else 'I'}-{etiquette}")

    def ligne(self, *morceaux):
        """morceaux : suite de (texte, étiquette) sur une même ligne."""
        for texte, etiq in morceaux:
            self.ajout(texte, etiq)
        self.tokens.append(RETOUR); self.labels.append("O")

    def texte(self):
        return " ".join(self.tokens).replace(f" {RETOUR} ", "\n").replace(RETOUR, "\n")


def faux_cv(r):
    secteur = r.choice(list(SECTEURS))
    postes, entreprises, missions, comps, diplomes = SECTEURS[secteur]
    prenom, nom = r.choice(PRENOMS), r.choice(NOMS)
    ville = r.choice(VILLES)
    cv = CV()
    # En-tête
    nom_txt = r.choice([f"{prenom} {nom}", f"{prenom} {nom.upper()}", f"{prenom.upper()} {nom.upper()}"])
    cv.ligne((nom_txt, "NOM"))
    if r.random() < .85:
        cv.ligne((r.choice(["", "", "Recherche alternance –", "Candidature :", "Objectif :"]), None),
                 (r.choice(postes) + r.choice(["", " junior", " en alternance", " (H/F)"]), "TITRE"))
    email = f"{prenom.lower()}.{nom.lower()}@{r.choice(['gmail.com', 'outlook.fr', 'hotmail.fr', 'yahoo.fr', 'icloud.com'])}"
    email = email.replace("ë", "e").replace("é", "e").replace("ï", "i")
    tel = r.choice([f"06 {r.randint(10, 99)} {r.randint(10, 99)} {r.randint(10, 99)} {r.randint(10, 99)}",
                    f"07{r.randint(10000000, 99999999)}", f"+33 6 {r.randint(10, 99)} {r.randint(10, 99)} {r.randint(10, 99)} {r.randint(10, 99)}"])
    contact = [(email, "EMAIL"), (tel, "TEL"), (ville + r.choice(["", f" ({r.randint(10, 95)})"]), "VILLE")]
    if r.random() < .4: contact.append((f"linkedin.com/in/{prenom.lower()}-{nom.lower()}", "LIEN"))
    r.shuffle(contact)
    if r.random() < .5:
        sep = r.choice(["|", "·", "–", "/"])
        morceaux = []
        for i, c in enumerate(contact):
            if i: morceaux.append((sep, None))
            morceaux.append(c)
        cv.ligne(*morceaux)
    else:
        prefixes = {"EMAIL": ["E-mail :", "Mail :", "@"], "TEL": ["Tél :", "Téléphone :", "Tel."], "VILLE": ["Adresse :", "Ville :"], "LIEN": ["LinkedIn :"]}
        for c in contact:
            cv.ligne((r.choice(prefixes[c[1]]) if r.random() < .3 else "", None), c)

    blocs = ["exp", "form", "comp", "lang", "int"]
    r.shuffle(blocs)
    if r.random() < .5: blocs.insert(0, "prof")
    for b in blocs:
        if r.random() < .1 and b in ("int", "lang"): continue
        cv.ligne((r.choice(TITRES_SECTION[b]), "SECTION"))
        if b == "prof":
            cv.ligne((f"{r.choice(['Motivé', 'Rigoureuse', 'Dynamique', 'Curieux'])} et {r.choice(['autonome', 'organisée', 'polyvalent'])}, je recherche un poste de {r.choice(postes).lower()} pour mettre à profit mes compétences en {r.choice(comps)}.", "RESUME"))
        elif b == "exp":
            for _ in range(r.randint(1, 4)):
                p, e, d = r.choice(postes), r.choice(entreprises), plage(r)
                lieu = r.choice(VILLES)
                f = r.randint(0, 4)
                if f == 0:
                    cv.ligne((d, "DATES"), (p, "POSTE"), (",", None), (e, "ENTREPRISE"))
                elif f == 1:
                    cv.ligne((p, "POSTE"), ("–", None), (e, "ENTREPRISE"), ("(", None), (lieu, "LIEU"), (")", None), ("|", None), (d, "DATES"))
                elif f == 2:
                    cv.ligne((p, "POSTE")); cv.ligne((e, "ENTREPRISE"), (",", None), (lieu, "LIEU")); cv.ligne((d, "DATES"))
                elif f == 3:
                    cv.ligne((e.upper(), "ENTREPRISE"), ("–", None), (lieu, "LIEU")); cv.ligne((p, "POSTE"), (d, "DATES"))
                else:
                    cv.ligne((d, "DATES")); cv.ligne((p, "POSTE"), ("chez", None), (e, "ENTREPRISE"))
                puce = r.choice(PUCES)
                for m in r.sample(missions, r.randint(1, 4)):
                    cv.ligne((puce.strip(), None) if puce.strip() else ("", None),
                             (m.format(n=r.randint(2, 9), p=r.randint(10, 45)), "MISSION"))
        elif b == "form":
            for _ in range(r.randint(1, 3)):
                dip, eco, d = r.choice(diplomes), r.choice(ECOLES), plage(r) if r.random() < .6 else str(r.randint(2014, 2027))
                f = r.randint(0, 2)
                if f == 0: cv.ligne((d, "DATES"), (dip, "DIPLOME"), (",", None), (eco, "ECOLE"))
                elif f == 1: cv.ligne((dip, "DIPLOME"), ("–", None), (eco, "ECOLE")); cv.ligne((d, "DATES"))
                else: cv.ligne((eco, "ECOLE")); cv.ligne((dip, "DIPLOME"), (r.choice(["", "– mention Bien", "(en cours)"]), None), (d, "DATES"))
        elif b == "comp":
            choisies = r.sample(comps, r.randint(3, min(8, len(comps))))
            if r.random() < .5:
                morceaux = []
                for i, c in enumerate(choisies):
                    if i: morceaux.append((r.choice([",", "·", "|"]), None))
                    morceaux.append((c, "COMPETENCE"))
                cv.ligne(*morceaux)
            else:
                for c in choisies:
                    cv.ligne((r.choice(PUCES).strip(), None), (c, "COMPETENCE"))
        elif b == "lang":
            for l in r.sample(LANGUES, r.randint(1, 3)):
                cv.ligne((f"{l} {r.choice([':', '–', '-', ''])} {r.choice(NIVEAUX)}", "LANGUE"))
        elif b == "int":
            cv.ligne(*[(x, "INTERET") for x in r.sample(INTERETS, r.randint(2, 4))])
    return {"tokens": cv.tokens, "labels": cv.labels, "secteur": secteur, "texte": cv.texte()}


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
