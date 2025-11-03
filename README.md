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

Both components can be built and run together using Docker.

---

## Project Structure

```
zprp-z25-pogoda/
├── backend/
│   ├── app/
│   │   ├── main.py        # API entry point
│   │   ├── fetchers.py    # Weather data retrieval logic
│   │   └── models.py      # Data models and schemas
│   └── requirements.txt   # Python dependencies
│
├── frontend/              # React (Vite) frontend
│
├── Dockerfile             # Container configuration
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
python -m app.main.py
```

#### Frontend
```bash
cd frontend
npm install
npm run dev
```

Frontend should now be available at `http://localhost:5173`, backend at `http://localhost:8000` (or whichever port is configured).

---

### 2. Docker Setup
To run the entire project in a container:
```bash
docker build -t zprp-pogoda .
docker run -p 8000:8000 zprp-pogoda
```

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
