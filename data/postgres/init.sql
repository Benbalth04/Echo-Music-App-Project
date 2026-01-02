CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY, -- Firebase UID
    email TEXT UNIQUE NOT NULL,
    display_name TEXT,
    spotify_user_id TEXT, -- Spotify account id
    spotify_access_token TEXT,
    spotify_refresh_token TEXT,
    spotify_token_expires TIMESTAMP,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ   
);

INSERT INTO users (
    user_id, email, display_name, spotify_user_id,
    spotify_access_token, spotify_refresh_token,
    spotify_token_expires
) VALUES (
    'AH09uzAAiGbm3arXLzUZpEamucv2',
    'test@gmail.com',
    'Test Account 1',
    'ben_balthes',
    'BQAfL8nowhWoFGX-YbitA2NMATwmhQ_tdQHrJUQAunBQt3dR_p9ZWmRhtjQuyiE25fcl1xOftVAsL2lrSRGLaoQu9iPRV50axPDfEieuvfw-9Vs0rDGesWoeaO1yvmAq9nU45_NfHp7Zaf4i1GvZkWHspf_-h5VtaMTz5j1M6yD-8kTrwCyMQJDmoR4sgiNdynSVxuNsyYcyW51kO7wVaAUsrRNg7RzjTovZWOY3ARAGGsvbDlwyUusYvwGXOKT2jErzwpzGz6tqeGtBXc6xxm0stERESY_vsIFbg32j_Q',
    'AQDsUEcS0JGKqT9r-M2POeYXl6qFW_F8j2OL1_1pAXqjCa4mxlcxJvAcRTJE7dDL_Mp6m98sepXBTgg-JeE8B1RvAAGSHmmOHtpL9uIS6DlXW1QNEg3kFBCYRx_dnG6E44o',
    '2025-10-10 04:13:41.797886'
);

INSERT INTO users (user_id, email, display_name)
VALUES
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 'test2@gmail.com', 'Test Account 2'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 'test3@gmail.com', 'Test Account 3'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 'test4@gmail.com', 'Test Account 4');


CREATE TABLE IF NOT EXISTS prompts (
    prompt_id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT FALSE, 
    expired BOOLEAN NOT NULL DEFAULT FALSE,
    vote_start_time TIMESTAMPTZ,
    vote_end_time TIMESTAMPTZ,
    vote_minutes INTEGER NOT NULL DEFAULT 2, 
    results_start_time TIMESTAMPTZ,
    results_end_time TIMESTAMPTZ,
    results_minutes INTEGER NOT NULL DEFAULT 2,
    current_state TEXT NOT NULL DEFAULT 'unactivated' CHECK (current_state IN ('unactivated', 'vote', 'results', 'expired')),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ
);

WITH prompt_list AS (
    SELECT *
    FROM (VALUES
        ('What is a song that reminds you of your childhood?'),
        ('What is a song that always makes you dance?'),
        ('What is a song you play when feeling sad?'),
        ('What is a song that reminds you of summer?'),
        ('What is a song that motivates you to work out?'),
        ('What is a song you associate with love?'),
        ('What is a song from your teenage years?'),
        ('What is a song that reminds you of a friend?'),
        ('What is a song you listen to on road trips?'),
        ('What is a song that cheers you up instantly?')
    ) AS t(title)
)
INSERT INTO prompts (title, active, expired)
SELECT title, FALSE AS active, FALSE AS expired
FROM prompt_list;

