import axios from "axios";

const API_BASE = "http://127.0.0.1:8000/api";

// Free external APIs for hotel data
const FREE_APIS = {
  // Overpass API for OpenStreetMap hotel data
  OVERPASS: "https://overpass-api.de/api/interpreter",
  
  // Nominatim for geocoding
  NOMINATIM: "https://nominatim.openstreetmap.org",
  
  // WikiMedia for place information
  WIKIPEDIA: "https://en.wikipedia.org/api/rest_v1/page/summary",
  
  // Open-Meteo for weather data
  WEATHER: "https://api.open-meteo.com/v1/forecast"
};

// Normalize args: support both positional and object styles
const normalizeSearchArgs = (args) => {
  if (args.length === 1 && typeof args[0] === 'object' && args[0] !== null) {
    const p = args[0];
    return {
      city: p.city,
      checkIn: p.check_in || p.checkIn,
      checkOut: p.check_out || p.checkOut,
      adults: p.guests || p.adults || 2,
      options: p.options || {}
    };
  }
  return {
    city: args[0],
    checkIn: args[1],
    checkOut: args[2],
    adults: args[3],
    options: args[4] || {}
  };
};

export const searchHotels = async (...rawArgs) => {
  const { city, checkIn, checkOut, adults, options } = normalizeSearchArgs(rawArgs);
  const opts = options || {};
  if (!city) {
    return [];
  }
  try {
    // First, try to get hotel data from our backend
    const response = await axios.get(`${API_BASE}/hotels`, {
      params: {
        city,
        check_in: checkIn,
        check_out: checkOut,
        adults,
        max_distance_km: opts.maxDistanceKm,
        min_amenity_score: opts.minAmenityScore,
        preferred_price_tier: opts.preferredPriceTier,
        include_neighborhood: opts.includeNeighborhood === true,
        neighborhood_radius_m: opts.neighborhoodRadiusM || 800,
      },
      timeout: 8000
    });
    
    // Unwrap backend shape
    let backendResults = [];
    if (response.data && response.data.data && response.data.data.body && response.data.data.body.searchResults) {
      backendResults = response.data.data.body.searchResults.results || [];
    } else if (Array.isArray(response.data)) {
      backendResults = response.data;
    }
    if (backendResults.length > 0) {
      // Optionally curate backend results for consistency
      if (opts.curate) {
        return curateHotels(backendResults, city, { preferredPriceTier: opts.preferredPriceTier });
      }
      return backendResults;
    }
    
    // If no backend data, fetch from free external APIs
  const externalHotels = await fetchHotelsFromExternalAPIs(city);
  return opts.curate ? curateHotels(externalHotels, city, { preferredPriceTier: opts.preferredPriceTier }) : externalHotels;
    
  } catch (err) {
    console.error("Error fetching hotels from backend:", err);
    
    // Fallback to external APIs
    try {
      const externalHotels = await fetchHotelsFromExternalAPIs(city);
      // Optional client-side ranking fallback
      if (opts.curate) {
        return curateHotels(externalHotels, city, { preferredPriceTier: opts.preferredPriceTier });
      }
      if (opts.preferredPriceTier || opts.maxDistanceKm || opts.minAmenityScore) {
        let filtered = [...externalHotels];
        if (opts.maxDistanceKm != null) {
          filtered = filtered.filter(h => (h.distance != null ? (h.distance/1000) <= opts.maxDistanceKm : true));
        }
        if (opts.minAmenityScore != null) {
          // External API path may not have amenityScore; skip if absent
        }
        filtered = sortHotelsClient(filtered, opts.preferredPriceTier);
        return filtered;
      }
      return externalHotels;
    } catch (externalErr) {
      console.error("Error fetching hotels from external APIs:", externalErr);
      throw externalErr;
    }
  }
};

