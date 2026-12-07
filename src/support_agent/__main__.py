"""CLI : traite tous les e-mails d'un dossier et écrit les brouillons dans out/.

    python -m support_agent                 # dossier data/inbox par défaut
    python -m support_agent mon/dossier -v  # affiche aussi les appels d'outils
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from . import Settings, build_agent
from .emails import load_inbox


def main() -> None:
    settings = Settings.from_env()
    parser = argparse.ArgumentParser(description="Agent IA de support client")
    parser.add_argument("inbox", nargs="?", type=Path, default=settings.inbox_dir)
    parser.add_argument("-v", "--verbose", action="store_true", help="affiche les appels d'outils")
    args = parser.parse_args()

    agent = build_agent(settings)
    emails = load_inbox(args.inbox)
    settings.output_dir.mkdir(exist_ok=True)
    report = []

    for email in emails:
        print(f"\n━━ {email.id} · {email.subject}")
        try:
            result = agent.run(email)
        except Exception as exc:  # quota, réseau… : on le signale et on passe au suivant
            print(f"   ❌ erreur API : {type(exc).__name__} — {str(exc)[:200]}")
            if "429" in str(exc):
                print("   (quota du fournisseur atteint : réessayez plus tard ou changez LLM_MODEL)")
                break
            continue
        if args.verbose:
            for t in result.trace:
                print(f"   ↳ {t.name}({json.dumps(t.arguments, ensure_ascii=False)})")
        flag = "⚠️  ACTION HUMAINE REQUISE" if result.needs_human else "✅ prêt à envoyer"
        print(f"   [{result.category} · priorité {result.priority}] {flag}")
        if result.human_reason:
            print(f"   à faire avant l'envoi : {result.human_reason}")
        print("   " + result.draft_reply.replace("\n", "\n   "))
        print(f"   sources : {', '.join(result.sources) or '-'}")

        (settings.output_dir / f"{email.id}.md").write_text(_markdown(email, result))
        report.append({k: v for k, v in asdict(result).items() if k != "trace"})

    (settings.output_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    n_human = sum(r["needs_human"] for r in report)
    print(f"\n{len(report)} e-mails traités · {len(report) - n_human} prêts · {n_human} avec action humaine → {settings.output_dir}/")


def _markdown(email, r) -> str:
    return (f"# {email.subject}\n\n**De :** {email.sender}  \n**Catégorie :** {r.category}  \n"
            f"**Priorité :** {r.priority}  \n**Action humaine requise :** {'oui — ' + r.human_reason if r.needs_human else 'non'}\n\n"
            f"## Résumé\n{r.summary}\n\n## Brouillon de réponse\n\n{r.draft_reply}\n\n"
            f"## Sources\n" + "\n".join(f"- {s}" for s in r.sources) + "\n")


if __name__ == "__main__":
    main()
