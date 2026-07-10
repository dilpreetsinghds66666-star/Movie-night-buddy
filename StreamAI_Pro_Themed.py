import streamlit as st
import pandas as pd
import requests
import ast
import urllib.parse

# ------------------------------
# 1. PAGE SETUP & CSS (Premium UI)
# ------------------------------
st.set_page_config(page_title="🎬 AI Movie Recommender Pro", layout="wide", initial_sidebar_state="expanded")

if 'watchlist' not in st.session_state:
    st.session_state.watchlist = []

st.markdown("""
<style>
/* Cinematic StreamAI theme */
.stApp {
    background: radial-gradient(circle at top, #1b2233 0%, #0b0f17 42%, #05070b 100%);
    color: #f5f7fb;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #111827 0%, #080b12 100%);
    border-right: 1px solid rgba(255,255,255,.08);
}
[data-testid="stSidebar"] * { color: #f5f7fb; }

.block-container {
    max-width: 1450px;
    padding-top: 2rem;
    padding-bottom: 4rem;
}
h1, h2, h3 {
    letter-spacing: -0.02em;
}
.movie-card {
    background: linear-gradient(145deg, rgba(31,41,55,.96), rgba(13,18,28,.96));
    border: 1px solid rgba(255,255,255,.08);
    border-radius: 18px;
    padding: 12px;
    margin-bottom: 12px;
    box-shadow: 0 12px 35px rgba(0,0,0,.35);
    text-align: center;
    transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease;
}
.movie-card:hover {
    transform: translateY(-7px);
    border-color: rgba(229,9,20,.8);
    box-shadow: 0 18px 45px rgba(229,9,20,.18);
}
.poster-img {
    border-radius: 13px;
    width: 100%;
    height: 350px;
    object-fit: cover;
    box-shadow: 0 8px 24px rgba(0,0,0,.5);
}
.movie-title {
    font-size: 1.05rem;
    font-weight: 750;
    color: #fff;
    margin-top: 12px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.movie-meta {
    font-size: .84rem;
    color: #aeb8c8;
    margin: 6px 0 4px;
}
div[data-testid="stTextInput"] input,
div[data-baseweb="select"] > div {
    background-color: rgba(17,24,39,.92);
    border-color: rgba(255,255,255,.12);
    border-radius: 12px;
}
div[data-testid="stExpander"] {
    background: rgba(17,24,39,.62);
    border: 1px solid rgba(255,255,255,.08);
    border-radius: 16px;
}
.stButton > button {
    border-radius: 12px;
    font-weight: 700;
    transition: transform .2s ease, box-shadow .2s ease;
}
.stButton > button:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 22px rgba(229,9,20,.2);
}
div[data-testid="stAlert"] {
    border-radius: 14px;
}
</style>
""", unsafe_allow_html=True)

# ------------------------------
# 2. DATA LOADING & CLEANING
# ------------------------------
@st.cache_data
def load_movies():
    try:
        df = pd.read_csv("movies_metadata.csv", low_memory=False)
    except FileNotFoundError:
        st.error("movies_metadata.csv file not found. Keep it in the same folder as this Python file.")
        st.stop()

    cols = ['id', 'title', 'overview', 'genres', 'original_language', 'release_date', 'vote_average', 'vote_count', 'popularity']
    df = df[cols].copy()
    
    def parse_genres(genres_str):
        try:
            genre_list = ast.literal_eval(genres_str)
            return [g['name'] for g in genre_list] if isinstance(genre_list, list) else []
        except:
            return []
            
    df['genres_list'] = df['genres'].apply(parse_genres)
    df['year'] = pd.to_datetime(df['release_date'], errors='coerce').dt.year
    df = df.dropna(subset=['title', 'vote_count'])
    df = df[df['vote_count'] > 20] 
    df['vote_average'] = pd.to_numeric(df['vote_average'], errors='coerce').fillna(0)
    df['popularity'] = pd.to_numeric(df['popularity'], errors='coerce').fillna(0)
    
    return df

