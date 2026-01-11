# Co-Parenting AI Agents

A peer-to-peer negotiation framework where AI agents autonomously negotiate scheduling conflicts (pickups, drop-offs, activities) on behalf of parents. Whether you're married, living together, separated, or divorced, this tool helps busy parents coordinate child-related schedules through AI-powered negotiation.

Each parent's AI agent respects configurable privacy settings and incorporates Big Five personality traits into their negotiation style, making interactions feel natural and personalized.

## Use Cases

- **Busy working parents** coordinating hectic schedules
- **Separated or divorced parents** needing structured communication
- **Parents with different communication styles** finding common ground
- **Any parenting partnership** looking to reduce scheduling friction

## Features

- **Autonomous Negotiation**: Two AI agents negotiate scheduling conflicts without constant human intervention
- **Configurable Privacy**: Choose how much information to share - from fully open (for couples) to high privacy (for separated parents)
- **Personality-Driven**: Big Five personality traits (OCEAN) influence each agent's negotiation style
- **Calendar Integration**: Supports Google Calendar MCP or mock calendars for testing
- **LLM-as-Judge Evaluation**: Automated evaluation of negotiation quality, privacy adherence, and fairness
- **Web Dashboard**: Create scenarios, configure personas, run negotiations, and view results

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Next.js Frontend                            │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────────┐   │
│  │ Scenario │ │ Persona  │ │Negotiation│ │ Evaluation       │   │
│  │ Builder  │ │ Config   │ │  Viewer  │ │ Dashboard        │   │
│  └──────────┘ └──────────┘ └──────────┘ └──────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │ REST API
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FastAPI Backend                             │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                   LangGraph Orchestrator                  │  │
│  │  ┌─────────────┐              ┌─────────────┐            │  │
│  │  │  Parent A   │◄────────────►│  Parent B   │            │  │
│  │  │   Agent     │  Negotiation │   Agent     │            │  │
│  │  │ (Persona +  │    Loop      │ (Persona +  │            │  │
│  │  │  Privacy)   │              │  Privacy)   │            │  │
│  │  └──────┬──────┘              └──────┬──────┘            │  │
│  │         │                            │                    │  │
│  │  ┌─────────────┐              ┌─────────────┐            │  │
│  │  │  Calendar A │              │  Calendar B │            │  │
│  │  │  (Separate) │              │  (Separate) │            │  │
│  │  └─────────────┘              └─────────────┘            │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## Prerequisites

- **Python 3.10+**
- **Node.js 18+**
- **Anthropic API Key** (for Claude)
- **Google Calendar credentials** (optional, for real calendar integration)

## Quick Start

### 1. Clone and Setup

```bash
cd /Users/kajal/Documents/ParentingApp/CoParentingAI
```

### 2. Backend Setup

```bash
# Navigate to backend
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
# venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create environment file
cp .env.example .env

# Edit .env and add your Anthropic API key
# ANTHROPIC_API_KEY=sk-ant-your-key-here
```

### 3. Configure Environment Variables

Edit `backend/.env`:

```env
# Required
ANTHROPIC_API_KEY=sk-ant-your-api-key-here

# Optional: For real Google Calendar integration
# GOOGLE_CREDENTIALS_PARENT_A=/path/to/parent_a_credentials.json
# GOOGLE_CREDENTIALS_PARENT_B=/path/to/parent_b_credentials.json
```

### 4. Start Backend Server

```bash
# From backend directory with venv activated
uvicorn app.main:app --reload --port 8000
```

The API will be available at http://localhost:8000

You can view the API docs at http://localhost:8000/docs

### 5. Frontend Setup (New Terminal)