/* 
Song ids 
    - Hello, Adele = "1Yk0cQdMLx5RzzFTYwmuld"
    - Rolling in the Deep, Adele = "4OSBTYWVwsQhGLF9NHvIbR"
    - Bohemium Rhapsody, Queen = "3z8h0TU7ReDPLIbEnYhWZb"
    - Somebody to Love, Queen = "5txoZyuAmtCfmDjUCEphWm"
    - Passionfruit, Drake = "5mCPDVBb16L4XQwDdbRUpz"
    - Nice for What, Drake = "3CA9pLiwRIGtUBiMjbZmRw"
*/
CREATE TABLE IF NOT EXISTS songs (
    song_id TEXT PRIMARY KEY, 
    title TEXT NOT NULL,
    artist TEXT NOT NULL,
    album TEXT,
    spotify_uri TEXT,
    added_at TIMESTAMPTZ DEFAULT NOW()
);
INSERT INTO songs (song_id, title, artist, album, spotify_uri)
VALUES
('1Yk0cQdMLx5RzzFTYwmuld', 'Hello', 'Adele', '25', 'spotify:track:1Yk0cQdMLx5RzzFTYwmuld'),
('4OSBTYWVwsQhGLF9NHvIbR', 'Rolling in the Deep', 'Adele', '21', 'spotify:track:4OSBTYWVwsQhGLF9NHvIbR'),
('3z8h0TU7ReDPLIbEnYhWZb', 'Bohemian Rhapsody', 'Queen', 'A Night at the Opera', 'spotify:track:3z8h0TU7ReDPLIbEnYhWZb'),
('5txoZyuAmtCfmDjUCEphWm', 'Somebody to Love', 'Queen', 'A Day at the Races', 'spotify:track:5txoZyuAmtCfmDjUCEphWm'),
('5mCPDVBb16L4XQwDdbRUpz', 'Passionfruit', 'Drake', 'More Life', 'spotify:track:5mCPDVBb16L4XQwDdbRUpz'),
('3CA9pLiwRIGtUBiMjbZmRw', 'Nice for What', 'Drake', 'Scorpion', 'spotify:track:3CA9pLiwRIGtUBiMjbZmRw');

CREATE TABLE IF NOT EXISTS votes (
    vote_id SERIAL PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    prompt_id INT NOT NULL REFERENCES prompts(prompt_id) ON DELETE CASCADE,
    song_id TEXT NOT NULL REFERENCES songs(song_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (user_id, prompt_id)  -- A user can only vote once per prompt
);
INSERT INTO VOTES (user_id, prompt_id, song_id) VALUES 
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 1,'1Yk0cQdMLx5RzzFTYwmuld'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 1,'4OSBTYWVwsQhGLF9NHvIbR'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 1,'3z8h0TU7ReDPLIbEnYhWZb'),
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 2,'3z8h0TU7ReDPLIbEnYhWZb'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 2,'5txoZyuAmtCfmDjUCEphWm'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 2,'5mCPDVBb16L4XQwDdbRUpz'),
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 3,'5mCPDVBb16L4XQwDdbRUpz'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 3,'3CA9pLiwRIGtUBiMjbZmRw'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 3,'1Yk0cQdMLx5RzzFTYwmuld'),
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 4,'4OSBTYWVwsQhGLF9NHvIbR'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 4,'1Yk0cQdMLx5RzzFTYwmuld'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 4,'5txoZyuAmtCfmDjUCEphWm'),
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 5,'3z8h0TU7ReDPLIbEnYhWZb'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 5,'5txoZyuAmtCfmDjUCEphWm'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 5,'3CA9pLiwRIGtUBiMjbZmRw'),
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 6,'5mCPDVBb16L4XQwDdbRUpz'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 6,'3CA9pLiwRIGtUBiMjbZmRw'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 6,'3z8h0TU7ReDPLIbEnYhWZb'),
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 7,'1Yk0cQdMLx5RzzFTYwmuld'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 7,'4OSBTYWVwsQhGLF9NHvIbR'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 7,'5txoZyuAmtCfmDjUCEphWm'),
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 8,'3z8h0TU7ReDPLIbEnYhWZb'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 8,'5txoZyuAmtCfmDjUCEphWm'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 8,'5mCPDVBb16L4XQwDdbRUpz'),
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 9,'3CA9pLiwRIGtUBiMjbZmRw'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 9,'5mCPDVBb16L4XQwDdbRUpz'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 9,'1Yk0cQdMLx5RzzFTYwmuld'),
('WoP10nyTSbY8kBfq5zbVR9K48NH3', 10,'3z8h0TU7ReDPLIbEnYhWZb'),
('DhhR9MwwoiXdeUqGpZSUGhCc2Kx1', 10,'5txoZyuAmtCfmDjUCEphWm'),
('6gZwQ7KzOWMEpIqRRbd63U9UQhl2', 10,'3CA9pLiwRIGtUBiMjbZmRw');


CREATE TABLE IF NOT EXISTS leaderboards (
    prompt_id INT NOT NULL REFERENCES prompts(prompt_id) ON DELETE CASCADE,
    song_id TEXT NOT NULL REFERENCES songs(song_id) ON DELETE CASCADE,
    votes_count INT DEFAULT 0,
    rank INT,
    generated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (prompt_id, song_id)
);
