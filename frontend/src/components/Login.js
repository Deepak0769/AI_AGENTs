import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import './Login.css';
import { api } from '../lib/apiClient';
import { loadGoogleAPI, requestAccessToken } from '../utils/googleApi';

const Login = () => {
  const navigate = useNavigate();

  useEffect(() => {
    // Check if user is already logged in
    const token = localStorage.getItem('auth_token');
    if (token) {
      navigate('/dashboard');
      return;
    }

    const clientId = process.env.REACT_APP_GOOGLE_CLIENT_ID;
    if (!clientId) {
      console.warn('REACT_APP_GOOGLE_CLIENT_ID not set. Google Sign-In will fail.');
    }

    let cancelled = false;

    loadGoogleAPI().then(() => {
      if (cancelled) return;
      // Ensure Google Identity Services loaded; we'll use a custom button click to request access token
      if (!window.google) {
        console.warn('Google APIs not available after load');
      }
    }).catch((err) => {
      console.error('Failed to load Google APIs', err);
    });

    return () => { cancelled = true; };
  }, [navigate]);

  const handleCredentialResponse = async (response) => {
    // response.credential is the ID token
    if (!response?.credential) return;

    try {
      const res = await api.post('/auth/google', { id_token: response.credential });
      const token = res.data?.access_token;
      if (token) {
        localStorage.setItem('auth_token', token);
        // also store user id if returned
        if (res.data.user_id) localStorage.setItem('user_id', res.data.user_id);
        if (res.data.user_email) localStorage.setItem('user_email', res.data.user_email);
        if (res.data.user_name) localStorage.setItem('user_name', res.data.user_name);
        if (res.data.user_picture) localStorage.setItem('user_picture', res.data.user_picture);

        // Navigate immediately so UI is responsive
        navigate('/dashboard');
      }
    } catch (e) {
      console.error('Login failed', e.response || e);
      alert('Login failed. See console for details.');
    }
  };

  // Custom sign-in handler: use token client on user click to get access token, then call backend
  const handleCustomSignIn = async () => {
    const clientId = process.env.REACT_APP_GOOGLE_CLIENT_ID;
    const scopes = 'https://www.googleapis.com/auth/calendar.events profile email openid';

    try {
      // Ensure scripts loaded
      await loadGoogleAPI();

      // Request access token interactively (this must be in a user gesture)
      let tok;
      try {
        tok = await requestAccessToken(clientId, scopes);
      } catch (err) {
        console.error('Interactive token request failed:', err);
        alert('Google sign-in failed. See console for details.');
        return;
      }

      console.debug('Google token response:', tok);
      if (!tok?.access_token) {
        console.error('No access token received from Google', tok);
        alert('Could not obtain Google access token.');
        return;
      }

      // Store access token locally for calendar operations
      localStorage.setItem('google_access_token', tok.access_token);

      // Exchange access token with backend (backend accepts access_token or id_token)
      try {
        const res = await api.post('/auth/google', { access_token: tok.access_token });
        const token = res.data?.access_token;
        if (token) {
          localStorage.setItem('auth_token', token);
          if (res.data.user_id) localStorage.setItem('user_id', res.data.user_id);
          if (res.data.user_email) localStorage.setItem('user_email', res.data.user_email);
          if (res.data.user_name) localStorage.setItem('user_name', res.data.user_name);
          if (res.data.user_picture) localStorage.setItem('user_picture', res.data.user_picture);
          navigate('/dashboard');
        } else {
          console.error('Backend did not return app JWT', res.data);
          alert('Login failed on server. See console for details.');
        }
      } catch (backendError) {
        console.error('Backend authentication error:', backendError);
        if (backendError.response) {
          console.error('Backend error details:', backendError.response.data);
          alert(`Backend error: ${backendError.response.data?.detail || 'Authentication failed'}`);
        } else {
          alert('Could not connect to backend server. Please ensure it is running on port 9000.');
        }
      }

    } catch (err) {
      console.error('Custom sign-in error:', err);
      alert('Sign-in failed. See console for details.');
    }
  };

  return (
    <div className="login-root">
      <div className="login-card">
        <h1 className="login-title">Welcome to Autonomous AI</h1>
        <p className="login-sub">Sign in with your Google account to continue</p>
        <div id="googleSignInDiv" className="google-button" />
        <button className="google-custom-btn" onClick={handleCustomSignIn}>Sign in with Google</button>
      </div>
    </div>
  );
};

export default Login;
