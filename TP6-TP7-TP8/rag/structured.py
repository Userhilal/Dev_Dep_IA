"""Appel LLM avec sortie JSON validée par un schéma Pydantic, et relance ciblée."""
from __future__ import annotations

import json
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from llm.client import LLMClient

T = TypeVar("T", bound=BaseModel)

CONSIGNE_FORMAT = (
    "Réponds UNIQUEMENT par un objet JSON valide, sans texte autour, "
    "conforme au schéma suivant :\n{schema}"
)


def schema_de_generation(schema: type[BaseModel]) -> dict:
    """Schéma imposé au modèle : tous les champs y sont obligatoires, même ceux qui ont une valeur par défaut.

    Sinon la génération contrainte autorise le modèle à omettre « citations », ce que RagAnswer refuse ensuite.
    """
    s = schema.model_json_schema()
    for objet in (s, *s.get("$defs", {}).values()):
        if "properties" in objet:
            objet["required"] = list(objet["properties"])
            objet["additionalProperties"] = False
    return s


def ask_structured(llm: LLMClient, schema: type[T], system: str, user: str, *, essais: int = 2) -> T:
    """Renvoie une instance validée de `schema`, ou lève la dernière erreur après `essais` tentatives."""
    system_complet = system + "\n\n" + CONSIGNE_FORMAT.format(
        schema=json.dumps(schema.model_json_schema(), ensure_ascii=False)
    )
    message = user
    derniere_erreur: Exception | None = None
    for _ in range(essais):
        # Schéma imposé à la génération : sans lui, le petit modèle recopie parfois le schéma au lieu de répondre.
        brut = llm.chat(system_complet, message, json_mode=schema_de_generation(schema))
        try:
            return schema.model_validate_json(brut)
        except (ValidationError, ValueError) as err:
            derniere_erreur = err
            # Relance : on renvoie la sortie fautive et l'erreur, le modèle corrige.
            message = (
                f"{user}\n\nTa réponse précédente était invalide :\n{brut}\n\n"
                f"Erreur de validation :\n{err}\n\nCorrige et renvoie uniquement le JSON."
            )
    assert derniere_erreur is not None
    raise derniere_erreur
