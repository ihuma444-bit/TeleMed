CREATE DATABASE IF NOT EXISTS telemed CHARACTER SET utf8mb4;
USE telemed;

CREATE TABLE users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  role ENUM('patient','doctor') NOT NULL,
  name VARCHAR(50) NOT NULL,
  email VARCHAR(120) NOT NULL UNIQUE,
  password VARCHAR(255) NOT NULL,
  phone VARCHAR(20) NOT NULL DEFAULT '',
  address VARCHAR(100) NOT NULL DEFAULT '',
  dob VARCHAR(10) NOT NULL DEFAULT '',
  specialization VARCHAR(40) NOT NULL DEFAULT '',
  license VARCHAR(20) NOT NULL DEFAULT '',
  experience INT NOT NULL DEFAULT 0,
  fee INT NOT NULL DEFAULT 100
);

CREATE TABLE appointments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  doctor_id INT NOT NULL,
  date DATE NOT NULL,
  time TIME NOT NULL,
  reason VARCHAR(500) NOT NULL,
  status ENUM('Pending','Confirmed','Completed','Cancelled') NOT NULL DEFAULT 'Pending',
  FOREIGN KEY (patient_id) REFERENCES users(id),
  FOREIGN KEY (doctor_id) REFERENCES users(id)
);

CREATE TABLE slots (
  id INT AUTO_INCREMENT PRIMARY KEY,
  doctor_id INT NOT NULL,
  time TIME NOT NULL,
  duration INT NOT NULL,
  FOREIGN KEY (doctor_id) REFERENCES users(id)
);

CREATE TABLE prescriptions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  appointment_id INT NOT NULL,
  text VARCHAR(500) NOT NULL,
  created DATE NOT NULL,
  FOREIGN KEY (appointment_id) REFERENCES appointments(id)
);

CREATE TABLE messages (
  id INT AUTO_INCREMENT PRIMARY KEY,
  appointment_id INT NOT NULL,
  sender_id INT NOT NULL,
  text VARCHAR(1000) NOT NULL,
  created VARCHAR(5) NOT NULL,
  FOREIGN KEY (appointment_id) REFERENCES appointments(id),
  FOREIGN KEY (sender_id) REFERENCES users(id)
);

INSERT INTO users (role,name,email,password,specialization,license,fee) VALUES
('doctor','Dr. Ahmed Khan','ahmed@telemed.my','scrypt:32768:8:1$elGV1jTpJ8xFu68P$e00bcf29b1dbc1360d64136b2329074149daa794f4bf3dcb5658b5f19428eafece4fe60b750f14dda48b45ac5368dc84e4a65c44edad9439e85f0dfc7c4781b6','Cardiology','MCN-123456',150),
('doctor','Dr. Fatima Ali','fatima@telemed.my','scrypt:32768:8:1$elGV1jTpJ8xFu68P$e00bcf29b1dbc1360d64136b2329074149daa794f4bf3dcb5658b5f19428eafece4fe60b750f14dda48b45ac5368dc84e4a65c44edad9439e85f0dfc7c4781b6','General Practice','MCN-123457',100),
('doctor','Dr. Hassan Raza','hassan@telemed.my','scrypt:32768:8:1$elGV1jTpJ8xFu68P$e00bcf29b1dbc1360d64136b2329074149daa794f4bf3dcb5658b5f19428eafece4fe60b750f14dda48b45ac5368dc84e4a65c44edad9439e85f0dfc7c4781b6','Neurology','MCN-123458',200),
('doctor','Dr. Ayesha Malik','ayesha@telemed.my','scrypt:32768:8:1$elGV1jTpJ8xFu68P$e00bcf29b1dbc1360d64136b2329074149daa794f4bf3dcb5658b5f19428eafece4fe60b750f14dda48b45ac5368dc84e4a65c44edad9439e85f0dfc7c4781b6','Pediatrics','MCN-123459',120),
('doctor','Dr. Usman Tariq','usman@telemed.my','scrypt:32768:8:1$elGV1jTpJ8xFu68P$e00bcf29b1dbc1360d64136b2329074149daa794f4bf3dcb5658b5f19428eafece4fe60b750f14dda48b45ac5368dc84e4a65c44edad9439e85f0dfc7c4781b6','Dermatology','MCN-123460',180),
('doctor','Dr. Zainab Shah','zainab@telemed.my','scrypt:32768:8:1$elGV1jTpJ8xFu68P$e00bcf29b1dbc1360d64136b2329074149daa794f4bf3dcb5658b5f19428eafece4fe60b750f14dda48b45ac5368dc84e4a65c44edad9439e85f0dfc7c4781b6','Orthopedic','MCN-123461',220);

INSERT INTO users (role,name,email,password) VALUES
('patient','Ali Ahmed','ali@example.com','scrypt:32768:8:1$elGV1jTpJ8xFu68P$e00bcf29b1dbc1360d64136b2329074149daa794f4bf3dcb5658b5f19428eafece4fe60b750f14dda48b45ac5368dc84e4a65c44edad9439e85f0dfc7c4781b6');
