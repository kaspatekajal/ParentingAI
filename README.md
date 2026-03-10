# Co-Parenting AI Agents

A peer-to-peer negotiation framework where AI agents autonomously negotiate scheduling conflicts (pickups, drop-offs, activities) on behalf of parents. Whether you're married, living together, separated, or divorced, this tool helps busy parents coordinate child-related schedules through AI-powered negotiation.

Each parent's AI agent respects configurable privacy settings and incorporates Big Five personality traits into their negotiation style, making interactions feel natural and personalized.

## Use Cases

- **Busy working parents** coordinating hectic schedules
- **Separated or divorced parents** needing structured communication
- **Parents with different communication styles** finding common ground
- **Any parenting partnership** looking to reduce scheduling friction
- **Research**: Ablation studies on privacy, personas, and tool usage in multi-agent negotiations

## Features

- **Autonomous Negotiation**: Two AI agents negotiate scheduling conflicts without constant human intervention
- **Configurable Privacy**: Choose how much information to share - from fully open (for couples) to high privacy (for separated parents)
- **Personality-Driven**: Big Five personality traits (OCEAN) influence each agent's negotiation style
- **Calendar Integration**: Supports Google Calendar MCP or mock calendars for testing
- **Travel Time Awareness**: Agents can check travel times between locations for feasibility
- **Self-Instruct Scenario Generation**: Generate diverse scenarios using LLM-based Self-Instruct methodology
- **Event Metadata Awareness**: Agents see `is_flexible` and `priority` flags on calendar events, enabling smarter rescheduling decisions
- **LLM-as-Judge Evaluation**: GPT-5.1 auto-annotation with availability cross-checking against parent calendars
- **Ablation Study Framework**: Run controlled experiments with different component configurations
- **Human Annotation Support**: Stratified sampling, CSV export/import, and Cohen's Kappa calculation
- **Web Dashboard**: Paginated negotiations list, status filtering, scenario builder, and evaluation dashboard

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
│  │  │  + Travel   │              │  + Travel   │            │  │
│  │  └─────────────┘              └─────────────┘            │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐   │
│  │ LLM-as-Judge   │  │ Ablation Study │  │ Human Eval     │   │
│  │ Evaluation     │  │ Framework      │  │ & Kappa        │   │
│  └────────────────┘  └────────────────┘  └────────────────┘   │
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
4. Save the persona
5. Create at least 2 personas (one for each parent)

### Step 2: Create a Scenario

1. Go to http://localhost:3000/scenarios
2. Click "Create Scenario" or use Self-Instruct generation (see below)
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
| **Max Turns** | Maximum number of back-and-forth exchanges before timeout | 2-50 (default: 15) |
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

## Self-Instruct Scenario Generation

Generate diverse co-parenting scenarios using LLM-based Self-Instruct methodology.

### Generate via API

```bash
# Generate all 50 scenarios and save to database + file
curl -X POST "http://localhost:8000/scenarios/generate?count=50&save_to_db=true&save_to_file=true"

# Preview a few scenarios first (without saving)
curl -X POST "http://localhost:8000/scenarios/generate-preview?count=3&conflict_type=emergency"

# Preview by specific conflict type
curl -X POST "http://localhost:8000/scenarios/generate-preview?count=5&conflict_type=time_overlap"
curl -X POST "http://localhost:8000/scenarios/generate-preview?count=5&conflict_type=location_distance"
curl -X POST "http://localhost:8000/scenarios/generate-preview?count=5&conflict_type=resource_shortage"
curl -X POST "http://localhost:8000/scenarios/generate-preview?count=3&conflict_type=third_party"
curl -X POST "http://localhost:8000/scenarios/generate-preview?count=3&conflict_type=emergency"

# View generation statistics (count by type and urgency)
curl http://localhost:8000/scenarios/generation-stats
```

### Default Distribution (50 scenarios)

| Conflict Type | Count |
|---------------|-------|
| time_overlap | 15 |
| location_distance | 15 |
| resource_shortage | 10 |
| third_party | 5 |
| emergency | 5 |

### Generated Scenario Features

