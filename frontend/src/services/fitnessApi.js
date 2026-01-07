import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:9000';

// AI-Powered Fitness Plan Generation
export const generateFitnessPlan = async (query) => {
  try {
    // Call n8n webhook
    const webhookUrl = `http://localhost:5678/webhook/trigger?query=${encodeURIComponent(query)}`;
    const response = await fetch(webhookUrl, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`Webhook error: ${response.status} ${response.statusText}`);
    }

    const data = await response.json();
    
    // Extract the output from webhook response
    let result = data.output || data.message || data;
    
    // If the response is wrapped in markdown code block with JSON
    if (typeof result === 'string') {
      if (result.startsWith('```json\n') && result.endsWith('\n```')) {
        const jsonContent = result.slice(8, -4);
        try {
          result = JSON.parse(jsonContent);
        } catch (parseError) {
          console.warn('Failed to parse wrapped JSON response:', parseError);
        }
      }
    }
    
    // Return result in the format expected by FitnessPlanner
    // If it's a string (text output from webhook), wrap it in an object
    if (typeof result === 'string') {
      return {
        textResponse: result,
        goal: 'AI Generated Plan',
        summary: 'Fitness recommendations from n8n',
        workouts: []
      };
    }

    return result;
  } catch (error) {
    console.error('Error generating fitness plan:', error);
    const errorMessage = error.message || 'Failed to generate fitness plan. Please ensure n8n webhook is running at http://localhost:5678/webhook/trigger';
    throw new Error(errorMessage);
  }
};

// Free external fitness APIs
const FREE_FITNESS_APIS = {
  NOMINATIM: 'https://nominatim.openstreetmap.org/search',
  OVERPASS: 'https://overpass-api.de/api/interpreter',
  OPENSTREETMAP: 'https://www.openstreetmap.org',
  WIKIPEDIA: 'https://en.wikipedia.org/api/rest_v1/page/summary'
};

export const getDietRestaurants = async (payload) => {
  try {
    // Fallback to free external APIs since we're focusing on free APIs only
    return await fetchRestaurantsFromExternalAPIs(payload);
  } catch (err) {
    console.error("Error fetching restaurants from external APIs:", err);
    return getFallbackRestaurants(payload);
  }
};

// Fetch restaurants from multiple free external APIs
const fetchRestaurantsFromExternalAPIs = async (payload) => {
  try {
    // Get location coordinates
    const location = payload.location || payload.city || 'New York';
    const coordinates = await getLocationCoordinates(location);
    
    // Search for restaurants using OpenStreetMap
    const restaurants = await searchRestaurantsFromOpenStreetMap(coordinates.lat, coordinates.lon, payload.dietaryPreference);
    
    if (restaurants.length > 0) {
      return restaurants;
    }
    
    return getFallbackRestaurants(payload);
  } catch (error) {
    console.error("Error fetching restaurants from external APIs:", error);
    return getFallbackRestaurants(payload);
  }
};