# ------------------------------
# 3. 100% STRICT POSTER FETCHER LOGIC (WITH LIVE PING CHECK)
# ------------------------------
@st.cache_data(show_spinner=False, ttl=3600)
def fetch_poster_url(movie_name):
    """Returns exact poster link ONLY if the image is actually alive on the server."""
    try:
        url = f"http://www.omdbapi.com/?s={urllib.parse.quote(movie_name)}&apikey=thewdb"
        response = requests.get(url, timeout=4)
        if response.status_code == 200:
            data = response.json()
            if data.get("Response") == "True":
                for search_result in data.get("Search", []):
                    poster = search_result.get("Poster")
                    if poster and poster != "N/A" and poster.startswith("http"):
                        # STRICT RULE: Check if the image link is ALIVE (Not 404 Dead Link)
                        try:
                            # Use HEAD request (faster than downloading the image) to verify it exists
                            img_check = requests.head(poster, timeout=2)
                            if img_check.status_code == 200:
                                return poster # Only return if server says OK (200)
                        except:
                            continue # If ping fails, check the next search result
    except:
        pass
    
    return None # Reject if no ALIVE poster is found

# ------------------------------
# 4. ADVANCED AI RECOMMENDATION ENGINE (STRICT MATCHING)
# ------------------------------
def recommend_movies(df, mood=None, interest=None, bollywood=None, weather=None, top_n=8, query=None):
    filtered = df.copy()
    ai_interests = []
    
    if query:
        query = query.lower()
        
        # 1. Multi-Industry Verification
        if any(word in query for word in ['bollywood', 'bollyword', 'hindi', 'indian']):
            bollywood = 'Bollywood'
        elif any(word in query for word in ['hollywood', 'hollyword', 'english', 'american']):
            bollywood = 'Hollywood'
            
        # 2. Multi-Genre Verification
        all_genres = set([g for g_list in df['genres_list'] for g in g_list])
        for g in all_genres:
            if g.lower() in query:
                ai_interests.append(g) 
                
        # 3. Mood Verification
        mood_keywords = {
            'happy': 'Happy', 'comedy': 'Happy', 'funny': 'Happy',
            'sad': 'Sad', 'emotional': 'Sad', 'cry': 'Sad',
            'action': 'Excited', 'thrill': 'Excited', 'excited': 'Excited',
            'scary': 'Scary', 'horror': 'Scary', 'ghost': 'Scary'
        }
        for k, v in mood_keywords.items():
            if k in query:
                mood = v
                
        # 4. Weather Verification
        if any(w in query for w in ['rain', 'rainy', 'monsoon']): weather = 'Rainy'
        elif any(w in query for w in ['sun', 'sunny', 'hot', 'summer']): weather = 'Sunny'
        elif any(w in query for w in ['cold', 'winter', 'snow', 'chill']): weather = 'Cold'

    # --- STRICT FILTERING RULES APPLY HERE ---
    
    # Industry Match
    if bollywood == 'Bollywood':
        filtered = filtered[filtered['original_language'] == 'hi']
    elif bollywood == 'Hollywood':
        filtered = filtered[filtered['original_language'] == 'en']
        
    # Genre Match
    if ai_interests:
        filtered = filtered[filtered['genres_list'].apply(lambda x: any(g in x for g in ai_interests))]
    elif interest and interest != "All":
        filtered = filtered[filtered['genres_list'].apply(lambda x: interest in x)]
        
    # Mood Match
    mood_map = {
        'Happy': ['Comedy', 'Adventure', 'Animation', 'Family'],
        'Sad': ['Drama', 'Romance'],
        'Excited': ['Action', 'Thriller', 'Science Fiction'],
        'Scary': ['Horror', 'Mystery']
    }
    if mood and mood in mood_map:
        filtered = filtered[filtered['genres_list'].apply(lambda x: any(g in x for g in mood_map[mood]))]

    # Weather Match
    weather_map = {
        'Rainy': ['Romance', 'Drama', 'Mystery'],
        'Sunny': ['Comedy', 'Adventure', 'Action'],
        'Cold': ['Thriller', 'Horror', 'Science Fiction']
    }
    if weather and weather in weather_map:
        filtered = filtered[filtered['genres_list'].apply(lambda x: any(g in x for g in weather_map[weather]))]

    if filtered.empty:
        return pd.DataFrame()

    filtered = filtered.sort_values(['vote_average', 'popularity'], ascending=[False, False])
    
    # --- 100% STRICT POSTER VERIFICATION LOGIC ---
    valid_movies = []
    
    # Scan through sorted movies dynamically until we find exactly top_n movies WITH alive posters
    for idx, row in filtered.iterrows():
        poster_url = fetch_poster_url(row['title'])
        if poster_url: 
            row['poster_url'] = poster_url 
            valid_movies.append(row)
            
        if len(valid_movies) == top_n:
            break
            
    return pd.DataFrame(valid_movies)