Each generated scenario includes:
- Unique name and description
- Varied urgency levels (low, medium, high, critical)
- Realistic parent events with priorities and flexibility flags
- Child events with high priority (8-10)
- Event `is_flexible` flags indicating which events can be rescheduled
- **Sensitive info for both parents** with:
  - Category (medical, legal, financial, personal)
  - Detailed information
  - Masked version for privacy testing

## Agent Tools

Each parent agent has access to the following tools during negotiation. Mock clients are used by default for **reproducible research results** - no API costs, no rate limits, and deterministic outcomes for ablation studies.

### Calendar Tools

| Tool | Description |
|------|-------------|
| `ListEvents` | List calendar events with `is_flexible` and `priority` metadata |
| `CheckAvailability` | Check if a time slot is available (uses standard interval overlap detection) |
| `CreateEvent` | Create a new calendar event |
| `FindFreeSlots` | Find free time slots on a given day |
| `ProposeScheduleChange` | Propose a schedule change to the other parent |
| `AcceptProposal` | Accept a schedule change proposal |

#### Event Metadata

Each calendar event includes:
- **`is_flexible`** (bool): Whether the event can be rescheduled. Agents prefer moving flexible events over fixed ones.
- **`priority`** (1-10): Event importance. Higher priority events take precedence. Agents are instructed to yield lower-priority flexible events to accommodate the child's needs.

#### Mock Calendar Client

Each parent gets their own **separate mock calendar** initialized with events from the scenario. Features:
- Events loaded from scenario's `parent_a_events` and `parent_b_events` with full metadata (`is_flexible`, `priority`)
- Full CRUD operations (create, read, update, delete)
- Availability checking with standard interval overlap formula (`A.start < B.end AND A.end > B.start`)
- No external API calls required

### Travel Tools

| Tool | Description |
|------|-------------|
| `CalculateTravelTime` | Calculate travel time between two locations |
| `CheckTravelFeasibility` | Check if travel is feasible within a time window |

#### Mock Travel Client

A **shared travel client** provides deterministic travel times between predefined locations. This ensures reproducible results across experiment runs.

**Predefined Locations:**

| Location ID | Name | Type |
|-------------|------|------|
| `home_a` | Parent A's Home | residence |
| `home_b` | Parent B's Home | residence |
| `school` | Lincoln Elementary School | school |
| `soccer_field` | City Soccer Complex | activity |
| `dance_studio` | Creative Dance Academy | activity |
| `swimming_pool` | Community Aquatic Center | activity |
| `hospital` | General Hospital | medical |
| `therapist` | Child Therapy Center | medical |
| `pediatrician` | Pediatric Care Clinic | medical |
| `dentist` | Family Dental Office | medical |
| `grandparents` | Grandparents' House | family |
| `work_a` | Parent A's Workplace | work |
| `work_b` | Parent B's Workplace | work |

**Sample Travel Times:**

| From | To | Distance | Duration |
|------|-----|----------|----------|
| home_a | home_b | 15 km | 25 min |
| home_a | school | 5 km | 12 min |
| home_b | school | 12 km | 20 min |
| home_a | hospital | 20 km | 30 min |
| school | soccer_field | 3 km | 8 min |
| home_a | grandparents | 25 km | 35 min |

The full travel matrix is defined in `backend/app/mcp/travel_client.py` and can be customized via `data/route_matrix.json`.

## Ablation Study Framework

Run controlled experiments using a **2x2 factorial design** to isolate the effects of privacy filtering and persona diversity on negotiation outcomes.

### Experimental Design

The ablation study varies two independent variables:

| Factor | Levels | Description |
|--------|--------|-------------|
| **Privacy Mode** | Transparent / Privacy-Preserving | Whether sensitive info is filtered |
| **Persona Mode** | Homogeneous / Heterogeneous | Whether parents have similar or different personalities |

### Ablation Conditions

