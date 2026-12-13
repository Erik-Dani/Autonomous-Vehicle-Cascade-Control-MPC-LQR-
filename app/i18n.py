"""
Translations of the web interface: Spanish (the source language) and English.

Every text of the pages is written in Spanish and passed through ``_()``, which
returns the English version when the current request asked for English
(``?lang=en``, remembered in a cookie; see app/web.py). The long help texts live in
``app/help.py`` (Spanish) and ``app/help_en.py`` (English), selected with ``H()``.

``tests/test_i18n.py`` checks that every ``_("...")`` text of the interface has
an English translation in ``EN``.
"""

from app import help as help_es
from app import help_en
from app.web import lang

from app.i18n_en import EN  # noqa: E402  (the dictionary is long: its own file)


def _(text):
    """The text in the language of the current request."""
    if lang() == "en":
        return EN.get(text, text)
    return text


def H():
    """Help texts (app/help.py) in the language of the current request."""
    return help_en if lang() == "en" else help_es
