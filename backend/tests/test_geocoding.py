import pytest
from app.services.geocoding_service import select_best_google_address, geocoding_service


def test_select_best_google_address_prefers_rooftop_and_premise():
    results = [
        {
            "formatted_address": "Ballari, Karnataka, India",
            "geometry": {"location_type": "APPROXIMATE"},
            "types": ["locality", "political"]
        },
        {
            "formatted_address": "BITM Campus, Jnana Prabha, Ballari, Karnataka 583104, India",
            "geometry": {"location_type": "ROOFTOP"},
            "types": ["premise", "establishment", "point_of_interest"]
        },
        {
            "formatted_address": "Hosapete Main Rd, Allipur, Ballari, Karnataka, India",
            "geometry": {"location_type": "RANGE_INTERPOLATED"},
            "types": ["route"]
        }
    ]

    best = select_best_google_address(results)
    assert best == "BITM Campus, Jnana Prabha, Ballari, Karnataka 583104, India"


def test_select_best_google_address_prefers_street_over_city():
    results = [
        {
            "formatted_address": "Karnataka, India",
            "geometry": {"location_type": "APPROXIMATE"},
            "types": ["administrative_area_level_1", "political"]
        },
        {
            "formatted_address": "Cantonment Main Rd, Ballari, Karnataka 583101, India",
            "geometry": {"location_type": "RANGE_INTERPOLATED"},
            "types": ["route"]
        }
    ]

    best = select_best_google_address(results)
    assert best == "Cantonment Main Rd, Ballari, Karnataka 583101, India"


import asyncio

def test_reverse_geocode_nominatim_fallback(monkeypatch):
    monkeypatch.setattr("app.config.settings.GOOGLE_MAPS_API_KEY", None)
    
    # Test reverse geocode returns a valid dictionary with address and coordinates
    result = asyncio.run(geocoding_service.reverse_geocode(15.1394, 76.9214))
    assert result is not None
    assert "address" in result
    assert result["latitude"] == 15.1394
    assert result["longitude"] == 76.9214