// Client-side ranking fallback mirroring server logic (amenities may be missing)
const sortHotelsClient = (hotels, preferredTier) => {
  const tierOrder = { 'budget': 0, 'mid-range': 1, 'luxury': 2 };
  const getTierOrder = (t) => tierOrder[(t || '').toLowerCase()] ?? 1;
  const getDistKm = (h) => {
    if (h.distanceKm != null) return h.distanceKm;
    if (h.distance != null) return h.distance / 1000;
    return 0;
  };
  const score = (h) => {
    const amen = Number(h.amenityScore || 0);
    const dist = Number(getDistKm(h));
    let bonus = 0;
    if (preferredTier) {
      const ht = (h.priceTier || '').toLowerCase();
      const pt = preferredTier.toLowerCase();
      if (ht === pt) bonus = 2;
      else if (Math.abs(getTierOrder(ht) - getTierOrder(pt)) === 1) bonus = 1;
    }
    return amen + bonus - 0.3 * dist;
  };
  return [...hotels].sort((a, b) => {
    const diff = score(b) - score(a);
    if (diff !== 0) return diff;
    return (getDistKm(a) - getDistKm(b));
  });
};

// Enhance hotel data with additional information
const enhanceHotelData = async (hotels, city) => {
  try {
    // Get location coordinates for the city
    const coordinates = await getCityCoordinates(city);
    
    // Get weather data for the city
    const weather = await getWeatherData(coordinates);
    
    // Enhance each hotel with additional information
    const enhancedHotels = await Promise.all(
      hotels.map(async (hotel) => {
        // Get additional details for each hotel
        const enhancedHotel = await enhanceSingleHotel(hotel, coordinates);
        return {
          ...hotel,
          ...enhancedHotel,
          weather: weather
        };
      })
    );
    
    return enhancedHotels;
  } catch (error) {
    console.error("Error enhancing hotel data:", error);
    return hotels; // Return original data if enhancement fails
  }
};

// Fetch hotels from multiple free external APIs
const fetchHotelsFromExternalAPIs = async (city) => {
  try {
    // Get city coordinates
    const coordinates = await getCityCoordinates(city);
    
    // Get weather data
    const weather = await getWeatherData(coordinates);
    
    // Fetch from multiple sources
    const [overpassHotels, nominatimHotels] = await Promise.allSettled([
      fetchHotelsFromOverpass(coordinates.lat, coordinates.lon, 10000, coordinates.bbox),
      fetchHotelsFromNominatim(city, coordinates.bbox)
    ]);
    
    // Combine results
    let allHotels = [];
    
    if (overpassHotels.status === "fulfilled") {
      allHotels = [...allHotels, ...overpassHotels.value];
    }
    
    if (nominatimHotels.status === "fulfilled") {
      allHotels = [...allHotels, ...nominatimHotels.value];
    }
    
    // Remove duplicates and enhance data
  const uniqueHotels = removeDuplicateHotels(allHotels);
    const enhancedHotels = await enhanceHotelDetails(uniqueHotels, coordinates, weather);
    
    return enhancedHotels;
  } catch (error) {
    console.error("Error fetching from external APIs:", error);
    return getFallbackHotels(city);
  }
};

// Get city coordinates using Nominatim with multiple strategies; do NOT return (0,0) silently.
const getCityCoordinates = async (city) => {
  const headers = { "User-Agent": "HotelAgent/1.1" };
  const attempts = [
    `${FREE_APIS.NOMINATIM}/search?q=${encodeURIComponent(city)}&format=json&limit=1`,
    `${FREE_APIS.NOMINATIM}/search?city=${encodeURIComponent(city)}&format=json&limit=1`,
  ];
  let lastErr;
  for (const url of attempts) {
    try {
      const resp = await axios.get(url, { headers, timeout: 10000 });
      if (resp.data && resp.data.length > 0) {
        const r = resp.data[0];
        const bbox = Array.isArray(r.boundingbox) && r.boundingbox.length === 4
          ? {
              south: parseFloat(r.boundingbox[0]),
              north: parseFloat(r.boundingbox[1]),
              west: parseFloat(r.boundingbox[2]),
              east: parseFloat(r.boundingbox[3]),
            }
          : undefined;
        return { lat: parseFloat(r.lat), lon: parseFloat(r.lon), bbox };
      }
    } catch (e) {
      lastErr = e;
    }
  }
  throw new Error(`City coordinates not found for ${city}: ${lastErr || 'no results'}`);
};

// Get weather data for location
const getWeatherData = async (coordinates) => {
  try {
    const response = await axios.get(
      `${FREE_APIS.WEATHER}?latitude=${coordinates.lat}&longitude=${coordinates.lon}&current_weather=true`,
      { timeout: 8000 }
    );
    
    return response.data.current_weather || null;
  } catch (error) {
    console.error("Error getting weather data:", error);
    return null;
  }
};

