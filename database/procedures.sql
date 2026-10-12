-- ==============================================================================
-- ArenaX — Stored Procedures & Helper Routines
-- ==============================================================================

USE `esports_db`;

DELIMITER //

-- Procedure to recalculate aggregated leaderboard for a tournament
DROP PROCEDURE IF EXISTS `sp_recalculate_tournament_leaderboard` //
CREATE PROCEDURE `sp_recalculate_tournament_leaderboard`(IN in_tournament_id INT)
BEGIN
    -- Delete existing leaderboard cache for this tournament
    DELETE FROM `leaderboard` WHERE `tournament_id` = in_tournament_id;

    -- Re-aggregate from match_scores
    INSERT INTO `leaderboard` (
        `tournament_id`,
        `team_id`,
        `matches_played`,
        `total_kills`,
        `total_kill_points`,
        `total_rank_points`,
        `total_points`
    )
    SELECT 
        ms.`tournament_id`,
        ms.`team_id`,
        COUNT(ms.`match_id`) AS matches_played,
        COALESCE(SUM(ms.`kills`), 0) AS total_kills,
        COALESCE(SUM(ms.`kill_points`), 0) AS total_kill_points,
        COALESCE(SUM(ms.`rank_points`), 0) AS total_rank_points,
        COALESCE(SUM(ms.`total_points`), 0) AS total_points
    FROM `match_scores` ms
    WHERE ms.`tournament_id` = in_tournament_id
    GROUP BY ms.`tournament_id`, ms.`team_id`
    ORDER BY total_points DESC, total_rank_points DESC, total_kills DESC;

    -- Assign ranks sequentially
    SET @rank := 0;
    UPDATE `leaderboard`
    SET `final_rank` = (@rank := @rank + 1)
    WHERE `tournament_id` = in_tournament_id
    ORDER BY `total_points` DESC, `total_rank_points` DESC, `total_kills` DESC;
END //

DELIMITER ;
