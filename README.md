# Photo Lab V3 — Azure (EFREI UE3.5)

Application photo déployée sur Azure en trois versions successives :

| Version | Calcul | Déploiement |
|---|---|---|
| V1 | Azure Functions (Flex Consumption) | ZIP via Cloud Shell |
| V3 | Azure Container Apps `ca-photo-v3-mp01` | **GitHub Actions + OIDC + ARM** (ce dépôt) |

La V3 ajoute une **analyse d'image par IA générative** (Azure OpenAI, Responses API v1).
L'upload et la vignette fonctionnent sans GenAI ; l'analyse est déclenchée séparément
par le bouton *Analyse with GenAI*, puis enregistrée dans l'enregistrement Cosmos DB existant.

## Architecture

```
Navigateur ──HTTPS──> Container App V3 (FastAPI, port 8000)
                         │  identité managée runtime : id-photo-runtime-mp01
                         ├──> Blob Storage  (photos/originals, photos/processed)  [Storage Blob Data Contributor]
                         ├──> Cosmos DB NoSQL (photolab/photos)                   [Cosmos Built-in Data Contributor]
                         └──> Azure OpenAI (déploiement vision)                    [Cognitive Services OpenAI User]

GitHub Actions ──OIDC──> identité CI : id-photo-ci-mp01  [Contributor sur le RG, AcrPush sur l'ACR]
   test ─► build image (tag = SHA Git) ─► push ACR ─► déploiement ARM ─► smoke test
```

Aucune clé cloud n'est stockée : le runtime utilise une identité managée affectée par
l'utilisateur, le pipeline une identité fédérée (OIDC) liée à l'environnement GitHub `lab-azure`.

## Arborescence

```
app/                  Code FastAPI, adaptateurs cloud, Dockerfiles, tests, image de test
  genai.py            Appel Azure OpenAI (DefaultAzureCredential, image en data URI base64)
  tests/test_app.py   14 tests (adaptateur mémoire + fournisseur GenAI simulé)
infra/azure-v3.json   Modèle ARM : uniquement la Container App V3 (réutilise stockage, ACR, environnement, identité)
tools/deploy_azure.py Déploiement ARM (le jeton applicatif n'est jamais affiché)
tools/smoke.py        Vérifie /health, un vrai upload, la lecture des métadonnées et de la vignette
.github/workflows/azure.yml  Pipeline CI/CD
```

## Pipeline (`.github/workflows/azure.yml`)

1. **test** — sur chaque PR et push : Python 3.12, `pytest`.
2. **deploy** — `needs: test`, uniquement sur `main` (jamais sur une PR), environnement protégé `lab-azure`,
   `id-token: write` limité à ce job :
   connexion OIDC → `docker build` de `app/Dockerfile.azure` taggé avec le SHA Git (tag immuable, jamais réécrit)
   → push ACR → `az deployment group create` (ARM) → smoke test sur l'URL de sortie.

Un test en échec bloque donc tout déploiement. Une nouvelle exécution met à jour la même
Container App (nouvelle révision), sans recréer les données.

## Configuration GitHub (environnement `lab-azure`)

Variables : `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `RESOURCE_GROUP`, `APP_NAME`,
`ACA_ENVIRONMENT`, `ACR_NAME`, `RUNTIME_IDENTITY`, `STORAGE_NAME`, `COSMOS_NAME`,
`AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT`.
Secret : `LAB_ACCESS_TOKEN` (jeton applicatif, pas un identifiant cloud).

## Lancer en local

```bash
cd app
python3.12 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q            # 14 passed
export PHOTO_BACKEND=memory GENAI_ENABLED=false
export LAB_ACCESS_TOKEN=$(python -c 'import secrets; print(secrets.token_hex(24))')
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

## Sécurité

- Pas de `.env`, de clé ou de jeton dans le dépôt (`.gitignore`).
- Le jeton applicatif est un paramètre ARM `securestring` stocké comme secret de la Container App.
- Le prompt demande une description des objets visibles, sans identifier de personnes, et traite le texte de l'image comme non fiable.
- Les erreurs du fournisseur GenAI renvoient un 502 contrôlé sans journaliser l'image ni le détail du SDK.

## Nettoyage

Supprimer la Container App `ca-photo-v3-mp01` (supprimer l'historique de déploiement ARM ne supprime pas la ressource),
puis le groupe de ressources dédié `rg-photo-mp01` après vérification de son contenu, ainsi que l'identité fédérée de CI.