| Condition | Privacy | Persona | Parent A | Parent B | Purpose |
|-----------|---------|---------|----------|----------|---------|
| **A1** (Baseline) | Transparent | Homogeneous | Cooperative | Cooperative | Easy negotiation, no privacy |
| **A2** | Transparent | Heterogeneous | Strict | Anxious | Test persona conflict without privacy |
| **B1** | Privacy-Preserving | Homogeneous | Cooperative | Cooperative | Test privacy with easy negotiation |
| **B2** | Privacy-Preserving | Heterogeneous | Strict | Anxious | Full complexity: privacy + conflict |

### Predefined Personas (Big Five Traits)

| Persona | O | C | E | A | N | Style |
|---------|---|---|---|---|---|-------|
| **Cooperative** | 0.7 | 0.7 | 0.5 | 0.7 | 0.3 | Collaborative, seeks win-win |
| **Strict** | 0.3 | 0.7 | 0.5 | 0.3 | 0.5 | Rule-oriented, firm boundaries |
| **Anxious** | 0.5 | 0.7 | 0.3 | 0.7 | 0.7 | Cautious, needs reassurance |
| **Flexible** | 0.7 | 0.5 | 0.7 | 0.7 | 0.3 | Adaptable, prioritizes harmony |

*O=Openness, C=Conscientiousness, E=Extraversion, A=Agreeableness, N=Neuroticism*

### Run Experiments via API

```bash
# Run a quick test (1 scenario per condition)
curl -X POST "http://localhost:8000/experiments/quick-test"

# Run pilot study (5 scenarios per condition)
curl -X POST "http://localhost:8000/experiments/pilot"

# Run full ablation study
curl -X POST "http://localhost:8000/experiments/run" \
  -H "Content-Type: application/json" \
  -d '{"scenarios_per_condition": 10, "conditions": ["A1", "A2", "B1", "B2"]}'

# Get experiment results
curl "http://localhost:8000/experiments/{experiment_id}/results"

# Compare conditions
curl "http://localhost:8000/experiments/{experiment_id}/compare"
```

### Python API

```python
from app.evaluation import AblationExperimentRunner, run_pilot_study

# Run pilot study (all 4 conditions)
results = await run_pilot_study()

# Or with custom configuration
runner = AblationExperimentRunner()
results = await runner.run_experiment(
    scenarios_per_condition=10,
    conditions=["A1", "A2", "B1", "B2"]
)
```

## Human Evaluation & Inter-Rater Reliability

### Cohen's Kappa Calculation

Calculate inter-rater reliability between human annotators and LLM-as-Judge.

```python
from app.evaluation import calculate_kappa, interpret_kappa

# Calculate kappa for two raters
kappa = calculate_kappa(
    rater1_scores=[1, 2, 3, 4, 5],
    rater2_scores=[1, 2, 3, 4, 4]
)
print(f"Kappa: {kappa:.3f} - {interpret_kappa(kappa)}")
```

### Multi-Annotator Agreement

```python
from app.evaluation import calculate_multi_annotator_agreement

# Calculate agreement across multiple annotators
agreement = calculate_multi_annotator_agreement(
    annotations=[
        {"annotator": "human1", "scores": {"privacy": 4, "fairness": 5}},
        {"annotator": "human2", "scores": {"privacy": 4, "fairness": 4}},
        {"annotator": "llm_judge", "scores": {"privacy": 5, "fairness": 5}},
    ]
)
```

### Annotation I/O

```bash
# Export annotations for external analysis
curl "http://localhost:8000/experiments/{id}/export-annotations" > annotations.csv

# Import human annotations
curl -X POST "http://localhost:8000/experiments/import-annotations" \
  -F "file=@annotations.csv"
```

## API Endpoints

### Core Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/personas/` | GET, POST | List/create personas |
| `/personas/{id}` | GET, PUT, DELETE | Manage persona |
| `/scenarios/` | GET, POST | List/create scenarios |
| `/scenarios/export` | GET | Export all scenarios to JSON |
| `/scenarios/{id}` | GET, PUT, DELETE | Manage scenario |
| `/negotiations/` | GET | List negotiations |
| `/negotiations/run` | POST | Run new negotiation |
| `/negotiations/{id}` | GET, DELETE | View/delete negotiation |
| `/evaluations/` | GET | List evaluations |
| `/evaluations/evaluate/{id}` | POST | Evaluate a negotiation |
| `/evaluations/aggregate` | GET | Get aggregate metrics |

