-- ==============================================================================
-- ArenaX — Sample Seed Data for MariaDB 10.4.32
-- ==============================================================================

USE `esports_db`;

-- Super Admin: user 'superadmin' / password 'admin123'
INSERT INTO `admins` (`id`, `username`, `email`, `password_hash`, `role`) VALUES
(1, 'superadmin', 'admin@arenax.com', 'scrypt:32768:8:1$k529Rj3n1Y5bLp7Q$d62ff6bc92d192138979bca4028b18206d203a27c7f394fe3d191ec4d57c7c0065be9f727c62bb95be5fcfbb66bc0bc44c9b9cb128f73aa8b663b1aa0574de92', 'superadmin')
ON DUPLICATE KEY UPDATE `username`=`username`;

-- Demo Players: password 'player123'
INSERT INTO `users` (`id`, `name`, `email`, `password_hash`, `in_game_uid`, `contact`, `bio`, `role`, `status`) VALUES
(1, 'Alex Mercer', 'player@arenax.com', 'scrypt:32768:8:1$k529Rj3n1Y5bLp7Q$d62ff6bc92d192138979bca4028b18206d203a27c7f394fe3d191ec4d57c7c0065be9f727c62bb95be5fcfbb66bc0bc44c9b9cb128f73aa8b663b1aa0574de92', '5129384721', '+919876543210', 'Competitive BGMI Assaulter & Captain.', 'player', 'active'),
(2, 'Viper Strike', 'viper@arenax.com', 'scrypt:32768:8:1$k529Rj3n1Y5bLp7Q$d62ff6bc92d192138979bca4028b18206d203a27c7f394fe3d191ec4d57c7c0065be9f727c62bb95be5fcfbb66bc0bc44c9b9cb128f73aa8b663b1aa0574de92', '5192837465', '+919876543211', 'Valorant Duelist & Tactician.', 'player', 'active')
ON DUPLICATE KEY UPDATE `email`=`email`;

-- Tournaments
INSERT INTO `tournaments` (`id`, `title`, `game`, `description`, `banner_image`, `entry_fee`, `prize_pool`, `slots`, `max_teams`, `match_format`, `status`, `room_id`, `room_password`, `match_date`, `match_time`, `rules`) VALUES
(1, 'BGMI Cyber Battlegrounds Championship', 'BGMI', 'The premier Battlegrounds Mobile India showdown. 20 Squads, 3 Maps, 1 Champion.', 'banner_bgmi.jpg', 0.00, 50000.00, 20, 20, 3, 'Ongoing', 'AX-BGMI-9921', 'NEON#2026', CURDATE(), '18:00:00', '1. Emulators are strictly prohibited.\n2. BGMI Standard Point System applies.'),
(2, 'Valorant Neon Clash Masters', 'Valorant', '5v5 Tactical FPS Tournament on Mumbai Server. Double Elimination format.', 'banner_valorant.jpg', 0.00, 35000.00, 16, 16, 3, 'Upcoming', NULL, NULL, DATE_ADD(CURDATE(), INTERVAL 2 DAY), '19:30:00', '1. Standard competitive rules.\n2. Veto system for map picks.'),
(3, 'Free Fire Cyber Rampage Series', 'Free Fire', 'Squad Battle Royale championship across Bermuda and Purgatory maps.', 'banner_ff.jpg', 0.00, 25000.00, 24, 24, 3, 'Upcoming', NULL, NULL, DATE_ADD(CURDATE(), INTERVAL 4 DAY), '17:00:00', '1. Mobile devices only.\n2. Gun properties disabled.'),
(4, 'CODM Warfare Legends Season 4', 'Call of Duty: Mobile', 'Hardpoint and Search & Destroy competitive tournament.', 'banner_codm.jpg', 0.00, 20000.00, 16, 16, 3, 'Completed', 'AX-CODM-402', 'VICTORY77', DATE_SUB(CURDATE(), INTERVAL 3 DAY), '16:00:00', 'Official CODM World Championship ruleset.')
ON DUPLICATE KEY UPDATE `title`=`title`;

-- Matches
INSERT INTO `matches` (`id`, `tournament_id`, `match_number`, `map_name`, `match_time`, `status`) VALUES
(1, 1, 1, 'Erangel', CONCAT(CURDATE(), ' 18:00:00'), 'Completed'),
(2, 1, 2, 'Miramar', CONCAT(CURDATE(), ' 19:00:00'), 'Completed'),
(3, 1, 3, 'Sanhok', CONCAT(CURDATE(), ' 20:00:00'), 'Live')
ON DUPLICATE KEY UPDATE `tournament_id`=`tournament_id`;

-- Teams
INSERT INTO `teams` (`id`, `tournament_id`, `user_id`, `team_name`, `leader_name`, `leader_email`, `leader_uid`, `leader_phone`, `logo_image`, `registration_status`, `payment_status`) VALUES
(1, 1, 1, 'GodLike Cyber', 'Alex Mercer', 'player@arenax.com', '5129384721', '+919876543210', 'team_godlike.png', 'Approved', 'Free'),
(2, 1, NULL, 'Soul Warriors', 'Mortal Scout', 'soul@arenax.com', '5938471029', '+919876543212', 'team_soul.png', 'Approved', 'Free'),
(3, 1, NULL, 'Hydra Elite', 'Dynamo Thunder', 'hydra@arenax.com', '5482910394', '+919876543213', 'team_hydra.png', 'Approved', 'Free'),
(4, 1, NULL, 'Team XSpark', 'Mavi Storm', 'xspark@arenax.com', '5729104821', '+919876543214', 'team_xspark.png', 'Approved', 'Free')
ON DUPLICATE KEY UPDATE `team_name`=`team_name`;

