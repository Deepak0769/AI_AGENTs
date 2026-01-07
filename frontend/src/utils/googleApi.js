// Google API Loader utility for TaskScheduler
export const loadGoogleAPI = () => {
  return new Promise((resolve, reject) => {
    // Check if already loaded
    if (window.gapi && window.google) {
      resolve({ gapi: window.gapi, google: window.google });
      return;
    }

    // Load Google API script
    const gapiScript = document.createElement('script');
    gapiScript.src = 'https://apis.google.com/js/api.js';
    gapiScript.async = true;
    gapiScript.defer = true;

    // Load Google Identity Services script
    const gisScript = document.createElement('script');
    gisScript.src = 'https://accounts.google.com/gsi/client';
    gisScript.async = true;
    gisScript.defer = true;

    let gapiLoaded = false;
    let gisLoaded = false;

    const checkBothLoaded = () => {
      if (gapiLoaded && gisLoaded) {
        if (window.gapi && window.google) {
          resolve({ gapi: window.gapi, google: window.google });
        } else {
          reject(new Error('Google APIs failed to load properly'));
        }
      }
    };

    gapiScript.onload = () => {
      gapiLoaded = true;
      checkBothLoaded();
    };

    gisScript.onload = () => {
      gisLoaded = true;
      checkBothLoaded();
    };

    gapiScript.onerror = () => {
      reject(new Error('Failed to load Google API script'));
    };

    gisScript.onerror = () => {
      reject(new Error('Failed to load Google Identity Services script'));
    };

    document.head.appendChild(gapiScript);
    document.head.appendChild(gisScript);
  });
};

// Initialize Google API with retry logic
export const initializeGoogleAPI = async (apiKey, discoveryDocs, maxRetries = 3) => {
  let retries = 0;
  
  while (retries < maxRetries) {
    try {
      await loadGoogleAPI();
      
      // Initialize GAPI client
      await new Promise((resolve) => window.gapi.load('client', resolve));
      await window.gapi.client.init({
        apiKey: apiKey,
        discoveryDocs: discoveryDocs,
      });
      
      return { success: true, gapi: window.gapi, google: window.google };
    } catch (error) {
      retries++;
      console.warn(`Google API initialization attempt ${retries} failed:`, error);
      
      if (retries >= maxRetries) {
        return { 
          success: false, 
          error: error.message || 'Failed to initialize Google API after multiple attempts' 
        };
      }
      
      // Wait before retrying
      await new Promise(resolve => setTimeout(resolve, 1000 * retries));
    }
  }
};

// Initialize OAuth2 token client
export const initializeTokenClient = (clientId, scope, callback) => {
  try {
    if (!window.google?.accounts?.oauth2) {
      throw new Error('Google Identity Services not loaded');
    }

    return window.google.accounts.oauth2.initTokenClient({
      client_id: clientId,
      scope: scope,
      callback: callback,
    });
  } catch (error) {
    console.error('Failed to initialize token client:', error);
    throw error;
  }
};

// Request access token interactively (must be called from user gesture)
export const requestAccessToken = (clientId, scopes) => {
  return new Promise((resolve, reject) => {
    try {
      if (!window.google?.accounts?.oauth2) {
        reject(new Error('Google Identity Services not loaded'));
        return;
      }

      const tokenClient = window.google.accounts.oauth2.initTokenClient({
        client_id: clientId,
        scope: scopes,
        callback: (response) => {
          if (response.error) {
            reject(response);
          } else {
            resolve(response);
          }
        },
      });

      tokenClient.requestAccessToken({ prompt: 'consent' });
    } catch (error) {
      reject(error);
    }
  });
};

// Utility to check if user is signed in
export const isGoogleSignedIn = () => {
  try {
    const token = window.gapi?.client?.getToken();
    return !!(token && token.access_token);
  } catch (error) {
    console.warn('Error checking Google sign-in status:', error);
    return false;
  }
};

// Utility to sign out from Google
export const signOutGoogle = () => {
  try {
    if (window.gapi?.client) {
      window.gapi.client.setToken('');
      return true;
    }
    return false;
  } catch (error) {
    console.error('Error signing out from Google:', error);
    return false;
  }
};