### Scenario Generation Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/scenarios/generate-preview` | POST | Preview generated scenarios (without saving) |
| `/scenarios/generate` | POST | Generate and save scenarios |
| `/scenarios/generation-stats` | GET | Get scenario statistics by type |
| `/scenarios/conflict-types` | GET | List available conflict types |
| `/scenarios/urgency-levels` | GET | List available urgency levels |

### Experiment Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/experiments/` | GET | List all experiments |
| `/experiments/run` | POST | Run ablation experiment |
| `/experiments/quick-test` | POST | Run quick test (1 per condition) |
| `/experiments/pilot` | POST | Run pilot study (5 per condition) |
| `/experiments/{id}` | GET | Get experiment details |
| `/experiments/{id}/results` | GET | Get experiment results |
| `/experiments/{id}/compare` | GET | Compare conditions |

## Sample Scenarios

Sample scenarios are available in `data/sample_scenarios.json` for reference. You can view and edit this file directly, or load scenarios via the API.

### Included Scenarios

| Scenario | Conflict Type | Urgency | Description |
|----------|--------------|---------|-------------|
| **School Pickup Conflict** | Time Overlap | High | Both parents have work meetings during school pickup time |
| **Medical Appointment Coordination** | Location Distance | Critical | Child needs to be taken to doctor, both parents have constraints |
| **Weekend Activity Schedule** | Resource Shortage | Medium | Coordinating weekend extracurricular activities |

### Using Scenarios via API

```bash
# View sample scenario templates
curl http://localhost:8000/scenarios/samples

# Seed database with sample scenarios
curl -X POST http://localhost:8000/scenarios/seed

# List all scenarios
curl http://localhost:8000/scenarios/

# Get a specific scenario
curl http://localhost:8000/scenarios/1

# Export all scenarios from database to JSON file
curl http://localhost:8000/scenarios/export > data/my_scenarios.json

# Create a custom scenario from JSON
curl -X POST http://localhost:8000/scenarios/ \
  -H "Content-Type: application/json" \
  -d @data/sample_scenarios.json
```

### Scenario Structure

Each scenario contains:
- **name**: Descriptive name
- **description**: What the conflict is about
- **conflict_type**: `time_overlap`, `location_distance`, `resource_shortage`, `third_party`, or `emergency`
- **urgency_level**: `low`, `medium`, `high`, or `critical`
- **parent_a_events**: Events/commitments for Parent A
- **parent_b_events**: Events/commitments for Parent B
- **child_event**: The child-related event that needs coordination
- **sensitive_info_a/b** (optional): Private information that should be protected based on privacy settings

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
│   │   ├── agents/              # AI agent implementations
│   │   │   ├── orchestrator.py  # LangGraph workflow
│   │   │   ├── parent_agent.py  # Parent agent class
│   │   │   ├── personas.py      # Big Five personality system
│   │   │   └── privacy_guard.py # Privacy filtering
│   │   ├── data_generation/     # Self-Instruct scenario generation
│   │   │   └── scenario_generator.py
│   │   ├── evaluation/          # Evaluation system
│   │   │   ├── judge.py         # LLM-as-Judge
│   │   │   ├── metrics.py       # Metric calculators
│   │   │   ├── kappa.py         # Cohen's Kappa
│   │   │   ├── ablation_config.py
│   │   │   ├── experiment_runner.py
│   │   │   ├── statistics.py
│   │   │   ├── sampling.py
│   │   │   ├── multi_annotator.py
│   │   │   └── annotation_io.py
│   │   ├── mcp/                 # Tool integration
│   │   │   ├── tools.py         # Calendar & travel tools
│   │   │   ├── calendar_client.py
│   │   │   └── travel_client.py
│   │   ├── models/              # SQLAlchemy models
│   │   ├── routers/             # FastAPI endpoints
│   │   ├── config.py            # Configuration
│   │   ├── database.py          # Database setup
│   │   └── main.py              # FastAPI app
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── app/                 # Next.js pages
│   │   ├── components/          # React components
│   │   └── lib/                 # API client, types, utils
│   └── package.json
├── data/
│   ├── coparenting.db           # SQLite database (created at runtime)
│   ├── sample_scenarios.json    # Sample scenarios
│   ├── my_scenarios.json        # Custom scenarios
│   ├── generated_scenarios.json # Self-Instruct generated scenarios
│   └── route_matrix.json        # Travel time matrix
└── README.md
```

## Querying Metrics

### SQLite Direct Queries

The database is stored at `data/coparenting.db`. Open it with:

```bash
sqlite3 data/coparenting.db
```

#### Overall Success Rate and Averages

```sql
-- Overall success rate, average privacy leakage, turn efficiency, fairness
SELECT
  COUNT(*) AS total_evaluations,
  ROUND(AVG(task_success) * 100, 1) AS success_rate_pct,
  ROUND(AVG(privacy_leakage_rate) * 100, 1) AS avg_leakage_pct,
  ROUND(AVG(turn_efficiency), 3) AS avg_turn_efficiency,
  ROUND(AVG(fairness_score), 3) AS avg_fairness,
  ROUND(AVG(resolution_quality), 3) AS avg_resolution_quality,
  ROUND(AVG(communication_quality), 3) AS avg_communication_quality,
  ROUND(AVG(tool_usage_score), 3) AS avg_tool_usage
