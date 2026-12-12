"""Mission contract — schemas/mission-contract.v1.schema.json + references/contrato-missao-general.md.

Obrigatório quando agent == "@general" e a tarefa envolver skill externa,
web bridge, PSIO ou output não-trivial (delegacao-e-board.md §1).
Campos obrigatórios do schema v1:
  skill_path, allowed_inputs, expected_outputs, forbidden_actions,
  local_validation_required, expected_evidence
  + objetivo OU objective (anyOf)
"""
from __future__ import annotations

REQUIRED = ["skill_path", "allowed_inputs", "expected_outputs",
            "forbidden_actions", "local_validation_required", "expected_evidence"]

def mission_contract_required(agent: str, skill_externa: bool = False,
                              web_bridge: bool = False, psio: bool = False,
                              output_nao_trivial: bool = False) -> bool:
    if agent != "@general":
        return False
    return skill_externa or web_bridge or psio or output_nao_trivial

def validate(contract: dict | None, agent: str, **flags) -> list[str]:
    errs = []
    if not mission_contract_required(agent, **flags):
        return errs
    if not isinstance(contract, dict):
        return ["mission_contract obrigatorio para @general nao-trivial, ausente"]
    for k in REQUIRED:
        if k not in contract:
            errs.append(f"mission_contract: missing '{k}'")
    if not contract.get("objetivo") and not contract.get("objective"):
        errs.append("mission_contract: missing 'objetivo' ou 'objective'")
    if "local_validation_required" in contract and not isinstance(contract["local_validation_required"], bool):
        errs.append("mission_contract: local_validation_required deve ser boolean")
    for k in ("allowed_inputs", "expected_outputs", "forbidden_actions", "expected_evidence"):
        if k in contract and not isinstance(contract[k], list):
            errs.append(f"mission_contract: '{k}' deve ser lista")
    return errs
