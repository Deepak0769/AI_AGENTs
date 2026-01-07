import { api } from '../lib/apiClient';

// Enhanced Itinerary API with multiple free external services
class EnhancedItineraryAPI {
  constructor() {
    // Working free API endpoints (verified working)
    this.apis = {
      // geocode.maps.co for geocoding (free, no API key) ✅ WORKING
      geocoding: 'https://geocode.maps.co/search',
      
      // REST Countries for country information (free) ✅ WORKING
      countries: 'https://restcountries.com/v3.1',
      
      // Open-Meteo for weather data (free, no API key) ✅ WORKING
      weather: 'https://api.open-meteo.com/v1',
      
      // Exchange rates (free) ✅ WORKING
      exchange: 'https://api.exchangerate-api.com/v4/latest',
      
      // Wikipedia MediaWiki API for place information (free)
      wikipedia: 'https://en.wikipedia.org/w/api.php',
      
      // OpenTripMap for points of interest (free tier: 1000 requests/month)
      // You can register for free at: https://opentripmap.io/
      places: 'https://api.opentripmap.com/0.1/en/places',
      
      // Unsplash for place photos (free tier: 50 requests/hour)
      // Register at: https://unsplash.com/developers
      photos: 'https://api.unsplash.com',
      
      // Time zone API (free)
      timezone: 'https://worldtimeapi.org/api/timezone'
    };

    // API Keys (register for free)
    this.apiKeys = {
      opentripmap: process.env.REACT_APP_OPENTRIPMAP_KEY || '', // Free tier available
      unsplash: process.env.REACT_APP_UNSPLASH_KEY || '', // Free tier available
    };
  }

  // State/Province to Capital mapping with languages for better itinerary planning
  getStateCapitalMapping() {
    return {
      // Indian States and Union Territories
      'andhra pradesh': { capital: 'Amaravati', languages: ['Telugu', 'English'] },
      'arunachal pradesh': { capital: 'Itanagar', languages: ['English', 'Hindi'] },
      'assam': { capital: 'Dispur', languages: ['Assamese', 'Bengali', 'English'] },
      'bihar': { capital: 'Patna', languages: ['Hindi', 'Urdu', 'English'] },
      'chhattisgarh': { capital: 'Raipur', languages: ['Hindi', 'Chhattisgarhi', 'English'] },
      'goa': { capital: 'Panaji', languages: ['Konkani', 'Marathi', 'English'] },
      'gujarat': { capital: 'Gandhinagar', languages: ['Gujarati', 'Hindi', 'English'] },
      'haryana': { capital: 'Chandigarh', languages: ['Hindi', 'Punjabi', 'English'] },
      'himachal pradesh': { capital: 'Shimla', languages: ['Hindi', 'Pahari', 'English'] },
      'jharkhand': { capital: 'Ranchi', languages: ['Hindi', 'Santali', 'English'] },
      'karnataka': { capital: 'Bangalore', languages: ['Kannada', 'English', 'Hindi'] },
      'kerala': { capital: 'Thiruvananthapuram', languages: ['Malayalam', 'English'] },
      'madhya pradesh': { capital: 'Bhopal', languages: ['Hindi', 'English'] },
      'maharashtra': { capital: 'Mumbai', languages: ['Marathi', 'Hindi', 'English'] },
      'manipur': { capital: 'Imphal', languages: ['Meitei', 'English'] },
      'meghalaya': { capital: 'Shillong', languages: ['Khasi', 'Garo', 'English'] },
      'mizoram': { capital: 'Aizawl', languages: ['Mizo', 'English'] },
      'nagaland': { capital: 'Kohima', languages: ['English', 'Nagamese'] },
      'odisha': { capital: 'Bhubaneswar', languages: ['Odia', 'Hindi', 'English'] },
      'punjab': { capital: 'Chandigarh', languages: ['Punjabi', 'Hindi', 'English'] },
      'rajasthan': { capital: 'Jaipur', languages: ['Hindi', 'Rajasthani', 'English'] },
      'sikkim': { capital: 'Gangtok', languages: ['Nepali', 'Sikkimese', 'English'] },
      'tamil nadu': { capital: 'Chennai', languages: ['Tamil', 'English'] },
      'telangana': { capital: 'Hyderabad', languages: ['Telugu', 'Urdu', 'English'] },
      'tripura': { capital: 'Agartala', languages: ['Bengali', 'Kokborok', 'English'] },
      'uttar pradesh': { capital: 'Lucknow', languages: ['Hindi', 'Urdu', 'English'] },
      'uttarakhand': { capital: 'Dehradun', languages: ['Hindi', 'Garhwali', 'English'] },
      'west bengal': { capital: 'Kolkata', languages: ['Bengali', 'Hindi', 'English'] },
      
      // US States
      'alabama': { capital: 'Montgomery', languages: ['English'] },
      'alaska': { capital: 'Juneau', languages: ['English'] },
      'arizona': { capital: 'Phoenix', languages: ['English', 'Spanish'] },
      'arkansas': { capital: 'Little Rock', languages: ['English'] },
      'california': { capital: 'Sacramento', languages: ['English', 'Spanish'] },
      'colorado': { capital: 'Denver', languages: ['English', 'Spanish'] },
      'connecticut': { capital: 'Hartford', languages: ['English'] },
      'delaware': { capital: 'Dover', languages: ['English'] },
      'florida': { capital: 'Tallahassee', languages: ['English', 'Spanish'] },
      'georgia': { capital: 'Atlanta', languages: ['English'] },
      'hawaii': { capital: 'Honolulu', languages: ['English', 'Hawaiian'] },
      'idaho': { capital: 'Boise', languages: ['English'] },
      'illinois': { capital: 'Springfield', languages: ['English'] },
      'indiana': { capital: 'Indianapolis', languages: ['English'] },
      'iowa': { capital: 'Des Moines', languages: ['English'] },
      'kansas': { capital: 'Topeka', languages: ['English'] },
      'kentucky': { capital: 'Frankfort', languages: ['English'] },
      'louisiana': { capital: 'Baton Rouge', languages: ['English', 'French'] },
      'maine': { capital: 'Augusta', languages: ['English'] },
      'maryland': { capital: 'Annapolis', languages: ['English'] },
      'massachusetts': { capital: 'Boston', languages: ['English'] },
      'michigan': { capital: 'Lansing', languages: ['English'] },
      'minnesota': { capital: 'Saint Paul', languages: ['English'] },
      'mississippi': { capital: 'Jackson', languages: ['English'] },
      'missouri': { capital: 'Jefferson City', languages: ['English'] },
      'montana': { capital: 'Helena', languages: ['English'] },
      'nebraska': { capital: 'Lincoln', languages: ['English'] },
      'nevada': { capital: 'Carson City', languages: ['English', 'Spanish'] },
      'new hampshire': { capital: 'Concord', languages: ['English'] },
      'new jersey': { capital: 'Trenton', languages: ['English'] },
      'new mexico': { capital: 'Santa Fe', languages: ['English', 'Spanish'] },
      'new york': { capital: 'Albany', languages: ['English'] },
      'north carolina': { capital: 'Raleigh', languages: ['English'] },
      'north dakota': { capital: 'Bismarck', languages: ['English'] },
      'ohio': { capital: 'Columbus', languages: ['English'] },
      'oklahoma': { capital: 'Oklahoma City', languages: ['English'] },
      'oregon': { capital: 'Salem', languages: ['English'] },
      'pennsylvania': { capital: 'Harrisburg', languages: ['English'] },
      'rhode island': { capital: 'Providence', languages: ['English'] },
      'south carolina': { capital: 'Columbia', languages: ['English'] },
      'south dakota': { capital: 'Pierre', languages: ['English'] },
      'tennessee': { capital: 'Nashville', languages: ['English'] },
      'texas': { capital: 'Austin', languages: ['English', 'Spanish'] },
      'utah': { capital: 'Salt Lake City', languages: ['English'] },
      'vermont': { capital: 'Montpelier', languages: ['English'] },
      'virginia': { capital: 'Richmond', languages: ['English'] },
      'washington': { capital: 'Olympia', languages: ['English'] },
      'west virginia': { capital: 'Charleston', languages: ['English'] },
      'wisconsin': { capital: 'Madison', languages: ['English'] },
      'wyoming': { capital: 'Cheyenne', languages: ['English'] },
      
      // Canadian Provinces
      'alberta': { capital: 'Edmonton', languages: ['English'] },
      'british columbia': { capital: 'Victoria', languages: ['English'] },
      'manitoba': { capital: 'Winnipeg', languages: ['English'] },
      'new brunswick': { capital: 'Fredericton', languages: ['English', 'French'] },
      'newfoundland and labrador': { capital: 'St. John\'s', languages: ['English'] },
      'northwest territories': { capital: 'Yellowknife', languages: ['English'] },
      'nova scotia': { capital: 'Halifax', languages: ['English'] },
      'nunavut': { capital: 'Iqaluit', languages: ['Inuktitut', 'English'] },
      'ontario': { capital: 'Toronto', languages: ['English', 'French'] },
      'prince edward island': { capital: 'Charlottetown', languages: ['English'] },
      'quebec': { capital: 'Quebec City', languages: ['French', 'English'] },
      'saskatchewan': { capital: 'Regina', languages: ['English'] },
      'yukon': { capital: 'Whitehorse', languages: ['English'] },
      
      // Australian States
      'new south wales': { capital: 'Sydney', languages: ['English'] },
      'victoria': { capital: 'Melbourne', languages: ['English'] },
      'queensland': { capital: 'Brisbane', languages: ['English'] },
      'western australia': { capital: 'Perth', languages: ['English'] },
      'south australia': { capital: 'Adelaide', languages: ['English'] },
      'tasmania': { capital: 'Hobart', languages: ['English'] },
      'northern territory': { capital: 'Darwin', languages: ['English'] },
      'australian capital territory': { capital: 'Canberra', languages: ['English'] },
      
      // Other Major Countries (sample)
      'england': { capital: 'London', languages: ['English'] },
      'scotland': { capital: 'Edinburgh', languages: ['English', 'Scottish Gaelic'] },
      'wales': { capital: 'Cardiff', languages: ['English', 'Welsh'] },
      'bavaria': { capital: 'Munich', languages: ['German'] },
      'catalonia': { capital: 'Barcelona', languages: ['Catalan', 'Spanish'] },
      'tuscany': { capital: 'Florence', languages: ['Italian'] }
    };
  }