# ------------------------------
# 5. UI DISPLAY LOGIC
# ------------------------------
def add_to_watchlist(movie_dict):
    if not any(m['title'] == movie_dict['title'] for m in st.session_state.watchlist):
        st.session_state.watchlist.append(movie_dict)
        st.toast(f"✅ Added '{movie_dict['title']}' to Watchlist!")

def display_movie_grid(movies_df):
    cols = st.columns(4)
    for idx, (_, row) in enumerate(movies_df.iterrows()):
        with cols[idx % 4]:
            movie_title = row['title']
            year = int(row['year']) if pd.notnull(row['year']) else 'N/A'
            
            poster_url = row.get('poster_url', '') 
            target_redirect_ott_url = f"https://www.justwatch.com/in/search?q={urllib.parse.quote(movie_title)}"
            
            card_html_block = f"""
            <div class="movie-card">
                <a href="{target_redirect_ott_url}" target="_blank" title="Click to check OTT availability on JustWatch">
                    <img src="{poster_url}" alt="{movie_title}" class="poster-img">
                </a>
                <div class='movie-title'>{movie_title} ({year})</div>
                <div class='movie-meta'>⭐ {row['vote_average']:.1f}/10 | {', '.join(row['genres_list'][:2])}</div>
            </div>
            """
            st.markdown(card_html_block, unsafe_allow_html=True)
            
            with st.expander("ℹ️ Summary"):
                st.write(row['overview'] if row['overview'] else "No description available.")
                m_dict = {'title': movie_title, 'poster_url': poster_url, 'link': target_redirect_ott_url}
                st.button("➕ Watchlist", key=f"wl_{idx}_{movie_title}", on_click=add_to_watchlist, args=(m_dict,))

# ------------------------------
# 6. MAIN APP LOOP
# ------------------------------
def main():
    df = load_movies()
    
    st.sidebar.title("🎬 StreamAI Pro")
    menu = st.sidebar.radio("Navigation", ["🔍 Discover Movies", "📺 My Watchlist"])
    st.sidebar.markdown("---")

    if menu == "🔍 Discover Movies":
        st.markdown("<h1>🎥 StreamAI Movie Finder</h1><p style=\"color:#aeb8c8;font-size:1.05rem;\">Discover movies matched to your mood, genre, industry and weather.</p>", unsafe_allow_html=True)
        st.caption("Click on any movie poster to instantly see where it is streaming online via JustWatch!")
        
        # AI Smart Search Bar
        query = st.text_input("🤖 Smart AI Search", placeholder="e.g., 'I want a rainy hollywood horror or adventure movie'")
        
        with st.expander("🎛️ Advanced Filters", expanded=True):
            c1, c2, c3, c4 = st.columns(4)
            with c1: mood = st.selectbox("Mood / Vibes", [None, "Happy", "Sad", "Excited", "Scary"])
            with c2: bollywood = st.selectbox("Film Industry", [None, "Bollywood", "Hollywood"])
            with c3: 
                all_genres = sorted(list(set([g for g_list in df['genres_list'] for g in g_list])))
                interest = st.selectbox("Genre Category", ["All"] + all_genres)
            with c4: weather = st.selectbox("Weather Condition", [None, "Sunny", "Rainy", "Cold"])
            
            top_n = st.slider("Number of Recommendations", 4, 24, 8, step=4)

        if st.button("🚀 Find Recommendations", use_container_width=True, type="primary"):
            with st.spinner("Analyzing request and verifying HD posters (Strict Mode)..."):
                recs = recommend_movies(df, mood, interest, bollywood, weather, top_n, query)
                
                if recs.empty:
                    st.error("No valid movies found matching these EXACT conditions! (Make sure the genres/industries exist together).")
                else:
                    st.success(f"Found {len(recs)} amazing strictly matched movies for you!")
                    display_movie_grid(recs)

    elif menu == "📺 My Watchlist":
        st.title("📺 Your Saved Watchlist")
        if not st.session_state.watchlist:
            st.info("Your watchlist is empty! Go find some movies to add.")
        else:
            cols = st.columns(4)
            for idx, movie in enumerate(st.session_state.watchlist):
                with cols[idx % 4]:
                    st.markdown(f"""
                    <div class='movie-card'>
                        <a href="{movie['link']}" target="_blank">
                            <img src="{movie['poster_url']}" class="poster-img">
                        </a>
                        <div class='movie-title'>{movie['title']}</div>
                    </div>
                    """, unsafe_allow_html=True)
            
            st.write("---")
            if st.button("🗑️ Clear Watchlist", type="primary"):
                st.session_state.watchlist = []
                st.rerun()

if __name__ == "__main__":
    main()