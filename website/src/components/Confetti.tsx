import React, { useState, useEffect } from "react";
import Confetti from "react-confetti";

interface FullScreenConfettiProps {
  show: boolean;
}

const FullScreenConfetti: React.FC<FullScreenConfettiProps> = ({ show }) => {
  // Store the current window dimmensions 
  const [dimensions, setDimensions] = useState({ width: window.innerWidth, height: window.innerHeight });

  useEffect(() => {
    /*
      Handles for window resizes by creating an event listener for window resizes
      If a window resize occurs, the dimmensions of the confetti animation are updated
    */
    const handleResize = () => setDimensions({ width: window.innerWidth, height: window.innerHeight });
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  // The animation is not rendered if show = false
  if (!show) return null;

  // Return the animation element
  return <Confetti width={dimensions.width} height={dimensions.height} />;
};

export default FullScreenConfetti;
