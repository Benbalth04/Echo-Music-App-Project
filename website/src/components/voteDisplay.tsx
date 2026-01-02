import React from 'react';
import { Prompt } from '../scripts/sessionUtils';

interface VoteDisplayProps {
  currentPrompt: Prompt;
  countdown: string;
  countdownLabel: string;
  userVote?: { voted: boolean; song?: string; artist?: string };
  isSignedIn: boolean;
  onVoteClick: () => void;
}

const VoteDisplay: React.FC<VoteDisplayProps> = ({
  currentPrompt,
  countdown,
  countdownLabel,
  userVote,
  isSignedIn,
  onVoteClick,
}) => {
  return (
    <div className="prompt-card">
        <h2 className="prompt-question">{currentPrompt.title}</h2>

        <div className="countdown">
        <p className="countdown-time">{countdown}</p>
        <p className="countdown-label">{countdownLabel}</p>
        </div>

        {isSignedIn && userVote?.voted && (
        <div className="current-vote" id="currentVote">
            <span className="label">Current Vote:</span><br />
            <span className="data">{userVote.song}, {userVote.artist}</span>
        </div>
        )}

        {!isSignedIn ? (
            <button className="vote-btn" onClick={onVoteClick}>Login to Vote</button>
            ) : (
            <button className="vote-btn" onClick={onVoteClick}>
                {userVote?.voted ? "Update Your Vote" : "Vote Now"}
            </button>
        )}
        </div>
  );
};

export default VoteDisplay;