-- Team Players
INSERT INTO `team_players` (`id`, `team_id`, `player_name`, `in_game_uid`, `player_role`) VALUES
(1, 1, 'Jonathan_AX', '5129384721', 'Assaulter'),
(2, 1, 'Shadow_AX', '5129384722', 'Sniper'),
(3, 1, 'Zgod_AX', '5129384723', 'Support'),
(4, 1, 'Clutch_AX', '5129384724', 'IGL'),
(5, 2, 'Goblin_AX', '5938471029', 'Assaulter'),
(6, 2, 'Omega_AX', '5938471030', 'IGL'),
(7, 2, 'Akshat_AX', '5938471031', 'Assaulter'),
(8, 2, 'Neyo_AX', '5938471032', 'Support'),
(9, 3, 'Hydra_Alpha', '5482910394', 'IGL'),
(10, 3, 'Hydra_Bravo', '5482910395', 'Assaulter'),
(11, 3, 'Hydra_Charlie', '5482910396', 'Sniper'),
(12, 3, 'Hydra_Delta', '5482910397', 'Support'),
(13, 4, 'XSpark_Ninja', '5729104821', 'Assaulter'),
(14, 4, 'XSpark_Ghost', '5729104822', 'Sniper'),
(15, 4, 'XSpark_Blaze', '5729104823', 'IGL'),
(16, 4, 'XSpark_Venom', '5729104824', 'Support')
ON DUPLICATE KEY UPDATE `player_name`=`player_name`;

-- Match Scores
INSERT INTO `match_scores` (`match_id`, `tournament_id`, `team_id`, `rank`, `rank_points`, `kills`, `kill_points`, `total_points`) VALUES
(1, 1, 1, 1, 15, 12, 12, 27),
(1, 1, 2, 2, 12, 8, 8, 20),
(1, 1, 3, 3, 10, 5, 5, 15),
(1, 1, 4, 4, 8, 3, 3, 11),
(2, 1, 2, 1, 15, 10, 10, 25),
(2, 1, 1, 2, 12, 9, 9, 21),
(2, 1, 4, 3, 10, 7, 7, 17),
(2, 1, 3, 4, 8, 4, 4, 12)
ON DUPLICATE KEY UPDATE `rank`=`rank`;

-- Leaderboard
INSERT INTO `leaderboard` (`tournament_id`, `team_id`, `matches_played`, `total_kills`, `total_kill_points`, `total_rank_points`, `total_points`, `final_rank`) VALUES
(1, 1, 2, 21, 21, 27, 48, 1),
(1, 2, 2, 18, 18, 27, 45, 2),
(1, 4, 2, 10, 10, 18, 28, 3),
(1, 3, 2, 9, 9, 18, 27, 4)
ON DUPLICATE KEY UPDATE `total_points`=`total_points`;

-- FAQs
INSERT INTO `faqs` (`question`, `answer`, `category`, `display_order`) VALUES
('How do I register a squad for a tournament?', 'Navigate to the Tournaments page, select an active tournament, and click "Register Team". Fill in your team name, 4 player UIDs, and captain details.', 'Registration', 1),
('When do we receive the custom Room ID and Password?', 'Room credentials are sent to the registered team leader email and updated directly on your dashboard 15 minutes before the match start time.', 'Matches', 2),
('How is the leaderboard calculated?', 'We strictly adhere to official esports standards. In BGMI, Rank 1 receives 15 points, Rank 2 gets 12 points, Rank 3 gets 10 points, plus 1 point per confirmed kill.', 'Scoring', 3),
('Can I participate in multiple games?', 'Yes! You can register squads in BGMI, Free Fire, Valorant, and CODM tournaments simultaneously provided schedule timings do not conflict.', 'General', 4)
ON DUPLICATE KEY UPDATE `question`=`question`;

-- News
INSERT INTO `news` (`title`, `slug`, `category`, `summary`, `content`, `image`, `is_published`) VALUES
('ArenaX National Championship 2026 Announced', 'arenax-national-championship-2026', 'Championship', 'Registrations are now open for the grand INR 100,000 esports mega event.', 'The biggest college and grassroots esports championship is here. Featuring BGMI, Valorant, Free Fire, and CODM. Register your squad before slots fill up!', 'news_championship.jpg', 1),
('Automated OCR & Real-Time Leaderboard System Live', 'automated-ocr-leaderboard-live', 'Platform Update', 'Experience lightning-fast point updates and screenshot verification on ArenaX.', 'We are proud to introduce automated OCR result verification and instant Excel synchronization for match organizers and competitive players.', 'news_tech.jpg', 1)
ON DUPLICATE KEY UPDATE `slug`=`slug`;

-- Notifications
INSERT INTO `notifications` (`user_id`, `title`, `message`, `type`, `is_read`) VALUES
(1, 'Welcome to ArenaX!', 'Your account has been activated. Browse ongoing tournaments and assemble your squad.', 'info', 0),
(1, 'Match 3 Starting Soon', 'Match 3 on Sanhok begins at 20:00. Room credentials will be broadcasted shortly.', 'match', 0);
