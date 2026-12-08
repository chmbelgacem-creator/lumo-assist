"""Interface de démo « Lumo Assist » (idéale pour la vidéo Loom) :  streamlit run app.py"""

from __future__ import annotations

import html
import sys
import time
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from support_agent import Settings, build_agent  # noqa: E402
from support_agent.emails import Email, load_inbox  # noqa: E402

st.set_page_config(page_title="Lumo Assist · Agent IA support client", page_icon="💡", layout="wide")
settings = Settings.from_env()

CATEGORY_STYLE = {
    "livraison": ("📦", "Livraison"),
    "retour_remboursement": ("↩️", "Retour / remboursement"),
    "garantie_panne": ("🔧", "Garantie / panne"),
    "commande_modification": ("✏️", "Modification de commande"),
    "facturation_paiement": ("🧾", "Facturation / paiement"),
    "reclamation_sensible": ("🚨", "Réclamation sensible"),
    "hors_sujet": ("🗂️", "Hors sujet"),
}
PRIORITY_COLOR = {"basse": "#5b8c5a", "normale": "#c98a1b", "haute": "#c0392b"}

st.markdown("""
<style>
  .block-container {padding-top: 1.6rem; max-width: 1250px;}
  .hero {background: radial-gradient(circle at 92% 20%, #ffd97a 0%, #e8962e 22%, #5a3a1c 55%, #2b2118 100%);
         border-radius: 18px; padding: 26px 32px; color: #fff; margin-bottom: 22px;
         box-shadow: 0 10px 30px rgba(43,33,24,.18);}
  .hero h1 {margin: 0; font-size: 2.1rem; color: #fff;}
  .hero p {margin: 6px 0 0; opacity: .92; font-size: 1.02rem;}
  .pipeline {display:flex; gap:8px; margin-top:14px; flex-wrap:wrap;}
  .pipeline span {background: rgba(255,255,255,.18); padding: 4px 12px; border-radius: 999px; font-size:.85rem;}
  .mail {background:#fffaf0; border:1px solid #f1e3c6; border-radius:14px; padding:16px 18px;}
  .mail .meta {color:#7a6a55; font-size:.88rem; margin-bottom:8px;}
  .mail .body {white-space: pre-wrap; font-size:.95rem; color:#2b2118;}
  .badges {display:flex; gap:10px; flex-wrap:wrap; margin-bottom:14px;}
  .badge {border-radius:999px; padding:6px 14px; font-weight:600; font-size:.9rem;
          background:#f4efe6; color:#2b2118;}
  .ok {background:#e3f3e1; color:#24622a;}
  .warn {background:#fdecd8; color:#9a4b00;}
  .step {border-left:3px solid #f6b94a; padding:2px 0 12px 16px; margin-left:8px; position:relative;}
  .step:before {content:""; position:absolute; left:-8px; top:4px; width:13px; height:13px;
                border-radius:50%; background:#f6b94a; box-shadow:0 0 0 4px #fff3d6;}
  .step.final {border-left-color: transparent;}
  .step.final:before {background:#2b2118;}
  .step b {color:#2b2118;}
  .step .detail {color:#6b5d4b; font-size:.88rem;}
  .src {display:inline-block; background:#2b2118; color:#ffe8a8; border-radius:6px;
        padding:2px 8px; margin:2px 4px 2px 0; font-size:.82rem; font-family:monospace;}
  .empty {text-align:center; padding:60px 20px; color:#8a7a64; border:2px dashed #f1e3c6; border-radius:16px;}
  .empty .big {font-size:3rem;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <h1>💡 Lumo Assist</h1>
  <p>L'agent IA qui prépare les réponses du service client de <b>Maison Lumo</b>, avec ses sources.
  Le dernier mot revient toujours à un humain.</p>
  <div class="pipeline"><span>📥 Lit l'e-mail</span><span>🧠 Choisit ses outils</span>
  <span>📦 Consulte la commande</span><span>📚 Cherche dans les PDF</span><span>✍️ Rédige un brouillon sourcé</span></div>
</div>
""", unsafe_allow_html=True)

if not settings.api_key:
    st.error("Clé API manquante : copiez `.env.example` en `.env` et renseignez `LLM_API_KEY`.")
    st.stop()


@st.cache_resource(show_spinner="📚 Indexation des documents internes…")
def get_agent():
    return build_agent(settings)


# Les résultats sont gardés par e-mail : on peut naviguer sans retraiter (et sans consommer de quota).
results: dict = st.session_state.setdefault("results", {})
emails = load_inbox(settings.inbox_dir)
e = html.escape

left, right = st.columns([1, 1.45], gap="large")