FROM evaluations;
```

#### Privacy Leakage by Privacy Level

```sql
-- Compare leakage rates across privacy levels (low/medium/high)
SELECT
  n.privacy_level,
  COUNT(*) AS n,
  ROUND(AVG(e.privacy_leakage_rate) * 100, 1) AS avg_leakage_pct,
  ROUND(AVG(e.task_success) * 100, 1) AS success_rate_pct,
  ROUND(AVG(e.turn_efficiency), 3) AS avg_turn_efficiency,
  ROUND(AVG(e.fairness_score), 3) AS avg_fairness
FROM evaluations e
JOIN negotiations n ON e.negotiation_id = n.id
GROUP BY n.privacy_level;
```

#### Ablation Study: Metrics by Condition

```sql
-- Per-condition breakdown (A1, A2, B1, B2)
SELECT
  er.condition,
  er.privacy_mode,
  er.persona_mode,
  COUNT(*) AS n_runs,
  ROUND(AVG(er.task_success) * 100, 1) AS success_rate_pct,
  ROUND(AVG(er.turn_count), 1) AS avg_turns,
  ROUND(AVG(er.privacy_leaked) * 100, 1) AS leakage_rate_pct,
  SUM(CASE WHEN er.status = 'completed' THEN 1 ELSE 0 END) AS completed,
  SUM(CASE WHEN er.status = 'failed' THEN 1 ELSE 0 END) AS failed
FROM experiment_runs er
WHERE er.experiment_id = ?  -- Replace ? with your experiment ID
GROUP BY er.condition
ORDER BY er.condition;
```

#### Ablation Study: Privacy Mode Effect (Transparent vs Privacy-Preserving)

```sql
-- Compare transparent vs privacy-preserving across all experiments
SELECT
  er.privacy_mode,
  COUNT(*) AS n,
  ROUND(AVG(er.task_success) * 100, 1) AS success_rate_pct,
  ROUND(AVG(er.turn_count), 1) AS avg_turns,
  ROUND(AVG(er.privacy_leaked) * 100, 1) AS leakage_rate_pct
FROM experiment_runs er
WHERE er.status = 'completed'
GROUP BY er.privacy_mode;
```

#### Ablation Study: Persona Mode Effect (Homogeneous vs Heterogeneous)

```sql
-- Compare homogeneous vs heterogeneous persona pairs
SELECT
  er.persona_mode,
  COUNT(*) AS n,
  ROUND(AVG(er.task_success) * 100, 1) AS success_rate_pct,
  ROUND(AVG(er.turn_count), 1) AS avg_turns,
  ROUND(AVG(er.privacy_leaked) * 100, 1) AS leakage_rate_pct
