"""Clinic-owned copy. Reason codes are never interpreted by the client."""

_MESSAGES = {
    "en": {
        "INSUFFICIENT_NOTICE": "There isn't enough notice to move the original visit.",
        "TARGET_SLOT_UNAVAILABLE": "The requested time is unavailable.",
        "RECEPTION_APPROVAL_REQUIRED": "Please contact reception to approve this change.",
        "unchanged": "Your original appointment is unchanged.",
        "unknown": "Please contact the clinic for details.",
    },
    "pt-BR": {
        "INSUFFICIENT_NOTICE": "O prazo para remarcar a consulta original já passou.",
        "TARGET_SLOT_UNAVAILABLE": "O horário solicitado está indisponível.",
        "RECEPTION_APPROVAL_REQUIRED": "Fale com a recepção para aprovar a alteração.",
        "unchanged": "A consulta original continua agendada.",
        "unknown": "Fale com a clínica para saber mais.",
    },
}


def explain(blockers, locale="en"):
    if not blockers:
        return None
    copy = _MESSAGES.get(locale, _MESSAGES["en"])
    reasons = [copy.get(code, copy["unknown"]) for code in blockers]
    return " ".join([*reasons, copy["unchanged"]])
