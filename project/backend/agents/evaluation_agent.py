"""
Evaluation Agent - Evaluates user answers using AI
Uses OpenAI API with structured rubrics and JSON schema validation
"""
import json
import openai
from typing import Dict, List, Optional
import logging
from datetime import datetime
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

class SkillEvaluation(BaseModel):
    """Pydantic model for skill evaluation"""
    skill_name: str = Field(..., description="Name of the skill being evaluated")
    score: float = Field(..., ge=0, le=10, description="Score out of 10")
    feedback: str = Field(..., description="Detailed feedback for this skill")
    strengths: List[str] = Field(default=[], description="Specific strengths demonstrated")
    improvements: List[str] = Field(default=[], description="Areas for improvement")

class AnswerEvaluation(BaseModel):
    """Pydantic model for complete answer evaluation"""
    overall_score: float = Field(..., ge=0, le=10, description="Overall score out of 10")
    clarity_score: float = Field(..., ge=0, le=10, description="Clarity and communication score")
    structure_score: float = Field(..., ge=0, le=10, description="Structure and framework usage score")
    strategic_thinking_score: float = Field(..., ge=0, le=10, description="Strategic thinking score")
    business_empathy_score: float = Field(..., ge=0, le=10, description="Business and user empathy score")
    communication_score: float = Field(..., ge=0, le=10, description="Communication effectiveness score")
    
    skill_evaluations: List[SkillEvaluation] = Field(default=[], description="Individual skill evaluations")
    
    overall_feedback: str = Field(..., description="Overall feedback on the answer")
    framework_usage: Optional[str] = Field(None, description="Framework used (STAR, CIRCLES, etc.)")
    word_count: int = Field(..., description="Word count of the answer")
    estimated_speaking_time: float = Field(..., description="Estimated speaking time in minutes")
    
    strengths: List[str] = Field(default=[], description="Key strengths in the answer")
    improvements: List[str] = Field(default=[], description="Key areas for improvement")
    next_steps: List[str] = Field(default=[], description="Recommended next steps for improvement")

