"""
Question Agent - Generates and retrieves interview questions
Uses embedding similarity, vector storage, and web scraping
"""
import json
import requests
from typing import List, Dict, Optional
import openai
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
import logging
from datetime import datetime
import hashlib

logger = logging.getLogger(__name__)

class QuestionAgent:
    def __init__(self, openai_api_key: str, pinecone_api_key: str = None, weaviate_url: str = None):
        """
        Initialize Question Agent with AI and vector storage capabilities
        
        Args:
            openai_api_key: OpenAI API key for embeddings and generation
            pinecone_api_key: Pinecone API key for vector storage (optional)
            weaviate_url: Weaviate instance URL (optional)
        """
        self.openai_client = openai.OpenAI(api_key=openai_api_key)
        self.pinecone_api_key = pinecone_api_key
        self.weaviate_url = weaviate_url
        
        # Question sources for scraping
        self.question_sources = [
            "https://www.glassdoor.com/Interview/product-manager-interview-questions-SRCH_KO0,15.htm",
            "https://igotanoffer.com/blogs/product-manager/product-manager-interview-questions",
            "https://www.productmanagementexercises.com/"
        ]
        
        # Cache for embeddings to avoid repeated API calls
        self.embedding_cache = {}
        
    def generate_questions(self, company: Optional[str] = None, experience: str = "3-5", 
                          region: str = "North America", count: int = 10) -> List[Dict]:
        """
        Generate interview questions based on inputs
        
        Args:
            company: Target company name (optional)
            experience: Experience level (0-2, 3-5, 6-10, 10+)
            region: Geographic region
            count: Number of questions to generate
            
        Returns:
            List of question dictionaries
        """
        try:
            # Step 1: Get base questions from database
            db_questions = self._get_database_questions(company, experience, count // 2)
            
            # Step 2: Generate additional questions using AI
            ai_questions = self._generate_ai_questions(company, experience, region, count - len(db_questions))
            
            # Step 3: Scrape questions from external sources if needed
            scraped_questions = []
            if len(db_questions) + len(ai_questions) < count:
                scraped_questions = self._scrape_questions(company, count - len(db_questions) - len(ai_questions))
            
            # Step 4: Combine and deduplicate using embeddings
            all_questions = db_questions + ai_questions + scraped_questions
            unique_questions = self._deduplicate_questions(all_questions, count)
            
            # Step 5: Store in vector database for future use
            self._store_questions_vector(unique_questions)
            
            return unique_questions[:count]
            
        except Exception as e:
            logger.error(f"Error generating questions: {str(e)}")
            return self._get_fallback_questions(count)
    
    def _get_database_questions(self, company: Optional[str], experience: str, count: int) -> List[Dict]:
        """Get questions from existing database"""
        from app import Question, Company, db
        
        query = Question.query.filter_by(is_active=True)
        
        # Filter by company if specified
        if company:
            company_obj = Company.query.filter_by(name=company).first()
            if company_obj:
                query = query.filter_by(company_id=company_obj.id)
        
        # Adjust difficulty based on experience
        difficulty_map = {
            "0-2": "easy",
            "3-5": "medium", 
            "6-10": "hard",
            "10+": "hard"
        }
        
        target_difficulty = difficulty_map.get(experience, "medium")
        questions = query.filter_by(difficulty=target_difficulty).limit(count).all()
        
        return [{
            'id': q.id,
            'type': q.type,
            'category': q.category,
            'question_text': q.question_text,
            'time_limit': q.time_limit,
            'difficulty': q.difficulty,
            'skills': json.loads(q.skills) if q.skills else [],
            'source': 'database'
        } for q in questions]
    
    def _generate_ai_questions(self, company: Optional[str], experience: str, 
                              region: str, count: int) -> List[Dict]:
        """Generate questions using OpenAI"""
        try:
            # Create context-aware prompt
            prompt = self._build_generation_prompt(company, experience, region, count)
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are an expert PM interviewer who creates challenging, realistic interview questions."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=2000
            )
            
            # Parse the response
            questions_text = response.choices[0].message.content
            questions = self._parse_ai_questions(questions_text, company, experience)
            
            return questions
            
        except Exception as e:
            logger.error(f"Error generating AI questions: {str(e)}")
            return []
    
    def _build_generation_prompt(self, company: Optional[str], experience: str, 
                                region: str, count: int) -> str:
        """Build prompt for AI question generation"""
        company_context = f" for {company}" if company else ""
        
        prompt = f"""
        Generate {count} product management interview questions{company_context} for a candidate with {experience} years of experience in {region}.
        
        Requirements:
        - Questions should be appropriate for {experience} experience level
        - Include a mix of: behavioral, product design, analytical, strategic, and technical questions
        - Each question should test specific PM skills
        - Questions should be realistic and commonly asked in interviews
        {"- Tailor questions to " + company + "'s interview style and values" if company else ""}
        
        Format each question as JSON with these fields:
        - type: (behavioral|product_design|analytical|strategic|technical)
        - category: Brief category name
        - question_text: The actual question
        - time_limit: Recommended time in seconds (180-600)
        - difficulty: (easy|medium|hard)
        - skills: Array of skills being tested
        
        Return as a JSON array of question objects.
        """
        
        return prompt
    
    def _parse_ai_questions(self, questions_text: str, company: Optional[str], 
                           experience: str) -> List[Dict]:
        """Parse AI-generated questions from text response"""
        try:
            # Try to extract JSON from the response
            start_idx = questions_text.find('[')
            end_idx = questions_text.rfind(']') + 1
            
            if start_idx != -1 and end_idx != -1:
                json_text = questions_text[start_idx:end_idx]
                questions = json.loads(json_text)
                
                # Add metadata
                for question in questions:
                    question['source'] = 'ai_generated'
                    question['company'] = company
                    question['target_experience'] = experience
                    question['generated_at'] = datetime.utcnow().isoformat()
                
                return questions
            else:
                logger.warning("Could not extract JSON from AI response")
                return []
                
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing AI questions JSON: {str(e)}")
            return []
    
    def _scrape_questions(self, company: Optional[str], count: int) -> List[Dict]:
        """Scrape questions from external sources"""
        scraped_questions = []
        
        try:
            # This is a simplified scraper - in production, use proper scraping tools
            # like Scrapy, BeautifulSoup, or Selenium
            
            for source_url in self.question_sources[:2]:  # Limit to 2 sources
                try:
                    # Mock scraping implementation
                    # In real implementation, parse HTML and extract questions
                    mock_questions = self._get_mock_scraped_questions(source_url, company)
                    scraped_questions.extend(mock_questions)
                    
                    if len(scraped_questions) >= count:
                        break
                        
                except Exception as e:
                    logger.warning(f"Error scraping from {source_url}: {str(e)}")
                    continue
            
            return scraped_questions[:count]
            
        except Exception as e:
            logger.error(f"Error in scraping questions: {str(e)}")
            return []
    
    def _get_mock_scraped_questions(self, source_url: str, company: Optional[str]) -> List[Dict]:
        """Mock implementation of scraped questions"""
        # In real implementation, this would parse actual web content
        mock_questions = [
            {
                'type': 'behavioral',
                'category': 'Leadership',
                'question_text': 'Describe a time when you had to make a difficult product decision with limited data.',
                'time_limit': 240,
                'difficulty': 'medium',
                'skills': ['Decision Making', 'Leadership', 'Data Analysis'],
                'source': 'scraped',
                'source_url': source_url
            },
            {
                'type': 'product_design',
                'category': 'Design Thinking',
                'question_text': 'How would you improve the user onboarding experience for a mobile banking app?',
                'time_limit': 300,
                'difficulty': 'medium',
                'skills': ['User Experience', 'Design Thinking', 'Mobile Product'],
                'source': 'scraped',
                'source_url': source_url
            }
        ]
        
        return mock_questions
    
    def _deduplicate_questions(self, questions: List[Dict], target_count: int) -> List[Dict]:
        """Remove duplicate questions using embedding similarity"""
        if len(questions) <= target_count:
            return questions
        
        try:
            # Generate embeddings for all questions
            question_texts = [q['question_text'] for q in questions]
            embeddings = self._get_embeddings(question_texts)
            
            # Calculate similarity matrix
            similarity_matrix = cosine_similarity(embeddings)
            
            # Select diverse questions
            selected_indices = [0]  # Start with first question
            
            for i in range(1, len(questions)):
                # Check if this question is too similar to already selected ones
                max_similarity = max(similarity_matrix[i][j] for j in selected_indices)
                
                if max_similarity < 0.8:  # Threshold for similarity
                    selected_indices.append(i)
                    
                if len(selected_indices) >= target_count:
                    break
            
            return [questions[i] for i in selected_indices]
            
        except Exception as e:
            logger.error(f"Error in deduplication: {str(e)}")
            return questions[:target_count]
    
    def _get_embeddings(self, texts: List[str]) -> np.ndarray:
        """Get embeddings for texts using OpenAI"""
        embeddings = []
        
        for text in texts:
            # Check cache first
            text_hash = hashlib.md5(text.encode()).hexdigest()
            if text_hash in self.embedding_cache:
                embeddings.append(self.embedding_cache[text_hash])
                continue
            
            try:
                response = self.openai_client.embeddings.create(
                    model="text-embedding-ada-002",
                    input=text
                )
                embedding = response.data[0].embedding
                embeddings.append(embedding)
                
                # Cache the embedding
                self.embedding_cache[text_hash] = embedding
                
            except Exception as e:
                logger.error(f"Error getting embedding for text: {str(e)}")
                # Use zero vector as fallback
                embeddings.append([0.0] * 1536)  # Ada-002 embedding size
        
        return np.array(embeddings)
    
    def _store_questions_vector(self, questions: List[Dict]):
        """Store questions in vector database for future retrieval"""
        try:
            if self.pinecone_api_key:
                self._store_in_pinecone(questions)
            elif self.weaviate_url:
                self._store_in_weaviate(questions)
            else:
                logger.info("No vector database configured, skipping storage")
                
        except Exception as e:
            logger.error(f"Error storing questions in vector DB: {str(e)}")
    
    def _store_in_pinecone(self, questions: List[Dict]):
        """Store questions in Pinecone vector database"""
        try:
            import pinecone
            
            pinecone.init(api_key=self.pinecone_api_key, environment="us-west1-gcp")
            
            # Create index if it doesn't exist
            index_name = "pm-interview-questions"
            if index_name not in pinecone.list_indexes():
                pinecone.create_index(index_name, dimension=1536)
            
            index = pinecone.Index(index_name)
            
            # Prepare vectors for upsert
            vectors = []
            for i, question in enumerate(questions):
                embedding = self._get_embeddings([question['question_text']])[0]
                
                vectors.append({
                    'id': f"q_{datetime.utcnow().timestamp()}_{i}",
                    'values': embedding.tolist(),
                    'metadata': {
                        'question_text': question['question_text'],
                        'type': question['type'],
                        'category': question['category'],
                        'difficulty': question['difficulty'],
                        'skills': json.dumps(question['skills']),
                        'source': question['source']
                    }
                })
            
            # Upsert vectors
            index.upsert(vectors)
            logger.info(f"Stored {len(vectors)} questions in Pinecone")
            
        except Exception as e:
            logger.error(f"Error storing in Pinecone: {str(e)}")
    
    def _store_in_weaviate(self, questions: List[Dict]):
        """Store questions in Weaviate vector database"""
        try:
            import weaviate
            
            client = weaviate.Client(self.weaviate_url)
            
            # Create schema if it doesn't exist
            schema = {
                "class": "PMQuestion",
                "properties": [
                    {"name": "questionText", "dataType": ["text"]},
                    {"name": "type", "dataType": ["string"]},
                    {"name": "category", "dataType": ["string"]},
                    {"name": "difficulty", "dataType": ["string"]},
                    {"name": "skills", "dataType": ["string[]"]},
                    {"name": "source", "dataType": ["string"]}
                ]
            }
            
            if not client.schema.exists("PMQuestion"):
                client.schema.create_class(schema)
            
            # Add questions
            for question in questions:
                client.data_object.create(
                    data_object={
                        "questionText": question['question_text'],
                        "type": question['type'],
                        "category": question['category'],
                        "difficulty": question['difficulty'],
                        "skills": question['skills'],
                        "source": question['source']
                    },
                    class_name="PMQuestion"
                )
            
            logger.info(f"Stored {len(questions)} questions in Weaviate")
            
        except Exception as e:
            logger.error(f"Error storing in Weaviate: {str(e)}")
    
    def _get_fallback_questions(self, count: int) -> List[Dict]:
        """Get fallback questions when generation fails"""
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
    
    def search_similar_questions(self, query: str, count: int = 5) -> List[Dict]:
        """Search for similar questions using vector similarity"""
        try:
            query_embedding = self._get_embeddings([query])[0]
            
            if self.pinecone_api_key:
                return self._search_pinecone(query_embedding, count)
            elif self.weaviate_url:
                return self._search_weaviate(query, count)
            else:
                logger.warning("No vector database configured for search")
                return []
                
        except Exception as e:
            logger.error(f"Error searching similar questions: {str(e)}")
            return []
    
    def _search_pinecone(self, query_embedding: np.ndarray, count: int) -> List[Dict]:
        """Search similar questions in Pinecone"""
        try:
            import pinecone
            
            pinecone.init(api_key=self.pinecone_api_key, environment="us-west1-gcp")
            index = pinecone.Index("pm-interview-questions")
            
            results = index.query(
                vector=query_embedding.tolist(),
                top_k=count,
                include_metadata=True
            )
            
            questions = []
            for match in results['matches']:
                metadata = match['metadata']
                questions.append({
                    'question_text': metadata['question_text'],
                    'type': metadata['type'],
                    'category': metadata['category'],
                    'difficulty': metadata['difficulty'],
                    'skills': json.loads(metadata['skills']),
                    'source': metadata['source'],
                    'similarity_score': match['score']
                })
            
            return questions
            
        except Exception as e:
            logger.error(f"Error searching Pinecone: {str(e)}")
            return []
    
    def _search_weaviate(self, query: str, count: int) -> List[Dict]:
        """Search similar questions in Weaviate"""
        try:
            import weaviate
            
            client = weaviate.Client(self.weaviate_url)
            
            result = client.query.get("PMQuestion", [
                "questionText", "type", "category", "difficulty", "skills", "source"
            ]).with_near_text({
                "concepts": [query]
            }).with_limit(count).do()
            
            questions = []
            for item in result['data']['Get']['PMQuestion']:
                questions.append({
                    'question_text': item['questionText'],
                    'type': item['type'],
                    'category': item['category'],
                    'difficulty': item['difficulty'],
                    'skills': item['skills'],
                    'source': item['source']
                })
            
            return questions
            
        except Exception as e:
            logger.error(f"Error searching Weaviate: {str(e)}")
            return []