// Fetch hotels from Overpass API (OpenStreetMap) with bbox preference and dedupe
const fetchHotelsFromOverpass = async (lat, lon, radius, bbox) => {
  try {
    const useBbox = bbox && typeof bbox === 'object';
    const region = useBbox
      ? `(${bbox.south},${bbox.west},${bbox.north},${bbox.east})`
      : `(around:${radius},${lat},${lon})`;
    const query = `
      [out:json][timeout:25];
      (
        node["tourism"="hotel"]${region};
        way["tourism"="hotel"]${region};
        node["amenity"="hotel"]${region};
        way["amenity"="hotel"]${region};
        node["tourism"="guest_house"]${region};
        way["tourism"="guest_house"]${region};
      );
      out center meta;
    `;
  const response = await axios.post(FREE_APIS.OVERPASS, query, { headers: { "Content-Type": "text/plain" }, timeout: 12000 });
    if (response.data && response.data.elements) {
      const seen = new Set();
      return response.data.elements
        .filter(el => el.tags && el.tags.name)
        .map(el => {
          const tags = el.tags;
          const coords = el.lat && el.lon ? [el.lat, el.lon] : (el.center ? [el.center.lat, el.center.lon] : [lat, lon]);
          const name = String(tags.name);
          const key = `${name.toLowerCase()}|${coords.map(c => Number(c).toFixed(3)).join(',')}`;
          if (seen.has(key)) return null;
          seen.add(key);
          return {
            id: `overpass-${el.id}`,
            name,
            type: tags.tourism || tags.amenity || 'hotel',
            address: formatAddress(tags),
            coordinates: coords,
            amenities: extractAmenities(tags),
            source: 'OpenStreetMap'
          };
        })
        .filter(Boolean);
    }
    return [];
  } catch (error) {
    console.error('Error fetching hotels from Overpass:', error);
    return [];
  }
};

// Fetch hotels from Nominatim
const fetchHotelsFromNominatim = async (city, bbox) => {
  try {
    const headers = { "User-Agent": "HotelAgent/1.1" };
    let url;
    if (bbox && typeof bbox === 'object') {
      // Constrain search within city bbox to avoid far-away results
      const viewbox = `${bbox.west},${bbox.north},${bbox.east},${bbox.south}`; // lon1,lat1,lon2,lat2
      url = `${FREE_APIS.NOMINATIM}/search?q=hotel&format=json&limit=50&bounded=1&viewbox=${encodeURIComponent(viewbox)}`;
    } else {
      url = `${FREE_APIS.NOMINATIM}/search?q=hotel+in+${encodeURIComponent(city)}&format=json&limit=20`;
    }
  const response = await axios.get(url, { headers, timeout: 10000 });
    
    if (response.data) {
      return response.data
        .filter(item => (item.display_name || item.name) && item.lat && item.lon)
        .map(item => ({
          id: `nominatim-${item.place_id}`,
          name: (item.name || item.display_name || '').split(',')[0],
          type: "hotel",
          address: item.display_name,
          coordinates: [parseFloat(item.lat), parseFloat(item.lon)],
          source: "Nominatim"
        }));
    }
    
    return [];
  } catch (error) {
    console.error("Error fetching hotels from Nominatim:", error);
    return [];
  }
};

// Enhance single hotel with additional details
const enhanceSingleHotel = async (hotel, coordinates) => {
  try {
    // Get distance from city center
    let distance = null;
    if (hotel.coordinates && coordinates) {
      distance = calculateDistance(
        coordinates.lat, 
        coordinates.lon, 
        hotel.coordinates[0], 
        hotel.coordinates[1]
      );
    }
    
    // Get place description from Wikipedia
    let description = null;
    if (hotel.name) {
      description = await getPlaceDescription(hotel.name);
    }
    
    // Generate placeholder images (since we can't get real images without API keys)
    const images = generatePlaceholderImages(hotel.name);
    
    return {
      distance: distance ? Math.round(distance) : null,
      description,
      images,
      enhanced: true
    };
  } catch (error) {
    console.error("Error enhancing single hotel:", error);
    return {};
  }
};

// Get place description from Wikipedia
const getPlaceDescription = async (placeName) => {
  try {
    const response = await axios.get(
      `https://en.wikipedia.org/api/rest_v1/page/summary/${encodeURIComponent(placeName)}`
    );
    
    return response.data.extract || null;
  } catch (error) {
    console.error("Error getting place description:", error);
    return null;
  }
};

