from dataclasses import dataclass
from decimal import Decimal

from django.utils.translation import gettext as _

from .models import Customisation

MAX_TEXT = 60


class InvalidAnswer(ValueError):
    pass


@dataclass
class Option:
    """One thing the customer asked for, and what it adds to the price."""

    name: str
    value: str
    price: Decimal


def field_name(design_pk, ask_pk) -> str:
    return f"option-{design_pk}-{ask_pk}"


def read_answers(design, data) -> dict[str, list[str]]:
    """What a submitted form says for this design: customisation id to values."""
    answers = {}
    for ask in design.asks:
        values = [value.strip() for value in data.getlist(field_name(design.pk, ask.pk))]
        if values := [value for value in values if value]:
            answers[str(ask.pk)] = values
    return answers


def check_answers(design, answers) -> list[Option]:
    """Price the answers against the design as it is now. Raises InvalidAnswer."""
    result = []
    for ask in design.asks:
        values = answers.get(str(ask.pk), [])
        is_text = ask.kind == Customisation.Kind.TEXT
        if not values:
            if ask.required and (is_text or ask.options):
                raise InvalidAnswer(_("Choose an option for: %(name)s") % {"name": ask.name})
            continue
        if ask.kind != Customisation.Kind.MANY and len(values) > 1:
            raise InvalidAnswer(_("Choose only one option for: %(name)s") % {"name": ask.name})
        if is_text:
            if len(values[0]) > MAX_TEXT:
                raise InvalidAnswer(_("Use fewer words for: %(name)s") % {"name": ask.name})
            result.append(Option(ask.name, values[0], ask.price))
            continue
        options = {str(option.pk): option for option in ask.options}
        for value in dict.fromkeys(values):
            if value not in options:
                raise InvalidAnswer(_("Choose an option for: %(name)s") % {"name": ask.name})
            result.append(Option(ask.name, options[value].name, options[value].price))
    return result
