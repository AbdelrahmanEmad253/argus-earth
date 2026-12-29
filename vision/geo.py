import math


def distance_km(lat1, lon1, lat2, lon2):
    """Approximate local distance for small search areas."""
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    return 6371 * math.hypot(x, math.radians(lat2 - lat1))
