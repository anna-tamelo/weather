# zprp-z25-pogoda

A prototype full-stack weather application that provides real-time weather data through a Python backend and a modern JavaScript frontend.  
The project is under active development and currently serves as an architectural and functional prototype.

---

## Overview

The system consists of two main components:

- **Backend (Python, FastAPI/Flask prototype)**  
  Handles API endpoints, weather data fetching, and response formatting.

- **Frontend (Vite + React)**  
  Provides a user interface for displaying weather information retrieved from the backend.

Both components can be run together using Docker Compose.

---

## Project Structure

```
zprp-z25-pogoda/
├── backend/
│   ├── Dockerfile         # Backend container
│   ├── app/
│   │   ├── main.py        # API entry point
│   │   ├── fetchers.py    # Weather data retrieval logic
│   │   └── models.py      # Data models and schemas
│   └── requirements.txt   # Python dependencies
│
├── frontend/              # React (Vite) frontend
│   ├── Dockerfile         # Frontend container (Vite dev server)
│   ├── package.json
│   └── src/
│
├── docker-compose.yml     # Runs backend + frontend together
├── .gitignore
└── README.md
```

---

## Getting Started

### 1. Local Setup (Development)

#### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m main  # Starts uvicorn via __main__ for local dev
```

#### Frontend
```bash
cd frontend
npm install # if there are vulnerabilities - just ignore, they dont affect on code for local development
npm run dev
```

Frontend should now be available at `http://localhost:5173`, backend at `http://localhost:8000` (or whichever port is configured).

#### Tests
For the tests run command (linux):
```bash
cd backend
PYTHONNOUSERSITE=1 python -m pytest -q
```

---

### 2. Docker Compose (run backend and frontend together)
```bash
docker compose up --build
```

Services:
- Backend: http://localhost:8000
- Frontend: http://localhost:5173

---

### Why run separately vs in Docker
- **Run separately (local dev)**: fastest hot reload for both apps; uses your local Python/Node toolchains. Frontend calls backend over HTTP (`http://localhost:8000`) with CORS enabled, so services are naturally decoupled.
- **Run with Docker Compose**: one command to start both; no local installs; consistent environment across machines; mirrors containerized deployment for onboarding/CI/integration.

---

## Technologies Used
- **Backend:** Python (FastAPI/Flask prototype)
- **Frontend:** JavaScript, React, Vite
- **Containerization:** Docker
- **API Integration:** External weather APIs (via `fetchers.py`)

---

## Roadmap
- Implement real API integration  
- Add persistent storage (database or cache)  
- Improve frontend visualization (charts, animations)  
- Integrate CI/CD  
- Finalize production Docker configuration  

---

## License
This project is currently for educational and prototype purposes at Politechnika Warszawska.
