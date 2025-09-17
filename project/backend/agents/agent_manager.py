"""
Agent Manager - Orchestrates all AI agents
Coordinates Question, Evaluation, and Benchmarking agents
"""
import logging
from typing import Dict, List, Optional
import os
from datetime import datetime

from .question_agent import QuestionAgent
from .evaluation_agent import EvaluationAgent
from .benchmarking_agent import BenchmarkingAgent

logger = logging.getLogger(__name__)

class AgentManager:
    def __init__(self, db_session, config: Dict = None):
        """
        Initialize Agent Manager with all AI agents
        
        Args:
            db_session: SQLAlchemy database session
            config: Configuration dictionary with API keys and settings
        """
        self.db = db_session
        self.config = config or {}
        
        # Initialize agents
        self.question_agent = None
        self.evaluation_agent = None
        self.benchmarking_agent = None
        
        self._initialize_agents()
    
    def _initialize_agents(self):
        """Initialize all AI agents with proper configuration"""
        try:
            # Get API keys from config or environment
            openai_api_key = self.config.get('OPENAI_API_KEY') or os.getenv('OPENAI_API_KEY')
            pinecone_api_key = self.config.get('PINECONE_API_KEY') or os.getenv('PINECONE_API_KEY')
            weaviate_url = self.config.get('WEAVIATE_URL') or os.getenv('WEAVIATE_URL')
            
            if not openai_api_key:
                logger.warning("OpenAI API key not found. AI features will be limited.")
                return
            
            # Initialize Question Agent
            self.question_agent = QuestionAgent(
                openai_api_key=openai_api_key,
                pinecone_api_key=pinecone_api_key,
                weaviate_url=weaviate_url
            )
            
            # Initialize Evaluation Agent
            self.evaluation_agent = EvaluationAgent(
                openai_api_key=openai_api_key
            )
            
            # Initialize Benchmarking Agent
            self.benchmarking_agent = BenchmarkingAgent(
                db_session=self.db
            )
            
            logger.info("All AI agents initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing agents: {str(e)}")
    
    def generate_interview_questions(self, company: Optional[str] = None, 
                                   experience: str = "3-5", region: str = "North America",
                                   job_description_id: Optional[int] = None,
                                   count: int = 10) -> List[Dict]:
        """
        Generate interview questions using Question Agent
        
        Args:
            company: Target company name
            experience: Experience level
            region: Geographic region
            job_description_id: Job description ID for custom questions
            count: Number of questions to generate
            
        Returns:
            List of generated questions
        """
        try:
            if not self.question_agent:
                logger.warning("Question agent not initialized, using fallback")
                return self._get_fallback_questions(count)
            
            # If job description provided, incorporate it
            if job_description_id:
                jd_content = self._get_job_description_content(job_description_id)
                if jd_content:
                    # Generate JD-specific questions
                    jd_questions = self._generate_jd_questions(jd_content, count // 2)
                    general_questions = self.question_agent.generate_questions(
                        company=company, experience=experience, region=region, count=count - len(jd_questions)
                    )
                    return jd_questions + general_questions
            
            # Generate regular questions
            return self.question_agent.generate_questions(
                company=company, experience=experience, region=region, count=count
            )
            
        except Exception as e:
            logger.error(f"Error generating questions: {str(e)}")
            return self._get_fallback_questions(count)
    
    def evaluate_interview_answer(self, answer_text: str, question_text: str,
                                question_type: str, skills: List[str],
                                time_spent: int, difficulty: str = "medium") -> Dict:
        """
        Evaluate interview answer using Evaluation Agent
        
        Args:
            answer_text: User's answer
            question_text: Original question
            question_type: Type of question
            skills: Skills being evaluated
            time_spent: Time spent on answer
            difficulty: Question difficulty
            
        Returns:
            Comprehensive evaluation results
        """
        try:
            if not self.evaluation_agent:
                logger.warning("Evaluation agent not initialized, using fallback")
                return self._get_fallback_evaluation(answer_text, skills)
            
            return self.evaluation_agent.evaluate_answer(
                answer_text=answer_text,
                question_text=question_text,
                question_type=question_type,
                skills=skills,
                time_spent=time_spent,
                difficulty=difficulty
            )
            
        except Exception as e:
            logger.error(f"Error evaluating answer: {str(e)}")
            return self._get_fallback_evaluation(answer_text, skills)
    
    def benchmark_user_performance(self, user_id: int, session_id: int) -> Dict:
        """
        Benchmark user performance using Benchmarking Agent
        
        Args:
            user_id: User ID
            session_id: Interview session ID
            
        Returns:
            Comprehensive benchmark results
        """
        try:
            if not self.benchmarking_agent:
                logger.warning("Benchmarking agent not initialized, using fallback")
                return self._get_fallback_benchmark()
            
            result = self.benchmarking_agent.benchmark_user_performance(user_id, session_id)
            
            # Convert dataclass to dictionary for JSON serialization
            return {
                'user_score': result.user_score,
                'overall_percentile': result.overall_percentile,
                'region_percentile': result.region_percentile,
                'experience_percentile': result.experience_percentile,
                'role_percentile': result.role_percentile,
                'comparison_insights': result.comparison_insights,
                'improvement_opportunities': result.improvement_opportunities,
                'competitive_position': result.competitive_position,
                'skill_benchmarks': result.skill_benchmarks,
                'trend_analysis': result.trend_analysis,
                'peer_groups': {
                    name: {
                        'region': group.region,
                        'experience': group.experience,
                        'role_category': group.role_category,
                        'sample_size': group.sample_size,
                        'avg_score': group.avg_score,
                        'median_score': group.median_score,
                        'percentile_90': group.percentile_90
                    } for name, group in result.peer_groups.items()
                }
            }
            
        except Exception as e:
            logger.error(f"Error benchmarking performance: {str(e)}")
            return self._get_fallback_benchmark()
    
    def process_complete_interview(self, user_id: int, session_id: int, 
                                 answers: List[Dict]) -> Dict:
        """
        Process complete interview with all agents
        
        Args:
            user_id: User ID
            session_id: Interview session ID
            answers: List of answer dictionaries
            
        Returns:
            Complete interview results with evaluations and benchmarks
        """
        try:
            results = {
                'session_id': session_id,
                'user_id': user_id,
                'processed_at': datetime.utcnow().isoformat(),
                'answer_evaluations': [],
                'overall_evaluation': {},
                'benchmark_results': {},
                'skill_scores': {},
                'recommendations': []
            }
            
            # Step 1: Evaluate each answer
            total_score = 0
            skill_scores = {}
            
            for answer_data in answers:
                evaluation = self.evaluate_interview_answer(
                    answer_text=answer_data['answer_text'],
                    question_text=answer_data['question_text'],
                    question_type=answer_data['question_type'],
                    skills=answer_data['skills'],
                    time_spent=answer_data['time_spent'],
                    difficulty=answer_data.get('difficulty', 'medium')
                )
                
                results['answer_evaluations'].append({
                    'question_id': answer_data.get('question_id'),
                    'evaluation': evaluation
                })
                
                total_score += evaluation['overall_score']
                
                # Aggregate skill scores
                for skill_eval in evaluation.get('skill_evaluations', []):
                    skill_name = skill_eval['skill_name']
                    if skill_name not in skill_scores:
                        skill_scores[skill_name] = []
                    skill_scores[skill_name].append(skill_eval['score'])
            
            # Step 2: Calculate overall scores
            overall_score = total_score / len(answers) if answers else 0
            
            # Average skill scores
            averaged_skill_scores = {}
            for skill, scores in skill_scores.items():
                averaged_skill_scores[skill] = {
                    'score': sum(scores) / len(scores),
                    'count': len(scores),
                    'max_score': max(scores),
                    'min_score': min(scores)
                }
            
            results['overall_evaluation'] = {
                'overall_score': overall_score,
                'total_questions': len(answers),
                'average_time_per_question': sum(a['time_spent'] for a in answers) / len(answers) if answers else 0
            }
            
            results['skill_scores'] = averaged_skill_scores
            
            # Step 3: Update database with scores
            self._update_session_scores(session_id, overall_score, averaged_skill_scores)
            
            # Step 4: Get benchmark results
            benchmark_results = self.benchmark_user_performance(user_id, session_id)
            results['benchmark_results'] = benchmark_results
            
            # Step 5: Generate recommendations
            recommendations = self._generate_recommendations(
                overall_score, averaged_skill_scores, benchmark_results
            )
            results['recommendations'] = recommendations
            
            return results
            
        except Exception as e:
            logger.error(f"Error processing complete interview: {str(e)}")
            return {
                'session_id': session_id,
                'error': 'Failed to process interview results',
                'processed_at': datetime.utcnow().isoformat()
            }
    
    def _get_job_description_content(self, jd_id: int) -> Optional[str]:
        """Get job description content from database"""
        try:
            from app import JobDescription
            
            jd = self.db.query(JobDescription).filter_by(id=jd_id).first()
            return jd.content if jd else None
            
        except Exception as e:
            logger.error(f"Error getting job description: {str(e)}")
            return None
    
    def _generate_jd_questions(self, jd_content: str, count: int) -> List[Dict]:
        """Generate questions based on job description"""
        try:
            if not self.question_agent:
                return []
            
            # Use OpenAI to analyze JD and generate questions
            prompt = f"""
            Analyze this job description and generate {count} specific interview questions:
            
            {jd_content}
            
            Generate questions that test skills and requirements mentioned in the JD.
            Format as JSON array with fields: type, category, question_text, time_limit, difficulty, skills
            """
            
            import openai
            response = self.question_agent.openai_client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are an expert at creating job-specific interview questions."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=1500
            )
            
            import json
            questions_text = response.choices[0].message.content
            
            # Extract JSON
            start_idx = questions_text.find('[')
            end_idx = questions_text.rfind(']') + 1
            
            if start_idx != -1 and end_idx != -1:
                json_text = questions_text[start_idx:end_idx]
                questions = json.loads(json_text)
                
                # Add metadata
                for question in questions:
                    question['source'] = 'job_description'
                    question['jd_generated'] = True
                
                return questions[:count]
            
            return []
            
        except Exception as e:
            logger.error(f"Error generating JD questions: {str(e)}")
            return []
    
    def _update_session_scores(self, session_id: int, overall_score: float, skill_scores: Dict):
        """Update interview session with calculated scores"""
        try:
            from app import InterviewSession, SkillScore
            
            # Update session overall score
            session = self.db.query(InterviewSession).filter_by(id=session_id).first()
            if session:
                session.overall_score = overall_score
                session.status = 'completed'
                session.end_time = datetime.utcnow()
            
            # Create or update skill scores
            for skill_name, skill_data in skill_scores.items():
                existing_score = self.db.query(SkillScore).filter_by(
                    session_id=session_id, skill_name=skill_name
                ).first()
                
                if existing_score:
                    existing_score.score = skill_data['score']
                else:
                    skill_score = SkillScore(
                        session_id=session_id,
                        skill_name=skill_name,
                        score=skill_data['score'],
                        max_score=100.0,
                        percentile=50.0,  # Will be updated by benchmarking
                        feedback=f"Score: {skill_data['score']:.1f}/100"
                    )
                    self.db.add(skill_score)
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Error updating session scores: {str(e)}")
            self.db.rollback()
    
    def _generate_recommendations(self, overall_score: float, skill_scores: Dict, 
                                benchmark_results: Dict) -> List[str]:
        """Generate personalized recommendations"""
        recommendations = []
        
        try:
            # Overall performance recommendations
            if overall_score >= 85:
                recommendations.append("Excellent performance! Focus on maintaining consistency and exploring advanced PM topics.")
            elif overall_score >= 70:
                recommendations.append("Good performance with room for improvement. Focus on your weaker skills.")
            elif overall_score >= 55:
                recommendations.append("Average performance. Practice structured frameworks and prepare more examples.")
            else:
                recommendations.append("Significant improvement needed. Focus on fundamentals and practice regularly.")
            
            # Skill-specific recommendations
            if skill_scores:
                weak_skills = [skill for skill, data in skill_scores.items() if data['score'] < 65]
                strong_skills = [skill for skill, data in skill_scores.items() if data['score'] >= 80]
                
                if weak_skills:
                    recommendations.append(f"Focus on improving: {', '.join(weak_skills[:3])}")
                
                if strong_skills:
                    recommendations.append(f"Leverage your strengths in: {', '.join(strong_skills[:3])}")
            
            # Benchmark-based recommendations
            competitive_position = benchmark_results.get('competitive_position', '')
            if competitive_position == 'Needs Improvement':
                recommendations.append("Consider taking a PM course or bootcamp to improve fundamentals.")
            elif competitive_position == 'Top Performer':
                recommendations.append("You're performing excellently! Consider mentoring others or exploring specialized PM roles.")
            
            # Add improvement opportunities from benchmark
            improvement_opportunities = benchmark_results.get('improvement_opportunities', [])
            recommendations.extend(improvement_opportunities[:2])
            
            return recommendations[:5]  # Limit to top 5 recommendations
            
        except Exception as e:
            logger.error(f"Error generating recommendations: {str(e)}")
            return ["Continue practicing to improve your PM interview skills."]
    
    def _get_fallback_questions(self, count: int) -> List[Dict]:
        """Fallback questions when agent fails"""
        fallback_questions = [
            {
                'type': 'behavioral',
                'category': 'Leadership',
                'question_text': 'Tell me about a time when you had to influence a team without direct authority.',
                'time_limit': 180,
                'difficulty': 'medium',
                'skills': ['Leadership', 'Communication', 'Influence'],
                'source': 'fallback'
            },
            {
                'type': 'product_design',
                'category': 'Product Strategy',
                'question_text': 'Design a product for people who are new to a city.',
                'time_limit': 300,
                'difficulty': 'medium',
                'skills': ['Product Strategy', 'User Research', 'Design Thinking'],
                'source': 'fallback'
            },
            {
                'type': 'analytical',
                'category': 'Data Analysis',
                'question_text': 'How would you measure the success of a new feature launch?',
                'time_limit': 240,
                'difficulty': 'medium',
                'skills': ['Analytics', 'Metrics', 'Success Measurement'],
                'source': 'fallback'
            }
        ]
        
        return fallback_questions[:count]
    
    def _get_fallback_evaluation(self, answer_text: str, skills: List[str]) -> Dict:
        """Fallback evaluation when agent fails"""
        word_count = len(answer_text.split())
        
        if word_count > 150:
            score = 7.0
        elif word_count > 75:
            score = 6.0
        else:
            score = 4.0
        
        return {
            'overall_score': score,
            'clarity_score': score,
            'structure_score': score - 1,
            'strategic_thinking_score': score,
            'business_empathy_score': score,
            'communication_score': score,
            'skill_evaluations': [
                {
                    'skill_name': skill,
                    'score': score,
                    'feedback': f'Basic demonstration of {skill}',
                    'strengths': [],
                    'improvements': [f'Provide more examples of {skill}']
                } for skill in skills
            ],
            'overall_feedback': 'Answer provided but could benefit from more structure and examples',
            'word_count': word_count,
            'estimated_speaking_time': round(word_count / 155, 1),
            'strengths': ['Attempted to answer the question'],
            'improvements': ['Use structured frameworks', 'Add specific examples'],
            'next_steps': ['Practice with frameworks', 'Prepare examples']
        }
    
    def _get_fallback_benchmark(self) -> Dict:
        """Fallback benchmark when agent fails"""
        return {
            'overall_percentile': 50.0,
            'region_percentile': 50.0,
            'experience_percentile': 50.0,
            'role_percentile': 50.0,
            'comparison_insights': ['Performance analysis completed'],
            'improvement_opportunities': ['Continue practicing to improve'],
            'competitive_position': 'Average',
            'skill_benchmarks': {},
            'trend_analysis': {'trend': 0.0, 'improvement_rate': 0.0, 'consistency': 0.0}
        }
    
    def get_agent_status(self) -> Dict:
        """Get status of all agents"""
        return {
            'question_agent': self.question_agent is not None,
            'evaluation_agent': self.evaluation_agent is not None,
            'benchmarking_agent': self.benchmarking_agent is not None,
            'openai_configured': bool(self.config.get('OPENAI_API_KEY') or os.getenv('OPENAI_API_KEY')),
            'pinecone_configured': bool(self.config.get('PINECONE_API_KEY') or os.getenv('PINECONE_API_KEY')),
            'weaviate_configured': bool(self.config.get('WEAVIATE_URL') or os.getenv('WEAVIATE_URL'))
        }