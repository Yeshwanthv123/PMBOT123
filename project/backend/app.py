from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import os
from functools import wraps
import requests
import json

# Import AI Agents
from agents.agent_manager import AgentManager

app = Flask(__name__)

# Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'postgresql://username:password@localhost/pm_interview_db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', 'your-secret-key-change-in-production')
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(days=7)

# Initialize extensions
db = SQLAlchemy(app)
jwt = JWTManager(app)
CORS(app)

# Initialize AI Agent Manager
agent_manager = None

# Database Models
class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(255), nullable=True)  # Nullable for social logins
    experience = db.Column(db.String(20), nullable=True)
    current_role = db.Column(db.String(100), nullable=True)
    region = db.Column(db.String(50), nullable=True)
    auth_provider = db.Column(db.String(20), default='email')  # email, google, linkedin
    provider_id = db.Column(db.String(100), nullable=True)
    avatar_url = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    interview_sessions = db.relationship('InterviewSession', backref='user', lazy=True)
    job_descriptions = db.relationship('JobDescription', backref='user', lazy=True)

class Company(db.Model):
    __tablename__ = 'companies'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    keywords = db.Column(db.Text, nullable=True)  # JSON string of keywords
    logo_url = db.Column(db.String(255), nullable=True)
    color_scheme = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    interview_types = db.relationship('InterviewType', backref='company', lazy=True)

class InterviewType(db.Model):
    __tablename__ = 'interview_types'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=True)
    description = db.Column(db.Text, nullable=True)
    duration = db.Column(db.Integer, nullable=False)  # in minutes
    question_count = db.Column(db.Integer, nullable=False)
    skills = db.Column(db.Text, nullable=True)  # JSON string of skills
    icon = db.Column(db.String(50), nullable=True)
    color = db.Column(db.String(100), nullable=True)
    is_general = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class JobDescription(db.Model):
    __tablename__ = 'job_descriptions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(200), nullable=True)
    company_name = db.Column(db.String(100), nullable=True)
    content = db.Column(db.Text, nullable=False)
    extracted_skills = db.Column(db.Text, nullable=True)  # JSON string
    difficulty_level = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    interview_sessions = db.relationship('InterviewSession', backref='job_description', lazy=True)

class Question(db.Model):
    __tablename__ = 'questions'
    
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(50), nullable=False)  # behavioral, product_design, analytical, etc.
    category = db.Column(db.String(100), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    time_limit = db.Column(db.Integer, nullable=False)  # in seconds
    difficulty = db.Column(db.String(20), nullable=False)  # easy, medium, hard
    skills = db.Column(db.Text, nullable=True)  # JSON string of skills
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=True)
    is_jd_generated = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class InterviewSession(db.Model):
    __tablename__ = 'interview_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    interview_type_id = db.Column(db.Integer, db.ForeignKey('interview_types.id'), nullable=False)
    job_description_id = db.Column(db.Integer, db.ForeignKey('job_descriptions.id'), nullable=True)
    status = db.Column(db.String(20), default='in_progress')  # in_progress, completed, abandoned
    overall_score = db.Column(db.Float, nullable=True)
    start_time = db.Column(db.DateTime, default=datetime.utcnow)
    end_time = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    answers = db.relationship('Answer', backref='interview_session', lazy=True)
    skill_scores = db.relationship('SkillScore', backref='interview_session', lazy=True)
    interview_type = db.relationship('InterviewType', backref='sessions')

