"""Validates source registration, not factual correctness or claim-level entailment."""
import re
from urllib.parse import urlsplit, urlunsplit


def canonical_url(value):
    if not isinstance(value, str) or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError('Invalid source URL')
    try:
        parsed = urlsplit(value)
        # Accessing port validates its syntax and range.
        parsed.port
        if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            raise ValueError('Invalid source URL')
    except ValueError as exc:
        raise ValueError('Invalid source URL') from exc
    # Keep query parameters: different document IDs must not collapse to the same source.
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path or '/', parsed.query, ''))


def validate_report(report, references):
    allowed = {canonical_url(url) for url in references}
    links = re.findall(r'https?://[^\s<>"\']+', report, flags=re.IGNORECASE)
    links = [canonical_url(url.rstrip(').,;]')) for url in links]
    if not allowed or not links:
        raise ValueError('Report has no registered source links')
    unknown = set(links) - allowed
    if unknown:
        raise ValueError('Report contains unregistered source links')
    return {'registered_sources': len(allowed), 'linked_sources': len(set(links))}
