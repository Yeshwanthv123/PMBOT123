# PM Interview Bot Backend with AI Agents

A comprehensive Flask-based REST API with integrated AI agents for intelligent question generation, answer evaluation, and peer benchmarking.

## 🤖 AI Agents Overview

### 1. Question Agent
**Purpose**: Generates and retrieves interview questions intelligently

**Features**:
- **Multi-source Question Generation**: Pulls from database, AI generation, and web scraping
- **Embedding Similarity**: Uses OpenAI embeddings to avoid duplicate questions
- **Vector Storage**: Stores questions in Pinecone/Weaviate for semantic search
- **Company-specific Questions**: Tailors questions based on target company
- **JD-based Generation**: Creates custom questions from job descriptions
- **Experience-level Adaptation**: Adjusts difficulty based on candidate experience

**Tools Used**:
- OpenAI GPT-4 for question generation
- OpenAI text-embedding-ada-002 for similarity detection
- Pinecone/Weaviate for vector storage
- Web scraping from Glassdoor, PM interview sites

### 2. Evaluation Agent
**Purpose**: Evaluates user answers using AI with structured rubrics

**Features**:
- **Multi-dimensional Scoring**: Evaluates clarity, structure, strategic thinking, business empathy, communication
- **Framework Detection**: Identifies use of STAR, CIRCLES, RICE, etc.
- **Skill-specific Assessment**: Evaluates individual PM skills
- **Structured Output**: Uses Pydantic models for consistent evaluation format
- **Rubric-based Consistency**: Combines AI evaluation with rule-based scoring
- **Actionable Feedback**: Provides specific improvement recommendations

**Evaluation Criteria**:
- **Clarity** (0-10): Communication effectiveness and logical flow
- **Structure** (0-10): Framework usage and organization
- **Strategic Thinking** (0-10): Long-term vision and market understanding
- **Business Empathy** (0-10): Understanding of business and user needs
- **Communication** (0-10): Persuasiveness and engagement

### 3. Benchmarking Agent
**Purpose**: Compares user performance with peer groups using statistical analysis

**Features**:
- **Multi-dimensional Peer Groups**: Region, experience, role, combined groups
- **Statistical Analysis**: Percentile calculations, trend analysis, consistency metrics
- **Market Insights**: Regional and experience-level market analysis
- **Skill Benchmarking**: Individual skill comparison with peers
- **Trend Analysis**: Performance improvement tracking over time
- **Competitive Positioning**: Determines user's competitive standing

**Peer Comparison Groups**:
- **Overall**: All candidates
- **Regional**: Same geographic region
- **Experience**: Same experience level
- **Role**: Similar role categories
- **Combined**: Region + experience intersection

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- PostgreSQL 12+
- OpenAI API key (required for AI features)
- Pinecone/Weaviate (optional for enhanced question storage)

### Installation

1. **Install Dependencies**
```bash
cd backend
pip install -r requirements.txt
```

2. **Environment Setup**
```bash
cp .env.example .env
# Edit .env with your API keys and database credentials
```

3. **Required Environment Variables**
```bash
# Essential
DATABASE_URL=postgresql://username:password@localhost/pm_interview_db
JWT_SECRET_KEY=your-jwt-secret-key
OPENAI_API_KEY=your-openai-api-key

# Optional (for enhanced features)
PINECONE_API_KEY=your-pinecone-api-key
WEAVIATE_URL=http://localhost:8080
```

4. **Database Setup**
```bash
# Create PostgreSQL database
createdb pm_interview_db

# Run the application (tables will be created automatically)
python run.py
```

## 🧠 AI Agent Integration

### Question Generation Flow
```python
# Example: Generate questions for Google PM interview
questions = agent_manager.generate_interview_questions(
    company="Google",
    experience="3-5",
    region="North America",
    job_description_id=123,  # Optional
    count=10
)
```

### Answer Evaluation Flow
```python
# Example: Evaluate a behavioral answer
evaluation = agent_manager.evaluate_interview_answer(
    answer_text="In my previous role at XYZ Corp...",
    question_text="Tell me about a time you influenced without authority",
    question_type="behavioral",
    skills=["Leadership", "Communication", "Influence"],
    time_spent=180,
    difficulty="medium"
)
```

### Benchmarking Flow
```python
# Example: Benchmark user performance
benchmark = agent_manager.benchmark_user_performance(
    user_id=123,
    session_id=456
)
```

## 📊 API Endpoints with AI Integration

### Enhanced Question Generation
```http
GET /api/questions?company_id=1&job_description_id=2
Authorization: Bearer <token>
```

**Response includes AI-generated questions**:
```json
{
  "questions": [
    {
      "id": 1,
      "type": "behavioral",
      "question_text": "Tell me about a time...",
      "skills": ["Leadership", "Communication"],
      "source": "ai_generated",
      "company": "Google",
      "difficulty": "medium"
    }
  ]
}
```

