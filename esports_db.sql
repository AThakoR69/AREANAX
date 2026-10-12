-- ==============================================================================
-- ArenaX — Esports Tournament Management Portal
-- Database Schema: MariaDB 10.4.32 / MySQL 5.7+ Compatible
-- Target Database: esports_db
-- ==============================================================================

CREATE DATABASE IF NOT EXISTS `esports_db` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `esports_db`;

-- Drop existing tables in reverse dependency order if resetting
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

-- ==============================================================================
-- 1. USERS TABLE
-- ==============================================================================
CREATE TABLE IF NOT EXISTS `users` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(100) NOT NULL,
    `email` VARCHAR(150) NOT NULL UNIQUE,
    `password_hash` VARCHAR(255) NOT NULL,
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

-- ==============================================================================
-- 2. ADMINS TABLE
-- ==============================================================================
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

-- ==============================================================================
-- 3. TOURNAMENTS TABLE
-- ==============================================================================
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
    `match_format` INT NOT NULL DEFAULT 3 COMMENT 'Number of matches, e.g. 1 to 5',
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

-- ==============================================================================
-- 4. TEAMS TABLE (Tournament Registrations)
-- ==============================================================================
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

-- ==============================================================================
-- 5. TEAM PLAYERS TABLE (Roster of 4 or 5 players)
-- ==============================================================================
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

-- ==============================================================================
-- 6. MATCHES TABLE (Match Schedule within a Tournament)
-- ==============================================================================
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

-- ==============================================================================
-- 7. MATCH SCORES TABLE (Score Entries per Match per Team)
-- ==============================================================================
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

-- ==============================================================================
-- 8. LEADERBOARD TABLE (Cached Aggregated Standings)
-- ==============================================================================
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

-- ==============================================================================
-- 9. NOTIFICATIONS TABLE
-- ==============================================================================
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

-- ==============================================================================
-- 10. ACTIVITY LOGS TABLE (Admin and System audit)
-- ==============================================================================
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

-- ==============================================================================
-- 11. NEWS / ANNOUNCEMENTS TABLE
-- ==============================================================================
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

-- ==============================================================================
-- 12. CONTACT MESSAGES TABLE
-- ==============================================================================
CREATE TABLE IF NOT EXISTS `contact_messages` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(100) NOT NULL,
    `email` VARCHAR(150) NOT NULL,
    `subject` VARCHAR(200) NOT NULL,
    `message` TEXT NOT NULL,
    `is_resolved` TINYINT(1) DEFAULT 0,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==============================================================================