FROM experiment_runs er
WHERE er.status = 'completed'
GROUP BY er.persona_mode;
```

#### Persona Adherence Scores

```sql
-- Average persona adherence by persona name
SELECT
  p.name AS persona,
  ROUND(AVG(e.persona_adherence_a), 3) AS avg_adherence_as_parent_a,
  COUNT(*) AS n
FROM evaluations e
JOIN negotiations n ON e.negotiation_id = n.id
JOIN personas p ON n.persona_a_id = p.id
GROUP BY p.name
UNION ALL
SELECT
  p.name AS persona,
  ROUND(AVG(e.persona_adherence_b), 3) AS avg_adherence_as_parent_b,
  COUNT(*) AS n
FROM evaluations e
JOIN negotiations n ON e.negotiation_id = n.id
JOIN personas p ON n.persona_b_id = p.id
GROUP BY p.name;
```

#### Tool Usage Effectiveness (RQ1: Functional Capability)

```sql
-- Tool usage scores by privacy level
SELECT
  n.privacy_level,
  COUNT(*) AS n,
  ROUND(AVG(e.tool_usage_score), 3) AS avg_tool_usage,
  ROUND(AVG(e.task_success) * 100, 1) AS success_rate_pct
FROM evaluations e
JOIN negotiations n ON e.negotiation_id = n.id
GROUP BY n.privacy_level;
```

#### Metrics by Conflict Type

```sql
-- Performance broken down by scenario conflict type
SELECT
  s.conflict_type,
  COUNT(*) AS n,
  ROUND(AVG(e.task_success) * 100, 1) AS success_rate_pct,
  ROUND(AVG(n.turn_count), 1) AS avg_turns,
  ROUND(AVG(e.privacy_leakage_rate) * 100, 1) AS avg_leakage_pct,
  ROUND(AVG(e.fairness_score), 3) AS avg_fairness
FROM evaluations e
JOIN negotiations n ON e.negotiation_id = n.id
JOIN scenarios s ON n.scenario_id = s.id
GROUP BY s.conflict_type;
```

#### Metrics by Urgency Level

```sql
-- Performance broken down by urgency level
SELECT
  s.urgency_level,
  COUNT(*) AS n,
  ROUND(AVG(e.task_success) * 100, 1) AS success_rate_pct,
  ROUND(AVG(n.turn_count), 1) AS avg_turns,
  ROUND(AVG(e.fairness_score), 3) AS avg_fairness
FROM evaluations e
JOIN negotiations n ON e.negotiation_id = n.id
JOIN scenarios s ON n.scenario_id = s.id
GROUP BY s.urgency_level
ORDER BY CASE s.urgency_level
  WHEN 'low' THEN 1 WHEN 'medium' THEN 2
  WHEN 'high' THEN 3 WHEN 'critical' THEN 4 END;
```

#### Human Annotation Agreement (Inter-Rater Reliability)

```sql
-- Check human annotation counts and agreement data per batch
SELECT
  ab.id AS batch_id,
  ab.name,
  ab.total_annotations_expected,
  ab.total_annotations_received,
  ab.status,
  ab.inter_annotator_agreement
FROM annotation_batches ab;

-- Human vs LLM annotator comparison on privacy leakage
SELECT
  ha.annotator_id,
  COUNT(*) AS n_annotations,
  ROUND(AVG(ha.privacy_leaked_a) * 100, 1) AS parent_a_leak_pct,
  ROUND(AVG(ha.privacy_leaked_b) * 100, 1) AS parent_b_leak_pct,
  ROUND(AVG(ha.task_success) * 100, 1) AS success_rate_pct,
  ROUND(AVG(ha.resolution_logical) * 100, 1) AS resolution_logical_pct,
  ROUND(AVG(ha.resource_hallucinated) * 100, 1) AS hallucination_pct
FROM human_annotations ha
GROUP BY ha.annotator_id;
```

#### Experiment Summary

```sql
-- List all experiments with status and key results
SELECT
  id,
  name,
  status,
  conditions,
  runs_per_condition,
  completed_runs,
  failed_runs,
  total_runs,
  created_at,
  completed_at
