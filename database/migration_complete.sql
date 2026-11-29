-- ==============================================================================
-- ArenaX — Schema Migration for Google OAuth, Room Email Scheduling & Match Tracking
-- ==============================================================================

USE `esports_db`;

-- 1. Users Table Updates (Fix Google Login and Nullable Password)
ALTER TABLE `users` MODIFY COLUMN `password_hash` VARCHAR(255) NULL;

-- Add auth_provider if not exists
SET @col_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = 'esports_db' AND TABLE_NAME = 'users' AND COLUMN_NAME = 'auth_provider');
SET @query = IF(@col_exists = 0, 'ALTER TABLE `users` ADD COLUMN `auth_provider` ENUM(\'local\', \'google\') DEFAULT \'local\' AFTER `password_hash`', 'SELECT 1');
PREPARE stmt FROM @query;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Add google_id if not exists
SET @col_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = 'esports_db' AND TABLE_NAME = 'users' AND COLUMN_NAME = 'google_id');
SET @query = IF(@col_exists = 0, 'ALTER TABLE `users` ADD COLUMN `google_id` VARCHAR(100) NULL AFTER `auth_provider`', 'SELECT 1');
PREPARE stmt FROM @query;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 2. Tournaments Table Updates (Scheduling & Release Tracking)
SET @col_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = 'esports_db' AND TABLE_NAME = 'tournaments' AND COLUMN_NAME = 'release_lead_minutes');
SET @query = IF(@col_exists = 0, 'ALTER TABLE `tournaments` ADD COLUMN `release_lead_minutes` INT DEFAULT 15 AFTER `room_credentials_sent`', 'SELECT 1');
PREPARE stmt FROM @query;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @col_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = 'esports_db' AND TABLE_NAME = 'tournaments' AND COLUMN_NAME = 'room_release_status');
SET @query = IF(@col_exists = 0, 'ALTER TABLE `tournaments` ADD COLUMN `room_release_status` ENUM(\'Locked\', \'Scheduled\', \'Released\', \'Failed\') DEFAULT \'Locked\' AFTER `release_lead_minutes`', 'SELECT 1');
PREPARE stmt FROM @query;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @col_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = 'esports_db' AND TABLE_NAME = 'tournaments' AND COLUMN_NAME = 'credentials_released_at');
SET @query = IF(@col_exists = 0, 'ALTER TABLE `tournaments` ADD COLUMN `credentials_released_at` DATETIME NULL AFTER `room_release_status`', 'SELECT 1');
PREPARE stmt FROM @query;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @col_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = 'esports_db' AND TABLE_NAME = 'tournaments' AND COLUMN_NAME = 'last_email_status');
SET @query = IF(@col_exists = 0, 'ALTER TABLE `tournaments` ADD COLUMN `last_email_status` VARCHAR(255) DEFAULT NULL AFTER `credentials_released_at`', 'SELECT 1');
PREPARE stmt FROM @query;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 3. Matches Table Updates
ALTER TABLE `matches` MODIFY COLUMN `status` ENUM('Scheduled', 'Registration Open', 'Registration Closed', 'Room Details Released', 'Live', 'Completed', 'Cancelled', 'Result Pending', 'Result Published') DEFAULT 'Scheduled';

SET @col_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = 'esports_db' AND TABLE_NAME = 'matches' AND COLUMN_NAME = 'room_id');
SET @query = IF(@col_exists = 0, 'ALTER TABLE `matches` ADD COLUMN `room_id` VARCHAR(100) NULL AFTER `map_name`', 'SELECT 1');
PREPARE stmt FROM @query;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @col_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = 'esports_db' AND TABLE_NAME = 'matches' AND COLUMN_NAME = 'room_password');
SET @query = IF(@col_exists = 0, 'ALTER TABLE `matches` ADD COLUMN `room_password` VARCHAR(100) NULL AFTER `room_id`', 'SELECT 1');
PREPARE stmt FROM @query;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @col_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = 'esports_db' AND TABLE_NAME = 'matches' AND COLUMN_NAME = 'start_time');
SET @query = IF(@col_exists = 0, 'ALTER TABLE `matches` ADD COLUMN `start_time` DATETIME NULL AFTER `match_time`', 'SELECT 1');
PREPARE stmt FROM @query;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @col_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = 'esports_db' AND TABLE_NAME = 'matches' AND COLUMN_NAME = 'end_time');
SET @query = IF(@col_exists = 0, 'ALTER TABLE `matches` ADD COLUMN `end_time` DATETIME NULL AFTER `start_time`', 'SELECT 1');
PREPARE stmt FROM @query;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 4. Email Logs Table (for tracking automated & manual credential dispatches)
CREATE TABLE IF NOT EXISTS `email_logs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `tournament_id` INT NULL,
    `match_id` INT NULL,
    `recipient_email` VARCHAR(150) NOT NULL,
    `recipient_name` VARCHAR(100) NULL,
    `team_name` VARCHAR(100) NULL,
    `subject` VARCHAR(255) NOT NULL,
    `status` ENUM('Queued', 'Sent', 'Failed') DEFAULT 'Queued',
    `error_message` TEXT NULL,
    `sent_at` DATETIME NULL,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`tournament_id`) REFERENCES `tournaments`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
