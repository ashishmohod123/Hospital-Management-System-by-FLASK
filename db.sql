-- Create database and tables
CREATE DATABASE IF NOT EXISTS hospital_db;
USE hospital_db;

CREATE TABLE IF NOT EXISTS doctors (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    specialization VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS patients (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    age INT,
    doctor_id INT,
    FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE SET NULL
);

INSERT INTO doctors (name, specialization) VALUES ('Dr. A', 'Cardiology'), ('Dr. B', 'Neurology');
INSERT INTO patients (name, age, doctor_id) VALUES ('John Doe', 45, 1), ('Jane Smith', 30, 2);
