import { api as apiClient } from '../lib/apiClient';

const BASE = '/api/transport';

export const geocode = async (query) => {
  try {
    const response = await apiClient.get(`${BASE}/geocode`, { params: { query } });
    return response.data.result;
  } catch (error) {
    if (error.response) {
      console.error('Geocoding HTTP error:', error.response.status, error.response.data);
    } else {
      console.error('Geocoding network error:', error.message);
    }
    throw error;
  }
};

export const getRoutes = async (origin, destination, departAt = null, preference = 'fastest') => {
  try {
    const params = {
      origin_lat: origin.lat,
      origin_lng: origin.lng,
      dest_lat: destination.lat,
      dest_lng: destination.lng,
      preference,
    };
    if (departAt) params.depart_at = departAt;
    const response = await apiClient.get(`${BASE}/routes`, { params });
    return response.data.routes;
  } catch (error) {
    if (error.response) {
      console.error('Routes HTTP error:', error.response.status, error.response.data);
    } else {
      console.error('Routes network error:', error.message);
    }
    throw error;
  }
};

export const queryTransport = async (query) => {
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
    
    // Return result in the format expected by TransportPlanner
    // If it's a string (text output from webhook), wrap it in an object
    if (typeof result === 'string') {
      return {
        textResponse: result,
        origin: { name: 'Origin' },
        destination: { name: 'Destination' },
        preference: 'recommended',
        summary: 'Transport recommendations from n8n',
        routes: []
      };
    }

    return result;
  } catch (error) {
    console.error('Transport query webhook error:', error);
    const errorMessage = error.message || 'Failed to process transport query. Please ensure n8n webhook is running at http://localhost:5678/webhook/trigger';
    throw new Error(errorMessage);
  }
};

