"""Accès (en lecture seule) à la base de commandes."""

from __future__ import annotations

import json
from pathlib import Path


class OrderStore:
    def __init__(self, path: Path):
        self._orders: dict[str, dict] = json.loads(path.read_text())

    def lookup(self, order_id: str, customer_email: str) -> dict:
        """Renvoie une commande uniquement si elle appartient à l'expéditeur de l'e-mail.

        L'adresse vient de l'en-tête de l'e-mail (fournie par le code), pas du modèle :
        un e-mail ne peut donc pas faire fuiter la commande d'un autre client.
        """
        order_id = order_id.strip().upper()
        order = self._orders.get(order_id)
        if order is None:
            return {"found": False, "error": f"Commande {order_id} introuvable."}
        if order["customer_email"].lower() != _address(customer_email):
            return {"found": False, "error": "Cette commande n'est pas associée à l'adresse de l'expéditeur."}
        return {"found": True, "order_id": order_id,
                **{k: v for k, v in order.items() if k != "customer_email"}}


def _address(sender: str) -> str:
    # "Claire <claire@x.com>" -> "claire@x.com"
    if "<" in sender and ">" in sender:
        sender = sender.split("<", 1)[1].split(">", 1)[0]
    return sender.strip().lower()
