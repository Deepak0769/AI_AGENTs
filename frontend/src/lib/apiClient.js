import axios from 'axios';

export const api = axios.create({
	baseURL: process.env.REACT_APP_API_URL || 'http://127.0.0.1:9000',
	timeout: 30000, // Increased timeout for AI processing
});


