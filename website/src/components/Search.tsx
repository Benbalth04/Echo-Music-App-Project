import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getCurrentPrompt, getUserHasVoted, Prompt } from '../scripts/sessionUtils';
import { getSpotifyStatus } from '../scripts/spotifyUtils';
import '../styles/search-page.css';
import useBroadcastSocket from '../hooks/useBroadcastSocket';

interface UserVote {
  voted: boolean;
  song?: string;
  artist?: string;
}

interface Song {
  name: string;
  id: string;
  artist: string;
  album: string;
  spotify_uri: string;
}

const Search: React.FC = () => {
  const [query, setQuery] = useState('');
  const [searchResults, setSearchResults] = useState<Song[]>([]);
  const [currentPrompt, setCurrentPrompt] = useState<Prompt | null>(null);
  const [userVote, setUserVote] = useState<UserVote | null>(null);
  const [spotifyReady, setSpotifyReady] = useState(false);
  const [loading, setLoading] = useState(true);
  const [searchLoading, setSearchLoading] = useState(false);
  const navigate = useNavigate();
  const [hasSearched, setHasSearched] = useState(false);

  useEffect(() => {
    const loadSearchPage = async () => {
      const sessionToken = sessionStorage.getItem('token');
      
      if (!sessionToken) {
        sessionStorage.clear();
        navigate('/home');
        return;
      }

      try {
        const prompt = await getCurrentPrompt();
        const vote = await getUserHasVoted(sessionToken);
        const spotifyStatus = await getSpotifyStatus(sessionToken);
        
        setCurrentPrompt(prompt);
        setUserVote(vote);
        setSpotifyReady(spotifyStatus);
      } catch (error) {
        console.error('Error loading search page:', error);
      } finally {
        setLoading(false);
      }
    };

    loadSearchPage();
  }, [navigate]);

  // ---------------- Websocket Handler ----------------
  useBroadcastSocket((message) => {
    if (message.type === 'prompt_transition') {
      navigate('/home');
    }
  });

  const searchSong = async (searchQuery: string): Promise<Song[]> => {
    // Returns a list of songs or []
    const sessionToken = sessionStorage.getItem('token');
    if (!sessionToken) return [];

    try {
      const resp = await fetch('http://localhost:8080/search/song', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${sessionToken}`
        },
        body: JSON.stringify({ query: encodeURIComponent(searchQuery) })
      });

      if (!resp.ok) return [];

      const data = await resp.json();
      return data.results || [];
    } catch (error) {
      console.error('Search failed:', error);
      return [];
    }
  }

  const voteSong = async (song: Song): Promise<boolean> => {
    const sessionToken = sessionStorage.getItem('token');
    if (!sessionToken || !currentPrompt) return false;

    try {
      // Construct backend request
      const resp = await fetch('http://localhost:8080/vote/postVote', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${sessionToken}`
        },
        body: JSON.stringify({
          prompt_id: currentPrompt.prompt_id,
          song_name: song.name,
          song_id: song.id,
          song_artist: song.artist,
          song_album: song.album,
          song_spotify_uri: song.spotify_uri
        })
      });
      return resp.status === 200;
    } catch (error) {
      console.error('Vote failed:', error);
      return false;
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;

    setSearchLoading(true);
    setHasSearched(false); 

    try {
      const results = await searchSong(query);
      setSearchResults(results);
      setHasSearched(true);
    } catch (error) {
      console.error('Search failed:', error);
      setSearchResults([]);
      setHasSearched(true);
    } finally {
      setSearchLoading(false);
    }
  };

  const handleVote = async (song: Song) => {
    const success = await voteSong(song);
    alert(success ? 'Vote submitted!' : 'Failed to submit vote.');
    window.location.reload();
  };

  const handleSetupSpotify = () => {
    navigate('/profile');
  };

  if (loading) {
    return <div>Loading...</div>;
  }

  return (
    <div id="searchContainer">
      <button id="goHomeButton" onClick={() => navigate('/home')}>
        ← Home
      </button>
    
      <section id="promptSection">
        <h2 id="promptTitle">
          {currentPrompt ? currentPrompt.title : 'Loading current prompt...'}
        </h2>
        <p id="currentVote">
          {userVote?.voted && userVote.song && userVote.artist
            ? `Current Vote: ${userVote.song}, ${userVote.artist}`
            : "You haven't voted yet"
          }
        </p>
      </section>

      <section id="searchSection" style={{ filter: !spotifyReady ? 'blur(5px)' : 'none' }}>
        <div id="searchBar">
          <form onSubmit={handleSearch}>
            <input
              type="text"
              id="songQuery"
              placeholder="Search for a song..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <button 
              type="submit" 
              id="searchButton"
              disabled={searchLoading}
              className={searchLoading ? 'loading' : ''}
            >
              {searchLoading ? 'Searching...' : 'Search'}
            </button>
          </form>
        </div>

        <div id="searchResults">
          {!searchLoading && hasSearched && searchResults.length === 0 ? (
            <p>No results found for "{query}".</p>
          ) : (
            searchResults.map((song, index) => (
              <div key={index} className="songRow">
                <div className="songInfo">
                  <span className="songName">{song.name}</span>
                  <span className="songArtist">{song.artist}</span>
                </div>
                <button
                  className="voteButton"
                  onClick={() => handleVote(song)}
                >
                  {userVote?.voted ? 'Change vote' : 'Vote for this song'}
                </button>
              </div>
            ))
          )}
        </div>
      </section>

      {!spotifyReady && (
        <div className="spotify-overlay">
          <p>Spotify connection required to search and vote</p>
          <button id="setupSpotifyButton" onClick={handleSetupSpotify}>
            Setup Spotify Connection
          </button>
        </div>
      )}
    </div>
  );
};

export default Search;
