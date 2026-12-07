"""Interface de démo (idéale pour la vidéo Loom) :  streamlit run app.py"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from support_agent import Settings, build_agent  # noqa: E402
from support_agent.emails import Email, load_inbox  # noqa: E402

st.set_page_config(page_title="Agent support client IA", page_icon="✉️", layout="wide")
settings = Settings.from_env()


@st.cache_resource(show_spinner="Indexation des PDF…")
def get_agent():
    return build_agent(settings)


st.title("✉️ Agent IA de support client")
st.caption("Lit l'e-mail → consulte les PDF internes et la base commandes → rédige un brouillon sourcé.")

if not settings.api_key:
    st.error("Clé API manquante : copiez `.env.example` en `.env` et renseignez `LLM_API_KEY`.")
    st.stop()

emails = load_inbox(settings.inbox_dir)
left, right = st.columns([1, 2], gap="large")

with left:
    st.subheader("Boîte de réception")
    options = {f"{e.subject} — {e.sender}": e for e in emails}
    options["✍️ Écrire un e-mail de test"] = None
    choice = st.radio("E-mail", list(options), label_visibility="collapsed")
    email = options[choice]
    if email is None:
        sender = st.text_input("Expéditeur", "claire.martin@example.com")
        subject = st.text_input("Objet", "Question")
        body = st.text_area("Message", height=180)
        email = Email("custom", sender, subject, body)
    else:
        st.markdown(f"**De :** {email.sender}  \n**Objet :** {email.subject}")
        st.text(email.body)
    run = st.button("Traiter avec l'agent", type="primary", use_container_width=True,
                    disabled=not email.body.strip())

with right:
    if run:
        with st.spinner("L'agent réfléchit…"):
            result = get_agent().run(email)
        st.session_state["result"] = (choice, result)

    if "result" in st.session_state and st.session_state["result"][0] == choice:
        result = st.session_state["result"][1]
        c1, c2, c3 = st.columns(3)
        c1.metric("Catégorie", result.category)
        c2.metric("Priorité", result.priority)
        c3.metric("Statut", "À valider" if result.needs_human else "Prêt")
        if result.needs_human:
            st.warning(f"Validation humaine requise : {result.human_reason}")
        st.info(result.summary)

        st.subheader("Brouillon de réponse")
        st.text_area("Brouillon", result.draft_reply, height=260, label_visibility="collapsed")
        st.markdown("**Sources :** " + (", ".join(f"`{s}`" for s in result.sources) or "aucune"))

        with st.expander(f"🔍 Raisonnement de l'agent ({len(result.trace)} appels d'outils)"):
            for i, t in enumerate(result.trace, 1):
                st.markdown(f"**{i}. `{t.name}`** `{json.dumps(t.arguments, ensure_ascii=False)}`")
                if t.name != "submit_reply":
                    st.json(t.result, expanded=False)
    else:
        st.write("👈 Choisissez un e-mail puis cliquez sur **Traiter avec l'agent**.")
