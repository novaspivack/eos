"""Repository-neutral evidence bindings and scientific context, separate from workflow."""
import audit_state

def run(epic, cards, rep):
    rep.errors.extend('audit state: ' + e for e in audit_state.validate(epic, cards))

def generated_files(epic, cards):
    return audit_state.generated_files(epic, cards)

def brief_section(epic, card, cards):
    return audit_state.brief_section(epic, card, cards)
