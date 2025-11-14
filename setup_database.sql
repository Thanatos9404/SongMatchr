-- SongMatchr Database Setup
-- Run this with: psql -U postgres -f setup_database.sql

-- Drop existing database if it exists
DROP DATABASE IF EXISTS songmatchr;
DROP USER IF EXISTS songmatchr;

-- Create new user first
CREATE USER songmatchr WITH PASSWORD 'songmatchr' CREATEDB;

-- Create new database with songmatchr as owner
CREATE DATABASE songmatchr OWNER songmatchr;

-- Grant all privileges
GRANT ALL PRIVILEGES ON DATABASE songmatchr TO songmatchr;

-- Connect to the database as postgres
\c songmatchr postgres

-- Grant schema privileges (for PostgreSQL 15+)
GRANT ALL ON SCHEMA public TO songmatchr;
GRANT CREATE ON SCHEMA public TO songmatchr;
GRANT USAGE ON SCHEMA public TO songmatchr;

-- Grant privileges on all existing tables and sequences
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO songmatchr;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO songmatchr;

-- Set default privileges for future objects created by postgres
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO songmatchr;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO songmatchr;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON FUNCTIONS TO songmatchr;

-- Set default privileges for objects created by songmatchr
ALTER DEFAULT PRIVILEGES FOR USER songmatchr IN SCHEMA public GRANT ALL ON TABLES TO songmatchr;
ALTER DEFAULT PRIVILEGES FOR USER songmatchr IN SCHEMA public GRANT ALL ON SEQUENCES TO songmatchr;

-- Make songmatchr the owner of the public schema
ALTER SCHEMA public OWNER TO songmatchr;

\echo 'Database songmatchr created successfully!'
\echo 'User songmatchr has full privileges!'
\echo 'Schema public owned by songmatchr!'
