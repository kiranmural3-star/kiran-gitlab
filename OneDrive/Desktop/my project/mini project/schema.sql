-- Smart Student Study Planner & Performance Tracker
-- MySQL Database Schema Definition (Updated with Admin & Presets)

CREATE DATABASE IF NOT EXISTS study_planner_db;
USE study_planner_db;

-- 1. Students Table
CREATE TABLE IF NOT EXISTS students (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    is_admin TINYINT(1) DEFAULT 0,
    status VARCHAR(20) DEFAULT 'active', -- 'active' or 'inactive'
    target_daily_hours DECIMAL(3,1) DEFAULT 3.5,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Subjects Table
CREATE TABLE IF NOT EXISTS subjects (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    subject VARCHAR(100) NOT NULL,
    total_units INT DEFAULT 5,
    difficulty INT DEFAULT 3, -- Rating from 1 (Easy) to 5 (Very Hard)
    exam_date DATETIME NOT NULL,
    color VARCHAR(20) DEFAULT '#06b6d4',
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 3. Tasks Table
CREATE TABLE IF NOT EXISTS tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    subject_id INT NOT NULL,
    task VARCHAR(255) NOT NULL,
    estimated_hours DECIMAL(3,1) DEFAULT 1.0,
    deadline DATE,
    status ENUM('pending', 'completed') DEFAULT 'pending',
    completed_at DATETIME NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);

-- 4. Study Sessions Table
CREATE TABLE IF NOT EXISTS study_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    subject VARCHAR(100) NOT NULL,
    duration INT NOT NULL, -- Duration in minutes
    date DATE DEFAULT (CURRENT_DATE),
    notes TEXT,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 5. Subject Presets Table (Admin Suggested Subjects)
CREATE TABLE IF NOT EXISTS subject_presets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    default_difficulty INT DEFAULT 3,
    category VARCHAR(50) DEFAULT 'General',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
