from django.conf import settings
from django.core.cache import cache
from django.utils import timezone


def ai_limited(user):
    """Counts one AI call for this user; True when the hourly limit is exceeded."""
    key = f"ai:{user.id}:{timezone.now():%Y%m%d%H}"
    n = cache.get(key, 0) + 1
    cache.set(key, n, 3700)
    return n > settings.AI_HOURLY_LIMIT
