# Autonomous AI Microservices

A multi-agent chatbot system built with Python, FastAPI, and React. This system features specialized AI agents for various domains including music, travel, movies, budgeting, fitness, mood analysis, itinerary planning, weather, task management, and a new **transport recommender**.

## Features

- **Multi-Agent Architecture**: Specialized agents for different domains.
- **Natural Language Processing**: Advanced NLP for understanding user intent.
- **Transport Recommender**: Multi-modal routing (walk, car, public transit) with ranked suggestions.
- **Conversational AI**: Context-aware conversations with memory.
- **Microservices Design**: Modular architecture for scalability.
- **Real-time Communication**: WebSocket support for live interactions.
- **Database Integration**: SQLite for data persistence.
- **Caching System**: In-memory cache for performance optimization.
- **Free LLM Integration**: Google Gemini for natural language understanding.
- **Chatbot Vector Recall**: FAISS (restricted to chatbot semantic memory only).

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────────┐
│   Frontend      │    │   API Gateway    │    │   Agents            │
│   (React)       │◄──►│   (FastAPI)      │◄──►│   (LangChain)       │
└─────────────────┘    └──────────────────┘    └─────────────────────┘
                              │                         │
                              ▼                         ▼
                    ┌──────────────────┐    ┌──────────────────┐
                    │   Database       │    │   Chatbot Vector │
                    │   (SQLite)       │    │   (FAISS scoped) │
                    └──────────────────┘    └──────────────────┘
                              │                         │
                              ▼                         ▼
                    ┌──────────────────┐    ┌──────────────────┐
                    │   Cache          │    │   LLM            │
                    │   (In-memory)    │    │   (GPT-2)        │
                    └──────────────────┘    └──────────────────┘
```

## Technology Stack

### Backend
- **FastAPI**: High-performance web framework.
- **LangChain**: Framework for developing applications with LLMs.
- **Google Gemini**: Primary language model for natural language understanding and generation.
- **FAISS (Chatbot Only)**: Semantic recall restricted to multi-agent chat.
- **SQLite**: Embedded database for persistence (GTFS data, etc.).
- **In-memory cache**: Async-safe cache for API results.
- **WebSocket**: Real-time communication protocol.

### Frontend
- **React**: JavaScript library for building user interfaces.
- **Styled Components**: CSS-in-JS library for styling.
- **Framer Motion**: Animation library for React.
- **React Intl**: Internationalization library.

## Agents and Services

The system includes specialized agents and services for different domains:

1. **Music Agent**: Mood-based music recommendations.
2. **Travel Agent**: Flight booking and travel planning.
3. **Movie Agent**: Movie recommendations and theater information.
4. **Transport Recommender**: Multi-modal route planning (walk, drive, transit).
5. **Fitness Agent**: Diet plans and fitness recommendations.
6. **Mood Agent**: Mood analysis and activity suggestions.
7. **Itinerary Agent**: Travel itinerary planning.
8. **Weather Agent**: Weather information and forecasts.
9. **Task Agent**: Task scheduling and productivity management.

## Getting Started

### Prerequisites

- Python 3.8+
- Node.js 14+

### Installation

1.  **Clone the repository:**
    ```bash
    git clone <repository-url>
    cd autonomous-AI-microservices
    ```

2.  **Set up the Python backend:**
    ```bash
    python -m venv .venv
    .venv\Scripts\activate      # Windows
    source .venv/bin/activate   # macOS/Linux
    pip install -r backend/requirements.txt
    cp backend/.env.example backend/.env
    ```
    Update `backend/.env` with your API keys. See the **Configuration** section below.

3.  **Set up the React frontend:**
    ```bash
    cd frontend
    npm install
    cp .env.example .env.local
    cd ..
    ```
    Adjust `frontend/.env.local` if your backend URL is different.

### Data Ingestion for Transport Recommender

The transport recommender requires a GTFS (General Transit Feed Specification) dataset for public transit routing.

1.  **Download and ingest GTFS data:**
    Find a GTFS zip file for your city/region (e.g., from [Transitland](https://www.transit.land/) or your local transit authority). Run the ingestion script from the `backend` directory:
    ```bash
    cd backend
    python -m scripts.download_gtfs "URL_TO_GTFS_ZIP_FILE"
    ```
    This will create a `data/gtfs.sqlite` file, which the application uses.

    *Example for Delhi, India:*
    ```bash
    python -m scripts.download_gtfs "https://storage.googleapis.com/datakaizenaibucket/gtfs/gtfs_delhi.zip"
    ```

### Running the Application

- **Quick start (recommended):**
  ```bash
  ./start_all.sh             # macOS/Linux
  start_all.bat              # Windows
  ```

- **Manual launch:**
  1.  **Backend**
      ```bash
      cd backend
      uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
      ```
  2.  **Frontend**
      ```bash
      cd frontend
      npm start
      ```

Visit `http://localhost:3000` for the UI and `http://localhost:8000/docs` for the API explorer.

## Configuration

Update `backend/.env` with your keys. The transport recommender uses the following:

- `ORS_API_KEY`: (Optional but recommended) Your API key from [OpenRouteService](https://openrouteservice.org/) for high-quality car, walk, and bike routing. The system falls back to basic distance calculations if this is not provided.
- `GTFS_DB_PATH`: Path to the GTFS SQLite database. Defaults to `./data/gtfs.sqlite`.
- `NOMINATIM_URL`: The URL for the geocoding service. Defaults to the public OpenStreetMap instance.

## API Documentation

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

The new transport recommender exposes the following endpoints:
- `GET /api/transport/geocode`: Look up coordinates for a location name.
- `GET /api/transport/routes`: Get multi-modal route recommendations.
- `POST /api/transport/feedback`: (Not implemented) Provide feedback on a route.

## Project Structure

```
autonomous-AI-microservices/
├── backend/
│   ├── app/                 # FastAPI source (agents, routers, services)
│   ├── scripts/             # Standalone scripts (e.g., GTFS ingestion)
│   ├── data/                # Data files (e.g., gtfs.sqlite)
│   ├── faiss_index/         # Local FAISS data for chatbot
│   ├── requirements.txt     # Python dependency list
│   └── .env.example         # Sample environment variables
├── frontend/
│   ├── src/                 # React components, contexts, hooks
│   ├── public/              # Static assets
│   └── package.json         # Frontend package manifest
├── .venv/                   # Python virtual environment
├── start_all.sh             # Cross-service launcher (bash)
├── start_all.bat            # Cross-service launcher (Windows)
└── README.md
```

## License

This project is licensed under the MIT License.

## Acknowledgments

- OpenAI / HF community for the GPT-2 model
- Facebook AI Research for FAISS library
- LangChain for the agent framework
- FastAPI and React communities
- OpenRouteService and OpenStreetMap for routing and geocoding data.