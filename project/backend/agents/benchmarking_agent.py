"""
Benchmarking Agent - Compares user performance with peers
Uses SQL queries and statistical models for peer comparison
"""
import logging
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import numpy as np
from sqlalchemy import func, and_, or_
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class PeerGroup:
    """Represents a peer group for comparison"""
    region: str
    experience: str
    role_category: str
    sample_size: int
    avg_score: float
    median_score: float
    std_deviation: float
    percentile_25: float
    percentile_75: float
    percentile_90: float

@dataclass
class BenchmarkResult:
    """Represents benchmarking results for a user"""
    user_score: float
    overall_percentile: float
    region_percentile: float
    experience_percentile: float
    role_percentile: float
    
    peer_groups: Dict[str, PeerGroup]
    comparison_insights: List[str]
    improvement_opportunities: List[str]
    competitive_position: str
    
    skill_benchmarks: Dict[str, Dict]
    trend_analysis: Dict[str, float]

class BenchmarkingAgent:
    def __init__(self, db_session):
        """
        Initialize Benchmarking Agent with database session
        
        Args:
            db_session: SQLAlchemy database session
        """
        self.db = db_session
        
        # Role categorization for better comparison
        self.role_categories = {
            'entry': ['associate pm', 'apm', 'junior pm', 'product analyst'],
            'mid': ['product manager', 'pm', 'senior pm'],
            'senior': ['senior product manager', 'lead pm', 'principal pm'],
            'executive': ['director', 'vp', 'head of product', 'cpo']
        }
        
        # Minimum sample sizes for reliable statistics
        self.min_sample_sizes = {
            'overall': 50,
            'region': 20,
            'experience': 15,
            'role': 10
        }
    
    def benchmark_user_performance(self, user_id: int, session_id: int) -> BenchmarkResult:
        """
        Comprehensive benchmarking of user performance against peers
        
        Args:
            user_id: User ID for benchmarking
            session_id: Specific interview session to benchmark
            
        Returns:
            Comprehensive benchmark results
        """
        try:
            # Get user and session data
            user_data = self._get_user_data(user_id)
            session_data = self._get_session_data(session_id)
            
            if not user_data or not session_data:
                logger.error(f"User or session data not found: user_id={user_id}, session_id={session_id}")
                return self._get_fallback_benchmark(session_data.get('overall_score', 50.0) if session_data else 50.0)
            
            # Define peer groups for comparison
            peer_groups = self._define_peer_groups(user_data)
            
            # Calculate percentiles for each peer group
            percentiles = self._calculate_percentiles(session_data['overall_score'], peer_groups)
            
            # Get skill-specific benchmarks
            skill_benchmarks = self._get_skill_benchmarks(session_id, user_data)
            
            # Analyze trends
            trend_analysis = self._analyze_user_trends(user_id)
            
            # Generate insights
            insights = self._generate_comparison_insights(user_data, session_data, percentiles, peer_groups)
            
            # Determine competitive position
            competitive_position = self._determine_competitive_position(percentiles['overall'])
            
            # Create benchmark result
            result = BenchmarkResult(
                user_score=session_data['overall_score'],
                overall_percentile=percentiles['overall'],
                region_percentile=percentiles['region'],
                experience_percentile=percentiles['experience'],
                role_percentile=percentiles['role'],
                peer_groups=peer_groups,
                comparison_insights=insights['comparisons'],
                improvement_opportunities=insights['improvements'],
                competitive_position=competitive_position,
                skill_benchmarks=skill_benchmarks,
                trend_analysis=trend_analysis
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Error benchmarking user performance: {str(e)}")
            return self._get_fallback_benchmark(50.0)
    
    def _get_user_data(self, user_id: int) -> Optional[Dict]:
        """Get user profile data"""
        try:
            from app import User
            
            user = self.db.query(User).filter_by(id=user_id).first()
            if not user:
                return None
            
            return {
                'id': user.id,
                'experience': user.experience,
                'current_role': user.current_role,
                'region': user.region,
                'role_category': self._categorize_role(user.current_role)
            }
            
        except Exception as e:
            logger.error(f"Error getting user data: {str(e)}")
            return None
    
    def _get_session_data(self, session_id: int) -> Optional[Dict]:
        """Get interview session data"""
        try:
            from app import InterviewSession, SkillScore
            
            session = self.db.query(InterviewSession).filter_by(id=session_id).first()
            if not session:
                return None
            
            skill_scores = self.db.query(SkillScore).filter_by(session_id=session_id).all()
            
            return {
                'id': session.id,
                'overall_score': session.overall_score,
                'start_time': session.start_time,
                'skill_scores': {
                    score.skill_name: {
                        'score': score.score,
                        'percentile': score.percentile
                    } for score in skill_scores
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting session data: {str(e)}")
            return None
    
    def _categorize_role(self, role: str) -> str:
        """Categorize role into standard categories"""
        if not role:
            return 'mid'  # Default category
        
        role_lower = role.lower()
        
        for category, keywords in self.role_categories.items():
            if any(keyword in role_lower for keyword in keywords):
                return category
        
        return 'mid'  # Default if no match
    
    def _define_peer_groups(self, user_data: Dict) -> Dict[str, PeerGroup]:
        """Define peer groups for comparison"""
        peer_groups = {}
        
        # Overall peer group (all users)
        peer_groups['overall'] = self._get_peer_group_stats(
            filters={},
            group_name='overall'
        )
        
        # Regional peer group
        peer_groups['region'] = self._get_peer_group_stats(
            filters={'region': user_data['region']},
            group_name='region'
        )
        
        # Experience peer group
        peer_groups['experience'] = self._get_peer_group_stats(
            filters={'experience': user_data['experience']},
            group_name='experience'
        )
        
        # Role category peer group
        peer_groups['role'] = self._get_peer_group_stats(
            filters={'role_category': user_data['role_category']},
            group_name='role'
        )
        
        # Combined peer group (region + experience)
        peer_groups['region_experience'] = self._get_peer_group_stats(
            filters={
                'region': user_data['region'],
                'experience': user_data['experience']
            },
            group_name='region_experience'
        )
        
        return peer_groups
    
    def _get_peer_group_stats(self, filters: Dict, group_name: str) -> PeerGroup:
        """Get statistical data for a peer group"""
        try:
            from app import User, InterviewSession
            
            # Build query with filters
            query = self.db.query(InterviewSession.overall_score).join(User)
            query = query.filter(InterviewSession.status == 'completed')
            query = query.filter(InterviewSession.overall_score.isnot(None))
            
            # Apply filters
            for field, value in filters.items():
                if field == 'region':
                    query = query.filter(User.region == value)
                elif field == 'experience':
                    query = query.filter(User.experience == value)
                elif field == 'role_category':
                    # Filter by role category using LIKE patterns
                    role_keywords = self.role_categories.get(value, [])
                    if role_keywords:
                        role_conditions = [User.current_role.ilike(f'%{keyword}%') for keyword in role_keywords]
                        query = query.filter(or_(*role_conditions))
            
            # Get scores
            scores = [score[0] for score in query.all()]
            
            if len(scores) < self.min_sample_sizes.get(group_name, 10):
                logger.warning(f"Small sample size for {group_name}: {len(scores)}")
            
            if not scores:
                # Return default stats if no data
                return PeerGroup(
                    region=filters.get('region', 'All'),
                    experience=filters.get('experience', 'All'),
                    role_category=filters.get('role_category', 'All'),
                    sample_size=0,
                    avg_score=75.0,
                    median_score=75.0,
                    std_deviation=10.0,
                    percentile_25=65.0,
                    percentile_75=85.0,
                    percentile_90=90.0
                )
            
            # Calculate statistics
            scores_array = np.array(scores)
            
            return PeerGroup(
                region=filters.get('region', 'All'),
                experience=filters.get('experience', 'All'),
                role_category=filters.get('role_category', 'All'),
                sample_size=len(scores),
                avg_score=float(np.mean(scores_array)),
                median_score=float(np.median(scores_array)),
                std_deviation=float(np.std(scores_array)),
                percentile_25=float(np.percentile(scores_array, 25)),
                percentile_75=float(np.percentile(scores_array, 75)),
                percentile_90=float(np.percentile(scores_array, 90))
            )
            
        except Exception as e:
            logger.error(f"Error getting peer group stats for {group_name}: {str(e)}")
            return PeerGroup(
                region='All', experience='All', role_category='All',
                sample_size=0, avg_score=75.0, median_score=75.0,
                std_deviation=10.0, percentile_25=65.0, percentile_75=85.0, percentile_90=90.0
            )
    
    def _calculate_percentiles(self, user_score: float, peer_groups: Dict[str, PeerGroup]) -> Dict[str, float]:
        """Calculate user's percentile in each peer group"""
        percentiles = {}
        
        for group_name, peer_group in peer_groups.items():
            if peer_group.sample_size == 0:
                percentiles[group_name] = 50.0  # Default percentile
                continue
            
            # Calculate percentile using normal distribution approximation
            if peer_group.std_deviation > 0:
                z_score = (user_score - peer_group.avg_score) / peer_group.std_deviation
                # Convert z-score to percentile (0-100)
                from scipy.stats import norm
                percentile = norm.cdf(z_score) * 100
                percentiles[group_name] = max(1.0, min(99.0, percentile))
            else:
                # If no variation in peer group, compare to mean
                if user_score > peer_group.avg_score:
                    percentiles[group_name] = 75.0
                elif user_score < peer_group.avg_score:
                    percentiles[group_name] = 25.0
                else:
                    percentiles[group_name] = 50.0
        
        return percentiles
    
    def _get_skill_benchmarks(self, session_id: int, user_data: Dict) -> Dict[str, Dict]:
        """Get skill-specific benchmarks"""
        try:
            from app import SkillScore, InterviewSession, User
            
            # Get user's skill scores
            user_skills = self.db.query(SkillScore).filter_by(session_id=session_id).all()
            
            skill_benchmarks = {}
            
            for skill_score in user_skills:
                skill_name = skill_score.skill_name
                user_skill_score = skill_score.score
                
                # Get peer scores for this skill
                peer_query = self.db.query(SkillScore.score).join(InterviewSession).join(User)
                peer_query = peer_query.filter(SkillScore.skill_name == skill_name)
                peer_query = peer_query.filter(InterviewSession.status == 'completed')
                
                # Filter by region and experience for more relevant comparison
                peer_query = peer_query.filter(User.region == user_data['region'])
                peer_query = peer_query.filter(User.experience == user_data['experience'])
                
                peer_scores = [score[0] for score in peer_query.all()]
                
                if len(peer_scores) < 5:  # If not enough regional peers, expand to all
                    peer_query = self.db.query(SkillScore.score).join(InterviewSession)
                    peer_query = peer_query.filter(SkillScore.skill_name == skill_name)
                    peer_query = peer_query.filter(InterviewSession.status == 'completed')
                    peer_scores = [score[0] for score in peer_query.all()]
                
                if peer_scores:
                    peer_scores_array = np.array(peer_scores)
                    
                    # Calculate percentile
                    percentile = (np.sum(peer_scores_array <= user_skill_score) / len(peer_scores_array)) * 100
                    
                    skill_benchmarks[skill_name] = {
                        'user_score': user_skill_score,
                        'peer_average': float(np.mean(peer_scores_array)),
                        'peer_median': float(np.median(peer_scores_array)),
                        'percentile': float(percentile),
                        'sample_size': len(peer_scores),
                        'peer_std': float(np.std(peer_scores_array)),
                        'rank': self._get_skill_rank(percentile)
                    }
                else:
                    skill_benchmarks[skill_name] = {
                        'user_score': user_skill_score,
                        'peer_average': 75.0,
                        'peer_median': 75.0,
                        'percentile': 50.0,
                        'sample_size': 0,
                        'peer_std': 10.0,
                        'rank': 'Average'
                    }
            
            return skill_benchmarks
            
        except Exception as e:
            logger.error(f"Error getting skill benchmarks: {str(e)}")
            return {}
    
    def _get_skill_rank(self, percentile: float) -> str:
        """Convert percentile to rank description"""
        if percentile >= 90:
            return 'Exceptional'
        elif percentile >= 75:
            return 'Strong'
        elif percentile >= 50:
            return 'Average'
        elif percentile >= 25:
            return 'Below Average'
        else:
            return 'Needs Improvement'
    
    def _analyze_user_trends(self, user_id: int) -> Dict[str, float]:
        """Analyze user's performance trends over time"""
        try:
            from app import InterviewSession
            
            # Get user's completed sessions ordered by date
            sessions = self.db.query(InterviewSession).filter_by(
                user_id=user_id, status='completed'
            ).filter(
                InterviewSession.overall_score.isnot(None)
            ).order_by(InterviewSession.start_time).all()
            
            if len(sessions) < 2:
                return {'trend': 0.0, 'improvement_rate': 0.0, 'consistency': 0.0}
            
            scores = [session.overall_score for session in sessions]
            
            # Calculate trend (linear regression slope)
            x = np.arange(len(scores))
            trend = np.polyfit(x, scores, 1)[0]  # Slope of the trend line
            
            # Calculate improvement rate (percentage change from first to last)
            improvement_rate = ((scores[-1] - scores[0]) / scores[0]) * 100 if scores[0] > 0 else 0
            
            # Calculate consistency (inverse of coefficient of variation)
            consistency = 100 - (np.std(scores) / np.mean(scores) * 100) if np.mean(scores) > 0 else 0
            consistency = max(0, min(100, consistency))
            
            return {
                'trend': float(trend),
                'improvement_rate': float(improvement_rate),
                'consistency': float(consistency),
                'total_sessions': len(sessions),
                'score_range': float(max(scores) - min(scores)),
                'latest_score': float(scores[-1]),
                'best_score': float(max(scores))
            }
            
        except Exception as e:
            logger.error(f"Error analyzing user trends: {str(e)}")
            return {'trend': 0.0, 'improvement_rate': 0.0, 'consistency': 0.0}
    
    def _generate_comparison_insights(self, user_data: Dict, session_data: Dict, 
                                    percentiles: Dict[str, float], 
                                    peer_groups: Dict[str, PeerGroup]) -> Dict[str, List[str]]:
        """Generate insights from peer comparison"""
        insights = {'comparisons': [], 'improvements': []}
        
        try:
            user_score = session_data['overall_score']
            
            # Overall performance insights
            overall_percentile = percentiles['overall']
            if overall_percentile >= 80:
                insights['comparisons'].append(f"You scored in the top {100-overall_percentile:.0f}% of all candidates")
            elif overall_percentile >= 60:
                insights['comparisons'].append(f"You performed above average, scoring better than {overall_percentile:.0f}% of candidates")
            elif overall_percentile >= 40:
                insights['comparisons'].append(f"You scored around the average, performing better than {overall_percentile:.0f}% of candidates")
            else:
                insights['comparisons'].append(f"You scored below average, with room for improvement compared to peers")
            
            # Regional comparison
            region_percentile = percentiles.get('region', 50)
            region_peer_group = peer_groups.get('region')
            if region_peer_group and region_peer_group.sample_size >= 10:
                if region_percentile > overall_percentile + 10:
                    insights['comparisons'].append(f"You performed particularly well compared to peers in {user_data['region']}")
                elif region_percentile < overall_percentile - 10:
                    insights['comparisons'].append(f"There's room for improvement compared to other candidates in {user_data['region']}")
            
            # Experience level comparison
            experience_percentile = percentiles.get('experience', 50)
            experience_peer_group = peer_groups.get('experience')
            if experience_peer_group and experience_peer_group.sample_size >= 10:
                if experience_percentile > 70:
                    insights['comparisons'].append(f"Strong performance for someone with {user_data['experience']} years of experience")
                elif experience_percentile < 30:
                    insights['improvements'].append(f"Consider gaining more experience or practicing skills typical for {user_data['experience']} years level")
            
            # Skill-specific insights
            skill_scores = session_data.get('skill_scores', {})
            if skill_scores:
                best_skills = [skill for skill, data in skill_scores.items() if data['score'] >= 85]
                weak_skills = [skill for skill, data in skill_scores.items() if data['score'] < 65]
                
                if best_skills:
                    insights['comparisons'].append(f"Particularly strong in: {', '.join(best_skills[:3])}")
                
                if weak_skills:
                    insights['improvements'].append(f"Focus on improving: {', '.join(weak_skills[:3])}")
            
            # Score-based improvement suggestions
            if user_score < 60:
                insights['improvements'].extend([
                    "Practice using structured frameworks like STAR for behavioral questions",
                    "Prepare specific examples from your experience",
                    "Work on clear, concise communication"
                ])
            elif user_score < 75:
                insights['improvements'].extend([
                    "Deepen your strategic thinking and market analysis",
                    "Practice more complex product design scenarios",
                    "Enhance your data analysis and metrics knowledge"
                ])
            elif user_score < 85:
                insights['improvements'].extend([
                    "Focus on advanced PM concepts and frameworks",
                    "Practice leadership and influence scenarios",
                    "Develop expertise in specific industry domains"
                ])
            
            return insights
            
        except Exception as e:
            logger.error(f"Error generating insights: {str(e)}")
            return {
                'comparisons': ['Performance analysis completed'],
                'improvements': ['Continue practicing to improve your skills']
            }
    
    def _determine_competitive_position(self, overall_percentile: float) -> str:
        """Determine competitive position based on percentile"""
        if overall_percentile >= 90:
            return "Top Performer"
        elif overall_percentile >= 75:
            return "Strong Candidate"
        elif overall_percentile >= 50:
            return "Competitive"
        elif overall_percentile >= 25:
            return "Developing"
        else:
            return "Needs Improvement"
    
    def _get_fallback_benchmark(self, user_score: float) -> BenchmarkResult:
        """Get fallback benchmark when data is insufficient"""
        # Estimate percentile based on score
        if user_score >= 85:
            percentile = 80.0
        elif user_score >= 75:
            percentile = 65.0
        elif user_score >= 65:
            percentile = 50.0
        elif user_score >= 55:
            percentile = 35.0
        else:
            percentile = 20.0
        
        return BenchmarkResult(
            user_score=user_score,
            overall_percentile=percentile,
            region_percentile=percentile,
            experience_percentile=percentile,
            role_percentile=percentile,
            peer_groups={},
            comparison_insights=[f"You scored {user_score:.1f} out of 100"],
            improvement_opportunities=["Continue practicing to improve your skills"],
            competitive_position=self._determine_competitive_position(percentile),
            skill_benchmarks={},
            trend_analysis={'trend': 0.0, 'improvement_rate': 0.0, 'consistency': 0.0}
        )
    
    def get_market_insights(self, region: str, experience: str) -> Dict:
        """Get market insights for a specific region and experience level"""
        try:
            from app import User, InterviewSession
            
            # Get market data
            query = self.db.query(InterviewSession.overall_score).join(User)
            query = query.filter(InterviewSession.status == 'completed')
            query = query.filter(User.region == region)
            query = query.filter(User.experience == experience)
            
            # Get recent data (last 6 months)
            six_months_ago = datetime.utcnow() - timedelta(days=180)
            query = query.filter(InterviewSession.start_time >= six_months_ago)
            
            scores = [score[0] for score in query.all()]
            
            if not scores:
                return {'message': 'Insufficient market data for this region and experience level'}
            
            scores_array = np.array(scores)
            
            return {
                'market_size': len(scores),
                'average_score': float(np.mean(scores_array)),
                'median_score': float(np.median(scores_array)),
                'top_10_percent_threshold': float(np.percentile(scores_array, 90)),
                'competitive_threshold': float(np.percentile(scores_array, 75)),
                'score_distribution': {
                    'excellent': len([s for s in scores if s >= 85]),
                    'good': len([s for s in scores if 70 <= s < 85]),
                    'average': len([s for s in scores if 55 <= s < 70]),
                    'below_average': len([s for s in scores if s < 55])
                },
                'insights': self._generate_market_insights(scores_array, region, experience)
            }
            
        except Exception as e:
            logger.error(f"Error getting market insights: {str(e)}")
            return {'error': 'Unable to generate market insights'}
    
    def _generate_market_insights(self, scores: np.ndarray, region: str, experience: str) -> List[str]:
        """Generate market-specific insights"""
        insights = []
        
        avg_score = np.mean(scores)
        std_score = np.std(scores)
        
        if avg_score >= 80:
            insights.append(f"Highly competitive market in {region} for {experience} years experience")
        elif avg_score >= 70:
            insights.append(f"Competitive market in {region} with good standards for {experience} years experience")
        else:
            insights.append(f"Developing market in {region} with opportunities for {experience} years experience")
        
        if std_score > 15:
            insights.append("High variation in performance - significant opportunity for differentiation")
        elif std_score < 8:
            insights.append("Consistent performance levels - need to excel to stand out")
        
        top_10_threshold = np.percentile(scores, 90)
        insights.append(f"To be in top 10%, aim for a score of {top_10_threshold:.1f} or higher")
        
        return insights