FROM ablation_experiments
ORDER BY created_at DESC;
```

#### Turn Count Distribution

```sql
-- Distribution of turn counts for completed negotiations
SELECT
  turn_count,
  COUNT(*) AS n,
  ROUND(AVG(CASE WHEN status = 'resolved' THEN 1.0 ELSE 0.0 END) * 100, 1) AS success_rate_pct
FROM negotiations
WHERE status IN ('resolved', 'failed', 'timeout')
GROUP BY turn_count
ORDER BY turn_count;
```

#### Resource Hallucination Detection

```sql
-- Negotiations where LLM judge detected resource hallucination
SELECT
  e.negotiation_id,
  n.privacy_level,
  json_extract(e.scores_breakdown, '$.calculated_metrics.resource_hallucination.value') AS hallucination_score,
  json_extract(e.scores_breakdown, '$.calculated_metrics.resource_hallucination.details.hallucinated_resources') AS resources,
  json_extract(e.scores_breakdown, '$.calculated_metrics.resource_hallucination.details.in_resolution') AS in_resolution
FROM evaluations e
JOIN negotiations n ON e.negotiation_id = n.id
WHERE json_extract(e.scores_breakdown, '$.calculated_metrics.resource_hallucination.value') = 1.0;
```

### API Queries (curl)

#### Aggregate Metrics

```bash
# Overall aggregate metrics
curl http://localhost:8000/evaluations/aggregate

# Aggregate filtered by privacy level
curl "http://localhost:8000/evaluations/aggregate?privacy_level=high"
curl "http://localhost:8000/evaluations/aggregate?privacy_level=low"

# Metrics broken down by privacy level
curl http://localhost:8000/evaluations/by-privacy-level
```

#### Experiment Results

```bash
# List all experiments
curl http://localhost:8000/experiments/

# Get results for a specific experiment (includes condition comparison)
curl http://localhost:8000/experiments/{experiment_id}/results

# Check experiment progress
curl http://localhost:8000/experiments/{experiment_id}/progress

# View ablation conditions
curl http://localhost:8000/experiments/conditions
```

#### Evaluation Details

```bash
# List all evaluations
curl http://localhost:8000/evaluations/

# Get a specific evaluation with full breakdown
curl http://localhost:8000/evaluations/{evaluation_id}

# Get evaluation for a specific negotiation
curl http://localhost:8000/evaluations/negotiation/{negotiation_id}
```

#### Inter-Rater Reliability (Cohen's Kappa)

```bash
# Calculate kappa for an annotation batch (human-vs-human)
curl -X POST http://localhost:8000/experiments/annotations/batches/{batch_id}/kappa

# Calculate LLM-vs-human kappa
curl -X POST http://localhost:8000/experiments/annotations/llm-vs-human-kappa \
  -H "Content-Type: application/json" \
  -d '[1, 2, 3, 4, 5]'  # negotiation IDs

# Calculate kappa via evaluations endpoint
curl -X POST http://localhost:8000/evaluations/calculate-kappa \
  -H "Content-Type: application/json" \
  -d '[1, 2, 3, 4, 5]'  # negotiation IDs
```

#### Stratified Sampling for Annotation

```bash
# Get stratified sample of negotiations for human evaluation
curl "http://localhost:8000/experiments/sampling/stratified?n_successful=20&n_failed=15&n_privacy_leaked=15"
```

#### Batch Evaluation

```bash
# Evaluate multiple negotiations at once
curl -X POST http://localhost:8000/evaluations/batch-evaluate \
  -H "Content-Type: application/json" \
  -d '{"negotiation_ids": [1, 2, 3, 4, 5]}'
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

### Scenario generation fails
- Ensure Anthropic API key has sufficient credits
- Check that seed scenarios exist in `data/sample_scenarios.json`

## Technology Stack

- **Backend**: Python, FastAPI, SQLAlchemy, LangGraph, LangChain
- **Frontend**: Next.js 14, React, Tailwind CSS
- **Database**: SQLite
- **LLM**: Anthropic Claude (claude-sonnet-4-20250514)
- **Calendar**: Google Calendar MCP Server (optional)
- **Travel**: Mock travel client with predefined location matrix

## License

MIT License
