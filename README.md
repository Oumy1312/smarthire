# SmartHire

Plateforme d'aide au rapprochement entre entreprises et candidats. L'analyse éclaire la lecture des CV et des offres. Elle ne prend pas de décision de recrutement.

Chaque score affiché à l'entreprise porte la mention : « Outil d'aide à la décision, pas une décision de recrutement ». Le candidat ne voit pas de note. Un test de compatibilité n'est jamais transmis à l'entreprise.

Le détail du pipeline est dans [docs/technique.md](docs/technique.md).

## Lancer le projet

Deux terminaux.

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

`sentence-transformers` est listé pour le modèle multilingue MiniLM. L'application fonctionne sans lui : la similarité est alors lexicale. Pour activer MiniLM une fois le paquet installé :

```bash
set SMART_HIRE_EMBEDDER=minilm
```

L'OCR de secours demande le binaire [Tesseract](https://github.com/tesseract-ocr/tesseract). Sans lui, seuls les PDF qui contiennent déjà du texte sont lus.

```bash
cd frontend
npm install
npm run dev
```

Ouvrir [http://127.0.0.1:5173](http://127.0.0.1:5173). Le frontend appelle le backend via `/api`.

Python 3.13 est utilisé sur cette machine. Le code reste compatible avec Python 3.11.

## Comptes, CV et postes

- L'e-mail doit avoir la forme `nom@domaine.fr` et compter au plus 254 caractères.
- Le mot de passe contient 8 à 72 caractères, une minuscule, une majuscule, un chiffre et un caractère spécial.
- Après l'inscription, la personne revient sur la connexion. Le compte n'est pas ouvert automatiquement.
- Une entreprise publie, modifie et clôture ses postes, puis consulte le classement, la fiche (extraits du CV) et les questions d'entretien, qu'elle peut reformuler.
- Un candidat dépose un PDF pour postuler ou pour un test privé. Le consentement à l'analyse automatisée est requis. Il peut retirer une candidature et supprimer son compte.

## Tests backend

```bash
cd backend
.venv\Scripts\python -m pytest
```

Les tests couvrent les critères de compte, l'extraction (précision, rappel, F1), les trois statuts de rapprochement, le verdict, l'isolation des scores et la suppression des données.

## Docker

Depuis la racine du dépôt :

```bash
docker compose up --build
```

L'interface est sur [http://127.0.0.1:8080](http://127.0.0.1:8080). Les CV et la base SQLite sont dans le volume `hiredata`. Pour PostgreSQL, remplacer `DATABASE_URL` par une URL `postgresql+psycopg://...`.

L'image Docker n'installe pas `sentence-transformers` (téléchargement lourd). Le comportement par défaut reste l'encodage lexical documenté ci-dessus.
