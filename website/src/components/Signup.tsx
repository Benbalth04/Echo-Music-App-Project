import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { createUserWithEmailAndPassword, getIdToken } from 'firebase/auth';
import { auth } from '../scripts/firebase-config';
import '../styles/signup-page.css';

const Signup: React.FC = () => {
  /*
  On startup, set:
    - Email = ''
    - Password = ''
    - displaName = ''
    - Error = ''
    - Loading = false
    - showSpotifyPopup = false 
    - sessionToken = null
  */
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [showSpotifyPopup, setShowSpotifyPopup] = useState(false);
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    // Redirect to homepage if already logged in (e.g. session token exists)
    if (sessionStorage.getItem('token')) {
      navigate('/home');
    }
  }, [navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      // Register user with Firebase
      const userCredential = await createUserWithEmailAndPassword(auth, email, password);
      const user = userCredential.user;
      const firebaseToken = await getIdToken(user, true);

      // Delay by 2 seconds to allow firebase token to process
      await new Promise(resolve => setTimeout(resolve, 2000));

      // Send signup request to backend
      const resp = await fetch('http://localhost:8080/auth/signup', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${firebaseToken}`,
        },
        body: JSON.stringify({ display_name: displayName }),
      });

      if (resp.status === 200) {
        const data = await resp.json();
        // Store internal session token in session storage 
        sessionStorage.setItem('token', data.token);
        setSessionToken(data.token);
        // Activate spotify popup
        setShowSpotifyPopup(true);
      } else if (resp.status === 401) {
        throw new Error('A user with this display name already exists.');
      } else if (resp.status === 402) {
        throw new Error('Invalid Firebase token. Please re-login.');
      } else if (resp.status === 429) {
        throw new Error('Too many attempts. Please wait and try again.');
      } else if (resp.status === 500) {
        throw new Error('Server error. Please try again later.');
      } else {
        throw new Error(`Unexpected error: ${resp.status}`);
      }
    } catch (err: any) {
      console.error('Signup failed:', err);

      let message = 'Signup failed. Please try again.';
      if (err.code) {
        // Common firebase-related error messages
        switch (err.code) {
          case 'auth/email-already-in-use':
            message = 'This email is already registered.';
            break;
          case 'auth/invalid-email':
            message = 'Invalid email format.';
            break;
          case 'auth/weak-password':
            message = 'Password must be at least 6 characters.';
            break;
          case 'auth/network-request-failed':
            message = 'Network error. Please check your connection.';
            break;
        }
      } else if (err.message) {
        message = err.message;
      }
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  const handleSpotifyConnect = async () => {
    // Handles for confirmation of Spotify oauth flow commencement
    if (!sessionToken) return;
    
    try {
      // Get redirec URL from backend 
      const oathTriggerResp = await fetch(`http://localhost:8080/auth/spotify/connect`, {
        headers: { 'Authorization': `Bearer ${sessionToken}` },
      });
      if (!oathTriggerResp.ok) throw new Error('Failed to trigger Spotify OAuth flow');
      const oathTriggerData = await oathTriggerResp.json();
      setShowSpotifyPopup(false);
      window.location.href = oathTriggerData.url._headers.location; // Redirect to spotify oauth page
    } catch (error) {
      console.error('Spotify connection failed:', error);
    }
  };

  const handleSkipSpotify = () => {
    // Handles for rejection of Spotify oath flow, will just refirect to home page 
    setShowSpotifyPopup(false);
    navigate('/home');
  };

  return (
    <>
      <form id="signupForm" onSubmit={handleSubmit}>
        <input
          type="email"
          id="email"
          placeholder="Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <input
          type="text"
          id="display_name"
          placeholder="Display Name"
          value={displayName}
          onChange={(e) => setDisplayName(e.target.value)}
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
          {loading ? 'Signing up...' : 'Signup'}
        </button>
        {error && <div id="signupError">{error}</div>}
        <Link to="/login" className="login-link">
          Already have an account? Sign In
        </Link>
      </form>

      {showSpotifyPopup && (
        <div id="spotifyPopup" className="popup">
          <div className="popup-content">
            <p>Echo connects with Spotify so you can search and vote for songs. We need your permission to link your Spotify account.</p>
            <p>We value your privacy and follow strict security standards. Plus you can disconnect at any time.</p>
            <p>Would you like to connect your Spotify account?</p>
            <div className="popup-buttons">
              <button id="goSpotify" onClick={handleSpotifyConnect}>
                Yes - Go to Spotify
              </button>
              <button id="skipSpotify" onClick={handleSkipSpotify}>
                No - I don't want to connect
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};

export default Signup;
