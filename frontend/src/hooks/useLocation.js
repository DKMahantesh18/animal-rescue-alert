import { useState, useEffect, useCallback } from 'react';
import { reportService } from '../services/reportService';

/**
 * Selects the most specific address from Google Maps Geocoder results.
 * Prefers ROOFTOP / precise street-level / establishment results over broad cities.
 */
function selectBestGoogleAddress(results) {
  if (!results || results.length === 0) return null;

  const getRank = (item) => {
    const types = item.types || [];
    const locationType = item.geometry?.location_type || '';

    if (locationType === 'ROOFTOP') return 1;
    if (types.some(t => ['premise', 'subpremise', 'point_of_interest', 'establishment', 'street_address'].includes(t))) return 2;
    if (locationType === 'RANGE_INTERPOLATED' || types.includes('route') || types.includes('intersection')) return 3;
    if (types.some(t => ['neighborhood', 'sublocality_level_1', 'sublocality', 'sublocality_level_2'].includes(t))) return 4;
    if (locationType === 'GEOMETRIC_CENTER') return 5;
    if (types.includes('locality')) return 6;
    if (types.includes('administrative_area_level_2')) return 7;
    return 8;
  };

  const sorted = [...results].sort((a, b) => getRank(a) - getRank(b));
  return sorted[0]?.formatted_address || results[0]?.formatted_address || null;
}

export const useLocation = () => {
  const [location, setLocation] = useState({
    latitude: null,
    longitude: null,
    address: '',
    loading: false,
    loaded: false,
    error: null,
    addressError: null,
    statusText: ''
  });

  const getCurrentLocation = useCallback(() => {
    if (!navigator || !navigator.geolocation) {
      setLocation((prev) => ({
        ...prev,
        loading: false,
        loaded: true,
        error: 'Geolocation is not supported by your browser.',
        statusText: ''
      }));
      return;
    }

    setLocation((prev) => ({
      ...prev,
      loading: true,
      error: null,
      addressError: null,
      statusText: 'Detecting your exact location...'
    }));

    const options = {
      enableHighAccuracy: true,
      timeout: 15000,
      maximumAge: 0
    };

    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const lat = position.coords.latitude;
        const lng = position.coords.longitude;

        let detectedAddress = '';
        let addressErrMsg = null;

        // 1. If Google Maps JS API is available on the window, try client-side Geocoder
        if (window.google && window.google.maps && window.google.maps.Geocoder) {
          try {
            const geocoder = new window.google.maps.Geocoder();
            const response = await geocoder.geocode({ location: { lat, lng } });
            if (response && response.results && response.results.length > 0) {
              detectedAddress = selectBestGoogleAddress(response.results);
            }
          } catch (gErr) {
            console.warn('Client-side Google Geocoder error, falling back to backend:', gErr);
          }
        }

        // 2. Fallback to Backend Geocoding service (supports Google API key and Nominatim)
        if (!detectedAddress) {
          try {
            const geoData = await reportService.reverseGeocode(lat, lng);
            if (geoData && geoData.address) {
              detectedAddress = geoData.address;
            }
          } catch (err) {
            console.warn('Reverse geocoding error:', err);
            addressErrMsg = 'Address could not be detected. Please try Refresh GPS.';
          }
        }

        setLocation({
          latitude: lat,
          longitude: lng,
          address: detectedAddress,
          loading: false,
          loaded: true,
          error: null,
          addressError: detectedAddress ? null : addressErrMsg,
          statusText: ''
        });
      },
      (error) => {
        let errorMessage = 'An error occurred while retrieving your location.';
        switch (error.code) {
          case 1: // PERMISSION_DENIED
            errorMessage = 'Location permission is required to automatically detect the address.';
            break;
          case 2: // POSITION_UNAVAILABLE
            errorMessage = 'Location information is currently unavailable. Please check your GPS settings and try again.';
            break;
          case 3: // TIMEOUT
            errorMessage = 'Location request timed out. Please click "Refresh GPS" to try again.';
            break;
          default:
            errorMessage = error.message || errorMessage;
            break;
        }

        setLocation((prev) => ({
          ...prev,
          loading: false,
          loaded: true,
          error: errorMessage,
          statusText: ''
        }));
      },
      options
    );
  }, []);

  useEffect(() => {
    getCurrentLocation();
  }, [getCurrentLocation]);

  return {
    location,
    loading: location.loading,
    error: location.error,
    refreshLocation: getCurrentLocation
  };
};


