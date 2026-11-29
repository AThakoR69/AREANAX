-- ==============================================================================
-- ArenaX Update 7.0 Migration: Player Ban System, Registration Editing & Audit
-- Safe, incremental, non-destructive migration
-- ==============================================================================

USE `esports_db`;

-- 1. Banned Records Table
CREATE TABLE IF NOT EXISTS `banned_records` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `ban_type` ENUM('email', 'uid') NOT NULL,
    `email` VARCHAR(150) DEFAULT NULL,
    `game` VARCHAR(50) DEFAULT NULL,
    `in_game_uid` VARCHAR(50) DEFAULT NULL,
    `reason` TEXT NOT NULL,
    `banned_by_admin_id` INT DEFAULT NULL,
    `admin_username` VARCHAR(100) DEFAULT NULL,
    `status` ENUM('active', 'revoked') DEFAULT 'active',
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `revoked_at` TIMESTAMP NULL DEFAULT NULL,
    `revoked_by_admin_id` INT DEFAULT NULL,
    FOREIGN KEY (`banned_by_admin_id`) REFERENCES `admins`(`id`) ON DELETE SET NULL,
    FOREIGN KEY (`revoked_by_admin_id`) REFERENCES `admins`(`id`) ON DELETE SET NULL,
    INDEX `idx_ban_type` (`ban_type`),
    INDEX `idx_ban_email` (`email`),
    INDEX `idx_ban_uid_game` (`game`, `in_game_uid`),
    INDEX `idx_ban_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Team Registration Edit Logs Table
CREATE TABLE IF NOT EXISTS `team_edit_logs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `team_id` INT NOT NULL,
    `tournament_id` INT NOT NULL,
    `edited_by_user_id` INT DEFAULT NULL,
    `changes_summary` TEXT NOT NULL,
    `previous_data` JSON DEFAULT NULL,
    `updated_data` JSON DEFAULT NULL,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`team_id`) REFERENCES `teams`(`id`) ON DELETE CASCADE,
    FOREIGN KEY (`tournament_id`) REFERENCES `tournaments`(`id`) ON DELETE CASCADE,
    FOREIGN KEY (`edited_by_user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL,
    INDEX `idx_team_edit_team` (`team_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Teams updated_at column
SET @col_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS 
    WHERE TABLE_SCHEMA = DATABASE() 
      AND TABLE_NAME = 'teams' 
      AND COLUMN_NAME = 'updated_at'
);
SET @sql = IF(@col_exists = 0, 'ALTER TABLE `teams` ADD COLUMN `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP AFTER `created_at`', 'SELECT 1');
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
