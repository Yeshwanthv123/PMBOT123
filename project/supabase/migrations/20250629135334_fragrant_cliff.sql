-- PostgreSQL Database Setup Script
-- Run this script to create the database and user

-- Create database
CREATE DATABASE pm_interview_db;

-- Create user (optional - you can use existing user)
CREATE USER pm_user WITH PASSWORD 'your_password_here';

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE pm_interview_db TO pm_user;

-- Connect to the database
\c pm_interview_db;

-- Grant schema privileges
GRANT ALL ON SCHEMA public TO pm_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO pm_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO pm_user;

-- Enable UUID extension (optional, for UUID primary keys)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";