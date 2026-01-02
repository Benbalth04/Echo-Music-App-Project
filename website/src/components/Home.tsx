import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import VoteDisplay from './voteDisplay';
import ResultsDisplay from './resultsDisplay';
import { getUserName, getCurrentPrompt, getUserHasVoted, getLeaderboard, Prompt, LeaderboardEntry} from '../scripts/sessionUtils';
import useBroadcastSocket from '../hooks/useBroadcastSocket';
import '../styles/home-page.css';
import FullScreenConfetti from './Confetti';

interface UserVote {
  voted: boolean;
  song?: string;
  artist?: string;
}

const Home: React.FC = () => {
  const [username, setUsername] = useState('');
  const [currentPrompt, setCurrentPrompt] = useState<Prompt | null>(null);
  const [userVote, setUserVote] = useState<UserVote | null>(null);
  const [countdown, setCountdown] = useState('00:00:00');
  const [countdownLabel, setCountdownLabel] = useState('Left to Vote');
  const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[] | null>(null);
  const [showAnimation, setShowAnimation] = useState(false);
  const [loading, setLoading] = useState(true);

  const navigate = useNavigate();
  const sessionToken = sessionStorage.getItem('token');
  const isSignedIn = !!sessionToken;
  const countdownInterval = useRef<number | null>(null);

  const formatTime = (ms: number) => {
    // Helper function for formatting the countdown time
    const totalSeconds = Math.max(Math.floor(ms / 1000), 0);
    const hours = Math.floor(totalSeconds / 3600).toString().padStart(2, '0');
    const minutes = Math.floor((totalSeconds % 3600) / 60).toString().padStart(2, '0');
    const seconds = (totalSeconds % 60).toString().padStart(2, '0');
    return `${hours}:${minutes}:${seconds}`;
  };

  const updateCountdown = () => {
    if (!currentPrompt) return;
    const now = new Date().getTime();
    const endTime = new Date(currentPrompt.vote_end_time).getTime();
    const diff = endTime - now;

    if (diff <= 0) {
      setCountdown('00:00:00');
      setCountdownLabel('Voting Closed');
      setShowAnimation(true);
      clearInterval(countdownInterval.current!);
      return;
    }
    setCountdown(formatTime(diff));
  };

  useEffect(() => {
    if (currentPrompt?.current_state === 'vote') {
      countdownInterval.current = setInterval(updateCountdown, 1000);
      return () => clearInterval(countdownInterval.current!);
    }
  }, [currentPrompt]);

  useEffect(() => {
    const loadHomePage = async () => {
      try {
        const prompt = await getCurrentPrompt();
        setCurrentPrompt(prompt);

        if (sessionToken) {
          const name = await getUserName(sessionToken);
          const vote = await getUserHasVoted(sessionToken);
          setUsername(name);
          setUserVote(vote);
        }

        // If results mode get the leaderboard immediately from the backend
        if (prompt.current_state === 'results' && sessionToken) {
          const leaderboardData = await getLeaderboard(sessionToken);
          setLeaderboard(leaderboardData);
          setShowAnimation(true);
          setTimeout(() => setShowAnimation(false), 10000);
        }
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    };
    loadHomePage();
  }, []);

  // ---------------- Websocket Handler ----------------
  useBroadcastSocket(async (message) => {
    // Refresh page when a broadcast is received
    if (message.type !== 'prompt_transition') return;
    window.location.reload();
  });

  const handleVoteClick = () => {
    if (!isSignedIn) return navigate('/login');
    navigate('/search');
  };

  const handleProfileClick = () => navigate('/profile');

  if (loading) return <div>Loading...</div>;

  return (
    <div className="container">
      <FullScreenConfetti show={showAnimation} />
      <div className="logo"></div>
      <p className="subtitle" id="subtitle">
        {isSignedIn ? `Hello ${username}` : ''}<br />
        Today's Prompt Is...
      </p>

      {currentPrompt?.current_state === 'vote' && currentPrompt && (
        <VoteDisplay
          currentPrompt={currentPrompt}
          countdown={countdown}
          countdownLabel={countdownLabel}
          userVote={userVote || undefined}
          isSignedIn={isSignedIn}
          onVoteClick={handleVoteClick}
        />
      )}

      {currentPrompt?.current_state === 'results' && currentPrompt && (
        <ResultsDisplay
          currentPrompt={currentPrompt}
          leaderboard={leaderboard}
          showAnimation={showAnimation}
          onLoginClick={handleVoteClick}
        />
      )}
      <footer>
        {isSignedIn && (
          <>
            <div className="profile-circle" onClick={handleProfileClick}>
              {username.charAt(0).toUpperCase()}
            </div>
            <p className="profile-text" onClick={handleProfileClick}>Profile</p>
          </>
        )}
      </footer>
    </div>
  );
};

export default Home;