class Answer(db.Model):
    __tablename__ = 'answers'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('interview_sessions.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False)
    answer_text = db.Column(db.Text, nullable=False)
    time_spent = db.Column(db.Integer, nullable=False)  # in seconds
    is_voice_answer = db.Column(db.Boolean, default=False)
    confidence_score = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    question = db.relationship('Question', backref='answers')

class SkillScore(db.Model):
    __tablename__ = 'skill_scores'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('interview_sessions.id'), nullable=False)
    skill_name = db.Column(db.String(100), nullable=False)
    score = db.Column(db.Float, nullable=False)
    max_score = db.Column(db.Float, default=100)
    percentile = db.Column(db.Float, nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    industry_average = db.Column(db.Float, nullable=True)
    trend = db.Column(db.String(20), nullable=True)  # up, down, stable

# Helper Functions
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        if not user or user.email != 'admin@abhyas.com':  # Change this to your admin email
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated_function

def verify_social_token(provider, token):
    """Verify social media token and return user info"""
    # This is a mock implementation - replace with actual verification
    if provider == 'google':
        # Verify Google token
        return {
            'id': 'google_123',
            'email': 'user@gmail.com',
            'name': 'John Doe',
            'avatar_url': 'https://example.com/avatar.jpg'
        }
    elif provider == 'linkedin':
        # Verify LinkedIn token
        return {
            'id': 'linkedin_123',
            'email': 'user@linkedin.com',
            'name': 'Jane Smith',
            'avatar_url': 'https://example.com/avatar.jpg'
        }
    return None

# Authentication Routes
@app.route('/api/auth/register', methods=['POST'])
def register():
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get('email') or not data.get('name'):
            return jsonify({'error': 'Email and name are required'}), 400
        
        # Check if user already exists
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'User already exists'}), 409
        
        # Create new user
        user = User(
            email=data['email'],
            name=data['name'],
            password_hash=generate_password_hash(data['password']) if data.get('password') else None,
            auth_provider='email'
        )
        
        db.session.add(user)
        db.session.commit()
        
        # Create access token
        access_token = create_access_token(identity=user.id)
        
        return jsonify({
            'message': 'User created successfully',
            'access_token': access_token,
            'user': {
                'id': user.id,
                'email': user.email,
                'name': user.name,
                'experience': user.experience,
                'current_role': user.current_role,
                'region': user.region
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        
        if not data.get('email') or not data.get('password'):
            return jsonify({'error': 'Email and password are required'}), 400
        
        user = User.query.filter_by(email=data['email']).first()
        
        if not user or not check_password_hash(user.password_hash, data['password']):
            return jsonify({'error': 'Invalid credentials'}), 401
        
        if not user.is_active:
            return jsonify({'error': 'Account is deactivated'}), 401
        
        access_token = create_access_token(identity=user.id)
        
        return jsonify({
            'message': 'Login successful',
            'access_token': access_token,
            'user': {
                'id': user.id,
                'email': user.email,
                'name': user.name,
                'experience': user.experience,
                'current_role': user.current_role,
                'region': user.region
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/social-login', methods=['POST'])
def social_login():
    try:
        data = request.get_json()
        provider = data.get('provider')  # 'google' or 'linkedin'
        token = data.get('token')
        
        if not provider or not token:
            return jsonify({'error': 'Provider and token are required'}), 400
        
        # Verify token with provider (implement actual verification)
        user_info = verify_social_token(provider, token)
        if not user_info:
            return jsonify({'error': 'Invalid token'}), 401
        
        # Check if user exists
        user = User.query.filter_by(email=user_info['email']).first()
        
        if not user:
            # Create new user
            user = User(
                email=user_info['email'],
                name=user_info['name'],
                auth_provider=provider,
                provider_id=user_info.get('id'),
                avatar_url=user_info.get('avatar_url')
            )
            db.session.add(user)
            db.session.commit()
        
        access_token = create_access_token(identity=user.id)
        
        return jsonify({
            'message': 'Social login successful',
            'access_token': access_token,
            'user': {
                'id': user.id,
                'email': user.email,
                'name': user.name,
                'experience': user.experience,
                'current_role': user.current_role,
                'region': user.region
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# User Profile Routes
@app.route('/api/user/profile', methods=['GET'])
@jwt_required()
def get_profile():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        return jsonify({
            'user': {
                'id': user.id,
                'email': user.email,
                'name': user.name,
                'experience': user.experience,
                'current_role': user.current_role,
                'region': user.region,
                'auth_provider': user.auth_provider,
                'avatar_url': user.avatar_url,
                'created_at': user.created_at.isoformat()
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/user/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        
        # Update allowed fields
        if 'name' in data:
            user.name = data['name']
        if 'experience' in data:
            user.experience = data['experience']
        if 'current_role' in data:
            user.current_role = data['current_role']
        if 'region' in data:
            user.region = data['region']
        
        user.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'message': 'Profile updated successfully',
            'user': {
                'id': user.id,
                'email': user.email,
                'name': user.name,
                'experience': user.experience,
                'current_role': user.current_role,
                'region': user.region
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# Company Routes
@app.route('/api/companies', methods=['GET'])
def get_companies():
    try:
        search = request.args.get('search', '').strip()
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        
        query = Company.query.filter_by(is_active=True)
        
        if search:
            search_filter = db.or_(
                Company.name.ilike(f'%{search}%'),
                Company.category.ilike(f'%{search}%'),
                Company.keywords.ilike(f'%{search}%')
            )
            query = query.filter(search_filter)
        
        companies = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'companies': [{
                'id': company.id,
                'name': company.name,
                'category': company.category,
                'keywords': json.loads(company.keywords) if company.keywords else [],
                'logo_url': company.logo_url,
                'color_scheme': company.color_scheme,
                'description': company.description
            } for company in companies.items],
            'pagination': {
                'page': companies.page,
                'pages': companies.pages,
                'per_page': companies.per_page,
                'total': companies.total
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/companies', methods=['POST'])
@jwt_required()
@admin_required
def create_company():
    try:
        data = request.get_json()
        
        if not data.get('name') or not data.get('category'):
            return jsonify({'error': 'Name and category are required'}), 400
        
        company = Company(
            name=data['name'],
            category=data['category'],
            keywords=json.dumps(data.get('keywords', [])),
            logo_url=data.get('logo_url'),
            color_scheme=data.get('color_scheme'),
            description=data.get('description')
        )
        
        db.session.add(company)
        db.session.commit()
        
        return jsonify({
            'message': 'Company created successfully',
            'company': {
                'id': company.id,
                'name': company.name,
                'category': company.category
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# Job Description Routes
@app.route('/api/job-descriptions', methods=['POST'])
@jwt_required()
def create_job_description():
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        if not data.get('content'):
            return jsonify({'error': 'Job description content is required'}), 400
        
        # Extract skills and analyze JD using AI agents
        extracted_skills = []
        difficulty_level = 'medium'
        
        if agent_manager and agent_manager.question_agent:
            try:
                # Use AI to extract skills from JD
                import openai
                prompt = f"""
                Analyze this job description and extract the top 6 most important skills required:
                
                {data['content']}
                
                Return only a JSON array of skill names, e.g., ["Product Strategy", "Analytics", "Leadership"]
                """
                
                response = agent_manager.question_agent.openai_client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "You are an expert at analyzing job descriptions."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=200
                )
                
                skills_text = response.choices[0].message.content
                extracted_skills = json.loads(skills_text)
                
                # Determine difficulty based on seniority keywords
                content_lower = data['content'].lower()
                if any(keyword in content_lower for keyword in ['senior', 'lead', 'principal', 'director']):
                    difficulty_level = 'hard'
                elif any(keyword in content_lower for keyword in ['junior', 'associate', 'entry']):
                    difficulty_level = 'easy'
                    
            except Exception as e:
                print(f"AI skill extraction failed: {e}")
                # Fallback to basic extraction
                extracted_skills = ['Product Strategy', 'Execution', 'Communication']
        
        jd = JobDescription(
            user_id=user_id,
            title=data.get('title'),
            company_name=data.get('company_name'),
            content=data['content'],
            extracted_skills=json.dumps(extracted_skills),
            difficulty_level=difficulty_level
        )
        
        db.session.add(jd)
        db.session.commit()
        
        return jsonify({
            'message': 'Job description saved successfully',
            'job_description': {
                'id': jd.id,
                'title': jd.title,
                'company_name': jd.company_name,
                'extracted_skills': extracted_skills,
                'difficulty_level': jd.difficulty_level,
                'created_at': jd.created_at.isoformat()
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/job-descriptions', methods=['GET'])
@jwt_required()
def get_job_descriptions():
    try:
        user_id = get_jwt_identity()
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 10))
        
        jds = JobDescription.query.filter_by(user_id=user_id).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'job_descriptions': [{
                'id': jd.id,
                'title': jd.title,
                'company_name': jd.company_name,
                'extracted_skills': json.loads(jd.extracted_skills) if jd.extracted_skills else [],
                'difficulty_level': jd.difficulty_level,
                'created_at': jd.created_at.isoformat()
            } for jd in jds.items],
            'pagination': {
                'page': jds.page,
                'pages': jds.pages,
                'per_page': jds.per_page,
                'total': jds.total
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Questions Routes with AI Agent Integration
@app.route('/api/questions', methods=['GET'])
@jwt_required()
def get_questions():
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        interview_type_id = request.args.get('interview_type_id')
        company_id = request.args.get('company_id')
        jd_id = request.args.get('job_description_id')
        
        # Get company name if company_id provided
        company_name = None
        if company_id:
            company = Company.query.get(company_id)
            company_name = company.name if company else None
        
        # Use AI Agent to generate questions
        if agent_manager:
            questions = agent_manager.generate_interview_questions(
                company=company_name,
                experience=user.experience or "3-5",
                region=user.region or "North America",
                job_description_id=int(jd_id) if jd_id else None,
                count=10
            )
            
            # Store generated questions in database for future reference
            stored_questions = []
            for q_data in questions:
                if q_data.get('source') in ['ai_generated', 'job_description']:
                    question = Question(
                        type=q_data['type'],
                        category=q_data['category'],
                        question_text=q_data['question_text'],
                        time_limit=q_data['time_limit'],
                        difficulty=q_data['difficulty'],
                        skills=json.dumps(q_data['skills']),
                        company_id=int(company_id) if company_id else None,
                        is_jd_generated=q_data.get('source') == 'job_description'
                    )
                    db.session.add(question)
                    stored_questions.append(question)
            
            try:
                db.session.commit()
                # Update questions with database IDs
                for i, question in enumerate(stored_questions):
                    if i < len(questions):
                        questions[i]['id'] = question.id
            except Exception as e:
                db.session.rollback()
                print(f"Error storing questions: {e}")
            
            return jsonify({'questions': questions}), 200
        
        # Fallback to database questions if AI agent not available
        query = Question.query.filter_by(is_active=True)
        
        if jd_id:
            # Get JD-generated questions
            query = query.filter_by(is_jd_generated=True)
        elif company_id:
            # Get company-specific questions
            query = query.filter_by(company_id=company_id)
        else:
            # Get general questions
            query = query.filter_by(company_id=None)
        
        questions = query.limit(10).all()
        
        return jsonify({
            'questions': [{
                'id': q.id,
                'type': q.type,
                'category': q.category,
                'question_text': q.question_text,
                'time_limit': q.time_limit,
                'difficulty': q.difficulty,
                'skills': json.loads(q.skills) if q.skills else []
            } for q in questions]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Interview Session Routes
@app.route('/api/interview-sessions', methods=['POST'])
@jwt_required()
def start_interview_session():
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        if not data.get('interview_type_id'):
            return jsonify({'error': 'Interview type ID is required'}), 400
        
        session = InterviewSession(
            user_id=user_id,
            interview_type_id=data['interview_type_id'],
            job_description_id=data.get('job_description_id'),
            status='in_progress'
        )
        
        db.session.add(session)
        db.session.commit()
        
        return jsonify({
            'message': 'Interview session started',
            'session': {
                'id': session.id,
                'status': session.status,
                'start_time': session.start_time.isoformat()
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/interview-sessions/<int:session_id>/answers', methods=['POST'])
@jwt_required()
def submit_answer(session_id):
    try:
        user_id = get_jwt_identity()
        session = InterviewSession.query.filter_by(
            id=session_id, user_id=user_id
        ).first()
        
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        data = request.get_json()
        
        if not data.get('question_id') or not data.get('answer_text'):
            return jsonify({'error': 'Question ID and answer text are required'}), 400
        
        answer = Answer(
            session_id=session_id,
            question_id=data['question_id'],
            answer_text=data['answer_text'],
            time_spent=data.get('time_spent', 0),
            is_voice_answer=data.get('is_voice_answer', False),
            confidence_score=data.get('confidence_score')
        )
        
        db.session.add(answer)
        db.session.commit()
        
        return jsonify({
            'message': 'Answer submitted successfully',
            'answer_id': answer.id
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/interview-sessions/<int:session_id>/complete', methods=['POST'])
@jwt_required()
def complete_interview_session(session_id):
    try:
        user_id = get_jwt_identity()
        session = InterviewSession.query.filter_by(
            id=session_id, user_id=user_id
        ).first()
        
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        # Get all answers for this session
        answers = Answer.query.filter_by(session_id=session_id).all()
        
        if not answers:
            return jsonify({'error': 'No answers found for this session'}), 400
        
        # Prepare answers for AI evaluation
        answer_data = []
        for answer in answers:
            question = answer.question
            answer_data.append({
                'question_id': question.id,
                'answer_text': answer.answer_text,
                'question_text': question.question_text,
                'question_type': question.type,
                'skills': json.loads(question.skills) if question.skills else [],
                'time_spent': answer.time_spent,
                'difficulty': question.difficulty
            })
        
        # Use AI Agent Manager to process complete interview
        if agent_manager:
            results = agent_manager.process_complete_interview(user_id, session_id, answer_data)
            
            return jsonify({
                'message': 'Interview session completed successfully',
                'session_id': session_id,
                'results': results
            }), 200
        else:
            # Fallback processing without AI
            session.status = 'completed'
            session.end_time = datetime.utcnow()
            session.overall_score = 75.0  # Default score
            db.session.commit()
            
            return jsonify({
                'message': 'Interview session completed successfully',
                'session_id': session_id
            }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# Results and Analytics Routes with AI Integration
@app.route('/api/interview-sessions/<int:session_id>/results', methods=['GET'])
@jwt_required()
def get_interview_results(session_id):
    try:
        user_id = get_jwt_identity()
        session = InterviewSession.query.filter_by(
            id=session_id, user_id=user_id, status='completed'
        ).first()
        
        if not session:
            return jsonify({'error': 'Completed session not found'}), 404
        
        # Get skill scores
        skill_scores = SkillScore.query.filter_by(session_id=session_id).all()
        
        # Get AI-powered benchmark data
        benchmark_data = {}
        if agent_manager:
            benchmark_data = agent_manager.benchmark_user_performance(user_id, session_id)
        
        return jsonify({
            'session_id': session_id,
            'overall_score': session.overall_score,
            'skill_scores': [{
                'skill': score.skill_name,
                'score': score.score,
                'max_score': score.max_score,
                'percentile': score.percentile,
                'feedback': score.feedback,
                'industry_average': score.industry_average,
                'trend': score.trend
            } for score in skill_scores],
            'benchmark_data': benchmark_data,
            'start_time': session.start_time.isoformat(),
            'end_time': session.end_time.isoformat() if session.end_time else None
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/user/interview-history', methods=['GET'])
@jwt_required()
def get_interview_history():
    try:
        user_id = get_jwt_identity()
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 10))
        
        sessions = InterviewSession.query.filter_by(
            user_id=user_id
        ).order_by(InterviewSession.start_time.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'sessions': [{
                'id': session.id,
                'interview_type': {
                    'name': session.interview_type.name,
                    'company': session.interview_type.company.name if session.interview_type.company else None
                },
                'status': session.status,
                'overall_score': session.overall_score,
                'start_time': session.start_time.isoformat(),
                'end_time': session.end_time.isoformat() if session.end_time else None
            } for session in sessions.items],
            'pagination': {
                'page': sessions.page,
                'pages': sessions.pages,
                'per_page': sessions.per_page,
                'total': sessions.total
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/user/analytics', methods=['GET'])
@jwt_required()
def get_user_analytics():
    try:
        user_id = get_jwt_identity()
        
        # Get user's completed sessions
        completed_sessions = InterviewSession.query.filter_by(
            user_id=user_id, status='completed'
        ).all()
        
        if not completed_sessions:
            return jsonify({
                'total_interviews': 0,
                'average_score': 0,
                'improvement_rate': 0,
                'skills_progress': []
            }), 200
        
        # Calculate analytics
        total_interviews = len(completed_sessions)
        average_score = sum(s.overall_score for s in completed_sessions if s.overall_score) / total_interviews
        
        # Calculate improvement rate
        if total_interviews >= 2:
            first_score = completed_sessions[-1].overall_score  # Oldest
            last_score = completed_sessions[0].overall_score   # Newest
            improvement_rate = ((last_score - first_score) / first_score) * 100 if first_score and first_score > 0 else 0
        else:
            improvement_rate = 0
        
        # Get skills progress using AI benchmarking if available
        skills_progress = {}
        if agent_manager and agent_manager.benchmarking_agent:
            try:
                trend_analysis = agent_manager.benchmarking_agent._analyze_user_trends(user_id)
                skills_progress = trend_analysis
            except Exception as e:
                print(f"Error getting trend analysis: {e}")
        
        return jsonify({
            'total_interviews': total_interviews,
            'average_score': round(average_score, 2),
            'improvement_rate': round(improvement_rate, 2),
            'skills_progress': skills_progress,
            'recent_sessions': [{
                'id': session.id,
                'score': session.overall_score,
                'date': session.start_time.isoformat()
            } for session in completed_sessions[:5]]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# AI Agent Status Route
@app.route('/api/agents/status', methods=['GET'])
@jwt_required()
def get_agent_status():
    try:
        if agent_manager:
            status = agent_manager.get_agent_status()
        else:
            status = {
                'question_agent': False,
                'evaluation_agent': False,
                'benchmarking_agent': False,
                'openai_configured': False,
                'pinecone_configured': False,
                'weaviate_configured': False
            }
        
        return jsonify({
            'agent_status': status,
            'message': 'AI agents are ready' if all(status.values()) else 'Some AI features may be limited'
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Initialize database and AI agents
@app.before_first_request
def create_tables():
    global agent_manager
    
    db.create_all()
    seed_initial_data()
    
    # Initialize AI Agent Manager
    try:
        agent_config = {
            'OPENAI_API_KEY': os.getenv('OPENAI_API_KEY'),
            'PINECONE_API_KEY': os.getenv('PINECONE_API_KEY'),
            'WEAVIATE_URL': os.getenv('WEAVIATE_URL')
        }
        agent_manager = AgentManager(db.session, agent_config)
        print("AI Agent Manager initialized successfully")
    except Exception as e:
        print(f"Warning: AI Agent Manager initialization failed: {e}")
        print("AI features will be limited")

def seed_initial_data():
    """Seed initial data if tables are empty"""
    if Company.query.count() == 0:
        companies_data = [
            {
                'name': 'Google',
                'category': 'Tech',
                'keywords': json.dumps(['google', 'alphabet', 'search', 'android', 'chrome']),
                'color_scheme': 'from-red-500 to-yellow-500'
            },
            {
                'name': 'Meta',
                'category': 'Social Media',
                'keywords': json.dumps(['meta', 'facebook', 'instagram', 'whatsapp', 'social']),
                'color_scheme': 'from-blue-600 to-purple-600'
            },
            {
                'name': 'Amazon',
                'category': 'E-commerce',
                'keywords': json.dumps(['amazon', 'aws', 'ecommerce', 'cloud', 'retail']),
                'color_scheme': 'from-orange-500 to-yellow-500'
            }
        ]
        
        for company_data in companies_data:
            company = Company(**company_data)
            db.session.add(company)
        
        db.session.commit()
    
    if Question.query.count() == 0:
        questions_data = [
            {
                'type': 'product_design',
                'category': 'Product Strategy',
                'question_text': 'Design a product for people who are new to a city. Walk me through your approach.',
                'time_limit': 300,
                'difficulty': 'medium',
                'skills': json.dumps(['Product Strategy', 'User Research', 'Design Thinking'])
            },
            {
                'type': 'analytical',
                'category': 'Data Analysis',
                'question_text': 'Instagram Stories engagement has dropped 15% over the last month. How would you investigate and address this?',
                'time_limit': 240,
                'difficulty': 'hard',
                'skills': json.dumps(['Analytics', 'Problem Solving', 'Hypothesis Testing'])
            },
            {
                'type': 'behavioral',
                'category': 'Leadership',
                'question_text': 'Tell me about a time when you had to influence a team without having direct authority over them.',
                'time_limit': 180,
                'difficulty': 'medium',
                'skills': json.dumps(['Leadership', 'Communication', 'Influence'])
            }
        ]
        
        for question_data in questions_data:
            question = Question(**question_data)
            db.session.add(question)
        
        db.session.commit()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)