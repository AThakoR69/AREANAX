-- ==============================================================================
-- ArenaX — Esports Tournament Management Portal
-- Database Schema: MariaDB 10.4.32 / MySQL 5.7+ Compatible
-- Target Database: esports_db
-- ==============================================================================

CREATE DATABASE IF NOT EXISTS `esports_db` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `esports_db`;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS `match_scores`;
DROP TABLE IF EXISTS `matches`;
DROP TABLE IF EXISTS `leaderboard`;
DROP TABLE IF EXISTS `team_players`;
DROP TABLE IF EXISTS `teams`;
DROP TABLE IF EXISTS `tournaments`;
DROP TABLE IF EXISTS `notifications`;
DROP TABLE IF EXISTS `activity_logs`;
DROP TABLE IF EXISTS `news`;
DROP TABLE IF EXISTS `contact_messages`;
DROP TABLE IF EXISTS `faqs`;
DROP TABLE IF EXISTS `admins`;
DROP TABLE IF EXISTS `users`;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE IF NOT EXISTS `users` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(100) NOT NULL,
    `email` VARCHAR(150) NOT NULL UNIQUE,
    `password_hash` VARCHAR(255) NULL,
    `auth_provider` ENUM('local', 'google') DEFAULT 'local',
    `profile_pic` VARCHAR(255) DEFAULT 'default_avatar.png',
    `in_game_uid` VARCHAR(50) DEFAULT NULL,
    `contact` VARCHAR(20) DEFAULT NULL,
    `bio` TEXT DEFAULT NULL,
    `role` ENUM('player', 'organizer') DEFAULT 'player',
    `status` ENUM('active', 'banned', 'suspended') DEFAULT 'active',
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX `idx_user_email` (`email`),
    INDEX `idx_user_uid` (`in_game_uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `admins` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `username` VARCHAR(50) NOT NULL UNIQUE,
    `email` VARCHAR(150) NOT NULL UNIQUE,
    `password_hash` VARCHAR(255) NOT NULL,
    `role` ENUM('superadmin', 'admin', 'moderator') DEFAULT 'admin',
    `last_login` DATETIME DEFAULT NULL,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_admin_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `tournaments` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `title` VARCHAR(200) NOT NULL,
    `game` ENUM('BGMI', 'Free Fire', 'Valorant', 'Call of Duty: Mobile') NOT NULL DEFAULT 'BGMI',
    `description` TEXT NOT NULL,
    `banner_image` VARCHAR(255) DEFAULT 'default_banner.jpg',
    `entry_fee` DECIMAL(10, 2) DEFAULT 0.00,
    `prize_pool` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    `slots` INT NOT NULL DEFAULT 20,
    `max_teams` INT NOT NULL DEFAULT 20,
    `match_format` INT NOT NULL DEFAULT 3,
    `status` ENUM('Upcoming', 'Ongoing', 'Completed') NOT NULL DEFAULT 'Upcoming',
    `room_id` VARCHAR(100) DEFAULT NULL,
    `room_password` VARCHAR(100) DEFAULT NULL,
    `room_credentials_sent` TINYINT(1) DEFAULT 0,
    `match_date` DATE NOT NULL,
    `match_time` TIME NOT NULL,
    `rules` TEXT DEFAULT NULL,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX `idx_tournament_game` (`game`),
    INDEX `idx_tournament_status` (`status`),
    INDEX `idx_tournament_date` (`match_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `teams` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `tournament_id` INT NOT NULL,
    `user_id` INT DEFAULT NULL,
    `team_name` VARCHAR(100) NOT NULL,
    `leader_name` VARCHAR(100) NOT NULL,
    `leader_email` VARCHAR(150) NOT NULL,
    `leader_uid` VARCHAR(50) NOT NULL,
    `leader_phone` VARCHAR(20) NOT NULL,
    `logo_image` VARCHAR(255) DEFAULT 'default_team.png',
    `registration_status` ENUM('Pending', 'Approved', 'Rejected') DEFAULT 'Approved',
    `payment_status` ENUM('Free', 'Unpaid', 'Paid') DEFAULT 'Free',
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`tournament_id`) REFERENCES `tournaments`(`id`) ON DELETE CASCADE,
    FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL,
    INDEX `idx_team_tournament` (`tournament_id`),
    INDEX `idx_team_leader_email` (`leader_email`),
    INDEX `idx_team_name` (`team_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `team_players` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `team_id` INT NOT NULL,
    `player_name` VARCHAR(100) NOT NULL,
    `in_game_uid` VARCHAR(50) NOT NULL,
    `player_role` ENUM('Leader', 'Assaulter', 'Sniper', 'Support', 'IGL', 'Substitute') DEFAULT 'Assaulter',
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`team_id`) REFERENCES `teams`(`id`) ON DELETE CASCADE,
    INDEX `idx_player_team` (`team_id`),
    INDEX `idx_player_uid` (`in_game_uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `matches` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `tournament_id` INT NOT NULL,
    `match_number` INT NOT NULL,
    `map_name` VARCHAR(100) DEFAULT 'Erangel',
    `match_time` DATETIME DEFAULT NULL,
    `status` ENUM('Scheduled', 'Live', 'Completed') DEFAULT 'Scheduled',
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`tournament_id`) REFERENCES `tournaments`(`id`) ON DELETE CASCADE,
    INDEX `idx_match_tournament` (`tournament_id`),
    INDEX `idx_match_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `match_scores` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `match_id` INT NOT NULL,
    `tournament_id` INT NOT NULL,
    `team_id` INT NOT NULL,
    `rank` INT NOT NULL,
    `rank_points` INT NOT NULL DEFAULT 0,
    `kills` INT NOT NULL DEFAULT 0,
    `kill_points` INT NOT NULL DEFAULT 0,
    `total_points` INT NOT NULL DEFAULT 0,
    `screenshot_path` VARCHAR(255) DEFAULT NULL,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`match_id`) REFERENCES `matches`(`id`) ON DELETE CASCADE,
    FOREIGN KEY (`tournament_id`) REFERENCES `tournaments`(`id`) ON DELETE CASCADE,
    FOREIGN KEY (`team_id`) REFERENCES `teams`(`id`) ON DELETE CASCADE,
    UNIQUE KEY `unique_match_team` (`match_id`, `team_id`),
    INDEX `idx_score_tournament` (`tournament_id`),
    INDEX `idx_score_team` (`team_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `leaderboard` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `tournament_id` INT NOT NULL,
    `team_id` INT NOT NULL,
    `matches_played` INT NOT NULL DEFAULT 0,
    `total_kills` INT NOT NULL DEFAULT 0,
    `total_kill_points` INT NOT NULL DEFAULT 0,
    `total_rank_points` INT NOT NULL DEFAULT 0,
    `total_points` INT NOT NULL DEFAULT 0,
    `final_rank` INT DEFAULT 0,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (`tournament_id`) REFERENCES `tournaments`(`id`) ON DELETE CASCADE,
    FOREIGN KEY (`team_id`) REFERENCES `teams`(`id`) ON DELETE CASCADE,
    UNIQUE KEY `unique_tournament_team_leaderboard` (`tournament_id`, `team_id`),
    INDEX `idx_lb_tournament` (`tournament_id`),
    INDEX `idx_lb_points` (`total_points` DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `notifications` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT DEFAULT NULL,
    `title` VARCHAR(200) NOT NULL,
    `message` TEXT NOT NULL,
    `type` ENUM('info', 'success', 'warning', 'danger', 'match') DEFAULT 'info',
    `is_read` TINYINT(1) DEFAULT 0,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE,
    INDEX `idx_notif_user` (`user_id`),
    INDEX `idx_notif_read` (`is_read`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `activity_logs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `admin_id` INT DEFAULT NULL,
    `user_id` INT DEFAULT NULL,
    `action` VARCHAR(150) NOT NULL,
    `module` VARCHAR(80) NOT NULL,
    `ip_address` VARCHAR(50) DEFAULT NULL,
    `details` TEXT DEFAULT NULL,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`admin_id`) REFERENCES `admins`(`id`) ON DELETE SET NULL,
    FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL,
    INDEX `idx_log_module` (`module`),
    INDEX `idx_log_created` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `news` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `title` VARCHAR(255) NOT NULL,
    `slug` VARCHAR(255) NOT NULL UNIQUE,
    `category` VARCHAR(50) DEFAULT 'Tournament',
    `summary` VARCHAR(500) DEFAULT NULL,
    `content` TEXT NOT NULL,
    `image` VARCHAR(255) DEFAULT 'default_news.jpg',
    `is_published` TINYINT(1) DEFAULT 1,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `contact_messages` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(100) NOT NULL,
    `email` VARCHAR(150) NOT NULL,
    `subject` VARCHAR(200) NOT NULL,
    `message` TEXT NOT NULL,
    `is_resolved` TINYINT(1) DEFAULT 0,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `faqs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `question` VARCHAR(255) NOT NULL,
    `answer` TEXT NOT NULL,
    `category` VARCHAR(50) DEFAULT 'General',
    `display_order` INT DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