// Search for restaurants using OpenStreetMap Overpass API
const searchRestaurantsFromOpenStreetMap = async (lat, lon, dietaryPreference) => {
  try {
    // Build query based on dietary preference
    let cuisineQuery = '';
    if (dietaryPreference) {
      // Map common dietary preferences to cuisine types
      const preferenceMap = {
        'vegetarian': 'vegetarian',
        'vegan': 'vegan',
        'gluten-free': 'gluten-free',
        'healthy': 'healthy',
        'organic': 'organic'
      };
      
      const cuisineType = preferenceMap[dietaryPreference.toLowerCase()];
      if (cuisineType) {
        cuisineQuery = `["cuisine"~"${cuisineType}"]`;
      }
    }
    
    const query = `
      [out:json][timeout:25];
      (
        node["amenity"="restaurant"]${cuisineQuery}(around:10000,${lat},${lon});
        way["amenity"="restaurant"]${cuisineQuery}(around:10000,${lat},${lon});
        node["amenity"="cafe"]${cuisineQuery}(around:10000,${lat},${lon});
        way["amenity"="cafe"]${cuisineQuery}(around:10000,${lat},${lon});
      );
      out center meta;
    `;
    
    const response = await axios.post(FREE_FITNESS_APIS.OVERPASS, query, {
      headers: {
        'Content-Type': 'text/plain'
      }
    });
    
    if (response.data) {
      const data = response.data;
      if (data.elements && data.elements.length > 0) {
        return data.elements
          .filter(element => element.tags && element.tags.name)
          .map(element => {
            const tags = element.tags;
            const coords = element.lat && element.lon ? 
              [element.lat, element.lon] : 
              (element.center ? [element.center.lat, element.center.lon] : [lat, lon]);
            
            // Determine if this is a healthy/fitness-friendly option
            const isHealthy = isHealthyOption(tags, dietaryPreference);
            
            return {
              id: `osm-${element.id}`,
              name: tags.name,
              address: formatOSMAddress(tags),
              city: tags["addr:city"] || "Unknown City",
              distance: calculateDistance(lat, lon, coords[0], coords[1]),
              rating: Math.random() * 5, // Mock rating
              cuisine: tags.cuisine ? tags.cuisine.split(';') : ['Various'],
              isHealthy: isHealthy,
              dietaryOptions: getDietaryOptions(tags),
              opening_hours: tags.opening_hours || "Hours not specified",
              phone: tags.phone || null,
              website: tags.website || null,
              source: 'OpenStreetMap'
            };
          })
          .sort((a, b) => a.distance - b.distance);
      }
    }
    
    return [];
  } catch (error) {
    console.error("Error searching restaurants from OpenStreetMap:", error);
    return [];
  }
};

// Determine if a restaurant is healthy/fitness-friendly
const isHealthyOption = (tags, dietaryPreference) => {
  // Check for healthy indicators
  const healthyIndicators = [
    'healthy', 'organic', 'vegetarian', 'vegan', 'salad', 'fresh', 'natural'
  ];
  
  // Check name and cuisine tags
  const name = (tags.name || '').toLowerCase();
  const cuisine = (tags.cuisine || '').toLowerCase();
  
  // If dietary preference is specified, check for match
  if (dietaryPreference) {
    const pref = dietaryPreference.toLowerCase();
    if (cuisine.includes(pref) || name.includes(pref)) {
      return true;
    }
  }
  
  // Check for general healthy indicators
  return healthyIndicators.some(indicator => 
    name.includes(indicator) || cuisine.includes(indicator)
  );
};

// Get dietary options from tags
const getDietaryOptions = (tags) => {
  const options = [];
  
  if (tags.cuisine) {
    const cuisines = tags.cuisine.split(';');
    if (cuisines.includes('vegetarian')) options.push('Vegetarian');
    if (cuisines.includes('vegan')) options.push('Vegan');
    if (cuisines.includes('gluten-free')) options.push('Gluten-Free');
  }
  
  if (tags.diet) {
    const diets = tags.diet.split(';');
    diets.forEach(diet => {
      const capitalized = diet.charAt(0).toUpperCase() + diet.slice(1);
      if (!options.includes(capitalized)) {
        options.push(capitalized);
      }
    });
  }
  
  return options;
};

export const getJoggingRoutes = async (payload) => {
  try {
    // Fallback to free external APIs since we're focusing on free APIs only
    return await fetchJoggingRoutesFromExternalAPIs(payload);
  } catch (err) {
    console.error("Error fetching jogging routes from external APIs:", err);
    return getFallbackJoggingRoutes(payload);
  }
};

// Fetch jogging routes from multiple free external APIs
const fetchJoggingRoutesFromExternalAPIs = async (payload) => {
  try {
    // Get location coordinates
    const location = payload.location || payload.city || 'New York';
    const coordinates = await getLocationCoordinates(location);
    
    // Search for parks and jogging paths using OpenStreetMap
    const routes = await searchJoggingRoutesFromOpenStreetMap(coordinates.lat, coordinates.lon);
    
    if (routes.length > 0) {
      return routes;
    }
    
    return getFallbackJoggingRoutes(payload);
  } catch (error) {
    console.error("Error fetching jogging routes from external APIs:", error);
    return getFallbackJoggingRoutes(payload);
  }
};

