"""Optional offline provider output. This interface has no execution capability."""
import math

from ..shared_asset import require
from ..visual_inspector.analysis import match, open_package


def review_observations(folder, package_id, observations):
    """Match a provider's image references to the externally selected MAYA-028 package."""
    package, _ = open_package(folder)
    require(package['package_id'] == package_id, 'HOLD_CAPTURE_BINDING')
    require(isinstance(observations, dict) and set(observations) == {'package_id', 'hypotheses'}
            and observations['package_id'] == package_id, 'HOLD_OBSERVATION_PACKAGE')
    items = observations['hypotheses']
    require(isinstance(items, list) and len(items) <= 64, 'HOLD_OBSERVATION_COUNT')
    hypotheses, scores = [], []
    for item in items:
        require(isinstance(item, dict), 'HOLD_OBSERVATION')
        score = item.get('confidence')
        require(type(score) in (int, float) and 0 <= score <= 1 and math.isfinite(score),
                'HOLD_OBSERVATION_CONFIDENCE')
        hypotheses.append({key: value for key, value in item.items() if key != 'confidence'})
        scores.append(score)
    result = match(package, {'package_id': package_id, 'hypotheses': hypotheses})
    for issue, score in zip(result['issues'], scores):
        issue.update(provider_confidence=score, requires_human_review=True)
    return result