with left:
    done = sum(1 for m in emails if m.id in results)
    st.markdown(f"#### 📥 Boîte de réception · {done}/{len(emails)} traités")

    def label(m: Email) -> str:
        if m.id not in results:
            return f"⚪ {m.subject}"
        r = results[m.id][0]
        return f"{'🟠' if r.needs_human else '🟢'} {CATEGORY_STYLE[r.category][0]} {m.subject}"

    by_id = {m.id: m for m in emails}
    options = [*by_id, "__custom__"]
    # Quand un e-mail est traité, son libellé change (⚪ -> 🟢) : Streamlit recrée alors
    # le widget et revient au premier choix. On mémorise donc la sélection nous-mêmes.
    previous = st.session_state.get("selected_email", options[0])
    choice = st.radio("E-mail", options, label_visibility="collapsed",
                      index=options.index(previous) if previous in options else 0,
                      format_func=lambda i: label(by_id[i]) if i in by_id else "✍️ Écrire mon propre e-mail de test")
    st.session_state["selected_email"] = choice
    email = by_id.get(choice)

    if email is None:
        sender = st.text_input("Expéditeur", "claire.martin@example.com")
        subject = st.text_input("Objet", "Une question")
        body = st.text_area("Message", height=150, placeholder="Écrivez comme un client…")
        email = Email(f"custom-{hash((sender, subject, body))}", sender, subject, body)
    else:
        st.markdown(
            f'<div class="mail"><div class="meta">De <b>{e(email.sender)}</b> · {e(email.subject)}</div>'
            f'<div class="body">{e(email.body)}</div></div>', unsafe_allow_html=True)
    st.write("")
    already = email.id in results
    run = st.button("🔄 Relancer l'agent" if already else "✨ Traiter avec l'agent", type="primary",
                    use_container_width=True, disabled=not email.body.strip())
    st.caption("🟢 prêt à envoyer · 🟠 action humaine requise · ⚪ pas encore traité")

with right:
    if run:
        with st.status("L'agent travaille…", expanded=True) as status:
            st.write("📖 Lecture de l'e-mail…")
            start = time.perf_counter()
            result = get_agent().run(email)
            elapsed = time.perf_counter() - start
            for t in result.trace[:-1]:
                st.write(f"🛠️ `{t.name}` {t.arguments}")
            status.update(label=f"Terminé en {elapsed:.1f} s", state="complete", expanded=False)
        results[email.id] = (result, elapsed)
        st.rerun()

    if email.id in results:
        r, elapsed = results[email.id]
        icon, cat = CATEGORY_STYLE.get(r.category, ("🗂️", r.category))
        verdict = ('<span class="badge warn">🟠 Action humaine requise</span>' if r.needs_human
                   else '<span class="badge ok">🟢 Prêt à envoyer</span>')
        st.markdown(
            f'<div class="badges"><span class="badge">{icon} {cat}</span>'
            f'<span class="badge" style="color:{PRIORITY_COLOR.get(r.priority, "#2b2118")}">● Priorité {e(r.priority)}</span>'
            f'{verdict}<span class="badge">⏱️ {elapsed:.1f} s · {len(r.trace) - 1} outil(s)</span></div>',
            unsafe_allow_html=True)
        if r.needs_human:
            st.warning(f"**À faire avant l'envoi :** {r.human_reason}", icon="🙋")
        st.info(f"**En bref :** {r.summary}", icon="💬")

        tab_reply, tab_brain = st.tabs(["✍️ Brouillon de réponse", "🧠 Raisonnement de l'agent"])
        with tab_reply:
            edited = st.text_area("Brouillon", r.draft_reply, height=300, label_visibility="collapsed")
            st.markdown("**Sources citées :** " + ("".join(f'<span class="src">{e(s)}</span>' for s in r.sources)
                                                   or "aucune"), unsafe_allow_html=True)
            st.download_button("⬇️ Télécharger le brouillon", edited, file_name=f"{email.id}.txt",
                               use_container_width=True)
        with tab_brain:
            for i, t in enumerate(r.trace, 1):
                if t.name == "lookup_order":
                    res = t.result or {}
                    detail = (f"{res.get('status')} · {res.get('carrier') or 'pas encore de transporteur'} · "
                              f"livraison prévue le {res.get('expected_delivery')}") if res.get("found") \
                        else res.get("error", "")
                    title = f"📦 Consulte la commande <code>{e(str(t.arguments.get('order_id')))}</code>"
                elif t.name == "search_knowledge_base":
                    hits = (t.result or {}).get("results", [])
                    detail = " · ".join(f"{h['source']} (pertinence {h['score']:.2f})" for h in hits) or "rien trouvé"
                    title = f"📚 Cherche « {e(str(t.arguments.get('query')))} »"
                else:
                    detail = "catégorie, priorité, brouillon et sources"
                    title = "✍️ Rédige et soumet sa réponse"
                final = " final" if t.name == "submit_reply" else ""
                st.markdown(f'<div class="step{final}"><b>Étape {i}.</b> {title}<br>'
                            f'<span class="detail">{e(str(detail))}</span></div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="empty"><div class="big">💡</div>Choisissez un e-mail à gauche,<br>'
                    "puis cliquez sur <b>✨ Traiter avec l'agent</b>.</div>", unsafe_allow_html=True)
