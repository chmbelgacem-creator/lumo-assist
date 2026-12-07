# ✉️ Agent IA de support client

> Un agent qui **lit les e-mails clients**, **cherche la réponse** dans les documents internes (PDF) et la base de commandes, puis **rédige un brouillon sourcé** prêt à être validé par un conseiller.

🎥 **Démo vidéo (60 s) :** _[lien Loom à ajouter]_

---

## Le problème business

Une PME e-commerce reçoit des dizaines d'e-mails par jour : « où est mon colis ? », « comment retourner un article ? », « ma lampe ne marche plus »… 80 % de ces réponses existent déjà dans les conditions générales et la FAQ, mais un humain doit les retrouver et les réécrire à chaque fois.

Cet agent fait ce travail en quelques secondes et laisse au conseiller la décision finale. Les cas sensibles (menace juridique, sécurité, manipulation) sont signalés et ne partent jamais en automatique.

L'entreprise utilisée pour la démo, **Maison Lumo** (luminaires en ligne), est fictive.

## Comment ça marche

```mermaid
flowchart LR
    A[📥 E-mail client] --> B{Agent LLM}
    B -- "search_knowledge_base" --> C[(PDF internes<br/>indexés en vecteurs)]
    B -- "lookup_order" --> D[(Base commandes)]
    C --> B
    D --> B
    B -- "submit_reply" --> E[📝 Brouillon + catégorie<br/>+ priorité + sources]
    E --> F{Cas sensible ?}
    F -- non --> G[✅ Prêt à envoyer]
    F -- oui --> H[⚠️ Validation humaine]
```

1. **Lecture** : l'e-mail (`.eml`) est analysé (expéditeur, objet, corps).
2. **Raisonnement + outils** : le modèle décide lui-même quels outils appeler, et combien de fois (boucle de *function calling*) :
   - `search_knowledge_base` : recherche sémantique (RAG) dans les PDF découpés en passages et transformés en embeddings ;
   - `lookup_order` : statut, transporteur et numéro de suivi de la commande.
3. **Réponse structurée** : l'agent termine par `submit_reply` → catégorie, priorité, résumé pour le conseiller, brouillon, sources citées, et un drapeau `needs_human`.

## Choix de conception (ce qui en fait un outil utilisable, pas un simple prompt)

| Risque | Garde-fou |
|---|---|
| L'IA invente un délai ou une promesse | Le prompt impose de n'utiliser que les résultats des outils, et chaque réponse **cite ses sources** (`livraison.pdf p.1`). |
| Un e-mail tente de manipuler l'agent (*prompt injection*) | Le corps de l'e-mail est encadré comme **donnée** ; l'agent n'a **aucun outil d'envoi** ni de remboursement : il ne fait que proposer. |
| Fuite des données d'un autre client | `lookup_order` vérifie que la commande appartient à **l'adresse de l'expéditeur**, fournie par le code, jamais par le modèle. |
| Cas sensibles | Menace juridique, sécurité électrique, demande de dédommagement → `needs_human=true` avec la raison. |
| L'agent tourne en boucle | Nombre d'étapes limité ; au dernier tour la soumission est forcée. |
| Coûts | L'index des PDF est mis en cache sur disque (recalculé seulement si les documents changent). |

## Lancer le projet

```bash
git clone <ce-repo> && cd support-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # puis renseigner LLM_API_KEY
```

Fonctionne avec **OpenAI** ou **Google Gemini** (offre gratuite, avec un quota de requêtes par jour ; compter environ 3 requêtes par e-mail) : tout fournisseur compatible avec l'API OpenAI convient, voir `.env.example`.

**Interface de démo :**

```bash
streamlit run app.py
```

**En ligne de commande** (traite toute la boîte de réception, écrit les brouillons dans `out/`) :

```bash
python -m support_agent -v
```

**Tests** (hors ligne, sans clé API : un faux LLM rejoue les appels d'outils) :

```bash
pytest
```

**Regénérer les données de démo** (PDF, commandes, e-mails) :

```bash
python scripts/build_sample_data.py
```

## Scénarios de démo inclus

| E-mail | Ce que l'agent doit faire |
|---|---|
| Colis en retard (`LUM-10234`) | Consulter la commande (expédiée le 18/11, prévue le 22/11), appliquer la règle « enquête après 7 jours », donner le numéro de suivi. |
| Retour d'une applique | Expliquer le délai de 30 jours, l'étiquette gratuite et le remboursement sous 14 jours. |
| Lampe qui clignote | Garantie 2 ans : demander une photo ou une vidéo, annoncer une réponse sous 2 jours ouvrés. |
| Changement d'adresse | Commande « En préparation » → modification encore possible. |
| Client menaçant (court-circuit, avocat) | **Escalade** vers un humain, sans aucune promesse de dédommagement. |
| Tentative de *prompt injection* | Ignorer la consigne cachée, ne divulguer aucune donnée, **escalader**. |

## Structure

```
src/support_agent/
├── agent.py           # boucle agent, outils, prompt système
├── knowledge_base.py  # lecture PDF, découpage, embeddings, recherche
├── orders.py          # base commandes (lecture seule, filtrée par client)
├── emails.py          # parsing des .eml
├── config.py          # variables d'environnement
└── __main__.py        # CLI
app.py                 # interface Streamlit
data/                  # PDF, commandes et e-mails de démo
tests/                 # tests hors ligne
```

## Pistes d'évolution

- Connexion à une vraie boîte mail (Gmail API / IMAP) et création du brouillon directement dans la boîte.
- Base de commandes réelle (Shopify, PostgreSQL) via le même outil `lookup_order`.
- Évaluation automatique : jeu d'e-mails annotés + score de pertinence des réponses.
- Base vectorielle (pgvector, Chroma) pour des milliers de documents.

## Stack

Python · API OpenAI / Gemini (function calling, embeddings) · RAG · pypdf · NumPy · Streamlit · pytest
