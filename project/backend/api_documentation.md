# PM Interview Bot API Documentation

## Base URL
```
http://localhost:5000/api
```

## Authentication
All protected endpoints require a JWT token in the Authorization header:
```
Authorization: Bearer <your_jwt_token>
```

## Endpoints

### Authentication

#### Register User
```http
POST /auth/register
Content-Type: application/json

{
  "email": "user@example.com",
  "name": "John Doe",
  "password": "securepassword"
}
```

#### Login User
```http
POST /auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "securepassword"
}
```

#### Social Login
```http
POST /auth/social-login
Content-Type: application/json

{
  "provider": "google", // or "linkedin"
  "token": "social_media_access_token"
}
```

### User Profile

#### Get User Profile
```http
GET /user/profile
Authorization: Bearer <token>
```

#### Update User Profile
```http
PUT /user/profile
Authorization: Bearer <token>
Content-Type: application/json

{
  "name": "Updated Name",
  "experience": "3-5",
  "current_role": "Senior Product Manager",
  "region": "North America"
}
```

### Companies

#### Get Companies (with search)
```http
GET /companies?search=google&page=1&per_page=20
```

#### Create Company (Admin only)
```http
POST /companies
Authorization: Bearer <admin_token>
Content-Type: application/json

{
  "name": "Company Name",
  "category": "Tech",
  "keywords": ["keyword1", "keyword2"],
  "logo_url": "https://example.com/logo.png",
  "color_scheme": "from-blue-500 to-purple-600",
  "description": "Company description"
}
```

### Job Descriptions

#### Create Job Description
```http
POST /job-descriptions
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "Senior Product Manager",
  "company_name": "Tech Corp",
  "content": "Full job description text here..."
}
```

#### Get User's Job Descriptions
```http
GET /job-descriptions?page=1&per_page=10
Authorization: Bearer <token>
```

### Questions

#### Get Questions
```http
GET /questions?interview_type_id=1&company_id=2&job_description_id=3
Authorization: Bearer <token>
```

### Interview Sessions

#### Start Interview Session
```http
POST /interview-sessions
Authorization: Bearer <token>
Content-Type: application/json

{
  "interview_type_id": 1,
  "job_description_id": 2 // optional
}
```

#### Submit Answer
```http
POST /interview-sessions/{session_id}/answers
Authorization: Bearer <token>
Content-Type: application/json

{
  "question_id": 1,
  "answer_text": "My detailed answer here...",
  "time_spent": 180,
  "is_voice_answer": false,
  "confidence_score": 0.85
}
```

#### Complete Interview Session
```http
POST /interview-sessions/{session_id}/complete
Authorization: Bearer <token>
```

### Results and Analytics

#### Get Interview Results
```http
GET /interview-sessions/{session_id}/results
Authorization: Bearer <token>
```

#### Get Interview History
```http
GET /user/interview-history?page=1&per_page=10
Authorization: Bearer <token>
```

#### Get User Analytics
```http
GET /user/analytics
Authorization: Bearer <token>
```

## Response Format

### Success Response
```json
{
  "message": "Success message",
  "data": {
    // Response data
  }
}
```

### Error Response
```json
{
  "error": "Error message"
}
```

## Status Codes
- 200: Success
- 201: Created
- 400: Bad Request
- 401: Unauthorized
- 403: Forbidden
- 404: Not Found
- 409: Conflict
- 500: Internal Server Error