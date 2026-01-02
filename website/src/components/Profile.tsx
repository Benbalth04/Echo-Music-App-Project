import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getUserName } from '../scripts/sessionUtils';
import { getSpotifyStatus, revokeSpotifyAccess } from '../scripts/spotifyUtils';
import '../styles/profile-page.css';

const Profile: React.FC = () => {
  const [username, setUsername] = useState<string>('');
  const [spotifyConnected, setSpotifyConnected] = useState<boolean>(false);
  const [showSpotifyPopup, setShowSpotifyPopup] = useState(false);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    const loadProfilePage = async () => {
      const sessionToken = sessionStorage.getItem('token');
      
      if (!sessionToken) {
        // If not logged in, clear session storage and redirect to homepage
        sessionStorage.clear();
        navigate('/home');
        return;
      }

      try {
        // Get username and spotify status from backend
        const displayName = await getUserName(sessionToken);
        const connected = await getSpotifyStatus(sessionToken);
        
        setUsername(displayName); 
        setSpotifyConnected(connected);
      } catch (error) {
        console.error('Error loading profile page:', error);
      } finally {
        setLoading(false);
      }
    };

    loadProfilePage();
  }, [navigate]);

  const handleSignOut = async () => {
    sessionStorage.clear();
    navigate('/home');
  };

  const handleSpotifyRevoke = async () => {
    const sessionToken = sessionStorage.getItem('token');
    if (!sessionToken) return; // Action only for authorised users

    const confirmed = window.confirm('Are you sure you want to revoke your Spotify connection?');
    if (!confirmed) return;

    try {
      const success = await revokeSpotifyAccess(sessionToken); // Remove Spotify credentials from backend
      if (success) {
        alert('Spotify connection revoked successfully.');
        window.location.reload();
      } else {
        alert('Failed to revoke Spotify connection.');
      }
    } catch (error) {
      console.error('Error revoking Spotify access:', error);
    }
  };

  const handleSpotifyPopupConnect = async () => {
    const sessionToken = sessionStorage.getItem('token');
    if (!sessionToken) return;

    try {
      // Trigger oauth redirect
      const oathTriggerResp = await fetch(`http://localhost:8080/auth/spotify/connect`, {
        headers: { 'Authorization': `Bearer ${sessionToken}` },
      });
      if (!oathTriggerResp.ok) throw new Error('Failed to trigger Spotify OAuth flow');
      const oathTriggerData = await oathTriggerResp.json();
      window.location.href = oathTriggerData.url._headers.location;
    } catch (error) {
      console.error('Spotify connection failed:', error);
    }
  };

  const handleSkipSpotify = () => {
    setShowSpotifyPopup(false);
  };

  if (loading) {
    return <div>Loading...</div>;
  }

  return (
    <>
      <div id="profileContainer">
        <div id="userIcon">{username.charAt(0).toUpperCase()}</div>
        <h2 id="displayName">{username}</h2>

        <div id="spotifySection">
          <img 
            id="spotifyLogo" 
            src="./spotifyLogo.png" 
            alt="Spotify Logo" 
            style={{ display: spotifyConnected ? 'block' : 'none' }}
          />
          <p id="spotifyStatus">
            {spotifyConnected 
              ? 'You are connected to Spotify!' 
              : 'Spotify is not connected.'
            }
          </p>
          <button 
            id="spotifyButton"
            className={spotifyConnected ? 'revoke' : ''}
            onClick={spotifyConnected ? handleSpotifyRevoke : () => setShowSpotifyPopup(true)}
          >
            {spotifyConnected ? 'Revoke Connection' : 'Connect to Spotify'}
          </button>
        </div>
        
        <button id="homeButton" onClick={() => navigate('/home')}>
          Return Home
        </button>
        <button id="signOutButton" onClick={handleSignOut}>
          Sign Out
        </button>
      </div>

      {showSpotifyPopup && (
        <div id="spotifyPopup" className="popup">
          <div className="popup-content">
            <p>Echo connects with Spotify so you can search and vote for songs. We need your permission to link your Spotify account.</p>
            <p>We value your privacy and follow strict security standards. Plus you can disconnect at any time.</p>
            <p>Would you like to connect your Spotify account?</p>
            <div className="popup-buttons">
              <button id="goSpotify" onClick={handleSpotifyPopupConnect}>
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

export default Profile;