class EvaluationAgent:
    def __init__(self, openai_api_key: str):
        """
        Initialize Evaluation Agent with OpenAI API
        
        Args:
            openai_api_key: OpenAI API key for evaluation
        """
        self.openai_client = openai.OpenAI(api_key=openai_api_key)
        
        # Evaluation rubrics for different aspects
        self.rubrics = {
            'clarity': {
                'excellent': (9, 10, "Crystal clear communication with logical flow and easy-to-follow explanations"),
                'good': (7, 8, "Clear communication with minor areas for improvement in flow or explanation"),
                'fair': (5, 6, "Generally understandable but with some unclear or confusing sections"),
                'poor': (0, 4, "Difficult to understand, unclear explanations, or poor communication")
            },
            'structure': {
                'excellent': (9, 10, "Perfect use of frameworks (STAR, CIRCLES, etc.) with logical structure"),
                'good': (7, 8, "Good structure with some framework usage, mostly logical flow"),
                'fair': (5, 6, "Basic structure present but could benefit from better framework application"),
                'poor': (0, 4, "Poor or no structure, rambling or disorganized response")
            },
            'strategic_thinking': {
                'excellent': (9, 10, "Exceptional strategic insight with long-term vision and market understanding"),
                'good': (7, 8, "Good strategic thinking with solid reasoning and market awareness"),
                'fair': (5, 6, "Some strategic elements but lacks depth or comprehensive thinking"),
                'poor': (0, 4, "Limited strategic thinking or short-term focus only")
            },
            'business_empathy': {
                'excellent': (9, 10, "Deep understanding of business needs and user pain points"),
                'good': (7, 8, "Good grasp of business and user perspectives with solid empathy"),
                'fair': (5, 6, "Basic understanding of business/user needs but could be deeper"),
                'poor': (0, 4, "Limited understanding of business context or user needs")
            },
            'communication': {
                'excellent': (9, 10, "Compelling storytelling with excellent persuasion and engagement"),
                'good': (7, 8, "Good communication skills with clear messaging and engagement"),
                'fair': (5, 6, "Adequate communication but could be more engaging or persuasive"),
                'poor': (0, 4, "Poor communication skills, difficult to engage with or follow")
            }
        }
    
    def evaluate_answer(self, answer_text: str, question_text: str, 
                       question_type: str, skills: List[str], 
                       time_spent: int, difficulty: str = "medium") -> Dict:
        """
        Evaluate a user's answer comprehensively
        
        Args:
            answer_text: The user's answer text
            question_text: The original question
            question_type: Type of question (behavioral, product_design, etc.)
            skills: List of skills being evaluated
            time_spent: Time spent answering in seconds
            difficulty: Question difficulty level
            
        Returns:
            Comprehensive evaluation dictionary
        """
        try:
            # Step 1: Get AI evaluation using structured prompt
            ai_evaluation = self._get_ai_evaluation(
                answer_text, question_text, question_type, skills, difficulty
            )
            
            # Step 2: Validate and structure the evaluation
            structured_evaluation = self._structure_evaluation(ai_evaluation, answer_text, time_spent)
            
            # Step 3: Add rubric-based scoring
            rubric_scores = self._apply_rubric_scoring(answer_text, question_type)
            
            # Step 4: Combine evaluations
            final_evaluation = self._combine_evaluations(structured_evaluation, rubric_scores)
            
            # Step 5: Generate skill-specific feedback
            skill_evaluations = self._evaluate_individual_skills(answer_text, skills, question_type)
            
            # Step 6: Create final evaluation object
            evaluation = AnswerEvaluation(
                overall_score=final_evaluation['overall_score'],
                clarity_score=rubric_scores['clarity'],
                structure_score=rubric_scores['structure'],
                strategic_thinking_score=rubric_scores['strategic_thinking'],
                business_empathy_score=rubric_scores['business_empathy'],
                communication_score=rubric_scores['communication'],
                skill_evaluations=skill_evaluations,
                overall_feedback=final_evaluation['overall_feedback'],
                framework_usage=final_evaluation.get('framework_usage'),
                word_count=len(answer_text.split()),
                estimated_speaking_time=self._estimate_speaking_time(answer_text),
                strengths=final_evaluation.get('strengths', []),
                improvements=final_evaluation.get('improvements', []),
                next_steps=final_evaluation.get('next_steps', [])
            )
            
            return evaluation.dict()
            
        except Exception as e:
            logger.error(f"Error evaluating answer: {str(e)}")
            return self._get_fallback_evaluation(answer_text, skills)
    
    def _get_ai_evaluation(self, answer_text: str, question_text: str, 
                          question_type: str, skills: List[str], difficulty: str) -> Dict:
        """Get AI-powered evaluation using OpenAI"""
        try:
            # Build evaluation prompt
            prompt = self._build_evaluation_prompt(
                answer_text, question_text, question_type, skills, difficulty
            )
            
            # Define JSON schema for structured output
            schema = {
                "type": "object",
                "properties": {
                    "overall_score": {"type": "number", "minimum": 0, "maximum": 10},
                    "overall_feedback": {"type": "string"},
                    "framework_usage": {"type": "string"},
                    "strengths": {"type": "array", "items": {"type": "string"}},
                    "improvements": {"type": "array", "items": {"type": "string"}},
                    "next_steps": {"type": "array", "items": {"type": "string"}},
                    "detailed_analysis": {"type": "string"}
                },
                "required": ["overall_score", "overall_feedback", "strengths", "improvements"]
            }
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are an expert product management interviewer and evaluator. Provide detailed, constructive feedback."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,  # Lower temperature for more consistent evaluation
                max_tokens=1500,
                response_format={"type": "json_object"}
            )
            
            evaluation_text = response.choices[0].message.content
            evaluation = json.loads(evaluation_text)
            
            # Validate the evaluation
            if not self._validate_evaluation(evaluation):
                logger.warning("AI evaluation failed validation, using fallback")
                return self._get_basic_evaluation(answer_text)
            
            return evaluation
            
        except Exception as e:
            logger.error(f"Error getting AI evaluation: {str(e)}")
            return self._get_basic_evaluation(answer_text)
    
    def _build_evaluation_prompt(self, answer_text: str, question_text: str, 
                                question_type: str, skills: List[str], difficulty: str) -> str:
        """Build comprehensive evaluation prompt"""
        
        framework_guidance = {
            'behavioral': "Look for STAR method (Situation, Task, Action, Result) or similar structured storytelling",
            'product_design': "Look for structured approach like CIRCLES (Comprehend, Identify, Report, Cut, List, Evaluate, Summarize)",
            'analytical': "Look for hypothesis-driven thinking, data analysis, and structured problem-solving",
            'strategic': "Look for strategic frameworks, long-term thinking, and market analysis",
            'technical': "Look for technical depth, trade-off analysis, and system thinking"
        }
        
        prompt = f"""
        Evaluate this product management interview answer comprehensively:
        
        QUESTION ({question_type.upper()}, {difficulty.upper()} difficulty):
        {question_text}
        
        CANDIDATE'S ANSWER:
        {answer_text}
        
        EVALUATION CRITERIA:
        1. Overall Quality (0-10): Consider completeness, relevance, and depth
        2. Framework Usage: {framework_guidance.get(question_type, 'Look for structured thinking and clear methodology')}
        3. Skills Assessment: Evaluate these specific skills: {', '.join(skills)}
        4. Communication: Clarity, persuasiveness, and engagement
        5. Strategic Thinking: Long-term vision and market understanding
        6. Business/User Empathy: Understanding of business needs and user pain points
        
        SPECIFIC FOCUS AREAS:
        - Did they use appropriate frameworks or structured thinking?
        - How well did they demonstrate the target skills: {', '.join(skills)}?
        - Was their reasoning logical and well-supported?
        - Did they show empathy for users and business needs?
        - How clear and engaging was their communication?
        
        Provide your evaluation as a JSON object with:
        - overall_score: Number between 0-10
        - overall_feedback: Comprehensive feedback (2-3 sentences)
        - framework_usage: Which framework they used or should have used
        - strengths: Array of 2-4 specific strengths
        - improvements: Array of 2-4 specific areas for improvement
        - next_steps: Array of 2-3 actionable recommendations
        - detailed_analysis: Detailed breakdown of their performance
        
        Be constructive, specific, and actionable in your feedback.
        """
        
        return prompt
    
    def _validate_evaluation(self, evaluation: Dict) -> bool:
        """Validate AI evaluation response"""
        required_fields = ['overall_score', 'overall_feedback', 'strengths', 'improvements']
        
        for field in required_fields:
            if field not in evaluation:
                return False
        
        # Validate score range
        if not (0 <= evaluation['overall_score'] <= 10):
            return False
        
        # Validate arrays
        if not isinstance(evaluation['strengths'], list) or not isinstance(evaluation['improvements'], list):
            return False
        
        return True
    
    def _structure_evaluation(self, ai_evaluation: Dict, answer_text: str, time_spent: int) -> Dict:
        """Structure and enhance the AI evaluation"""
        structured = ai_evaluation.copy()
        
        # Add metadata
        structured['word_count'] = len(answer_text.split())
        structured['time_spent'] = time_spent
        structured['estimated_speaking_time'] = self._estimate_speaking_time(answer_text)
        
        # Ensure required fields exist
        if 'framework_usage' not in structured:
            structured['framework_usage'] = self._detect_framework_usage(answer_text)
        
        if 'next_steps' not in structured:
            structured['next_steps'] = self._generate_next_steps(structured.get('improvements', []))
        
        return structured
    
    def _apply_rubric_scoring(self, answer_text: str, question_type: str) -> Dict[str, float]:
        """Apply rubric-based scoring for consistency"""
        scores = {}
        
        # Analyze answer characteristics
        word_count = len(answer_text.split())
        has_structure = self._has_clear_structure(answer_text)
        has_examples = self._has_concrete_examples(answer_text)
        shows_empathy = self._shows_user_business_empathy(answer_text)
        
        # Score clarity
        if word_count > 200 and has_structure and has_examples:
            scores['clarity'] = 8.5
        elif word_count > 100 and has_structure:
            scores['clarity'] = 7.0
        elif word_count > 50:
            scores['clarity'] = 5.5
        else:
            scores['clarity'] = 3.0
        
        # Score structure
        framework_detected = self._detect_framework_usage(answer_text)
        if framework_detected and framework_detected != "None detected":
            scores['structure'] = 8.0
        elif has_structure:
            scores['structure'] = 6.5
        else:
            scores['structure'] = 4.0
        
        # Score strategic thinking
        strategic_keywords = ['strategy', 'long-term', 'market', 'competitive', 'vision', 'roadmap']
        strategic_count = sum(1 for keyword in strategic_keywords if keyword in answer_text.lower())
        scores['strategic_thinking'] = min(9.0, 4.0 + strategic_count * 1.0)
        
        # Score business empathy
        if shows_empathy and has_examples:
            scores['business_empathy'] = 8.0
        elif shows_empathy:
            scores['business_empathy'] = 6.5
        else:
            scores['business_empathy'] = 4.5
        
        # Score communication
        communication_score = 5.0
        if word_count > 150:
            communication_score += 1.0
        if has_examples:
            communication_score += 1.5
        if self._has_clear_conclusion(answer_text):
            communication_score += 1.0
        scores['communication'] = min(9.5, communication_score)
        
        return scores
    
    def _combine_evaluations(self, structured_evaluation: Dict, rubric_scores: Dict) -> Dict:
        """Combine AI and rubric evaluations"""
        # Weight AI evaluation more heavily but use rubric for consistency
        ai_weight = 0.7
        rubric_weight = 0.3
        
        # Calculate weighted overall score
        ai_score = structured_evaluation['overall_score']
        rubric_avg = sum(rubric_scores.values()) / len(rubric_scores)
        
        combined_score = (ai_score * ai_weight) + (rubric_avg * rubric_weight)
        
        structured_evaluation['overall_score'] = round(combined_score, 1)
        structured_evaluation['rubric_scores'] = rubric_scores
        
        return structured_evaluation
    
    def _evaluate_individual_skills(self, answer_text: str, skills: List[str], question_type: str) -> List[SkillEvaluation]:
        """Evaluate individual skills mentioned in the question"""
        skill_evaluations = []
        
        for skill in skills:
            try:
                # Get skill-specific evaluation
                skill_prompt = f"""
                Evaluate how well this answer demonstrates the skill "{skill}":
                
                Answer: {answer_text}
                
                Rate the demonstration of {skill} from 0-10 and provide specific feedback.
                Focus on concrete evidence of this skill in the answer.
                
                Respond in JSON format:
                {{
                    "score": <number 0-10>,
                    "feedback": "<specific feedback>",
                    "strengths": ["<strength1>", "<strength2>"],
                    "improvements": ["<improvement1>", "<improvement2>"]
                }}
                """
                
                response = self.openai_client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "You are an expert at evaluating specific PM skills."},
                        {"role": "user", "content": skill_prompt}
                    ],
                    temperature=0.3,
                    max_tokens=300,
                    response_format={"type": "json_object"}
                )
                
                skill_eval_data = json.loads(response.choices[0].message.content)
                
                skill_evaluation = SkillEvaluation(
                    skill_name=skill,
                    score=skill_eval_data.get('score', 5.0),
                    feedback=skill_eval_data.get('feedback', f"Basic demonstration of {skill}"),
                    strengths=skill_eval_data.get('strengths', []),
                    improvements=skill_eval_data.get('improvements', [])
                )
                
                skill_evaluations.append(skill_evaluation)
                
            except Exception as e:
                logger.error(f"Error evaluating skill {skill}: {str(e)}")
                # Fallback skill evaluation
                skill_evaluations.append(SkillEvaluation(
                    skill_name=skill,
                    score=5.0,
                    feedback=f"Unable to fully evaluate {skill} demonstration",
                    strengths=[],
                    improvements=[f"Provide more specific examples of {skill}"]
                ))
        
        return skill_evaluations
    
    def _estimate_speaking_time(self, answer_text: str) -> float:
        """Estimate speaking time based on word count"""
        word_count = len(answer_text.split())
        # Average speaking rate is 150-160 words per minute
        speaking_rate = 155
        return round(word_count / speaking_rate, 1)
    
    def _detect_framework_usage(self, answer_text: str) -> str:
        """Detect if specific frameworks were used"""
        frameworks = {
            'STAR': ['situation', 'task', 'action', 'result'],
            'CIRCLES': ['comprehend', 'identify', 'report', 'cut', 'list', 'evaluate', 'summarize'],
            'RICE': ['reach', 'impact', 'confidence', 'effort'],
            'Jobs-to-be-Done': ['job to be done', 'jobs', 'outcome'],
            '5 Whys': ['why', 'root cause'],
            'SWOT': ['strengths', 'weaknesses', 'opportunities', 'threats']
        }
        
        answer_lower = answer_text.lower()
        
        for framework, keywords in frameworks.items():
            if sum(1 for keyword in keywords if keyword in answer_lower) >= 2:
                return framework
        
        return "None detected"
    
    def _has_clear_structure(self, answer_text: str) -> bool:
        """Check if answer has clear structure"""
        structure_indicators = [
            'first', 'second', 'third', 'finally',
            'initially', 'then', 'next', 'lastly',
            'step 1', 'step 2', 'step 3',
            'to start', 'moving on', 'in conclusion'
        ]
        
        answer_lower = answer_text.lower()
        return sum(1 for indicator in structure_indicators if indicator in answer_lower) >= 2
    
    def _has_concrete_examples(self, answer_text: str) -> bool:
        """Check if answer includes concrete examples"""
        example_indicators = [
            'for example', 'for instance', 'such as', 'like when',
            'in my experience', 'at my previous company', 'when I worked',
            'specifically', 'particular case', 'real example'
        ]
        
        answer_lower = answer_text.lower()
        return any(indicator in answer_lower for indicator in example_indicators)
    
    def _shows_user_business_empathy(self, answer_text: str) -> bool:
        """Check if answer shows empathy for users and business"""
        empathy_indicators = [
            'user', 'customer', 'business', 'stakeholder',
            'pain point', 'need', 'problem', 'challenge',
            'value', 'benefit', 'impact', 'outcome'
        ]
        
        answer_lower = answer_text.lower()
        return sum(1 for indicator in empathy_indicators if indicator in answer_lower) >= 3
    
    def _has_clear_conclusion(self, answer_text: str) -> bool:
        """Check if answer has a clear conclusion"""
        conclusion_indicators = [
            'in conclusion', 'to summarize', 'overall',
            'in summary', 'ultimately', 'final'
        ]
        
        # Check last 20% of the answer
        last_portion = answer_text[-len(answer_text)//5:].lower()
        return any(indicator in last_portion for indicator in conclusion_indicators)
    
    def _generate_next_steps(self, improvements: List[str]) -> List[str]:
        """Generate actionable next steps from improvements"""
        next_steps = []
        
        for improvement in improvements[:3]:  # Limit to top 3
            if 'framework' in improvement.lower():
                next_steps.append("Practice using structured frameworks like STAR or CIRCLES")
            elif 'example' in improvement.lower():
                next_steps.append("Prepare specific examples from your experience")
            elif 'strategic' in improvement.lower():
                next_steps.append("Study strategic thinking frameworks and market analysis")
            elif 'communication' in improvement.lower():
                next_steps.append("Practice clear, concise communication with storytelling")
            else:
                next_steps.append(f"Focus on improving: {improvement}")
        
        return next_steps
    
    def _get_basic_evaluation(self, answer_text: str) -> Dict:
        """Get basic evaluation when AI fails"""
        word_count = len(answer_text.split())
        
        if word_count > 200:
            score = 7.0
            feedback = "Comprehensive answer with good detail"
        elif word_count > 100:
            score = 6.0
            feedback = "Good answer with adequate detail"
        elif word_count > 50:
            score = 4.5
            feedback = "Basic answer, could use more detail"
        else:
            score = 3.0
            feedback = "Very brief answer, needs more development"
        
        return {
            'overall_score': score,
            'overall_feedback': feedback,
            'strengths': ['Provided a response'],
            'improvements': ['Add more specific examples', 'Use structured frameworks'],
            'framework_usage': 'None detected'
        }
    
    def _get_fallback_evaluation(self, answer_text: str, skills: List[str]) -> Dict:
        """Get fallback evaluation when everything fails"""
        word_count = len(answer_text.split())
        
        return {
            'overall_score': 5.0,
            'clarity_score': 5.0,
            'structure_score': 5.0,
            'strategic_thinking_score': 5.0,
            'business_empathy_score': 5.0,
            'communication_score': 5.0,
            'skill_evaluations': [
                {
                    'skill_name': skill,
                    'score': 5.0,
                    'feedback': f'Basic demonstration of {skill}',
                    'strengths': [],
                    'improvements': [f'Provide more specific examples of {skill}']
                } for skill in skills
            ],
            'overall_feedback': 'Answer provided but could benefit from more structure and specific examples',
            'framework_usage': 'None detected',
            'word_count': word_count,
            'estimated_speaking_time': round(word_count / 155, 1),
            'strengths': ['Attempted to answer the question'],
            'improvements': ['Use structured frameworks', 'Add specific examples', 'Improve clarity'],
            'next_steps': ['Practice with frameworks', 'Prepare concrete examples', 'Work on communication clarity']
        }
    
    def batch_evaluate_answers(self, answers: List[Dict]) -> List[Dict]:
        """Evaluate multiple answers in batch for efficiency"""
        evaluations = []
        
        for answer_data in answers:
            try:
                evaluation = self.evaluate_answer(
                    answer_text=answer_data['answer_text'],
                    question_text=answer_data['question_text'],
                    question_type=answer_data['question_type'],
                    skills=answer_data['skills'],
                    time_spent=answer_data['time_spent'],
                    difficulty=answer_data.get('difficulty', 'medium')
                )
                evaluations.append(evaluation)
                
            except Exception as e:
                logger.error(f"Error in batch evaluation: {str(e)}")
                evaluations.append(self._get_fallback_evaluation(
                    answer_data['answer_text'], 
                    answer_data['skills']
                ))
        
        return evaluations