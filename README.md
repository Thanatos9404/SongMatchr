# SongMatchr 🎵📸

Turn any photo into a **5‑song mini‑soundtrack** powered by your music taste, computer vision, and a ranking ML model.

> 📸 ➜ 🤖 ➜ 🎧  
> Drop a photo → SongMatchr reads the *vibe* → You get a curated tracklist.

---

## 🌟 Why SongMatchr?

- **Photo‑aware** — Uses image embeddings (CLIP) to understand mood, colors, and context.
- **You‑aware** — Blends in your Spotify listening history and preferences.
- **Context‑aware** — Knows what’s trending so results don’t feel stale.

The result: recommendations that feel like a *friend with perfect music taste* looked at your photo and built you a mini playlist.

---

## 🧩 High‑Level Architecture

```text
frontend/   → React + Tailwind single‑page app
backend/    → FastAPI service (auth, ML, recommendations)
ml/         → Training & evaluation code for the ranking model
config/     → Tunable weights & shared configuration
```

**Data flow:**
1. User links Spotify (optional Instagram), then uploads a photo.
2. Backend extracts CLIP embeddings and combines them with Spotify audio features.
3. ML ranker scores candidate songs.
4. Top‑5 songs + explanation are returned to the frontend.

---

## ⚡ Quickstart (Local Dev)

### 1. Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt

# Run API
uvicorn app.main:app --reload
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Now open `http://localhost:5173` in your browser.

For a more detailed step‑by‑step guide, see **START_HERE.md** and **RUN.md** in the repo.

---

## 🔐 Config & Environment

Copy `.env.example` into the backend as `.env` and fill in your own values:

```env
DATABASE_URL=postgresql+asyncpg://songmatchr:songmatchr@localhost:5432/songmatchr
SECRET_KEY=your-secret-key
ENCRYPTION_KEY=your-32-byte-base64-encryption-key

SPOTIFY_CLIENT_ID=your-spotify-client-id
SPOTIFY_CLIENT_SECRET=your-spotify-client-secret
SPOTIFY_REDIRECT_URI=http://localhost:8000/api/auth/spotify/callback

FRONTEND_URL=http://localhost:5173
MODEL_PATH=./ml/models/ranker_v1.pkl
USE_ML_RANKING=true
FALLBACK_TO_HEURISTIC=true
```

Frontend `.env` example:

```env
VITE_API_URL=http://localhost:8000
```

---

## 🎛 Feature Highlights

- **Hybrid recommendation engine**  
  ML ranker (LightGBM / neural) + heuristic fallback for cold‑start users.

- **Rich signals**  
  Uses CLIP image embeddings, Spotify audio features (valence, energy, tempo, etc.), and trend scores.

- **Online learning**  
  Thumbs‑up / thumbs‑down feedback can be fed back into the training pipeline.

- **Privacy‑respecting**  
  Tokens are stored locally (and can be revoked), and data stays in your own environment.

---

## 🤖 Training the Ranker (Optional)

If you want to experiment with the ML side:

```bash
cd backend
python -m app.ml.training.bootstrap_data   # bootstrap synthetic training data
python -m app.ml.training.train_model      # train initial model
```

You can later retrain with feedback data or alternative configurations using the scripts in `app/ml/training`.

---

## 🧪 Tests

Backend tests (if available):

```bash
cd backend
pytest -v
```

Frontend tests (if configured):

```bash
cd frontend
npm test
```

---

## 🛠 Tech Stack

- **Backend** – FastAPI, SQLAlchemy, PostgreSQL, LightGBM, CLIP
- **Frontend** – React 18, Vite, Tailwind CSS
- **ML / Data** – PyTorch / scikit‑learn / pandas / numpy

---

## 📌 Roadmap Ideas

- Add "Add to Spotify playlist" one‑click action.
- Richer explanations for why each track was chosen.
- Multi‑photo mood boards.
- Simple public "share my soundtrack" page.

---

## 📄 License

This project is released under the **MIT License**. See `LICENSE` for details.

---

**Built for people who screenshot everything and still want the perfect soundtrack.** 🎶