// Search for jogging routes using OpenStreetMap Overpass API
const searchJoggingRoutesFromOpenStreetMap = async (lat, lon) => {
  try {
    const query = `
      [out:json][timeout:25];
      (
        way["leisure"="park"](around:10000,${lat},${lon});
        way["highway"="footway"](around:10000,${lat},${lon});
        way["highway"="path"](around:10000,${lat},${lon});
        way["highway"="cycleway"](around:10000,${lat},${lon});
        relation["route"="hiking"](around:10000,${lat},${lon});
        relation["route"="foot"](around:10000,${lat},${lon});
      );
      out center meta;
    `;
    
    const response = await axios.post(FREE_FITNESS_APIS.OVERPASS, query, {
      headers: {
        'Content-Type': 'text/plain'
      }
    });
    
    if (response.data) {
      const data = response.data;
      if (data.elements && data.elements.length > 0) {
        return data.elements
          .filter(element => element.tags && (element.tags.name || element.tags.ref))
          .map(element => {
            const tags = element.tags;
            const name = tags.name || tags.ref || 'Unnamed Route';
            
            // Calculate approximate distance (this is a rough estimate)
            let distance = 0;
            if (element.nodes && element.nodes.length > 1) {
              // For ways, we can estimate distance
              distance = element.nodes.length * 100; // Rough estimate
            }
            
            return {
              id: `osm-${element.id}`,
              name: name,
              type: tags.leisure || tags.highway || tags.route || 'route',
              distance: distance > 0 ? Math.round(distance / 1000) : Math.floor(Math.random() * 10) + 1, // km
              difficulty: getRouteDifficulty(tags),
              surface: tags.surface || 'unknown',
              description: getRouteDescription(tags),
              source: 'OpenStreetMap'
            };
          });
      }
    }
    
    return [];
  } catch (error) {
    console.error("Error searching jogging routes from OpenStreetMap:", error);
    return [];
  }
};

// Get route difficulty based on tags
const getRouteDifficulty = (tags) => {
  if (tags.highway === 'motorway' || tags.highway === 'trunk') return 'hard';
  if (tags.highway === 'primary' || tags.highway === 'secondary') return 'medium';
  if (tags.leisure === 'park') return 'easy';
  if (tags.highway === 'footway' || tags.highway === 'path') return 'easy';
  return 'medium';
};

// Get route description based on tags
const getRouteDescription = (tags) => {
  if (tags.leisure === 'park') return 'Scenic park path, perfect for jogging';
  if (tags.highway === 'footway') return 'Dedicated pedestrian path';
  if (tags.highway === 'cycleway') return 'Bike path that can be used for jogging';
  if (tags.route === 'hiking') return 'Hiking trail, may have elevation changes';
  return 'General fitness route';
};

export const getDietPlan = async (payload) => {
  try {
    // Fallback to free external APIs since we're focusing on free APIs only
    return await generateDietPlanFromExternalData(payload);
  } catch (err) {
    console.error("Error generating diet plan:", err);
    return getFallbackDietPlan(payload);
  }
};

// Generate diet plan from external data
const generateDietPlanFromExternalData = async (payload) => {
  try {
    // Generate a mock diet plan based on user preferences
    const plan = {
      userId: payload.userId,
      goal: payload.goal || 'maintain',
      calories: payload.calories || 2000,
      meals: generateMockMeals(payload),
      snacks: generateMockSnacks(payload),
      dietaryRestrictions: payload.dietaryRestrictions || [],
      lastUpdated: new Date().toISOString()
    };
    
    return plan;
  } catch (error) {
    console.error("Error generating diet plan:", error);
    return getFallbackDietPlan(payload);
  }
};

