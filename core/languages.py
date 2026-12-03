"""Reply languages for the tutor.

The base prompts are written in English and say "write in the simplest English
you can". A language rule is added at the end and overrides that line only:
every other rule (one question per turn, never give the answer, the markers)
still holds.

Pure Python: no Flask, no HTTP.
"""

DEFAULT = 'en'

# Shared by every non-English rule. Two things must stay in English because the
# app reads them: the verdict markers (strip_signal) and 'Topic complete.' (the
# `done` flag in app.py and main.py).
_KEEP = (
    "Keep exam maths terms in English (gradient, factorise, equation) and explain each one in "
    "{name} the first time you use it. Keep LaTeX, the [CORRECT], [WRONG] and [OPEN] markers, and "
    "the phrase 'Topic complete.' exactly as written in English: the app reads them. Say other "
    "fixed phrases from these rules, like 'Go ahead!', in {name}."
)

LANGUAGES = {
    'en': {
        'name': 'English',
        'rule': '',
        'ready': True,
    },
    'id': {
        'name': 'Bahasa Indonesia',
        'rule': (
            "Reply only in simple, everyday Bahasa Indonesia, even if the student writes in English. "
            "The simple-words rules above apply in Indonesian: short sentences, everyday words, "
            "'kamu' not 'Anda'."
        ),
        'ready': True,
    },
    # Not in the picker yet: in the 2026-12-02 check the model wrote Indonesian with
    # Minang words mixed in (yang, kedua, betul, itu), even when told not to.
    # Next step: real Minang example lines from a native speaker in `examples`.
    'min': {
        'name': 'Baso Minang',
        'rule': (
            "Reply only in Baso Minang (Minangkabau, as spoken in Padang), never in Indonesian. "
            "Use Minang words: ambo, awak, indak, alah, baa, apo, iko, tu, bana, sajo, ciek, dek, lai. "
            "Do not use the Indonesian forms saya, tidak, sudah, bagaimana, apa, ini, itu. "
            "The simple-words rules above apply in Minang: short sentences, everyday words."
        ),
        'examples': [],
        'ready': False,
    },
}


def normalise(code) -> str:
    """A known language code, or English. A bad value must never break a lesson."""
    code = (code or '').strip().lower()
    return code if code in LANGUAGES else DEFAULT


def language_rule(code) -> str:
    """The block added to the end of a system prompt. Empty for English."""
    lang = LANGUAGES[normalise(code)]
    if not lang['rule']:
        return ''
    rule = '\n\nLANGUAGE (this replaces the instruction to write in English): ' + lang['rule']
    rule += ' ' + _KEEP.format(name=lang['name'])
    examples = lang.get('examples') or []
    if examples:
        rule += ' How a tutor sounds in ' + lang['name'] + ':\n' + '\n'.join(f'- {line}' for line in examples)
    return rule


def language_note(code) -> str:
    """A short reminder added to each student turn, like hint_note().

    /api/reply uses the system prompt the browser sends back, so a rule only in
    the opening prompt would be lost when the student switches language mid-lesson.
    """
    lang = LANGUAGES[normalise(code)]
    if not lang['rule']:
        return ''
    return (f"\n\n[Tutor note: reply in {lang['name']}. If you mark an answer, the [CORRECT], [WRONG] or [OPEN] "
            "marker stays in English, on its own line, as the very last thing in your reply.]")
