import math
from typing import Optional

def calculate_haversine_km(lat1: Optional[float], lon1: Optional[float], lat2: Optional[float], lon2: Optional[float]) -> Optional[float]:
    """
    Calculates great-circle distance between two GPS coordinates using Haversine formula in kilometers.
    """
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return None
    r = 6371.0 # Earth radius in km
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi / 2.0)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0)**2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(r * c, 2)

def calculate_eta_minutes(distance_km: Optional[float], avg_speed_kmh: float = 35.0) -> Optional[int]:
    """
    Calculates estimated time of arrival (ETA) in minutes based on distance and average driving speed.
    """
    if distance_km is None:
        return None
    if distance_km <= 0.05:
        return 1
    minutes = int(round((distance_km / avg_speed_kmh) * 60.0))
    return max(1, minutes)