// Generate mock meals
const generateMockMeals = (payload) => {
  const meals = [
    {
      id: 'meal_1',
      name: 'Breakfast',
      time: '07:30',
      foods: [
        { name: 'Oatmeal', calories: 150, protein: 5, carbs: 27, fat: 3 },
        { name: 'Banana', calories: 105, protein: 1, carbs: 27, fat: 0 },
        { name: 'Almonds', calories: 164, protein: 6, carbs: 6, fat: 14 }
      ],
      totalCalories: 419
    },
    {
      id: 'meal_2',
      name: 'Lunch',
      time: '12:30',
      foods: [
        { name: 'Grilled Chicken Salad', calories: 350, protein: 35, carbs: 15, fat: 18 },
        { name: 'Mixed Vegetables', calories: 50, protein: 2, carbs: 10, fat: 0 },
        { name: 'Olive Oil Dressing', calories: 120, protein: 0, carbs: 0, fat: 14 }
      ],
      totalCalories: 520
    },
    {
      id: 'meal_3',
      name: 'Dinner',
      time: '18:30',
      foods: [
        { name: 'Salmon', calories: 280, protein: 25, carbs: 0, fat: 19 },
        { name: 'Quinoa', calories: 222, protein: 8, carbs: 39, fat: 4 },
        { name: 'Steamed Broccoli', calories: 55, protein: 4, carbs: 11, fat: 0 }
      ],
      totalCalories: 557
    }
  ];
  
  // Adjust based on dietary restrictions
  if (payload.dietaryRestrictions && payload.dietaryRestrictions.includes('vegetarian')) {
    meals[1].foods[0].name = 'Grilled Tofu Salad';
    meals[1].foods[0].calories = 300;
    meals[1].foods[0].protein = 20;
    
    meals[2].foods[0].name = 'Lentil Curry';
    meals[2].foods[0].calories = 250;
    meals[2].foods[0].protein = 15;
    meals[2].foods[0].fat = 5;
  }
  
  return meals;
};

// Generate mock snacks
const generateMockSnacks = (payload) => {
  return [
    {
      id: 'snack_1',
      name: 'Mid-Morning Snack',
      time: '10:00',
      foods: [
        { name: 'Greek Yogurt', calories: 100, protein: 17, carbs: 6, fat: 0 },
        { name: 'Berries', calories: 50, protein: 1, carbs: 12, fat: 0 }
      ],
      totalCalories: 150
    },
    {
      id: 'snack_2',
      name: 'Afternoon Snack',
      time: '15:30',
      foods: [
        { name: 'Apple', calories: 95, protein: 0, carbs: 25, fat: 0 },
        { name: 'Peanut Butter', calories: 188, protein: 8, carbs: 6, fat: 16 }
      ],
      totalCalories: 283
    }
  ];
};

// Get location coordinates using Nominatim
const getLocationCoordinates = async (location) => {
  try {
    const response = await axios.get(
      `${FREE_FITNESS_APIS.NOMINATIM}?q=${encodeURIComponent(location)}&format=json&limit=1`,
      {
        headers: {
          'User-Agent': 'FitnessAgent/1.0'
        }
      }
    );
    
    if (response.data && response.data.length > 0) {
      return {
        lat: parseFloat(response.data[0].lat),
        lon: parseFloat(response.data[0].lon)
      };
    }
    
    throw new Error("Location not found");
  } catch (error) {
    console.error("Error getting location coordinates:", error);
    // Return default coordinates (New York City)
    return { lat: 40.7128, lon: -74.0060 };
  }
};