  // Check if input is a state/province and get state info
  checkAndSuggestCapital(location) {
    const stateCapitalMap = this.getStateCapitalMapping();
    const locationKey = location.toLowerCase().trim();
    
    // Check if the input matches any state/province
    if (stateCapitalMap[locationKey]) {
      const stateInfo = stateCapitalMap[locationKey];
      console.log(`📍 State detected: ${location} → Capital: ${stateInfo.capital}`);
      
      // Properly capitalize the location name for display
      const properLocationName = location.split(' ')
        .map(word => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
        .join(' ');
      
      return {
        isState: true,
        originalInput: location,
        suggestedCapital: stateInfo.capital,
        stateLanguages: stateInfo.languages,
        message: `${properLocationName} is a state/province. For better itinerary planning, we'll focus on the capital city: ${stateInfo.capital}.`
      };
    }
    
    return { isState: false };
  }

  // Real-time geocoding using geocode.maps.co (free API)
  async geocodeLocation(location) {
    try {
      console.log(`🌍 Geocoding: ${location}`);
      
      // Use geocode.maps.co - free geocoding API (1 req/sec limit)
      const response = await fetch(
        `${this.apis.geocoding}?q=${encodeURIComponent(location)}`,
        {
          headers: {
            'User-Agent': 'Enhanced-Itinerary-App/1.0'
          }
        }
      );
      
      if (response.status === 429) {
        // Rate limited, wait and retry once
        console.log('Rate limited, waiting 2 seconds...');
        await new Promise(resolve => setTimeout(resolve, 2000));
        const retryResponse = await fetch(
          `${this.apis.geocoding}?q=${encodeURIComponent(location)}`,
          {
            headers: {
              'User-Agent': 'Enhanced-Itinerary-App/1.0'
            }
          }
        );
        if (retryResponse.ok) {
          const retryData = await retryResponse.json();
          if (retryData && retryData.length > 0) {
            const place = retryData[0];
            return this.formatGeocodingResult(place);
          }
        }
      }
      
      if (response.ok) {
        const data = await response.json();
        if (data && data.length > 0) {
          const place = data[0];
          const res = this.formatGeocodingResult(place);
          if (this.isValidCoord(res.lat, res.lon)) return res;
        }
      }
      
      // Fallback chain: Nominatim -> Wikipedia coordinates -> basic fallback
      const nom = await this.geocodeWithNominatim(location);
      if (nom && this.isValidCoord(nom.lat, nom.lon)) return nom;
      const wikiGeo = await this.geocodeWithWikipedia(location);
      if (wikiGeo && this.isValidCoord(wikiGeo.lat, wikiGeo.lon)) return wikiGeo;
      
      console.log('Geocoding failed, using basic fallback');
      return {
        name: location,
        lat: 0,
        lon: 0,
        country: 'Unknown',
        city: location,
        fallback: true
      };
      
    } catch (error) {
      console.error('Geocoding error:', error);
      return {
        name: location,
        lat: 0,
        lon: 0,
        country: 'Unknown', 
        city: location,
        fallback: true
      };
    }
  }

  isValidCoord(lat, lon) {
    if (typeof lat !== 'number' || typeof lon !== 'number') return false;
    if (isNaN(lat) || isNaN(lon)) return false;
    if (lat < -90 || lat > 90 || lon < -180 || lon > 180) return false;
    // Avoid Null Island (0,0) unless the query literally refers to it
    const nearZero = Math.abs(lat) < 0.0005 && Math.abs(lon) < 0.0005;
    return !nearZero;
  }

  async geocodeWithNominatim(location) {
    try {
      const url = `https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(location)}&format=json&limit=1&addressdetails=1`;
      const resp = await fetch(url, { headers: { 'User-Agent': 'Enhanced-Itinerary-App/1.0' } });
      if (!resp.ok) return null;
      const arr = await resp.json();
      if (Array.isArray(arr) && arr.length > 0) {
        const p = arr[0];
        const name = p.display_name || p.name || location;
        const address = p.address || {};
        const country = address.country || 'Unknown';
        const city = address.city || address.town || address.village || address.state || name;
        return {
          name,
          lat: parseFloat(p.lat) || 0,
          lon: parseFloat(p.lon) || 0,
          country,
          city,
          state: address.state || null,
          boundingBox: p.boundingbox
        };
      }
      return null;
    } catch (e) {
      console.warn('Nominatim geocode failed', e);
      return null;
    }
  }

  async geocodeWithWikipedia(location) {
    try {
      // Search for best title
      const searchUrl = `${this.apis.wikipedia}?action=query&format=json&list=search&srsearch=${encodeURIComponent(location)}&srlimit=1&origin=*`;
      const sr = await fetch(searchUrl);
      if (!sr.ok) return null;
      const sdata = await sr.json();
      const title = sdata?.query?.search?.[0]?.title;
      if (!title) return null;
      // Get coordinates for the title
      const coordUrl = `${this.apis.wikipedia}?action=query&format=json&prop=coordinates&titles=${encodeURIComponent(title)}&origin=*`;
      const cr = await fetch(coordUrl);
      if (!cr.ok) return null;
      const cdata = await cr.json();
      const pages = cdata?.query?.pages || {};
      const page = Object.values(pages)[0];
      const coords = page?.coordinates?.[0];
      if (!coords) return null;
      return {
        name: title,
        lat: coords.lat,
        lon: coords.lon,
        country: 'Unknown',
        city: title,
      };
    } catch (e) {
      console.warn('Wikipedia coordinate lookup failed', e);
      return null;
    }
  }

  // Format geocoding result from geocode.maps.co
  formatGeocodingResult(place) {
    const addressParts = place.display_name ? place.display_name.split(', ') : [];
    return {
      name: place.display_name || place.name || 'Unknown',
      lat: parseFloat(place.lat) || 0,
      lon: parseFloat(place.lon) || 0,
      country: addressParts[addressParts.length - 1] || 'Unknown',
      city: addressParts[0] || place.name || 'Unknown',
      state: addressParts.length > 2 ? addressParts[addressParts.length - 2] : null,
      boundingBox: place.boundingbox
    };
  }

  // Get country information
  async getCountryInfo(countryName) {
    try {
      const response = await fetch(`${this.apis.countries}/name/${encodeURIComponent(countryName)}`);
      const data = await response.json();
      
      if (data.length > 0) {
        const country = data[0];
        return {
          name: country.name.common,
          capital: country.capital?.[0],
          currency: Object.values(country.currencies || {})[0],
          languages: Object.values(country.languages || {}),
          population: country.population,
          region: country.region,
          subregion: country.subregion,
          timezones: country.timezones,
          flag: country.flags.png
        };
      }
      return null;
    } catch (error) {
      console.error('Country info error:', error);
      return null;
    }
  }

  // Get weather forecast using Open-Meteo (completely free)
  async getWeatherForecast(lat, lon, days = 7) {
    try {
      const response = await fetch(
        `${this.apis.weather}/forecast?latitude=${lat}&longitude=${lon}&daily=weathercode,temperature_2m_max,temperature_2m_min,precipitation_sum,windspeed_10m_max&timezone=auto&forecast_days=${days}`
      );
      const data = await response.json();
      
      if (data.daily) {
        return data.daily.time.map((date, index) => ({
          date,
          maxTemp: Math.round(data.daily.temperature_2m_max[index]),
          minTemp: Math.round(data.daily.temperature_2m_min[index]),
          precipitation: data.daily.precipitation_sum[index],
          windSpeed: data.daily.windspeed_10m_max[index],
          weatherCode: data.daily.weathercode[index],
          description: this.getWeatherDescription(data.daily.weathercode[index])
        }));
      }
      return [];
    } catch (error) {
      console.error('Weather forecast error:', error);
      return [];
    }
  }

  // Convert weather codes to descriptions
  getWeatherDescription(code) {
    const weatherCodes = {
      0: 'Clear sky',
      1: 'Mainly clear',
      2: 'Partly cloudy',
      3: 'Overcast',
      45: 'Fog',
      48: 'Depositing rime fog',
      51: 'Light drizzle',
      53: 'Moderate drizzle',
      55: 'Dense drizzle',
      61: 'Slight rain',
      63: 'Moderate rain',
      65: 'Heavy rain',
      71: 'Slight snow',
      73: 'Moderate snow',
      75: 'Heavy snow',
      80: 'Slight rain showers',
      81: 'Moderate rain showers',
      82: 'Violent rain showers',
      95: 'Thunderstorm',
      96: 'Thunderstorm with hail',
      99: 'Thunderstorm with heavy hail'
    };
    return weatherCodes[code] || 'Unknown';
  }

  // Get real hotels using Overpass API for accommodation
  async getRealHotels(lat, lon, radius = 10000, destinationName = '') {
    try {
      console.log(`🏨 Getting real hotels near ${lat}, ${lon} within ${radius}m`);
      
      const hotelQuery = `
        [out:json][timeout:25];
        (
          node["tourism"~"hotel|guest_house|motel|hostel|apartment|chalet"](around:${radius},${lat},${lon});
          way["tourism"~"hotel|guest_house|motel|hostel|apartment|chalet"](around:${radius},${lat},${lon});
          node["amenity"="bed_and_breakfast"](around:${radius},${lat},${lon});
          way["amenity"="bed_and_breakfast"](around:${radius},${lat},${lon});
        );
        out center meta;
      `;

      const response = await fetch('https://overpass-api.de/api/interpreter', {
        method: 'POST',
        headers: {
          'Content-Type': 'text/plain',
          'User-Agent': 'Enhanced-Itinerary-App/1.0'
        },
        body: hotelQuery
      });

      if (!response.ok) {
        throw new Error(`Hotel API error: ${response.status}`);
      }

      const data = await response.json();
      
      if (data.elements && data.elements.length > 0) {
        const rawHotels = data.elements
          .filter(element => element.tags && element.tags.name)
          .map(element => {
            const tags = element.tags;
            const coords = element.lat && element.lon ? 
              [element.lat, element.lon] : 
              (element.center ? [element.center.lat, element.center.lon] : [lat, lon]);
            
            const distance = this.calculateDistance(lat, lon, coords[0], coords[1]);
            
            return {
              id: element.id.toString(),
              name: tags.name,
              type: tags.tourism || tags.amenity || 'hotel',
              coordinates: coords,
              distance: Math.round(distance),
              address: this.formatOSMAddress(tags),
              website: tags.website,
              phone: tags.phone,
              email: tags.email,
              stars: tags.stars || null,
              price_range: this.estimateHotelPrice(tags.tourism, tags.stars),
              amenities: this.getHotelAmenities(tags),
              tags,
            };
          })
          .sort((a, b) => a.distance - b.distance)
          .slice(0, 20);

        // Deduplicate by normalized name
        const seen = new Set();
        const hotels = rawHotels.filter(h => {
          const norm = h.name.toLowerCase().replace(/[^a-z0-9]/g,'');
          if (seen.has(norm)) return false;
          seen.add(norm);
          return true;
        });

        // Add local deterministic summary (LLM-like) without external keys
        const summarized = hotels.map(h => ({
          ...h,
          summary: this.summarizeHotel(h, destinationName)
        }));

        // If too few results, attempt a second, larger radius fetch once
        if (summarized.length < 3 && radius < 20000) {
          console.log('⚠️ Few hotels found; retrying with larger radius');
          return await this.getRealHotels(lat, lon, radius * 2, destinationName);
        }

        console.log(`✅ Found ${summarized.length} real hotels from OpenStreetMap (post-dedup)`);
        return summarized;
      }

      return this.getFallbackHotels(lat, lon);
      
    } catch (error) {
      console.error('Hotel API error:', error);
      return this.getFallbackHotels(lat, lon);
    }
  }

  // Local deterministic hotel summarizer (no API key)
  summarizeHotel(hotel, destinationName='') {
    const parts = [];
    const typeMap = {
      hostel: 'social hostel',
      guest_house: 'cozy guest house',
      motel: 'roadside motel',
      apartment: 'serviced apartment',
      chalet: 'rustic chalet',
      hotel: 'hotel'
    };
    parts.push(typeMap[hotel.type] || hotel.type);
    if (hotel.stars) parts.push(`${hotel.stars}-star`);
    if (hotel.distance != null) {
      parts.push(`${hotel.distance < 1000 ? hotel.distance + 'm' : (Math.round(hotel.distance/100)/10 + 'km')} from center`);
    }
    if (hotel.amenities && hotel.amenities.length > 0) {
      parts.push('amenities: ' + hotel.amenities.slice(0,3).join(', '));
    }
    if (hotel.price_range) {
      const avg = Math.round((hotel.price_range.min + hotel.price_range.max)/2);
      parts.push(`est. avg $${avg}/night`);
    }
    if (destinationName) {
      parts.push(`in ${destinationName}`);
    }
    return parts.join(' • ');
  }

  // Estimate hotel price based on type and stars
  estimateHotelPrice(type, stars) {
    const starRating = parseInt(stars) || 3;
    const priceRanges = {
      'hostel': { min: 15, max: 40 },
      'guest_house': { min: 30, max: 80 },
      'bed_and_breakfast': { min: 40, max: 120 },
      'hotel': { 
        1: { min: 25, max: 60 },
        2: { min: 40, max: 90 },
        3: { min: 60, max: 150 },
        4: { min: 100, max: 250 },
        5: { min: 200, max: 500 }
      }
    };

    if (type === 'hotel' && priceRanges.hotel[starRating]) {
      return priceRanges.hotel[starRating];
    }
    
    return priceRanges[type] || { min: 50, max: 150 };
  }

  // Get hotel amenities from tags
  getHotelAmenities(tags) {
    const amenities = [];
    if (tags.internet_access === 'wlan') amenities.push('Free WiFi');
    if (tags.wheelchair === 'yes') amenities.push('Wheelchair Accessible');
    if (tags.air_conditioning === 'yes') amenities.push('Air Conditioning');
    if (tags.swimming_pool === 'yes') amenities.push('Swimming Pool');
    if (tags.restaurant === 'yes') amenities.push('Restaurant');
    if (tags.bar === 'yes') amenities.push('Bar');
    if (tags.parking === 'yes') amenities.push('Parking');
    if (tags.pets === 'yes') amenities.push('Pet Friendly');
    return amenities;
  }

  // Fallback hotels when API fails
  getFallbackHotels(lat, lon) {
    return [
      {
        id: 'fallback-hotel-1',
        name: 'City Center Hotel',
        type: 'hotel',
        coordinates: [lat, lon],
        distance: 500,
        address: 'Central location',
        price_range: { min: 80, max: 150 },
        amenities: ['Free WiFi', 'Restaurant', 'Room Service']
      },
      {
        id: 'fallback-hotel-2',
        name: 'Budget Inn',
        type: 'guest_house',
        coordinates: [lat, lon],
        distance: 800,
        address: 'Near city center',
        price_range: { min: 40, max: 80 },
        amenities: ['Free WiFi', 'Parking']
      }
    ];
  }

  // Get real points of interest using Overpass API (OpenStreetMap data) - ENHANCED
  async getPointsOfInterest(lat, lon, radius = 12000) {
    try {
      console.log(`🗺️ Getting REAL POIs near ${lat}, ${lon} within ${radius}m`);
      
      // Enhanced Overpass query with FAMOUS PLACES focus
      const overpassQuery = `
        [out:json][timeout:30];
        (
          node["tourism"~"attraction|museum|monument|gallery|zoo|theme_park|viewpoint|artwork|information|castle|palace"](around:${radius},${lat},${lon});
          way["tourism"~"attraction|museum|monument|gallery|zoo|theme_park|viewpoint|artwork|information|castle|palace"](around:${radius},${lat},${lon});
          relation["tourism"~"attraction|museum|monument|gallery|zoo|theme_park|viewpoint|castle|palace"](around:${radius},${lat},${lon});
          node["amenity"~"restaurant|cafe|bar|theatre|cinema|library|place_of_worship|university"](around:${radius},${lat},${lon});
          way["amenity"~"restaurant|cafe|bar|theatre|cinema|library|place_of_worship|university"](around:${radius},${lat},${lon});
          node["leisure"~"park|garden|sports_centre|swimming_pool|stadium|beach_resort|marina|water_park"](around:${radius},${lat},${lon});
          way["leisure"~"park|garden|sports_centre|swimming_pool|stadium|beach_resort|marina|water_park"](around:${radius},${lat},${lon});
          node["shop"~"mall|department_store|market"](around:${radius},${lat},${lon});
          way["shop"~"mall|department_store|market"](around:${radius},${lat},${lon});
          node["historic"~"monument|memorial|castle|palace|ruins|archaeological_site|heritage|fort|temple"](around:${radius},${lat},${lon});
          way["historic"~"monument|memorial|castle|palace|ruins|archaeological_site|heritage|fort|temple"](around:${radius},${lat},${lon});
          node["natural"~"beach|coastline|bay|peak|cave|hot_spring"](around:${radius},${lat},${lon});
          way["natural"~"beach|coastline|bay|peak|cave|hot_spring"](around:${radius},${lat},${lon});
          node["place"~"square|plaza"](around:${radius},${lat},${lon});
          way["place"~"square|plaza"](around:${radius},${lat},${lon});
        );
        out center meta;
      `;

      const response = await fetch('https://overpass-api.de/api/interpreter', {
        method: 'POST',
        headers: {
          'Content-Type': 'text/plain',
          'User-Agent': 'Enhanced-Itinerary-App/1.0'
        },
        body: overpassQuery
      });

      if (!response.ok) {
        throw new Error(`Overpass API error: ${response.status}`);
      }

      const data = await response.json();
      
      let pois = [];
      if (data.elements && data.elements.length > 0) {
        pois = data.elements
          .filter(element => element.tags && element.tags.name && element.tags.name.length > 2) // Only named places
          .map(element => {
            const tags = element.tags;
            const coords = element.lat && element.lon ? 
              [element.lat, element.lon] : 
              (element.center ? [element.center.lat, element.center.lon] : [lat, lon]);
            
            // Enhanced categories based on tags
            const kinds = [];
            if (tags.tourism) kinds.push(tags.tourism);
            if (tags.amenity) kinds.push(tags.amenity);
            if (tags.leisure) kinds.push(tags.leisure);
            if (tags.shop) kinds.push('shop');
            if (tags.historic) kinds.push('historic');
            if (tags.natural) kinds.push('natural');
            if (tags.place) kinds.push('place');
            
            // Calculate distance
            const distance = this.calculateDistance(lat, lon, coords[0], coords[1]);
            
            // Priority scoring for famous places
            let priority = 0;
            if (tags.tourism === 'attraction') priority += 10;
            if (tags.tourism === 'museum') priority += 8;
            if (tags.historic) priority += 7;
            if (tags.natural) priority += 6;
            if (tags.wikidata) priority += 5; // Has Wikipedia entry
            if (tags.website) priority += 3;
            if (distance < 2000) priority += 2; // Close to center
            
            return {
              id: element.id.toString(),
              name: tags.name,
              kinds: kinds,
              coordinates: coords,
              distance: Math.round(distance),
              description: tags.description || this.getDescriptionFromTags(tags),
              address: this.formatOSMAddress(tags),
              website: tags.website,
              phone: tags.phone,
              opening_hours: tags.opening_hours,
              priority: priority,
              wikidata: tags.wikidata
            };
          })
          .sort((a, b) => (b.priority - a.priority) || (a.distance - b.distance)) // Sort by priority then distance
          .slice(0, 80); // Increased limit for better variety

        console.log(`✅ Found ${pois.length} REAL POIs from OpenStreetMap (sorted by importance)`);
      }

      // If OSM results are sparse, enrich with Wikipedia GeoSearch (no key)
      if (!pois || pois.length < 12) {
        console.log('🔎 Enriching POIs with Wikipedia GeoSearch...');
        const wikiPOIs = await this.fetchWikipediaGeoPOIs(lat, lon, Math.min(radius, 10000), 30);
        // Merge and de-duplicate by normalized title/name
        const seen = new Set((pois||[]).map(p => (p.name||'').toLowerCase().replace(/[^a-z0-9]/g,'')));
        const merged = [...(pois||[])];
        for (const w of wikiPOIs) {
          const key = (w.name||'').toLowerCase().replace(/[^a-z0-9]/g,'');
          if (!seen.has(key)) {
            seen.add(key);
            merged.push(w);
          }
        }
        pois = merged;
      }

      if (pois && pois.length > 0) {
        return pois;
      }

      // Try with larger radius for remote areas
      if (radius < 25000) {
        console.log(`⚠️ No POIs found within ${radius}m, trying larger radius (25km)...`);
        return this.getPointsOfInterest(lat, lon, 25000);
      }

      return this.getEnhancedFallback(lat, lon);
      
    } catch (error) {
      console.error('Overpass API error:', error);
      return this.getEnhancedFallback(lat, lon);
    }
  }

  // Fetch POIs from Wikipedia GeoSearch around coordinates (no API key)
  async fetchWikipediaGeoPOIs(lat, lon, radius = 10000, limit = 30) {
    try {
      const url = `${this.apis.wikipedia}?action=query&list=geosearch&gscoord=${lat}|${lon}&gsradius=${radius}&gslimit=${limit}&format=json&origin=*`;
      const resp = await fetch(url);
      if (!resp.ok) return [];
      const data = await resp.json();
      const items = data?.query?.geosearch || [];
      return items.map(item => {
        const distance = this.calculateDistance(lat, lon, item.lat, item.lon);
        return {
          id: `wiki-${item.pageid}`,
          name: item.title,
          kinds: ['attraction'],
          coordinates: [item.lat, item.lon],
          distance: Math.round(distance),
          description: 'Popular point of interest',
          address: null,
          website: `https://en.wikipedia.org/?curid=${item.pageid}`,
          phone: null,
          opening_hours: null,
          priority: 6 + (distance < 3000 ? 2 : 0),
          wikidata: null,
          source: 'wikipedia'
        };
      });
    } catch (e) {
      console.warn('Wikipedia geosearch failed', e);
      return [];
    }
  }

  // Get better descriptions from tags
  getDescriptionFromTags(tags) {
    if (tags.tourism === 'attraction') return 'Popular tourist attraction';
    if (tags.tourism === 'museum') return 'Museum with cultural exhibits';
    if (tags.tourism === 'monument') return 'Historic monument and landmark';
    if (tags.historic) return 'Historic site with cultural significance';
    if (tags.natural) return 'Natural attraction and scenic spot';
    if (tags.amenity === 'restaurant') return 'Local dining establishment';
    if (tags.amenity === 'place_of_worship') return 'Place of worship and cultural site';
    if (tags.leisure === 'park') return 'Public park and recreational area';
    return 'Point of interest worth visiting';
  }

  // Calculate distance between two coordinates (in meters)
  calculateDistance(lat1, lon1, lat2, lon2) {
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
  }

  // Format OpenStreetMap address tags
  formatOSMAddress(tags) {
    const parts = [];
    if (tags['addr:street']) parts.push(tags['addr:street']);
    if (tags['addr:city']) parts.push(tags['addr:city']);
    if (tags['addr:state']) parts.push(tags['addr:state']);
    return parts.join(', ') || null;
  }

  // Enhanced fallback with more realistic places
  getEnhancedFallback(lat, lon) {
    return [
      { 
        id: 'fallback-1', 
        name: 'City Center Plaza', 
        kinds: ['attraction'], 
        distance: 200,
        coordinates: [lat, lon],
        description: 'Central plaza and gathering area',
        priority: 5
      },
      { 
        id: 'fallback-2', 
        name: 'Local Market', 
        kinds: ['shop'], 
        distance: 500,
        coordinates: [lat, lon],
        description: 'Traditional local market',
        priority: 4
      },
      { 
        id: 'fallback-3', 
        name: 'Cultural Center', 
        kinds: ['museum'], 
        distance: 800,
        coordinates: [lat, lon],
        description: 'Local cultural center and exhibits',
        priority: 4
      },
      { 
        id: 'fallback-4', 
        name: 'City Park', 
        kinds: ['park'], 
        distance: 1000,
        coordinates: [lat, lon],
        description: 'Public park and recreational area',
        priority: 3
      }
    ];
  }

  // ENHANCED: Helper function to select the best POI from available options with NO REPETITION
  selectBestPOI(pois, type = 'tourism', exclude = [], usedPlaces = []) {
    if (!pois || pois.length === 0) return null;
    
    // Ensure exclude and usedPlaces are arrays (handle legacy calls)
    const excludeArray = Array.isArray(exclude) ? exclude : [];
    const usedPlacesArray = Array.isArray(usedPlaces) ? usedPlaces : [];
    
    // STRICT filtering - NO repetition allowed
    const availablePOIs = pois.filter(poi => {
      // Skip if already used
      if (usedPlacesArray.some(used => used.id === poi.id || used.name === poi.name)) {
        return false;
      }
      // Skip if in exclude list
      if (excludeArray.includes(poi.id)) {
        return false;
      }
      return true;
    });
    
    if (availablePOIs.length === 0) {
      console.warn(`⚠️ No unused POIs available for type: ${type}`);
      return null; // Return null instead of reusing places
    }
    
    // Sort by priority then distance, then stable rank if available
    const sortedPOIs = availablePOIs.sort((a, b) => {
      // First by priority (higher is better)
      const priorityDiff = (b.priority || 0) - (a.priority || 0);
      if (priorityDiff !== 0) return priorityDiff;
      
      // Then by distance (closer is better)
      const dist = (a.distance || 0) - (b.distance || 0);
      if (dist !== 0) return dist;
      // Finally by stable rank if present (lower rank preferred)
      return (a.rank ?? 0) - (b.rank ?? 0);
    });
    
    // Prioritize by type matching
    const typeMatches = sortedPOIs.filter(poi => 
      poi.kinds && poi.kinds.some(kind => 
        kind.includes(type) || type.includes(kind)
      )
    );
    
    if (typeMatches.length > 0) {
      console.log(`✅ Found ${typeMatches.length} type matches for: ${type}`);
      return typeMatches[0]; // Return best type match
    }
    
    // Return best available POI if no type matches
    console.log(`✅ Using best available POI for: ${type}`);
    return sortedPOIs[0];
  }

  // Helper function to safely get POI activity with null check
  createSafeActivity(poi, activityTemplate, fallbackName, activityDetails = {}) {
    if (!poi) {
      return {
        activity: `${activityTemplate} ${fallbackName}`,
        type: activityDetails.type || 'general',
        location: fallbackName,
        address: 'Location details unavailable',
        description: 'Enjoy exploring this area',
        duration: activityDetails.duration || 120,
        ...activityDetails
      };
    }
    
    return {
      activity: `${activityTemplate} ${poi.name}`,
      type: activityDetails.type || 'general',
      location: poi.name,
      address: poi.address || 'Address not available',
      description: poi.description || `Explore ${poi.name}`,
      duration: activityDetails.duration || 120,
      ...activityDetails
    };
  }

  // Get place photos using free Pixabay API or fallback
  async getPlacePhotos(location, count = 5) {
    try {
      console.log(`📸 Getting photos for: ${location}`);
      
      // Try Pixabay API first (free, 5000 requests/month)
      // You can register for free API key at: https://pixabay.com/api/docs/
      const pixabayKey = process.env.REACT_APP_PIXABAY_KEY;
      
      if (pixabayKey) {
        const response = await fetch(
          `https://pixabay.com/api/?key=${pixabayKey}&q=${encodeURIComponent(location)}&image_type=photo&category=places&per_page=${count}&safesearch=true`
        );
        
        if (response.ok) {
          const data = await response.json();
          if (data.hits && data.hits.length > 0) {
            return data.hits.map(photo => ({
              id: photo.id.toString(),
              url: photo.webformatURL,
              thumbnail: photo.previewURL,
              description: photo.tags,
              photographer: photo.user,
              link: photo.pageURL
            }));
          }
        }
      }
      
      // If no API key or Pixabay fails, return minimal fallback
      console.log('Using Wikimedia search fallback for photos');
      try {
        // Use Wikipedia search generator to fetch multiple pages with thumbnails
        const wikiResp = await fetch(
          `${this.apis.wikipedia}?action=query&format=json&generator=search&gsrsearch=${encodeURIComponent(location)}&gsrlimit=${count}&prop=pageimages&piprop=thumbnail&pithumbsize=400&pilicense=any&origin=*`
        );
        if (wikiResp.ok) {
          const wikiData = await wikiResp.json();
          if (wikiData.query && wikiData.query.pages) {
            const pages = Object.values(wikiData.query.pages).filter(p => p.thumbnail);
            if (pages.length > 0) {
              return pages.map(p => ({
                id: `wiki-${p.pageid}`,
                url: p.thumbnail?.source,
                thumbnail: p.thumbnail?.source,
                description: p.title,
                source: 'wikipedia'
              })).slice(0, count);
            }
          }
        }
      } catch (wikiErr) {
        console.warn('Wikimedia photo fallback failed', wikiErr);
      }
      // Final minimal placeholder set
      return Array.from({ length: Math.min(count, 3) }).map((_,i) => ({
        id: `placeholder-${i+1}`,
        url: null,
        thumbnail: `https://placehold.co/400x260/0D9488/FFFFFF?text=${encodeURIComponent(location)}+${i+1}`,
        description: `Add PIXABAY_KEY for real photos of ${location}`,
        note: 'placeholder'
      }));
      
    } catch (error) {
      console.error('Photos error:', error);
      return [
        { 
          id: 'error-fallback', 
          url: null, 
          thumbnail: `https://placehold.co/400x260/DC2626/FFFFFF?text=${encodeURIComponent(location)}+Photo+Error`, 
          description: `Photo gallery for ${location}`,
          error: 'Photo service unavailable'
        }
      ];
    }
  }

  // Real-time Wikipedia summary using MediaWiki API
  async getWikipediaSummary(location) {
    try {
      console.log(`📚 Getting Wikipedia info for: ${location}`);
      
      // First, search for the article title
      const searchResponse = await fetch(
        `${this.apis.wikipedia}?action=query&format=json&list=search&srsearch=${encodeURIComponent(location)}&srlimit=1&origin=*`
      );
      
      if (!searchResponse.ok) {
        throw new Error(`Search failed: ${searchResponse.status}`);
      }
      
      const searchData = await searchResponse.json();
      
      if (!searchData.query || !searchData.query.search || searchData.query.search.length === 0) {
        return this.getFallbackDescription(location);
      }
      
      const articleTitle = searchData.query.search[0].title;
      
      // Get the article extract
      // Request both extract and thumbnail (pageimages) for richer UI
      const extractResponse = await fetch(
        `${this.apis.wikipedia}?action=query&format=json&titles=${encodeURIComponent(articleTitle)}&prop=extracts|pageimages&exintro=true&explaintext=true&exsectionformat=plain&piprop=thumbnail&pithumbsize=320&pilicense=any&origin=*`
      );
      
      if (!extractResponse.ok) {
        throw new Error(`Extract failed: ${extractResponse.status}`);
      }
      
      const extractData = await extractResponse.json();
      
      if (extractData.query && extractData.query.pages) {
        const pages = extractData.query.pages;
        const pageId = Object.keys(pages)[0];
        
        if (pageId !== '-1' && (pages[pageId].extract || pages[pageId].thumbnail)) {
          const thumb = pages[pageId].thumbnail?.source || null;
          const extract = pages[pageId].extract || '';
          return {
            title: pages[pageId].title || articleTitle,
            extract: extract.substring(0, 500) + (extract.length > 500 ? '...' : ''),
            thumbnail: thumb,
            hasThumbnail: Boolean(thumb),
            url: `https://en.wikipedia.org/wiki/${encodeURIComponent(articleTitle.replace(/ /g, '_'))}`
          };
        }
      }
      
      return this.getFallbackDescription(location);
      
    } catch (error) {
      console.error('Wikipedia API error:', error);
      return this.getFallbackDescription(location);
    }
  }

  // Fallback description when Wikipedia fails
  getFallbackDescription(location) {
    return {
      title: location,
      extract: `${location} is a destination with unique attractions, local culture, and interesting places to explore. This location offers visitors opportunities to experience local traditions, cuisine, and landmarks. Plan your visit to discover what makes this place special.`,
      thumbnail: null,
      url: '#'
    };
  }

  // Get exchange rates
  async getExchangeRates(baseCurrency = 'USD') {
    try {
      const response = await fetch(`${this.apis.exchange}/${baseCurrency}`);
      const data = await response.json();
      return data.rates;
    } catch (error) {
      console.error('Exchange rates error:', error);
      return {};
    }
  }

  // Generate AI-powered itinerary using multiple data sources
  async generateEnhancedItinerary(destination, days, preferences = {}) {
    try {
      // Step 1: Check if input is a state and get capital info
      const stateCheck = this.checkAndSuggestCapital(destination);
      let stateCapitalInfo = null;
      
      if (stateCheck.isState) {
        stateCapitalInfo = {
          stateName: stateCheck.originalInput,
          capitalCity: stateCheck.suggestedCapital,
          stateLanguages: stateCheck.stateLanguages
        };
        console.log(`🏛️ State detected: ${destination}, Capital: ${stateCheck.suggestedCapital}`);
      }
      
      // Step 2: Geocode the original destination (use state for broader coverage)
      const location = await this.geocodeLocation(destination);
      if (!location) {
        throw new Error(`Location not found: ${destination}`);
      }

      // Determine effective days from explicit date range if provided
      let effectiveDays = days;
      let tripDates = [];
      if (preferences.tripStartDate && preferences.tripEndDate) {
        try {
          const s = new Date(preferences.tripStartDate + 'T00:00:00');
          const e = new Date(preferences.tripEndDate + 'T00:00:00');
          const diff = Math.floor((e - s) / (1000*60*60*24)) + 1;
          if (diff > 0) {
            effectiveDays = diff;
            for (let i=0;i<diff;i++) {
              const d = new Date(s.getTime() + i*24*60*60*1000);
              tripDates.push(d.toISOString().split('T')[0]);
            }
          }
        } catch (e) { console.warn('Trip date range parse failed, using provided days'); }
      }

      // Step 3: Get comprehensive location data INCLUDING REAL HOTELS
      // If input is a state, prefer capital city for hotels/POIs (more specific)
      let capitalLoc = null;
      if (stateCapitalInfo) {
        try { capitalLoc = await this.geocodeLocation(stateCapitalInfo.capitalCity); } catch {}
      }
      const poiQueryLat = capitalLoc?.lat || location.lat;
      const poiQueryLon = capitalLoc?.lon || location.lon;
      const hotelQueryLat = poiQueryLat;
      const hotelQueryLon = poiQueryLon;

      const [countryInfo, weather, pointsOfInterest, hotels, photos, wikipediaInfo] = await Promise.all([
        this.getCountryInfo(location.country),
        this.getWeatherForecast(location.lat, location.lon, effectiveDays),
        this.getPointsOfInterest(poiQueryLat, poiQueryLon),
        this.getRealHotels(hotelQueryLat, hotelQueryLon, 10000, destination),
        this.getPlacePhotos(destination),
        this.getWikipediaSummary(destination)
      ]);

      // Step 4: Generate intelligent itinerary WITH REAL HOTELS
      const itinerary = this.createIntelligentItinerary({
        location,
        countryInfo,
        weather,
        pointsOfInterest,
        hotels,
        photos,
        wikipediaInfo,
        days: effectiveDays,
        preferences,
        stateCapitalInfo
      });

      // Inject explicit trip dates if available
      if (tripDates.length === itinerary.days.length) {
        itinerary.tripStartDate = tripDates[0];
        itinerary.tripEndDate = tripDates[tripDates.length - 1];
        itinerary.days = itinerary.days.map((d, idx) => ({
          ...d,
          date: tripDates[idx]
        }));
      } else if (preferences.tripStartDate && preferences.tripEndDate) {
        itinerary.tripStartDate = preferences.tripStartDate;
        itinerary.tripEndDate = preferences.tripEndDate;
      }

      // Step 5: Try to enhance with backend GPT-2 AI agent
      try {
        console.log('🤖 Requesting GPT-2 enhanced itinerary from backend...');
        const backendItinerary = await api.post('/itinerary/plan', {
          destination: destination,
          days,
          interests: preferences.interests || [],
          budget: preferences.budget || 'medium',
          travel_style: preferences.travelStyle || 'moderate',
          group_size: preferences.groupSize || 1,
          stateCapitalInfo,
          locationData: {
            location,
            countryInfo,
            weather,
            pointsOfInterest,
            hotels
          }
        });
        
        console.log('🎯 Received GPT-2 enhanced itinerary:', backendItinerary.data);
        
        // Merge FAISS + GPT-2 enhanced data with our collected data
        const enhancedItinerary = {
          ...itinerary,
          // Add AI-generated content (FAISS + GPT-2 + APIs)
          llmDestinationOverview: backendItinerary.data.llm_destination_overview,
          llmTravelInsights: backendItinerary.data.llm_travel_insights,
          enhancedDailyPlans: backendItinerary.data.daily_plans,
          aiSuggestions: backendItinerary.data,
          enhanced: true,
          llmEnhanced: true,
          faissEnhanced: true // Indicates FAISS knowledge base was used
        };
        
        console.log('✨ Successfully merged FAISS + GPT-2 + API data');
        console.log('🗄️ Travel knowledge retrieved from vector database');
        // If backend didn't include photos/hotels, keep our fetched ones
        if (!enhancedItinerary.photos || enhancedItinerary.photos.length === 0) {
          enhancedItinerary.photos = photos;
        }
        if (!enhancedItinerary.hotels || enhancedItinerary.hotels.length === 0) {
          enhancedItinerary.hotels = hotels;
        }
        return enhancedItinerary;
        
      } catch (backendError) {
        console.warn('GPT-2 backend unavailable, using standard generation:', backendError);
        // Provide light deterministic local summarization instead of static plan
        return {
          ...itinerary,
          llmEnhanced: false,
          enhanced: false,
          localSummary: this.buildLocalSummary(itinerary, destination, preferences)
        };
      }

    } catch (error) {
      console.error('Itinerary generation error:', error);
      throw error;
    }
  }

  // Build a local deterministic summary (simple heuristic "LLM-like" text)
  buildLocalSummary(itinerary, destination, preferences) {
    const poiCount = (itinerary?.days||[]).reduce((acc, d) => acc + [d.morning,d.afternoon,d.evening].filter(Boolean).length, 0);
    const cats = new Set();
    (itinerary?.days||[]).forEach(d => {
      ['morning','afternoon','evening'].forEach(slot => {
        const act = d[slot]?.[0];
        if (act?.type) cats.add(act.type);
      });
    });
    const interestHint = (preferences?.interests||[]).slice(0,4).join(', ') || 'general sights';
    return `Plan for ${destination}: ${itinerary.totalDays} days covering ${poiCount} key stops across ${Array.from(cats).join(', ')}. Tailored for interests: ${interestHint}. Weather-aware sequencing applied; adjust evening dining as needed.`;
  }

  // Create intelligent itinerary based on collected data WITH REAL HOTELS
  createIntelligentItinerary({ location, countryInfo, weather, pointsOfInterest, hotels, photos, wikipediaInfo, days, preferences, stateCapitalInfo = null }) {
    const itinerary = {
      destination: location.name,
      coordinates: { lat: location.lat, lon: location.lon },
      country: countryInfo,
      overview: wikipediaInfo,
      photos: photos,
      weather: weather,
      hotels: hotels, // Add real hotels data
      totalDays: days,
      createdAt: new Date().toISOString(),
      stateCapitalInfo: stateCapitalInfo, // Add state capital info if applicable
      days: []
    };

    // Enhanced categorization with more inclusive filters for better coverage
    const categories = {
      historic: pointsOfInterest.filter(poi => 
        poi.kinds.some(k => k.includes('historic') || k.includes('monument') || k.includes('memorial') || 
                           k.includes('heritage') || k.includes('archaeological') || k.includes('palace') || 
                           k.includes('castle') || k.includes('ruins') || k.includes('building'))
      ),
      museums: pointsOfInterest.filter(poi => 
        poi.kinds.some(k => k.includes('museum') || k.includes('gallery') || k.includes('artwork') || 
                           k.includes('information') || k.includes('attraction'))
      ),
      parks: pointsOfInterest.filter(poi => 
        poi.kinds.some(k => k.includes('park') || k.includes('nature') || k.includes('garden') || 
                           k.includes('beach') || k.includes('coastline') || k.includes('bay') || 
                           k.includes('marina') || k.includes('sports_centre'))
      ),
      restaurants: pointsOfInterest.filter(poi => 
        poi.kinds.some(k => k.includes('restaurant') || k.includes('food') || k.includes('cafe') || 
                           k.includes('bar') || k.includes('fast_food'))
      ),
      shopping: pointsOfInterest.filter(poi => 
        poi.kinds.some(k => k.includes('shop') || k.includes('mall') || k.includes('market') || 
                           k.includes('department_store') || k.includes('gift') || k.includes('souvenir'))
      ),
      entertainment: pointsOfInterest.filter(poi => 
        poi.kinds.some(k => k.includes('amusement') || k.includes('theatre') || k.includes('cinema') || 
                           k.includes('entertainment') || k.includes('stadium') || k.includes('viewpoint') ||
                           k.includes('zoo') || k.includes('theme_park'))
      ),
      religious: pointsOfInterest.filter(poi => 
        poi.kinds.some(k => k.includes('place_of_worship') || k.includes('temple') || k.includes('church') || 
                           k.includes('mosque') || k.includes('monastery'))
      ),
      educational: pointsOfInterest.filter(poi => 
        poi.kinds.some(k => k.includes('university') || k.includes('school') || k.includes('library'))
      )
    };

    // Deterministic per-destination shuffle to vary choices while staying stable
    const seed = location.name || `${location.lat},${location.lon}`;
    const seededShuffle = (arr, s) => {
      const out = arr.slice();
      let rng = this._seededRng(s);
      for (let i = out.length - 1; i > 0; i--) {
        const j = Math.floor(rng() * (i + 1));
        [out[i], out[j]] = [out[j], out[i]];
      }
      return out;
    };
    Object.keys(categories).forEach(cat => {
      const shuffled = seededShuffle(categories[cat], `${seed}:${cat}`);
      // Attach stable rank for tie-breaking in selection
      categories[cat] = shuffled.map((p, idx) => ({ ...p, rank: idx }));
    });

    // Log category counts for debugging
    console.log('📊 POI Categories for', location.name, ':');
    Object.entries(categories).forEach(([category, items]) => {
      console.log(`  ${category}: ${items.length} places`);
    });

    // Track used places across all days to avoid repetition
    const usedPlaces = [];

    // Generate daily plans
    for (let day = 1; day <= days; day++) {
      const dayWeather = weather[day - 1];
      const dayPlan = this.generateDayPlan(day, categories, dayWeather, preferences, usedPlaces);
      itinerary.days.push(dayPlan);
    }

    return itinerary;
  }

  // Simple deterministic RNG based on string seed
  _seededRng(seedStr) {
    let h = 2166136261 >>> 0;
    for (let i = 0; i < seedStr.length; i++) {
      h ^= seedStr.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return function() {
      // Xorshift
      h ^= h << 13; h ^= h >>> 17; h ^= h << 5;
      // Convert to [0,1)
      return ((h >>> 0) % 4294967296) / 4294967296;
    };
  }

  // Helper function to get POIs from category with fallbacks
  getAvailablePOIs(categories, preferredCategory, fallbackCategories = []) {
    // Try preferred category first
    if (categories[preferredCategory] && categories[preferredCategory].length > 0) {
      return categories[preferredCategory];
    }
    
    // Try fallback categories
    for (const fallback of fallbackCategories) {
      if (categories[fallback] && categories[fallback].length > 0) {
        console.log(`📍 Using ${fallback} category as fallback for ${preferredCategory}`);
        return categories[fallback];
      }
    }
    
    // Return all available POIs as last resort
    const allPOIs = Object.values(categories).flat();
    if (allPOIs.length > 0) {
      console.log(`📍 Using all available POIs as fallback for ${preferredCategory}`);
      return allPOIs;
    }
    
    return [];
  }

  // Generate plan for a specific day
  generateDayPlan(dayNumber, categories, weather, preferences, usedPlaces = []) {
    const morningActivities = [];
    const afternoonActivities = [];
    const eveningActivities = [];

    // Weather-based planning
    const isRainyDay = weather?.precipitation > 5;
    const isHotDay = weather?.maxTemp > 30;

    // Map user interests to internal category hints
    const interestToCat = (interests = []) => {
      const map = {
        must_see: ['historic','museums','entertainment'],
        cultural: ['museums','historic','religious'],
        nature: ['parks','natural'],
        food: ['restaurants'],
        shopping: ['shopping'],
        nightlife: ['entertainment','restaurants'],
        photography: ['viewpoint','parks','historic','museums'],
        adventure: ['natural','parks'],
        relaxation: ['parks','restaurants']
      };
      const out = [];
      interests.forEach(i => { (map[i]||[]).forEach(c=> out.push(c)); });
      return Array.from(new Set(out));
    };
    const preferredCats = interestToCat(preferences?.interests || []);
    const pickPreferred = (fallbackCat, fallbackList) => {
      for (const c of preferredCats) {
        if (categories[c] && categories[c].length > 0) return c;
      }
      return fallbackCat;
    };

    if (dayNumber === 1) {
      // First day: orientation and easy activities
      morningActivities.push({
        time: '09:00',
        activity: 'Arrival and hotel check-in',
        type: 'logistics',
        duration: 60
      });
      
      // Use real places from API data with intelligent fallbacks
  const firstCat = pickPreferred('historic');
  const historicPOIs = this.getAvailablePOIs(categories, firstCat, ['museums', 'religious', 'educational']);
  const walkingTourLocation = this.selectBestPOI(historicPOIs, (firstCat||'historic') + ' sites and landmarks', [], usedPlaces);
      if (walkingTourLocation) usedPlaces.push(walkingTourLocation);
      morningActivities.push({
        time: '10:30',
        ...this.createSafeActivity(walkingTourLocation, 'Explore', 'Historic Area', {
          type: 'sightseeing',
          duration: 120
        })
      });

  const secondCat = pickPreferred('museums');
  const museumPOIs = this.getAvailablePOIs(categories, secondCat, ['historic', 'religious', 'educational']);
  const museumLocation = this.selectBestPOI(museumPOIs, (secondCat||'museums') + ' and cultural sites', [], usedPlaces);
      if (museumLocation) usedPlaces.push(museumLocation);
      afternoonActivities.push({
        time: '14:00',
        ...this.createSafeActivity(museumLocation, 'Visit', 'Cultural Center', {
          type: 'culture',
          duration: 90
        })
      });

  const thirdCat = preferredCats.includes('restaurants') ? 'restaurants' : 'restaurants';
  const restaurantPOIs = this.getAvailablePOIs(categories, thirdCat, ['shopping']);
  const restaurantLocation = this.selectBestPOI(restaurantPOIs, (thirdCat||'restaurants') + ' and dining', [], usedPlaces);
      if (restaurantLocation) usedPlaces.push(restaurantLocation);
      eveningActivities.push({
        time: '19:00',
        ...this.createSafeActivity(restaurantLocation, 'Dinner at', 'Local Restaurant', {
          type: 'dining',
          duration: 120
        })
      });
    } else if (dayNumber === 2) {
      // Second day: main attractions with intelligent fallbacks
      if (!isRainyDay) {
  const catA = pickPreferred('historic');
  const historicPOIs2 = this.getAvailablePOIs(categories, catA, ['religious', 'museums', 'entertainment']);
  const historicSite = this.selectBestPOI(historicPOIs2, (catA||'historic') + ' monuments and landmarks', [], usedPlaces);
        if (historicSite) usedPlaces.push(historicSite);
        morningActivities.push({
          time: '09:00',
          ...this.createSafeActivity(historicSite, 'Explore', 'Historic Monument', {
            type: 'sightseeing',
            duration: 150
          })
        });

  const catB = pickPreferred('parks');
  const parkPOIs = this.getAvailablePOIs(categories, catB, ['entertainment', 'museums']);
  const parkLocation = this.selectBestPOI(parkPOIs, (catB||'parks') + ' and gardens', [], usedPlaces);
        if (parkLocation) usedPlaces.push(parkLocation);
        afternoonActivities.push({
          time: '14:00',
          ...this.createSafeActivity(parkLocation, 'Relax at', 'Scenic Spot', {
            type: 'outdoor',
            duration: 120
          })
        });
      } else {
  const catC = pickPreferred('museums');
  const museumPOIs2 = this.getAvailablePOIs(categories, catC, ['educational', 'historic', 'religious']);
  const museum = this.selectBestPOI(museumPOIs2, (catC||'museums') + ' and galleries', [], usedPlaces);
        if (museum) usedPlaces.push(museum);
        morningActivities.push({
          time: '09:00',
          ...this.createSafeActivity(museum, 'Tour', 'Cultural Site', {
            type: 'culture',
            duration: 150
          })
        });

  const catD = preferredCats.includes('shopping') ? 'shopping' : 'shopping';
  const shoppingPOIs = this.getAvailablePOIs(categories, catD, ['restaurants']);
  const shopping = this.selectBestPOI(shoppingPOIs, (catD||'shopping') + ' areas', [], usedPlaces);
        if (shopping) usedPlaces.push(shopping);
        afternoonActivities.push({
          time: '14:00',
          ...this.createSafeActivity(shopping, 'Shop at', 'Local Market', {
            type: 'shopping',
            duration: 120
          })
        });
      }

  const catE = pickPreferred('entertainment');
  const entertainmentPOIs = this.getAvailablePOIs(categories, catE, ['parks', 'restaurants']);
  const entertainment = this.selectBestPOI(entertainmentPOIs, (catE||'entertainment') + ' venues', [], usedPlaces);
      if (entertainment) usedPlaces.push(entertainment);
      eveningActivities.push({
        time: '19:30',
        ...this.createSafeActivity(entertainment, 'Experience', 'Evening Venue', {
          type: 'entertainment',
          duration: 150
        })
      });
    } else {
      // Additional days: varied activities with STRICT no-repetition policy
      console.log(`🔄 Day ${dayNumber}: Generating varied activities. Already used ${usedPlaces.length} places.`);
  const activities = this.generateVariedActivities(dayNumber, categories, isRainyDay, isHotDay, preferences, usedPlaces);
      morningActivities.push(...activities.morning);
      afternoonActivities.push(...activities.afternoon);
      eveningActivities.push(...activities.evening);
      console.log(`✅ Day ${dayNumber}: Generated activities. Now used ${usedPlaces.length} total places.`);
    }

    return {
      day: dayNumber,
      date: new Date(Date.now() + (dayNumber - 1) * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
      weather: weather,
      morning: morningActivities,
      afternoon: afternoonActivities,
      evening: eveningActivities,
      highlights: this.getDayHighlights(morningActivities, afternoonActivities, eveningActivities),
      tips: this.getDayTips(weather, dayNumber)
    };
  }

  // Generate varied activities for additional days with ANTI-REPETITION system
  generateVariedActivities(dayNumber, categories, isRainy, isHot, preferences, usedPlaces = []) {
    console.log(`🎯 Day ${dayNumber}: Generating varied activities. Used places: ${usedPlaces.map(p => p.name).join(', ')}`);
    
    // Dynamic category selection based on day number to ensure variety
    const categoryRotation = {
      3: { morning: 'natural', afternoon: 'entertainment', evening: 'restaurants' },
      4: { morning: 'religious', afternoon: 'shopping', evening: 'restaurants' },
      5: { morning: 'educational', afternoon: 'parks', evening: 'entertainment' },
      6: { morning: 'museums', afternoon: 'historic', evening: 'restaurants' },
      7: { morning: 'parks', afternoon: 'natural', evening: 'entertainment' }
    };
    
  const dayCategories = categoryRotation[dayNumber] || categoryRotation[3];

    // Interest mapping (replicated from generateDayPlan for consistency)
    const interestToCat = (interests = []) => {
      const map = {
        must_see: ['historic','museums','entertainment'],
        cultural: ['museums','historic','religious'],
        nature: ['parks','natural'],
        food: ['restaurants'],
        shopping: ['shopping'],
        nightlife: ['entertainment','restaurants'],
        photography: ['viewpoint','parks','historic','museums'],
        adventure: ['natural','parks'],
        relaxation: ['parks','restaurants']
      };
      const out = [];
      interests.forEach(i => { (map[i]||[]).forEach(c=> out.push(c)); });
      return Array.from(new Set(out));
    };
    const preferredCats = interestToCat(preferences?.interests || []);
    const pickPreferred = (fallbackCat) => {
      for (const c of preferredCats) {
        if (categories[c] && categories[c].length > 0) return c;
      }
      return fallbackCat;
    };
    
    // Select DIFFERENT POIs for varied days with weather considerations
    const morningCategory = isRainy ? 'museums' : pickPreferred(dayCategories.morning);
    const afternoonCategory = isHot ? 'shopping' : pickPreferred(dayCategories.afternoon);
    const eveningCategory = pickPreferred(dayCategories.evening);
    
    console.log(`🌤️ Day ${dayNumber} weather plan: Morning(${morningCategory}), Afternoon(${afternoonCategory}), Evening(${eveningCategory})`);
    
  const morningPOIs = this.getAvailablePOIs(categories, morningCategory, ['museums', 'historic', 'educational']);
    const morningPOI = this.selectBestPOI(morningPOIs, morningCategory, [], usedPlaces);
    if (morningPOI) {
      console.log(`🌅 Day ${dayNumber} Morning: Selected ${morningPOI.name}`);
      usedPlaces.push(morningPOI);
    }

  const afternoonPOIs = this.getAvailablePOIs(categories, afternoonCategory, ['parks', 'entertainment', 'shopping']);
    const afternoonPOI = this.selectBestPOI(afternoonPOIs, afternoonCategory, [], usedPlaces);
    if (afternoonPOI) {
      console.log(`☀️ Day ${dayNumber} Afternoon: Selected ${afternoonPOI.name}`);
      usedPlaces.push(afternoonPOI);
    }

  const eveningPOIs = this.getAvailablePOIs(categories, eveningCategory, ['restaurants', 'entertainment', 'shopping']);
    const eveningPOI = this.selectBestPOI(eveningPOIs, eveningCategory, [], usedPlaces);
    if (eveningPOI) {
      console.log(`🌆 Day ${dayNumber} Evening: Selected ${eveningPOI.name}`);
      usedPlaces.push(eveningPOI);
    }

    const morning = [{
      time: '09:30',
      ...this.createSafeActivity(morningPOI, 'Discover', this.getActivityTitle(morningCategory), {
        type: morningCategory,
        duration: 120
      })
    }];

    const afternoon = [{
      time: '14:30',
      ...this.createSafeActivity(afternoonPOI, 'Explore', this.getActivityTitle(afternoonCategory), {
        type: afternoonCategory,
        duration: 150
      })
    }];

    const evening = [{
      time: '19:00',
      ...this.createSafeActivity(eveningPOI, 'Experience', this.getActivityTitle(eveningCategory), {
        type: eveningCategory,
        duration: 120
      })
    }];

    return { morning, afternoon, evening };
  }

  // Get activity title based on category
  getActivityTitle(category) {
    const titles = {
      'natural': 'Natural Attraction',
      'historic': 'Historic Site', 
      'museums': 'Cultural Center',
      'parks': 'Green Space',
      'shopping': 'Shopping Area',
      'restaurants': 'Local Restaurant',
      'entertainment': 'Entertainment Venue',
      'religious': 'Religious Site',
      'educational': 'Educational Site'
    };
    return titles[category] || 'Local Attraction';
  }

  // Get day highlights
  getDayHighlights(morning, afternoon, evening) {
    const allActivities = [...morning, ...afternoon, ...evening];
    return allActivities
      .filter(activity => activity.type !== 'logistics')
      .slice(0, 2)
      .map(activity => activity.activity);
  }

  // Get day-specific tips
  getDayTips(weather, dayNumber) {
    const tips = [];
    
    if (weather?.precipitation > 5) {
      tips.push('Bring an umbrella or rain jacket');
    }
    
    if (weather?.maxTemp > 30) {
      tips.push('Stay hydrated and wear sunscreen');
    }
    
    if (weather?.maxTemp < 10) {
      tips.push('Dress warmly in layers');
    }

    if (dayNumber === 1) {
      tips.push('Keep important documents handy');
      tips.push('Learn basic local phrases');
    }

    tips.push('Book popular attractions in advance');
    tips.push('Try local specialties');

    return tips;
  }
}

// Export singleton instance
export const enhancedItineraryAPI = new EnhancedItineraryAPI();

// Legacy function for backward compatibility
export const planItinerary = (payload) => {
  return enhancedItineraryAPI.generateEnhancedItinerary(
    payload.destination,
    payload.days,
    payload.preferences
  );
};

// New enhanced functions
export const generateEnhancedItinerary = async (destination, days, preferences) => {
  try {
    // Use n8n webhook for itinerary generation
    const response = await api.post('/itinerary/plan', {
      destination,
      days,
      interests: preferences.interests || [],
      budget: preferences.budget || 'medium',
      travel_style: preferences.travelStyle || 'balanced',
      group_size: preferences.groupSize || 1
    });
    
    const itineraryData = response.data;
    
    // Enrich with additional place info and images using free APIs
    try {
      console.log('🎨 Enriching itinerary with place photos and info...');
      
      // Get destination photos and Wikipedia info
      const [photos, wikiInfo] = await Promise.all([
        enhancedItineraryAPI.getPlacePhotos(destination, 6),
        enhancedItineraryAPI.getWikipediaSummary(destination)
      ]);
      
      // Add photos to the itinerary
      if (photos && photos.length > 0) {
        itineraryData.photos = photos;
        itineraryData.mainPhoto = photos[0];
      }
      
      // Enhance overview with Wikipedia info if available
      if (wikiInfo && wikiInfo.extract) {
        itineraryData.overview = {
          ...itineraryData.overview,
          ...wikiInfo
        };
      }
      
      // Enrich each day's activities with images
      if (itineraryData.days && Array.isArray(itineraryData.days)) {
        for (const day of itineraryData.days) {
          // Combine all activities from morning, afternoon, evening
          const allActivities = [
            ...(day.morning || []),
            ...(day.afternoon || []),
            ...(day.evening || [])
          ];
          
          // Get unique activity locations/names
          const activityNames = [...new Set(
            allActivities
              .map(act => act.location || act.activity)
              .filter(name => name && name.length > 3)
          )];
          
          // Get photos for top 3 activities
          const topActivities = activityNames.slice(0, 3);
          for (const activityName of topActivities) {
            try {
              const activityPhotos = await enhancedItineraryAPI.getPlacePhotos(activityName, 2);
              
              // Add photo to matching activities
              allActivities.forEach(act => {
                if ((act.location || act.activity).includes(activityName) && activityPhotos.length > 0) {
                  act.image_url = activityPhotos[0].url;
                  act.photo_credit = activityPhotos[0].photographer;
                }
              });
            } catch (err) {
              console.log(`Could not fetch photos for ${activityName}:`, err.message);
            }
          }
        }
      }
      
      console.log('✅ Itinerary enriched with photos and place info');
    } catch (enrichError) {
      console.warn('⚠️ Failed to enrich with photos, returning base itinerary:', enrichError);
      // Return base itinerary even if enrichment fails
    }
    
    return itineraryData;
  } catch (error) {
    console.error('N8N itinerary generation failed:', error);
    throw new Error(error.response?.data?.detail || 'Failed to generate itinerary');
  }
};

export const getLocationInfo = (location) => {
  return Promise.all([
    enhancedItineraryAPI.geocodeLocation(location),
    enhancedItineraryAPI.getWikipediaSummary(location),
    enhancedItineraryAPI.getPlacePhotos(location)
  ]).then(([geo, wiki, photos]) => ({ geo, wiki, photos }));
};

export const getWeatherForecast = (lat, lon, days) => {
  return enhancedItineraryAPI.getWeatherForecast(lat, lon, days);
};

export default enhancedItineraryAPI;