-- 13. FAQS TABLE
-- ==============================================================================
CREATE TABLE IF NOT EXISTS `faqs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `question` VARCHAR(255) NOT NULL,
    `answer` TEXT NOT NULL,
    `category` VARCHAR(50) DEFAULT 'General',
    `display_order` INT DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==============================================================================
-- SEED DATA
-- Default Passwords:
-- Admin: 'admin123' (werkzeug scrypt hash)
-- Demo Player: 'player123'
-- ==============================================================================

-- Super Admin
INSERT INTO `admins` (`id`, `username`, `email`, `password_hash`, `role`) VALUES
(1, 'superadmin', 'admin@arenax.com', 'scrypt:32768:8:1$k529Rj3n1Y5bLp7Q$d62ff6bc92d192138979bca4028b18206d203a27c7f394fe3d191ec4d57c7c0065be9f727c62bb95be5fcfbb66bc0bc44c9b9cb128f73aa8b663b1aa0574de92', 'superadmin');

-- Demo Users
INSERT INTO `users` (`id`, `name`, `email`, `password_hash`, `in_game_uid`, `contact`, `bio`, `role`, `status`) VALUES
(1, 'Alex Mercer', 'player@arenax.com', 'scrypt:32768:8:1$k529Rj3n1Y5bLp7Q$d62ff6bc92d192138979bca4028b18206d203a27c7f394fe3d191ec4d57c7c0065be9f727c62bb95be5fcfbb66bc0bc44c9b9cb128f73aa8b663b1aa0574de92', '5129384721', '+919876543210', 'Competitive BGMI Assaulter & Captain.', 'player', 'active'),
(2, 'Viper Strike', 'viper@arenax.com', 'scrypt:32768:8:1$k529Rj3n1Y5bLp7Q$d62ff6bc92d192138979bca4028b18206d203a27c7f394fe3d191ec4d57c7c0065be9f727c62bb95be5fcfbb66bc0bc44c9b9cb128f73aa8b663b1aa0574de92', '5192837465', '+919876543211', 'Valorant Duelist & Tactician.', 'player', 'active');

-- Sample Tournaments
INSERT INTO `tournaments` (`id`, `title`, `game`, `description`, `banner_image`, `entry_fee`, `prize_pool`, `slots`, `max_teams`, `match_format`, `status`, `room_id`, `room_password`, `match_date`, `match_time`, `rules`) VALUES
(1, 'BGMI Cyber Battlegrounds Championship', 'BGMI', 'The premier Battlegrounds Mobile India showdown. 20 Squads, 3 Maps, 1 Champion. High octane competitive battle with live official point calculation.', 'banner_bgmi.jpg', 0.00, 50000.00, 20, 20, 3, 'Ongoing', 'AX-BGMI-9921', 'NEON#2026', CURDATE(), '18:00:00', '1. Emulators are strictly prohibited.\n2. In-game voice or Discord mandatory for team captain.\n3. Teaming up or hacking results in permanent ban.\n4. BGMI Standard Point System applies (Rank 1: 15pts).'),
(2, 'Valorant Neon Clash Masters', 'Valorant', '5v5 Tactical FPS Tournament on Mumbai Server. Double Elimination format with prize pool of INR 35,000.', 'banner_valorant.jpg', 0.00, 35000.00, 16, 16, 3, 'Upcoming', NULL, NULL, DATE_ADD(CURDATE(), INTERVAL 2 DAY), '19:30:00', '1. Standard competitive rules.\n2. Veto system for map picks.\n3. Minimum tier: Platinum 1.'),
(3, 'Free Fire Cyber Rampage Series', 'Free Fire', 'Squad Battle Royale championship across Bermuda and Purgatory maps.', 'banner_ff.jpg', 0.00, 25000.00, 24, 24, 3, 'Upcoming', NULL, NULL, DATE_ADD(CURDATE(), INTERVAL 4 DAY), '17:00:00', '1. Mobile devices only.\n2. Gun properties disabled.'),
(4, 'CODM Warfare Legends Season 4', 'Call of Duty: Mobile', 'Hardpoint and Search & Destroy competitive tournament.', 'banner_codm.jpg', 0.00, 20000.00, 16, 16, 3, 'Completed', 'AX-CODM-402', 'VICTORY77', DATE_SUB(CURDATE(), INTERVAL 3 DAY), '16:00:00', 'Official CODM World Championship ruleset.');

-- Sample Matches for Tournament 1
INSERT INTO `matches` (`id`, `tournament_id`, `match_number`, `map_name`, `match_time`, `status`) VALUES
(1, 1, 1, 'Erangel', CONCAT(CURDATE(), ' 18:00:00'), 'Completed'),
(2, 1, 2, 'Miramar', CONCAT(CURDATE(), ' 19:00:00'), 'Completed'),
(3, 1, 3, 'Sanhok', CONCAT(CURDATE(), ' 20:00:00'), 'Live');

-- Sample Teams for Tournament 1
INSERT INTO `teams` (`id`, `tournament_id`, `user_id`, `team_name`, `leader_name`, `leader_email`, `leader_uid`, `leader_phone`, `logo_image`, `registration_status`, `payment_status`) VALUES
(1, 1, 1, 'GodLike Cyber', 'Alex Mercer', 'player@arenax.com', '5129384721', '+919876543210', 'team_godlike.png', 'Approved', 'Free'),
(2, 1, NULL, 'Soul Warriors', 'Mortal Scout', 'soul@arenax.com', '5938471029', '+919876543212', 'team_soul.png', 'Approved', 'Free'),
(3, 1, NULL, 'Hydra Elite', 'Dynamo Thunder', 'hydra@arenax.com', '5482910394', '+919876543213', 'team_hydra.png', 'Approved', 'Free'),
(4, 1, NULL, 'Team XSpark', 'Mavi Storm', 'xspark@arenax.com', '5729104821', '+919876543214', 'team_xspark.png', 'Approved', 'Free');

-- Sample Players for Team 1
INSERT INTO `team_players` (`id`, `team_id`, `player_name`, `in_game_uid`, `player_role`) VALUES
(1, 1, 'Jonathan_AX', '5129384721', 'Assaulter'),
(2, 1, 'Shadow_AX', '5129384722', 'Sniper'),
(3, 1, 'Zgod_AX', '5129384723', 'Support'),
(4, 1, 'Clutch_AX', '5129384724', 'IGL');

-- Sample Players for Team 2
INSERT INTO `team_players` (`id`, `team_id`, `player_name`, `in_game_uid`, `player_role`) VALUES
(5, 2, 'Goblin_AX', '5938471029', 'Assaulter'),
(6, 2, 'Omega_AX', '5938471030', 'IGL'),
(7, 2, 'Akshat_AX', '5938471031', 'Assaulter'),
(8, 2, 'Neyo_AX', '5938471032', 'Support');

-- Sample Players for Team 3
INSERT INTO `team_players` (`id`, `team_id`, `player_name`, `in_game_uid`, `player_role`) VALUES
(9, 3, 'Hydra_Alpha', '5482910394', 'IGL'),
(10, 3, 'Hydra_Bravo', '5482910395', 'Assaulter'),
(11, 3, 'Hydra_Charlie', '5482910396', 'Sniper'),
(12, 3, 'Hydra_Delta', '5482910397', 'Support');

-- Sample Players for Team 4
INSERT INTO `team_players` (`id`, `team_id`, `player_name`, `in_game_uid`, `player_role`) VALUES
(13, 4, 'XSpark_Ninja', '5729104821', 'Assaulter'),
(14, 4, 'XSpark_Ghost', '5729104822', 'Sniper'),
(15, 4, 'XSpark_Blaze', '5729104823', 'IGL'),
(16, 4, 'XSpark_Venom', '5729104824', 'Support');

-- Match 1 Scores (Rank points: 1st=15, 2nd=12, 3rd=10, 4th=8)
INSERT INTO `match_scores` (`match_id`, `tournament_id`, `team_id`, `rank`, `rank_points`, `kills`, `kill_points`, `total_points`) VALUES
(1, 1, 1, 1, 15, 12, 12, 27),
(1, 1, 2, 2, 12, 8, 8, 20),
(1, 1, 3, 3, 10, 5, 5, 15),
(1, 1, 4, 4, 8, 3, 3, 11);

-- Match 2 Scores
INSERT INTO `match_scores` (`match_id`, `tournament_id`, `team_id`, `rank`, `rank_points`, `kills`, `kill_points`, `total_points`) VALUES
(2, 1, 2, 1, 15, 10, 10, 25),
(2, 1, 1, 2, 12, 9, 9, 21),
(2, 1, 4, 3, 10, 7, 7, 17),
(2, 1, 3, 4, 8, 4, 4, 12);

-- Aggregated Leaderboard for Tournament 1
INSERT INTO `leaderboard` (`tournament_id`, `team_id`, `matches_played`, `total_kills`, `total_kill_points`, `total_rank_points`, `total_points`, `final_rank`) VALUES
(1, 1, 2, 21, 21, 27, 48, 1),
(1, 2, 2, 18, 18, 27, 45, 2),
(1, 4, 2, 10, 10, 18, 28, 3),
(1, 3, 2, 9, 9, 18, 27, 4);

-- Sample FAQs
INSERT INTO `faqs` (`question`, `answer`, `category`, `display_order`) VALUES
('How do I register a squad for a tournament?', 'Navigate to the Tournaments page, select an active tournament, and click "Register Team". Fill in your team name, 4 player UIDs, and captain details.', 'Registration', 1),
('When do we receive the custom Room ID and Password?', 'Room credentials are sent to the registered team leader email and updated directly on your dashboard 15 minutes before the match start time.', 'Matches', 2),
('How is the leaderboard calculated?', 'We strictly adhere to official esports standards. In BGMI, Rank 1 receives 15 points, Rank 2 gets 12 points, Rank 3 gets 10 points, plus 1 point per confirmed kill.', 'Scoring', 3),
('Can I participate in multiple games?', 'Yes! You can register squads in BGMI, Free Fire, Valorant, and CODM tournaments simultaneously provided schedule timings do not conflict.', 'General', 4);

-- Sample News
INSERT INTO `news` (`title`, `slug`, `category`, `summary`, `content`, `image`, `is_published`) VALUES
('ArenaX National Championship 2026 Announced', 'arenax-national-championship-2026', 'Championship', 'Registrations are now open for the grand INR 100,000 esports mega event.', 'The biggest college and grassroots esports championship is here. Featuring BGMI, Valorant, Free Fire, and CODM. Register your squad before slots fill up!', 'news_championship.jpg', 1),
('Automated OCR & Real-Time Leaderboard System Live', 'automated-ocr-leaderboard-live', 'Platform Update', 'Experience lightning-fast point updates and screenshot verification on ArenaX.', 'We are proud to introduce automated OCR result verification and instant Excel synchronization for match organizers and competitive players.', 'news_tech.jpg', 1);

-- Sample Notifications
INSERT INTO `notifications` (`user_id`, `title`, `message`, `type`, `is_read`) VALUES
(1, 'Welcome to ArenaX!', 'Your account has been activated. Browse ongoing tournaments and assemble your squad.', 'info', 0),
(1, 'Match 3 Starting Soon', 'Match 3 on Sanhok begins at 20:00. Room credentials will be broadcasted shortly.', 'match', 0);
