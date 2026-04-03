# Dynamic PowerTechsOS

A dynamic workforce intelligence platform that analyzes and forecasts the impact of emerging technologies on the industrial workforce.

## Key Features

- **Dynamic Analysis Pipeline**: Push new emerging tasks and watch the entire analysis automatically recompute
- **Real-time Skill Growth Projections**: LQ-scaled growth forecasts for California
- **Policy Caveat Overlay**: Compare CA projections against France macro decomposition for policy sensitivity analysis
- **Direction Consistency Index**: Track net growth/decline signals across sectors
- **ETD Workbench**: Generate and validate emerging task statements using AI

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Frontend (React)                        │
│  - Dashboard, ETD Workbench, Skills Analysis                │
│  - React Query for data fetching                            │
│  - Auto-refetch when computation completes                  │
└────────────────────────┬────────────────────────────────────┘
                         │ REST API
┌────────────────────────▼────────────────────────────────────┐
│                    Backend (FastAPI)                         │
│  - /api/v1/tasks (CRUD + push)                              │
│  - /api/v1/analysis/* (computed results)                    │
│  - /api/v1/etd/* (LLM generation/validation)               │
│  - Background task runner for recomputation                 │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│              Computation Pipeline                            │
│  1. Task Clustering (TF-IDF + KMeans k=20)                  │
│  2. Skill Name Mapping                                       │
│  3. LQ-Scaled Growth Projections                            │
│  4. Policy Caveat Overlay (CA vs France)                    │
│  5. Direction Consistency Index                              │
│  6. Cache results in PostgreSQL                             │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│                   PostgreSQL Database                        │
│  - emerging_tasks, occupations, industries                  │
│  - computed_results (cached analysis)                       │
│  - computation_runs (pipeline status)                       │
└─────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Node.js 20+ (for local frontend development)
- Python 3.12+ (for local backend development)
- OpenAI API key (for ETD generation)

### Using Docker Compose

```bash
# Clone and navigate
cd "Dynamic PowerTechsOS"

# Create environment file
cp backend/.env.example backend/.env
# Edit backend/.env and add your OPENAI_API_KEY

# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Access the app
# Frontend: http://localhost:5173
# Backend API: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

### Local Development

**Backend:**

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env with your settings

# Run database migrations
alembic upgrade head

# Start server
uvicorn main:app --reload
```

**Frontend:**

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

## Data Migration from v1

To import data from the original PowerTechsOS:

```bash
cd backend
python scripts/migrate_from_v1.py
```

This will:
- Import occupations and industries from ETD database
- Import technology trends
- Import emerging tasks (as validated)
- Import certifications from TypeScript files
- Import France macro decomposition from CSV files

## API Endpoints

### Tasks
- `GET /api/v1/tasks` - List all tasks (paginated)
- `GET /api/v1/tasks/{sector}` - Tasks by sector
- `POST /api/v1/tasks` - Push single task (triggers recompute)
- `POST /api/v1/tasks/batch` - Push multiple tasks
- `DELETE /api/v1/tasks/{id}` - Delete task (triggers recompute)

### Reference Data
- `GET /api/v1/occupations` - All occupations
- `GET /api/v1/industries` - All industries
- `GET /api/v1/tech-trends` - Technology trends
- `GET /api/v1/certifications` - Certifications
- `GET /api/v1/transitions` - Workforce transitions

### Analysis (Computed)
- `GET /api/v1/analysis/skill-growth` - Skill growth projections
- `GET /api/v1/analysis/policy-caveat` - Policy caveat overlay
- `GET /api/v1/analysis/macro-decomp/{sector}` - Macro decomposition
- `GET /api/v1/analysis/dci` - Direction Consistency Index
- `GET /api/v1/analysis/task-bridge/{sector}` - Task-to-skill bridges
- `GET /api/v1/analysis/status` - Computation pipeline status

### ETD Generation (LLM)
- `POST /api/v1/etd/generate` - Generate tasks with AI
- `POST /api/v1/etd/validate` - Validate tasks with AI

### Admin
- `POST /api/v1/admin/recompute` - Manually trigger recomputation

## How It Works: Push → Recompute → Display

1. **Push Tasks**: User generates tasks in ETD Workbench, validates them, clicks "Push"
2. **Save to Database**: Tasks are inserted into `emerging_tasks` table
3. **Invalidate Cache**: All `computed_results` marked as `is_valid=false`
4. **Background Recompute**: Pipeline runs asynchronously:
   - Cluster tasks (TF-IDF + KMeans)
   - Map to skill names
   - Compute LQ growth
   - Apply policy overlay
   - Calculate DCI
   - Cache results
5. **Frontend Polls**: React Query polls `/analysis/status`, auto-refetches when complete
6. **Display Fresh Data**: UI shows updated analysis with "stale" indicator during computation

## Configuration

Key environment variables (see `backend/.env.example`):

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://...` |
| `OPENAI_API_KEY` | OpenAI API key for ETD | Required |
| `CLUSTERING_K` | Number of skill clusters | `20` |
| `MIN_VALIDATION_SCORE` | Minimum score for task validation | `3.5` |
| `AUTO_RECOMPUTE_ON_PUSH` | Trigger pipeline on task push | `true` |

## Project Structure

```
Dynamic PowerTechsOS/
├── backend/
│   ├── api/               # FastAPI routes and schemas
│   ├── compute/           # Analysis pipeline
│   │   ├── pipeline.py    # Main orchestrator
│   │   ├── clustering.py  # TF-IDF + KMeans
│   │   ├── lq_forecaster.py
│   │   ├── policy_overlay.py
│   │   └── dci.py
│   ├── db/                # SQLAlchemy models + migrations
│   ├── scripts/           # Data migration
│   ├── main.py            # FastAPI app
│   └── config.py          # Settings
├── frontend/
│   ├── src/
│   │   ├── api/           # React Query hooks
│   │   ├── components/    # Shared UI components
│   │   ├── features/      # Feature modules
│   │   └── App.tsx
│   └── package.json
├── docker-compose.yml
└── README.md
```

## License

MIT
