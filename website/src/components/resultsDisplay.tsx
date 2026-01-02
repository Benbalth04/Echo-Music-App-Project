import React from 'react';
import Confetti from 'react-confetti';
import LeaderboardChart from './LeaderboardChart';
import { Prompt } from '../scripts/sessionUtils';
import { LeaderboardEntry } from "../scripts/sessionUtils";

interface ResultsDisplayProps {
  currentPrompt: Prompt;
  leaderboard: LeaderboardEntry[] | null;
  showAnimation?: boolean;
  onLoginClick: () => void; 
}

const ResultsDisplay: React.FC<ResultsDisplayProps> = ({
  currentPrompt,
  leaderboard,
  showAnimation = false,
  onLoginClick
}) => {  
  return (
    <div className="prompt-card">
      {showAnimation && <Confetti />}
      <h2 className="prompt-question">{currentPrompt.title}</h2>

      <div className="leaderboard-container">
        {leaderboard && leaderboard.length > 0 ? (
          <>
            <LeaderboardChart data={leaderboard} />
          </>
        ) : (
          <button className="vote-btn" onClick={onLoginClick}>
            Login to View Results
          </button>
        )}
      </div>
    </div>
  );
};

export default ResultsDisplay;
