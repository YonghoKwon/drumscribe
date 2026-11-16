"""Optional velocity-based notation marks. Not wired into the pipeline."""


def derive_marks(events, *, ghost_below=None, accent_above=None):
    """Return copies of ``events`` with ``ghost`` / ``accent`` derived from ``velocity``.

    ``ghost_below``: snare events with velocity strictly below it get ``ghost: True``.
    ``accent_above``: events of any instrument with velocity strictly above it get
    ``accent: True``.

    Both thresholds default to None, which leaves the events unmarked (only copied).
    Events without a ``velocity`` and marks that are already set are never changed.
    The thresholds are deliberately not given defaults: they must be chosen later
    on measured data (velocity estimates against reference scores), so this helper
    is not called by the transcription pipeline by default.
    """
    marked = []
    for event in events:
        event = dict(event)
        velocity = event.get('velocity')
        if velocity is not None:
            if (ghost_below is not None and event.get('instrument') == 'snare'
                    and velocity < ghost_below):
                event.setdefault('ghost', True)
            if accent_above is not None and velocity > accent_above:
                event.setdefault('accent', True)
        marked.append(event)
    return marked
