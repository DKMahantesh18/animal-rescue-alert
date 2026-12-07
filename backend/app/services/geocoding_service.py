import os
import logging
import httpx
from typing import Optional, Dict, Any, List
from app.config import settings

logger = logging.getLogger(__name__)


def select_best_google_address(results: List[Dict[str, Any]]) -> Optional[str]:
    """
    Selects the most specific human-readable address from Google Geocoding results.
    Prefers ROOFTOP / precise street-level / establishment results over broad city names.
    """
    if not results:
        return None

    def get_specificity_rank(item: Dict[str, Any]) -> int:
        types = item.get("types", [])
        loc_type = item.get("geometry", {}).get("location_type", "")

        # Rank 1: Exact rooftop or precise premises / building / point of interest
        if loc_type == "ROOFTOP":
            return 1
        if any(t in types for t in ["premise", "subpremise", "point_of_interest", "establishment", "street_address"]):
            return 2
        # Rank 3: Road / street / intersection
        if loc_type == "RANGE_INTERPOLATED" or "route" in types or "intersection" in types:
            return 3
        # Rank 4: Neighborhood / sublocality
        if any(t in types for t in ["neighborhood", "sublocality_level_1", "sublocality", "sublocality_level_2"]):
            return 4
        # Rank 5: Geometric center of small area
        if loc_type == "GEOMETRIC_CENTER":
            return 5
        # Rank 6: Locality / City level
        if "locality" in types:
            return 6
        # Rank 7: District / State
        if "administrative_area_level_2" in types:
            return 7
        return 8

    sorted_results = sorted(results, key=get_specificity_rank)
    best = sorted_results[0].get("formatted_address") if sorted_results else None
    return best or results[0].get("formatted_address")


class GeocodingService:
    @staticmethod
    async def reverse_geocode(latitude: float, longitude: float) -> Optional[Dict[str, Any]]:
        """
        Reverse geocodes exact GPS coordinates to the most specific human-readable address.
        Uses Google Maps Geocoding API if key is available, and falls back to Nominatim OSM.
        """
        google_api_key = (
            settings.GOOGLE_MAPS_API_KEY
            or os.getenv("GOOGLE_MAPS_API_KEY")
            or os.getenv("GOOGLE_API_KEY")
            or os.getenv("VITE_GOOGLE_MAPS_API_KEY")
        )

        # 1. Try Google Maps Geocoding API if key is present
        if google_api_key and google_api_key.strip() and not google_api_key.startswith("your_"):
            try:
                async with httpx.AsyncClient(timeout=8.0, verify=False) as client:
                    resp = await client.get(
                        "https://maps.googleapis.com/maps/api/geocode/json",
                        params={
                            "latlng": f"{latitude},{longitude}",
                            "key": google_api_key.strip()
                        }
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        status = data.get("status")
                        if status == "OK" and data.get("results"):
                            best_address = select_best_google_address(data["results"])
                            if best_address:
                                return {
                                    "address": best_address,
                                    "latitude": latitude,
                                    "longitude": longitude,
                                    "provider": "google",
                                    "status": "OK"
                                }
                        else:
                            logger.warning(f"Google Geocoding API returned status: {status}")
            except Exception as e:
                logger.error(f"Error calling Google Geocoding API: {e}")

        # 2. Fallback to OpenStreetMap Nominatim for dynamic reverse geocoding
        try:
            async with httpx.AsyncClient(timeout=8.0, verify=False) as client:
                resp = await client.get(
                    "https://nominatim.openstreetmap.org/reverse",
                    params={
                        "lat": latitude,
                        "lon": longitude,
                        "format": "json",
                        "addressdetails": 1
                    },
                    headers={
                        "User-Agent": "AnimalRescueAlertSystem/1.0 (Emergency Animal Rescue Dispatch)"
                    }
                )
                if resp.status_code == 200:
                    data = resp.json()
                    addr = data.get("address", {})
                    
                    # Construct specific address hierarchy
                    specific_parts = []
                    for key in ["amenity", "building", "house_name", "house_number", "road", "pedestrian", "suburb", "neighbourhood", "city_district", "city", "town", "village", "state", "postcode", "country"]:
                        val = addr.get(key)
                        if val and val not in specific_parts:
                            specific_parts.append(val)

                    formatted = ", ".join(specific_parts) if specific_parts else data.get("display_name")
                    if formatted:
                        return {
                            "address": formatted,
                            "latitude": latitude,
                            "longitude": longitude,
                            "provider": "nominatim",
                            "status": "OK"
                        }
        except Exception as e:
            logger.error(f"Error calling OpenStreetMap reverse geocoding: {e}")

        return None


geocoding_service = GeocodingService()