// Generate placeholder images for hotels
const generatePlaceholderImages = (hotelName) => {
  // Since we can't access real hotel images without API keys,
  // we'll generate placeholder image URLs
  const baseUrls = [
    "https://placehold.co/600x400/4F46E5/FFFFFF?text=",
    "https://placehold.co/600x400/7C3AED/FFFFFF?text=",
    "https://placehold.co/600x400/0D9488/FFFFFF?text=",
    "https://placehold.co/600x400/DC2626/FFFFFF?text=",
    "https://placehold.co/600x400/EA580C/FFFFFF?text="
  ];
  
  return baseUrls.map((url, index) => ({
    id: `placeholder-${index}`,
    url: `${url}${encodeURIComponent(hotelName || "Hotel")}`,
    thumbnail: `${url}${encodeURIComponent(hotelName || "Hotel")}`,
    isPlaceholder: true
  }));
};

// Enhance hotel details with weather and distance
const enhanceHotelDetails = async (hotels, coordinates, weather) => {
  return hotels.map(hotel => ({
    ...hotel,
    distance: hotel.coordinates ? 
      Math.round(calculateDistance(
        coordinates.lat, 
        coordinates.lon, 
        hotel.coordinates[0], 
        hotel.coordinates[1]
      )) : null,
    weather: weather,
    images: generatePlaceholderImages(hotel.name)
  }));
};

