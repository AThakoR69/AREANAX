-- ==============================================================================
-- ArenaX — Google OAuth Login Migration
-- This migration adds support for Google OAuth authentication
-- ==============================================================================

USE `esports_db`;

-- Make password_hash nullable for Google accounts
ALTER TABLE `users` MODIFY COLUMN `password_hash` VARCHAR(255) NULL;

-- Add auth_provider column to track authentication method
ALTER TABLE `users` ADD COLUMN `auth_provider` ENUM('local', 'google') DEFAULT 'local' AFTER `password_hash`;

-- Update existing users to have 'local' auth_provider
UPDATE `users` SET `auth_provider` = 'local' WHERE `auth_provider` IS NULL OR `auth_provider` = '';
