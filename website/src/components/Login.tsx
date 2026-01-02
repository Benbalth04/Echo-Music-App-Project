import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom'; // Internall linking tool for intra-site navigation
import { signInWithEmailAndPassword } from 'firebase/auth';
import { auth } from '../scripts/firebase-config';
import '../styles/login-page.css';

const Login: React.FC = () => {
  /*
  On startup, set:
    - Email = ''
    - Password = ''
    - Error = ''
    - Loading = false
  */
  const [email, setEmail] = useState(''); 
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate(); // Use site navigation

  useEffect(() => {
    // If a session token exists on load, redirect to the home page 
    if (sessionStorage.getItem('token')) {
      navigate('/home');
    }
  }, [navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    // Handler for the form submission
    e.preventDefault(); // Prevents browser refresh on submit
    setError('');
    setLoading(true); // Activate loading animation
    try {
      // Attempt Firebase login
      const userCredential = await signInWithEmailAndPassword(auth, email, password);
      const firebaseToken = await userCredential.user.getIdToken();

      // Delay by 2 seconds to allow firebase token to process
      await new Promise(resolve => setTimeout(resolve, 2000));

      // Get internal JWT token from backend
      const resp = await fetch('http://localhost:8080/auth/login', {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${firebaseToken}`
        }
      });

      if (!resp.ok) {
        switch (resp.status) {
          case 401:
            throw new Error('Missing Firebase token. Please log in again.');
          case 402:
            throw new Error('Failed to decode Firebase token. Try logging in again.');
          case 429:
            throw new Error('Too many login attempts. Please wait and try again later.');
          default:
            throw new Error(`Backend login failed with status ${resp.status}`);
        }
      }
      const data = await resp.json();
      // Set session token and navigate to home screen on success
      sessionStorage.setItem('token', data.token); 
      navigate('/home');
    } catch (err: any) {
      // Catch login errors and fidplay them in loginError field
      console.error('Login failed:', err);
      setError('Login failed. Please try again.');
    } finally {
      setLoading(false); // Turn off loading animation regardless of login attempt outcome
    }
  };

  return (
    <form id="loginForm" onSubmit={handleSubmit}>
      <input
        type="email"
        id="email"
        placeholder="Email"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        required
      />
      <input
        type="password"
        id="password"
        placeholder="Password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        required
      />
      <button type="submit" disabled={loading} className={loading ? 'loading' : ''}>
        {loading ? 'Logging in...' : 'Login'}
      </button>
      {error && <div id="loginError">{error}</div>}
      <Link to="/signup" className="signup-link">
        Don't have an account? Sign up
      </Link>
    </form>
  );
};

export default Login;
