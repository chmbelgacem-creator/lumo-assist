# ✉️ Agent IA de support client

> Un agent qui **lit les e-mails clients**, **cherche la réponse** dans les documents internes (PDF) et la base de commandes, puis **rédige un brouillon sourcé** prêt à être validé par un conseiller.

🎥 **[Voir la démo vidéo (2 min)](https://www.loom.com/share/161d5245e74a4b4f9c2f772b8cc132f6)**

| 🟢 Prêt à envoyer : brouillon sourcé | 🟠 Action humaine requise : raisonnement de l'agent |
|---|---|
| ![Brouillon de réponse à une demande de retour](docs/brouillon.png) | ![Étapes suivies par l'agent pour un colis en retard](docs/raisonnement.png) |

---

## Pourquoi ce projet

Je voulais un projet qui résout un vrai problème d'entreprise, pas une démo de chatbot. Le support client m'a paru le cas idéal : une PME e-commerce reçoit des dizaines d'e-mails par jour (« où est mon colis ? », « comment retourner un article ? », « ma lampe ne marche plus »), et la plupart des réponses existent déjà dans les conditions générales et la FAQ. Pourtant, un humain doit les retrouver et les réécrire à chaque fois.

Mon objectif : que l'agent fasse ce travail en quelques secondes, **sans jamais rien inventer**, et que le conseiller garde la décision finale. Les cas sensibles (menace juridique, sécurité, manipulation) sont signalés et ne partent jamais en automatique.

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

## Détails techniques

**Recherche dans les PDF (RAG)**
- Extraction du texte avec `pypdf`, puis découpage en passages d'environ 700 caractères, avec une ligne de chevauchement pour ne pas couper une règle en deux.
- Chaque passage est transformé en vecteur (*embedding*, `gemini-embedding-001` ou `text-embedding-3-small`). La recherche compare la question aux passages par **similarité cosinus** (vecteurs normalisés + produit scalaire NumPy) et garde les 3 meilleurs au-dessus d'un score minimal.
- L'index est mis en cache sur disque, avec une clé de cache calculée à partir du modèle et du texte des documents (`sha256`) : il n'est recalculé que si un PDF change.
- Un mode `EMBEDDING_MODEL=local` (vecteurs lexicaux hachés) permet de tourner sans appel API, utile pour les tests.

**Boucle d'agent**
- *Function calling* au format OpenAI, compatible avec OpenAI, Gemini et tout fournisseur qui suit ce format.
- `tool_choice="required"` force le modèle à passer par les outils : il ne peut pas répondre de mémoire.
- Maximum 8 étapes. Au dernier tour, l'appel à `submit_reply` est imposé, ce qui garantit toujours un résultat exploitable.
- La sortie structurée (catégorie, priorité, sources, `needs_human`) passe par un **outil** plutôt que par un mode JSON : cela fonctionne de la même façon chez tous les fournisseurs.
- `temperature=0.2` pour des réponses stables et factuelles.

**Sécurité**
- Le corps de l'e-mail est encadré par des balises `<email>` et le prompt le désigne comme une donnée, pas comme une instruction.
- L'adresse utilisée pour vérifier une commande vient de l'**en-tête de l'e-mail**, transmise par le code : le modèle ne peut pas demander la commande d'un autre client.
- L'agent n'a aucun outil d'action (envoi, remboursement, modification) : le pire cas est un mauvais brouillon, relu par un humain.

**Tests**
- 8 tests `pytest` qui tournent hors ligne : un faux client LLM rejoue des appels d'outils prédéfinis, ce qui permet de tester la boucle, la recherche et le cloisonnement des commandes sans clé ni coût.

## Problèmes rencontrés et solutions

| Problème | Ce que j'ai constaté | Solution |
|---|---|---|
| **Promesse impossible** | Pour un changement d'adresse, l'agent écrivait « nous avons pris en compte la modification » et marquait la réponse « prête à envoyer », alors qu'il ne peut rien modifier. | Règle ajoutée au prompt : toute action d'un conseiller → ne jamais l'annoncer comme faite + `needs_human=true`. Re-testé : corrigé. |
| **Erreur 400 avec Gemini 3+** | `Function call is missing a thought_signature` : les nouveaux modèles exigent qu'on leur renvoie une signature de raisonnement à chaque tour. | Le message du modèle est retransmis tel quel (`model_dump`) au lieu d'être reconstruit champ par champ. |
| **Modèle introuvable (404)** | Le nom de modèle prévu n'était pas disponible pour ma clé. | Liste des modèles via l'API, puis test de chacun avec un appel d'outil avant de choisir. |
| **Quota gratuit dépassé (429)** | L'offre gratuite de Gemini limite le nombre de requêtes par jour (environ 3 requêtes par e-mail). | Passage au modèle *lite*, nouvelles tentatives automatiques, et une erreur claire dans la CLI au lieu d'un plantage. |

## Comment je l'ai construit

J'ai choisi le cas d'usage, défini ce que l'agent devait faire et ne jamais faire, et développé le code avec l'aide de **Claude Code** (assistant de programmation IA). J'ai ensuite testé l'agent sur de vrais appels à Gemini, relu chaque réponse, et fait corriger les problèmes listés ci-dessus jusqu'à obtenir des brouillons justes et sourcés.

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