### AI-Powered Interview Completion
```http
POST /api/interview-sessions/{id}/complete
Authorization: Bearer <token>
```

**Response includes comprehensive AI analysis**:
```json
{
  "session_id": 123,
  "results": {
    "overall_evaluation": {
      "overall_score": 82.5,
      "total_questions": 8
    },
    "answer_evaluations": [
      {
        "evaluation": {
          "overall_score": 8.5,
          "clarity_score": 9.0,
          "structure_score": 8.0,
          "framework_usage": "STAR",
          "strengths": ["Clear communication", "Good examples"],
          "improvements": ["Add more strategic thinking"],
          "skill_evaluations": [...]
        }
      }
    ],
    "benchmark_results": {
      "overall_percentile": 78.5,
      "competitive_position": "Strong Candidate",
      "comparison_insights": [...],
      "skill_benchmarks": {...}
    },
    "recommendations": [
      "Focus on improving strategic thinking",
      "Practice more product design scenarios"
    ]
  }
}
```

### Enhanced Results with Benchmarking
```http
GET /api/interview-sessions/{id}/results
Authorization: Bearer <token>
```

**Response includes peer comparison**:
```json
{
  "session_id": 123,
  "overall_score": 82.5,
  "skill_scores": [...],
  "benchmark_data": {
    "overall_percentile": 78.5,
    "region_percentile": 82.0,
    "experience_percentile": 75.0,
    "competitive_position": "Strong Candidate",
    "peer_groups": {
      "overall": {
        "sample_size": 2847,
        "avg_score": 76.2,
        "percentile_90": 88.5
      }
    },
    "skill_benchmarks": {
      "Product Strategy": {
        "user_score": 85.0,
        "peer_average": 78.5,
        "percentile": 82.0,
        "rank": "Strong"
      }
    }
  }
}
```

## 🔧 Configuration Options

### AI Agent Configuration
```python
# In your .env file
OPENAI_API_KEY=sk-...                    # Required for all AI features
PINECONE_API_KEY=...                     # Optional: Enhanced question storage
WEAVIATE_URL=http://localhost:8080       # Optional: Alternative vector DB
```

### Agent Customization
```python
# Custom agent initialization
agent_config = {
    'OPENAI_API_KEY': 'your-key',
    'question_sources': [
        'https://custom-source.com',
        'https://another-source.com'
    ],
    'embedding_model': 'text-embedding-ada-002',
    'evaluation_model': 'gpt-4'
}

agent_manager = AgentManager(db.session, agent_config)
```

## 📈 Performance Monitoring

### Agent Status Endpoint
```http
GET /api/agents/status
Authorization: Bearer <token>
```

**Response**:
```json
{
  "agent_status": {
    "question_agent": true,
    "evaluation_agent": true,
    "benchmarking_agent": true,
    "openai_configured": true,
    "pinecone_configured": false,
    "weaviate_configured": false
  },
  "message": "AI agents are ready"
}
```

## 🛡️ Error Handling & Fallbacks

The system includes comprehensive fallback mechanisms:

1. **Question Generation Fallback**: Uses database questions if AI fails
2. **Evaluation Fallback**: Uses rule-based scoring if AI unavailable
3. **Benchmarking Fallback**: Uses statistical averages if insufficient data
4. **Graceful Degradation**: Core functionality works without AI agents

## 🔍 Monitoring & Debugging

### Logging
```python
import logging
logging.basicConfig(level=logging.INFO)

# Agent-specific logging
logger = logging.getLogger('agents.question_agent')
logger.info("Question generation completed")
```

### Performance Metrics
- Question generation time
- Evaluation processing time
- Benchmark calculation time
- API response times
- Agent success/failure rates

## 🚀 Production Deployment

### Docker Deployment
```dockerfile
FROM python:3.9-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "app:app"]
```

### Environment Variables for Production
```bash
# Production settings
FLASK_ENV=production
DATABASE_URL=postgresql://prod-user:password@prod-db:5432/pm_interview_db
OPENAI_API_KEY=sk-prod-key...
JWT_SECRET_KEY=super-secure-production-key
```

## 📚 Advanced Features

### Custom Question Sources
Add your own question sources by extending the QuestionAgent:

```python
class CustomQuestionAgent(QuestionAgent):
    def _scrape_questions(self, company, count):
        # Add custom scraping logic
        return custom_questions
```

### Custom Evaluation Rubrics
Extend evaluation criteria:

```python
custom_rubrics = {
    'technical_depth': {
        'excellent': (9, 10, "Deep technical understanding"),
        'good': (7, 8, "Good technical knowledge"),
        # ...
    }
}
```

### Advanced Benchmarking
Add custom peer group definitions:

```python
custom_peer_groups = {
    'startup_experience': {
        'filters': {'company_size': 'startup'},
        'min_sample': 15
    }
}
```

This AI-powered backend provides a comprehensive, intelligent interview preparation system that adapts to user needs and provides personalized, data-driven feedback for continuous improvement.