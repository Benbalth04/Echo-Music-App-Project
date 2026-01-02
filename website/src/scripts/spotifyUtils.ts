async function attemptSpotifyRefresh(sessionToken: string): Promise<boolean> {
    // Return true if successfully refreshed. False otherwise
    const resp = await fetch("http://localhost:8080/auth/spotify/refresh", {
        headers: { "Authorization": `Bearer ${sessionToken}` }
    });

    if (!resp.ok) throw new Error("Spotify refresh request failed");
    const data = await resp.json();
    return data.status === 200;
}

async function getSpotifyStatus(sessionToken: string): Promise<boolean> {
    // Returns true if spotify connection is setup, false otherwise
    try {
        const resp = await fetch("http://localhost:8080/auth/spotify/ready", {
            method: "GET",
            headers: {
            "Authorization": `Bearer ${sessionToken}`
            }
        });
        if (resp.status === 401) {
            throw new Error("Authentication error");
        } else if (resp.status === 429) {
            throw new Error("Database error");
        } else if (resp.status === 500) {
            throw new Error("Database error");
        } else if (resp.status === 200) {
            const data = await resp.json(); 
            if (data.ready) {
                return true;
            } else if (data.ready === false && data.needs_refresh === true) {
                return await attemptSpotifyRefresh(sessionToken);
            } else {
                return false;
            }
        } else {
            throw new Error(`Unexpected status code: ${resp.status}`);
        }
    } catch (err: any) {
        if (err instanceof Error) {
            throw err;
        }
        throw new Error("Unknown error occurred");
    }
}

async function revokeSpotifyAccess(sessionToken: string): Promise<boolean> {
    // Returns true if spotify access was revoked, false otherwise
     try {
        const resp = await fetch("http://localhost:8080/auth/spotify/revoke", {
            method: "POST",
            headers: {
            "Authorization": `Bearer ${sessionToken}`
            }
        });
        if (resp.status === 401) {
            throw new Error("Authentication error");
        } else if (resp.status === 429) {
            throw new Error("Database error");
        } else if (resp.status === 500) {
            throw new Error("Database error");
        } else if (resp.status === 200) {
            return true;
        } else {
            throw new Error(`Unexpected status code: ${resp.status}`);
        }
    } catch (err: any) {
        if (err instanceof Error) {
            throw err;
        }
        throw new Error("Unknown error occurred");
    }
}

async function setupSpotifyAccess(sessionToken: string): Promise<void> {
    // Returns true if the spotify access was sucessfully setup, false othewise 
    const resp = await fetch(`http://localhost:8080/auth/spotify/connect`, {
                    headers: { "Authorization": `Bearer ${sessionToken}` }
    });
    if (resp.status != 200) throw new Error("Failed to get Spotify auth URL");
    const data = await resp.json();
    window.location.href = data.url._headers.location;
}

export {getSpotifyStatus, revokeSpotifyAccess, setupSpotifyAccess}