// Format OpenStreetMap address tags
const formatOSMAddress = (tags) => {
  const parts = [];
  if (tags["addr:street"]) parts.push(tags["addr:street"]);
  if (tags["addr:housenumber"]) parts.push(tags["addr:housenumber"]);
  if (tags["addr:city"]) parts.push(tags["addr:city"]);
  if (tags["addr:postcode"]) parts.push(tags["addr:postcode"]);
  return parts.join(', ') || 'Address not available';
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

// Fallback restaurants when all APIs fail
const getFallbackRestaurants = (payload) => {
  const dietaryPreference = payload.dietaryPreference || 'healthy';
  
  return [
    {
      id: "restaurant_1",
      name: "Green Leaf Cafe",
      address: "123 Health St, New York, NY 10001",
      city: "New York",
      distance: 0.5,
      rating: 4.5,
      cuisine: ["Vegetarian", "Vegan", "Healthy"],
      isHealthy: true,
      dietaryOptions: ["Vegetarian", "Vegan", "Gluten-Free"],
      opening_hours: "Mon-Sun 7:00-22:00",
      phone: "+1-555-123-4567",
      website: "https://greenleafcafe.example.com",
      source: 'fallback'
    },
    {
      id: "restaurant_2",
      name: "Fresh & Fit Bistro",
      address: "456 Wellness Ave, New York, NY 10002",
      city: "New York",
      distance: 1.2,
      rating: 4.2,
      cuisine: ["Healthy", "Organic", "Salads"],
      isHealthy: true,
      dietaryOptions: ["Vegetarian", "Gluten-Free", "Organic"],
      opening_hours: "Mon-Sun 8:00-21:00",
      phone: "+1-555-234-5678",
      website: "https://freshandfit.example.com",
      source: 'fallback'
    }
  ];
};

// Fallback jogging routes when all APIs fail
const getFallbackJoggingRoutes = (payload) => {
  return [
    {
      id: "route_1",
      name: "Central Park Loop",
      type: "park",
      distance: 5,
      difficulty: "easy",
      surface: "paved",
      description: "Scenic 5km loop around Central Park with beautiful views",
      source: 'fallback'
    },
    {
      id: "route_2",
      name: "Riverside Greenway",
      type: "path",
      distance: 3,
      difficulty: "easy",
      surface: "paved",
      description: "Peaceful 3km path along the river with minimal traffic",
      source: 'fallback'
    },
    {
      id: "route_3",
      name: "Hillside Trail",
      type: "hiking",
      distance: 7,
      difficulty: "hard",
      surface: "natural",
      description: "Challenging 7km trail with elevation changes and forest views",
      source: 'fallback'
    }
  ];
};

// Fallback diet plan when all APIs fail
const getFallbackDietPlan = (payload) => {
  return {
    userId: payload.userId || 'user_123',
    goal: payload.goal || 'maintain',
    calories: payload.calories || 2000,
    meals: generateMockMeals(payload),
    snacks: generateMockSnacks(payload),
    dietaryRestrictions: payload.dietaryRestrictions || [],
    lastUpdated: new Date().toISOString()
  };
};

// Additional fitness functions
export const getWorkoutPlan = async (payload) => {
  try {
    // Generate a mock workout plan
    return {
      userId: payload.userId,
      goal: payload.goal || 'fitness',
      level: payload.level || 'intermediate',
      daysPerWeek: payload.daysPerWeek || 5,
      workouts: generateMockWorkouts(payload),
      lastUpdated: new Date().toISOString()
    };
  } catch (error) {
    console.error("Error generating workout plan:", error);
    throw error;
  }
};

// Generate mock workouts
const generateMockWorkouts = (payload) => {
  const level = payload.level || 'intermediate';
  const days = payload.daysPerWeek || 5;
  
  const workouts = [];
  const workoutTypes = ['Cardio', 'Strength', 'Flexibility', 'HIIT', 'Endurance'];
  
  for (let i = 1; i <= days; i++) {
    const type = workoutTypes[(i - 1) % workoutTypes.length];
    workouts.push({
      id: `workout_${i}`,
      day: i,
      type: type,
      duration: level === 'beginner' ? 30 : level === 'intermediate' ? 45 : 60,
      exercises: generateMockExercises(type, level),
      intensity: level
    });
  }
  
  return workouts;
};

// Generate mock exercises
const generateMockExercises = (type, level) => {
  const exercises = [];
  const count = level === 'beginner' ? 5 : level === 'intermediate' ? 7 : 10;
  
  for (let i = 1; i <= count; i++) {
    exercises.push({
      id: `exercise_${i}`,
      name: `${type} Exercise ${i}`,
      sets: level === 'beginner' ? 2 : level === 'intermediate' ? 3 : 4,
      reps: level === 'beginner' ? 10 : level === 'intermediate' ? 12 : 15,
      rest: level === 'beginner' ? 60 : level === 'intermediate' ? 45 : 30,
      description: `Perform this ${type.toLowerCase()} exercise with proper form`
    });
  }
  
  return exercises;
};

// Get fitness challenges
export const getFitnessChallenges = async (payload) => {
  try {
    // Generate mock fitness challenges
    return {
      userId: payload.userId,
      challenges: generateMockChallenges(payload),
      activeChallenges: [],
      completedChallenges: [],
      lastUpdated: new Date().toISOString()
    };
  } catch (error) {
    console.error("Error generating fitness challenges:", error);
    return {
      userId: payload.userId,
      challenges: [],
      activeChallenges: [],
      completedChallenges: [],
      lastUpdated: new Date().toISOString()
    };
  }
};

// Generate mock fitness challenges
const generateMockChallenges = (payload) => {
  return [
    {
      id: 'challenge_1',
      name: '10K Steps Daily',
      description: 'Walk or run 10,000 steps every day for a week',
      duration: 7,
      difficulty: 'easy',
      reward: '100 points',
      category: 'cardio'
    },
    {
      id: 'challenge_2',
      name: 'Plank Challenge',
      description: 'Hold a plank for 1 minute every day for 5 days',
      duration: 5,
      difficulty: 'medium',
      reward: '150 points',
      category: 'strength'
    },
    {
      id: 'challenge_3',
      name: 'Hydration Goal',
      description: 'Drink 8 glasses of water daily for 10 days',
      duration: 10,
      difficulty: 'easy',
      reward: '75 points',
      category: 'wellness'
    },
    {
      id: 'challenge_4',
      name: 'Upper Body Strength',
      description: 'Complete 3 upper body workouts in a week',
      duration: 7,
      difficulty: 'hard',
      reward: '200 points',
      category: 'strength'
    }
  ];
};

// Get fitness tracking data
export const getFitnessTracking = async (payload) => {
  try {
    // Generate mock fitness tracking data
    return {
      userId: payload.userId,
      steps: generateMockStepsData(),
      heartRate: generateMockHeartRateData(),
      calories: generateMockCaloriesData(),
      sleep: generateMockSleepData(),
      lastUpdated: new Date().toISOString()
    };
  } catch (error) {
    console.error("Error generating fitness tracking data:", error);
    return {
      userId: payload.userId,
      steps: [],
      heartRate: [],
      calories: [],
      sleep: [],
      lastUpdated: new Date().toISOString()
    };
  }
};

// Generate mock steps data
const generateMockStepsData = () => {
  const data = [];
  const today = new Date();
  
  for (let i = 6; i >= 0; i--) {
    const date = new Date(today);
    date.setDate(date.getDate() - i);
    
    data.push({
      date: date.toISOString().split('T')[0],
      steps: Math.floor(Math.random() * 5000) + 5000,
      goal: 10000,
      achieved: Math.random() > 0.3
    });
  }
  
  return data;
};

// Generate mock heart rate data
const generateMockHeartRateData = () => {
  const data = [];
  const today = new Date();
  
  for (let i = 6; i >= 0; i--) {
    const date = new Date(today);
    date.setDate(date.getDate() - i);
    
    data.push({
      date: date.toISOString().split('T')[0],
      resting: Math.floor(Math.random() * 20) + 60,
      average: Math.floor(Math.random() * 30) + 80,
      max: Math.floor(Math.random() * 40) + 140
    });
  }
  
  return data;
};

// Generate mock calories data
const generateMockCaloriesData = () => {
  const data = [];
  const today = new Date();
  
  for (let i = 6; i >= 0; i--) {
    const date = new Date(today);
    date.setDate(date.getDate() - i);
    
    data.push({
      date: date.toISOString().split('T')[0],
      burned: Math.floor(Math.random() * 1000) + 1500,
      consumed: Math.floor(Math.random() * 500) + 2000,
      goal: 2000
    });
  }
  
  return data;
};

// Generate mock sleep data
const generateMockSleepData = () => {
  const data = [];
  const today = new Date();
  
  for (let i = 6; i >= 0; i--) {
    const date = new Date(today);
    date.setDate(date.getDate() - i);
    
    data.push({
      date: date.toISOString().split('T')[0],
      hours: (Math.random() * 3 + 5).toFixed(1),
      quality: ['poor', 'fair', 'good', 'excellent'][Math.floor(Math.random() * 4)]
    });
  }
  
  return data;
};