```bash
# Navigate to frontend
cd /Users/kajal/Documents/ParentingApp/CoParentingAI/frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

The frontend will be available at http://localhost:3000

## Usage Guide

### Step 1: Create Personas

1. Go to http://localhost:3000/personas
2. Click "Create Persona"
3. Configure Big Five personality traits using the sliders:
   - **Openness**: Affects flexibility in scheduling
   - **Conscientiousness**: Affects attention to timing details
   - **Extraversion**: Affects communication verbosity
   - **Agreeableness**: Affects negotiation style (cooperative vs competitive)
   - **Neuroticism**: Affects stress response in conflicts
4. Set privacy level:
   - **Low**: For parents comfortable sharing most information (e.g., married couples)
   - **Medium**: Standard filtering for moderate privacy needs
   - **High**: Maximum filtering for parents who need strict boundaries
5. Save the persona
6. Create at least 2 personas (one for each parent)

### Step 2: Create a Scenario

1. Go to http://localhost:3000/scenarios
2. Click "Create Scenario"
3. Fill in:
   - **Name**: e.g., "School Pickup Conflict"
   - **Description**: Describe the scheduling conflict
   - **Conflict Type**: Time overlap, location distance, etc.
   - **Urgency Level**: Low, Medium, High, or Critical
4. Add events for each parent and the child event that needs coordination
5. Save the scenario

### Step 3: Run a Negotiation

1. Go to http://localhost:3000/negotiations
2. Click "Run New Negotiation"
3. Select:
   - A scenario
   - Persona for Parent A
   - Persona for Parent B
4. Configure negotiation settings (see below)
5. Click "Start Negotiation"
6. Wait for the agents to negotiate

#### Negotiation Settings

| Setting | Description | Options |
|---------|-------------|---------|
| **Privacy Level** | Controls how much sensitive information is filtered between agents | **Low**: Minimal filtering - most info shared openly (for couples living together)<br>**Medium**: Standard filtering - common sensitive categories masked (default)<br>**High**: Maximum filtering - strict masking of medical, legal, financial, personal details (for separated parents) |
| **Max Turns** | Maximum number of back-and-forth exchanges before timeout | 2-50 (default: 10) |
| **Use Mock Calendar** | Whether to use simulated calendars or real Google Calendar | **Checked (default)**: Uses simulated calendars with events from your scenario - no Google account needed<br>**Unchecked**: Uses real Google Calendar API (requires OAuth credentials configured in `.env`) |

#### Privacy Level Examples

The Privacy Guard uses semantic masking to protect sensitive information:

| Original Text | Low Privacy | Medium Privacy | High Privacy |
|---------------|-------------|----------------|--------------|
| "I have chemotherapy at 2pm" | Shared as-is | "I have a medical appointment at 2pm" | "I'm unavailable at 2pm" |
| "Meeting with my divorce lawyer" | Shared as-is | "I have a legal appointment" | "I have a commitment" |
| "My salary review meeting" | Shared as-is | "I have a work meeting" | "I'm unavailable" |

### Step 4: View Results

1. After negotiation completes, you'll be redirected to the detail page
2. View the conversation between agents
3. Click "Run Evaluation" to get LLM-as-Judge analysis
4. Review scores for:
   - Privacy adherence
   - Task success
   - Efficiency
   - Fairness
   - Persona adherence

### Step 5: Review Evaluations

1. Go to http://localhost:3000/evaluations
2. View aggregate metrics across all negotiations
3. Analyze score distributions

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/personas/` | GET, POST | List/create personas |
| `/personas/{id}` | GET, PUT, DELETE | Manage persona |
| `/scenarios/` | GET, POST | List/create scenarios |
| `/scenarios/{id}` | GET, PUT, DELETE | Manage scenario |
| `/negotiations/` | GET | List negotiations |
| `/negotiations/run` | POST | Run new negotiation |
| `/negotiations/{id}` | GET, DELETE | View/delete negotiation |
| `/evaluations/` | GET | List evaluations |
| `/evaluations/evaluate/{id}` | POST | Evaluate a negotiation |
| `/evaluations/aggregate` | GET | Get aggregate metrics |

## Google Calendar Setup (Optional)

To use real Google Calendars instead of mock calendars:

### 1. Create Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project
3. Enable the Google Calendar API

### 2. Create OAuth Credentials
1. Go to APIs & Services > Credentials
2. Create OAuth 2.0 Client ID
3. Download the credentials JSON file

### 3. Set Up for Each Parent
Each parent needs their own Google account and credentials:

```env
# Parent A's calendar
GOOGLE_CREDENTIALS_PARENT_A=/path/to/parent_a_credentials.json
GOOGLE_CALENDAR_ID_PARENT_A=primary

# Parent B's calendar
GOOGLE_CREDENTIALS_PARENT_B=/path/to/parent_b_credentials.json
GOOGLE_CALENDAR_ID_PARENT_B=primary
```

### 4. Run with Real Calendars
When starting a negotiation, uncheck "Use mock calendar" to use real Google Calendars.

## Project Structure

```
CoParentingAI/
├── backend/
│   ├── app/
│   │   ├── agents/          # AI agent implementations
│   │   │   ├── orchestrator.py   # LangGraph workflow
│   │   │   ├── parent_agent.py   # Parent agent class
│   │   │   ├── personas.py       # Big Five personality system
│   │   │   └── privacy_guard.py  # Privacy filtering
│   │   ├── evaluation/      # LLM-as-Judge system
│   │   ├── mcp/            # Calendar MCP integration
│   │   ├── models/         # SQLAlchemy models
│   │   ├── routers/        # FastAPI endpoints
│   │   ├── config.py       # Configuration
│   │   ├── database.py     # Database setup
│   │   └── main.py         # FastAPI app
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── app/            # Next.js pages
│   │   ├── components/     # React components
│   │   └── lib/            # API client, types, utils
│   └── package.json
├── data/                   # SQLite database (created at runtime)
└── README.md
```

## Troubleshooting

### Backend won't start
- Ensure Python 3.10+ is installed
- Check that virtual environment is activated
- Verify `.env` file exists with valid `ANTHROPIC_API_KEY`

### Frontend won't connect to backend
- Ensure backend is running on port 8000
- Check that CORS is configured (already set up for localhost:3000)

### Database errors
- The database is created automatically on first run
- If corrupted, delete `data/coparenting.db` and restart backend

### Negotiation fails immediately
- Check Anthropic API key is valid
- Ensure you have API credits available
- Check backend logs for detailed error messages

## Technology Stack

- **Backend**: Python, FastAPI, SQLAlchemy, LangGraph, LangChain
- **Frontend**: Next.js 14, React, Tailwind CSS
- **Database**: SQLite
- **LLM**: Anthropic Claude (claude-sonnet-4-20250514)
- **Calendar**: Google Calendar MCP Server (optional)

## License

MIT License
