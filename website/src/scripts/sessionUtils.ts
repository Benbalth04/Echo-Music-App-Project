export interface Prompt {
  prompt_id: number;
  title: string;
  active: boolean;
  expired: boolean;
  vote_start_time: string; 
  vote_end_time: string;
  results_start_time: string;
  current_state: 'unactivated' | 'vote' | 'results' | 'expired';
  created_at: string;
  updated_at: string;
}

interface UserVote {
    voted: boolean;
    song?: string;
    artist?: string;
}

interface LeaderboardEntry {
  artist: string;
  votes: number;
}


async function getUserName(sessionToken: string): Promise<string> {
    try {
        const resp = await fetch("http://localhost:8080/auth/userDetails", {
            headers: { "Authorization": `Bearer ${sessionToken}` }
        });

        if (resp.status === 401) {
            throw new Error("Authentication error");
        } else if (resp.status === 404) {
            throw new Error("User not found");
        } else if (resp.status === 429) {
            throw new Error("Rate limited");
        } else if (resp.status === 500) {
            throw new Error("Database error");
        } else if (resp.status === 200) {
            const data = await resp.json(); 
            const user_display_name = data.user?.display_name;
            if (user_display_name) {
                return user_display_name;
            } else {
                throw new Error("User details not received");
            }
        } else {
            throw new Error(`Unexpected status code: ${resp.status}`);
        }

    } catch (err) {
        // Re-throw errors (can handle errors here)
        if (err instanceof Error) {
            throw err;
        }
        throw new Error("Unknown error occurred");
    }
}

async function getCurrentPrompt(): Promise<Prompt> {
    try {
        const resp = await fetch("http://localhost:8080/prompt/current");

        if (resp.status === 401) {
            throw new Error("Authentication error");
        } else if (resp.status === 404) {
            throw new Error("Current prompt not found");
        } else if (resp.status === 429) {
            throw new Error("Rate limited");
        } else if (resp.status === 500) {
            throw new Error("Database error");
        } else if (resp.status === 200) {
            const data = await resp.json(); 
             if (!data.prompt) {
                throw new Error("Prompt data missing from response");
            }
            const prompt: Prompt = data.prompt
            return prompt;
        } else {
            throw new Error(`Unexpected status code: ${resp.status}`);
        }
    } catch (err) {
        // Re-throw errors (can handle errors here)
        if (err instanceof Error) {
            throw err;
        }
        throw new Error("Unknown error occurred");
    }
}

async function getUserHasVoted(sessionToken: string): Promise<UserVote> {
    try {
        const resp = await fetch("http://localhost:8080/vote/userHasVoted", {
            headers: { "Authorization": `Bearer ${sessionToken}` }
        });

        if (resp.status === 401) {
            throw new Error("Authentication error");
        } else if (resp.status === 500) {
            throw new Error("Database error");
        } else if (resp.status === 200) {
            const data = await resp.json(); 

            // Validate that voted property exists
            if (typeof data.voted !== "boolean") {
                throw new Error("Vote status data missing from response");
            }
            return data as UserVote;
        } else {
            throw new Error(`Unexpected status code: ${resp.status}`);
        }
    } catch (err) {
        if (err instanceof Error) {
            throw err;
        }
        throw new Error("Unknown error occurred");
    }
}

async function getLeaderboard(sessionToken: string): Promise<LeaderboardEntry[]> {
    try {
        const resp = await fetch("http://localhost:8080/leaderboard/current/artists", {
            headers: { "Authorization": `Bearer ${sessionToken}` }
        });

        if (resp.status === 401) {
            throw new Error("Authentication error");
        } else if (resp.status === 500) {
            throw new Error("Database error");
        } else if (resp.status === 200) {
            const data = await resp.json(); 
            if (!data.leaderboard) throw new Error("Leaderboard missing in response");
            const leaderboard: LeaderboardEntry[] = data.leaderboard
            return leaderboard
            
        } else {
            throw new Error(`Unexpected status code: ${resp.status}`);
        }
    } catch (err) {
        if (err instanceof Error) {
            throw err;
        }
        throw new Error("Unknown error occurred");
    }
}

export {getUserName, getCurrentPrompt, getUserHasVoted, getLeaderboard, LeaderboardEntry}