// Remove duplicate hotels based on name and location
const removeDuplicateHotels = (hotels) => {
  const seen = new Set();
  // Safe diacritic removal (avoid Unicode property escapes for broad compatibility)
  const norm = (s) => (s || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
  return hotels.filter(hotel => {
    const [lat, lon] = Array.isArray(hotel.coordinates) ? hotel.coordinates : [null, null];
    const latr = lat != null ? Number(lat).toFixed(3) : 'x';
    const lonr = lon != null ? Number(lon).toFixed(3) : 'x';
    const key = `${norm(hotel.name)}|${latr},${lonr}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
};

// Heuristic price tier based on brand keywords and amenities
const determinePriceTier = (name = '', amenities = []) => {
  const n = name.toLowerCase();
  const has = (kw) => n.includes(kw);
  if (has('ritz') || has('st regis') || has('waldorf') || has('four seasons') || has('marriott') || has('hilton')) {
    return 'luxury';
  }
  if (has('ibis budget') || has('formule 1') || has('premiere classe') || has('budget')) {
    return 'budget';
  }
  if (has('ibis') || has('kyriad') || has('campanile') || has('b&b')) {
    return 'mid-range';
  }
  // fallback by amenity richness
  const rich = (amenities || []).length;
  if (rich >= 6) return 'luxury';
  if (rich >= 3) return 'mid-range';
  return 'budget';
};

// Local LLM-like summarization without external keys
const summarizeHotel = (hotel, city, stylePreference) => {
  const km = hotel.distance != null ? `${(Number(hotel.distance)/1000).toFixed(1)} km` : '–';
  const tier = hotel.priceTier || determinePriceTier(hotel.name, hotel.amenities);
  const am = (hotel.amenities || []).slice(0, 3).join(', ');
  const parts = [];
  parts.push(`${hotel.name}`);
  if (hotel.address) parts.push(hotel.address.split(',').slice(0,5).join(', '));
  parts.push(`Approx. ${km} from ${city} center`);
  parts.push(`Category: ${tier}${stylePreference?` (pref: ${stylePreference})`:''}`);
  if (am) parts.push(`Highlights: ${am}`);
  return parts.join(' · ');
};

// Curate and rank hotels according to options
const curateHotels = (hotels, city, options = {}) => {
  const preferred = (options.preferredPriceTier || '').toLowerCase();
  const getDist = (h) => (h.distance != null ? Number(h.distance) : (h.distanceKm != null ? h.distanceKm * 1000 : Infinity));
  const withTier = hotels.map(h => ({ ...h, priceTier: h.priceTier || determinePriceTier(h.name, h.amenities) }));
  const score = (h) => {
    const tier = (h.priceTier || '').toLowerCase();
    const tierBonus = preferred ? (tier === preferred ? 3 : (Math.abs(['budget','mid-range','luxury'].indexOf(tier) - ['budget','mid-range','luxury'].indexOf(preferred)) === 1 ? 1 : 0)) : 0;
    const amen = (h.amenities || []).length * 0.3;
    const dist = getDist(h);
    const distPenalty = isFinite(dist) ? Math.min(dist / 1000, 50) * 0.1 : 5; // up to -5
    return tierBonus + amen - distPenalty;
  };
  const deduped = removeDuplicateHotels(withTier);
  const ranked = deduped.sort((a,b) => score(b) - score(a));
  // Ensure variety: take top preferred and sprinkle others
  let final = ranked;
  if (preferred) {
    const hit = ranked.filter(h => (h.priceTier||'').toLowerCase() === preferred).slice(0, 7);
    const others = ranked.filter(h => (h.priceTier||'').toLowerCase() !== preferred).slice(0, 5);
    final = [...hit, ...others].slice(0, 10);
  } else {
    final = ranked.slice(0, 10);
  }
  return final.map(h => ({
    ...h,
    summary: summarizeHotel(h, city, options.preferredPriceTier)
  }));
};

// Format address from OSM tags
const formatAddress = (tags) => {
  const parts = [];
  if (tags["addr:street"]) parts.push(tags["addr:street"]);
  if (tags["addr:city"]) parts.push(tags["addr:city"]);
  if (tags["addr:postcode"]) parts.push(tags["addr:postcode"]);
  return parts.join(", ") || null;
};

// Extract amenities from OSM tags
const extractAmenities = (tags) => {
  const amenities = [];
  if (tags.internet_access === "wlan") amenities.push("Free WiFi");
  if (tags.wheelchair === "yes") amenities.push("Wheelchair Accessible");
  if (tags.air_conditioning === "yes") amenities.push("Air Conditioning");
  if (tags.swimming_pool === "yes") amenities.push("Swimming Pool");
  if (tags.restaurant === "yes") amenities.push("Restaurant");
  if (tags.bar === "yes") amenities.push("Bar");
  if (tags.parking === "yes") amenities.push("Parking");
  if (tags.pets === "yes") amenities.push("Pet Friendly");
  return amenities;
};

// Calculate distance between two coordinates (in meters)
const calculateDistance = (lat1, lon1, lat2, lon2) => {
  const R = 6371e3; // Earth's radius in meters
  const φ1 = lat1 * Math.PI/180;
  const φ2 = lat2 * Math.PI/180;
  const Δφ = (lat2-lat1) * Math.PI/180;
  const Δλ = (lon2-lon1) * Math.PI/180;

  const a = Math.sin(Δφ/2) * Math.sin(Δφ/2) +
            Math.cos(φ1) * Math.cos(φ2) *
            Math.sin(Δλ/2) * Math.sin(Δλ/2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));

  return R * c;
};

// Fallback hotels when all APIs fail
const getFallbackHotels = (city) => {
  return [
    {
      id: "fallback-1",
      name: `${city} Central Hotel`,
      type: "hotel",
      address: `Central ${city}`,
      coordinates: [0, 0],
      amenities: ["Free WiFi", "Restaurant", "Parking"],
      description: `A comfortable hotel located in the heart of ${city}`,
      images: generatePlaceholderImages(`${city} Central Hotel`),
      source: "fallback"
    },
    {
      id: "fallback-2",
      name: `${city} Garden Inn`,
      type: "hotel",
      address: `Garden Street, ${city}`,
      coordinates: [0, 0],
      amenities: ["Free WiFi", "Air Conditioning", "Restaurant"],
      description: `A peaceful hotel surrounded by beautiful gardens in ${city}`,
      images: generatePlaceholderImages(`${city} Garden Inn`),
      source: "fallback"
    },
    {
      id: "fallback-3",
      name: `${city} Business Suites`,
      type: "hotel",
      address: `Business District, ${city}`,
      coordinates: [0, 0],
      amenities: ["Free WiFi", "Business Center", "Parking"],
      description: `A modern hotel perfect for business travelers in ${city}`,
      images: generatePlaceholderImages(`${city} Business Suites`),
      source: "fallback"
    }
  ];
};

// Convenience wrapper to always curate using local LLM-like summarization
export const searchAndCurateHotels = async (city, checkIn, checkOut, adults, options = {}) => {
  const results = await searchHotels(city, checkIn, checkOut, adults, { ...options, curate: true });
  return results;
};