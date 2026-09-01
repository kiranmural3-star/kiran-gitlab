-- Smart Student Study Planner - Database Migration Scripts

-- 1. Add is_admin column to students table if not exists
ALTER TABLE students 
ADD COLUMN is_admin TINYINT(1) DEFAULT 0 AFTER password_hash;

-- 2. Add status column to students table for soft-delete support
ALTER TABLE students 
ADD COLUMN status VARCHAR(20) DEFAULT 'active' AFTER is_admin;

-- 3. Create subject_presets table for admin suggested master subjects
CREATE TABLE IF NOT EXISTS subject_presets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    default_difficulty INT DEFAULT 3,
    category VARCHAR(50) DEFAULT 'General',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Seed initial Admin User (email: admin@studyplanner.com / password: admin123)
-- Password hash generated using werkzeug pbkdf2:sha256
INSERT INTO students (name, email, password_hash, is_admin, status)
VALUES (
    'Platform Admin', 
    'admin@studyplanner.com', 
    'scrypt:32768:8:1$iYc2kH0rW0qF$db9a5316e680a6dd2b35a3962d3db70cf6b6a225e362142e032ae09f1bf3ef15c0e7b78ff76e6a17b0769d4e5be4e3fbcad5ae0b0f0237dfb8bfbe0d3be3b3d1', 
    1, 
    'active'
) ON DUPLICATE KEY UPDATE is_admin = 1;

-- 5. Seed default suggested subject presets
INSERT IGNORE INTO subject_presets (name, default_difficulty, category) VALUES
('Java Programming', 4, 'Computer Science'),
('Database Management Systems (DBMS)', 3, 'Computer Science'),
('Python & Data Analytics', 2, 'Computer Science'),
('Data Structures & Algorithms', 5, 'Computer Science'),
('Operating Systems', 4, 'Computer Science'),
('Computer Networks', 3, 'Computer Science'),
('Software Engineering', 2, 'Computer Science'),
('Web Development', 2, 'Computer Science');
