# Everglades Discord Bot

## Overview
A Discord bot for Everglades server with password-protected role deletion and a comprehensive strike system. Features include configurable strike roles, automated member management, and detailed logging.

## Current State
- Bot is fully functional with all commands synced
- Strike system with configurable roles and logging
- Automated member kicking after receiving another strike post-Strike 3
- DM notifications for striked members
- Bot logged in as: initium novum#7142 (ID: 1414378448843182192)

## Recent Changes (October 29, 2025)
- **NEW: Role-Based Permissions System**
  - `/configmodroles` command to set which roles can use moderation commands
  - Non-admin moderators can now use strike commands (in addition to administrators)
  - Flexible permission system supporting up to 5 moderator roles per server
- **NEW: `/removestrike` Command**
  - Remove specific strike levels (1, 2, or 3) from members
  - Automatically downgrades to lower strike level if applicable
  - Deletes strike records from MongoDB database
  - Full logging and audit trail
- Added comprehensive strike system with `/strike` command
- Implemented `/configstrikes` command for setting up strike roles and log channel
- Added `/strikeinfo` command to view current configuration (now shows moderator roles)
- Strike progression: Strike 1 → Strike 2 → Strike 3 → Kick
- Beautiful embeds with color coding for different strike levels
- DM notifications to members when they receive strikes
- Log channel integration for strike tracking
- Configuration stored in JSON file (per-guild settings)
- **MongoDB Integration:** Complete persistent strike history database
- `/strikehistory` command to view full strike records for any member
- `/strikestats` command for server-wide analytics and statistics
- `/clearstrikes` command to reset member strike history with audit trail
- All strikes now logged to MongoDB with timestamps, reasons, and moderator info
- **Error Handling:** Robust database error handling with clear user-facing messages
- Database operations return explicit error states instead of silent failures
- Commands show specific error messages when database is unavailable

## Previous Changes (October 9, 2025)
- Created Discord bot with password-protected role deletion functionality
- Implemented `/initiumnovum` slash command
- Hardcoded authorized user IDs and role IDs to delete
- Set up workflow to run the bot automatically
- Bot successfully deployed and running
- Added UptimeRobot integration with Flask web server for 24/7 uptime
- Web server running on port 5000 with /ping endpoint for monitoring

## Features

### Strike System
The bot features a comprehensive strike system for member moderation with role-based permissions:

#### `/configmodroles` Command (Administrator Only)
Configure which roles can use moderation commands:
- **Parameters**:
  - `role1`: First moderator role (required)
  - `role2` through `role5`: Additional moderator roles (optional)
- **Features**:
  - Allows non-admin moderators to use strike commands
  - Supports up to 5 moderator roles per server
  - Shows list of available commands
  - Moderator roles work in addition to administrators

#### `/configstrikes` Command (Administrator Only)
Configure the strike system for your server:
- **Parameters**:
  - `strike_1_role`: The role for Strike 1 (warning level)
  - `strike_2_role`: The role for Strike 2 (serious warning)
  - `strike_3_role`: The role for Strike 3 (final warning)
  - `log_channel`: Optional text channel for strike logs
- **Features**:
  - Per-server configuration stored in JSON
  - Cool embed showing configured roles
  - Validates role permissions

#### `/strike` Command (Administrator or Moderator Role)
Issue a strike to a member:
- **Parameters**:
  - `member`: The member to strike
  - `reason`: The reason for the strike
- **Behavior**:
  - Automatically detects current strike level
  - Progresses member to next strike level
  - Kicks member if they receive another strike after Strike 3
  - Sends DM to member with strike details
  - Logs strike in configured log channel
  - Beautiful color-coded embeds:
    - Strike 1: Yellow (⚠️)
    - Strike 2: Red (🔴)
    - Strike 3: Dark Gray (🚨)
    - Kick: Black (🚫)
- **Protections**:
  - Cannot strike bots
  - Cannot strike yourself
  - Cannot strike administrators

#### `/removestrike` Command (Administrator or Moderator Role)
Remove a specific strike level from a member:
- **Parameters**:
  - `member`: The member whose strike to remove
  - `strike_level`: Choose Strike 1, 2, or 3
  - `reason`: Reason for removing the strike
- **Features**:
  - Removes the specified strike role from member
  - Automatically downgrades to lower strike if they don't have it
  - Deletes strike records from MongoDB database
  - Shows number of database records deleted
  - Logs action in log channel with full details
  - Validates role configuration before downgrading

#### `/strikeinfo` Command (Administrator Only)
View current strike system configuration:
- Shows all configured strike roles
- Shows configured log channel
- Shows configured moderator roles
- Shows MongoDB database connection status
- Validates that roles and channels still exist

#### `/strikehistory` Command (Administrator or Moderator Role)
View complete strike history for any member:
- **Parameters**:
  - `member`: The member whose history to view
- **Features**:
  - Shows up to 10 most recent strikes
  - Displays timestamps, reasons, and issuing moderators
  - Shows summary statistics (total strikes, kicks)
  - Color-coded by action type

#### `/clearstrikes` Command (Administrator or Moderator Role)
Clear all strikes for a member:
- **Parameters**:
  - `member`: The member whose strikes to clear
  - `reason`: Reason for clearing strikes
- **Features**:
  - Removes all database records
  - Removes all strike roles from member
  - Logs action in log channel
  - Shows audit trail of cleared strikes

#### `/strikestats` Command (Administrator or Moderator Role)
View server-wide strike statistics:
- **Features**:
  - Total strikes and kicks for the server
  - Strike breakdown by level (Strike 1, 2, 3)
  - Number of unique members with strikes
  - Top 5 moderators by strike count
  - Beautiful visual summary embed

### `/initiumnovum` Command
- **Password**: LONGLIVECRISPY (hardcoded)
- **Authorized Users** (hardcoded):
  - User ID: 719711408136388720
  - User ID: 755654019581608036
- **Roles to Delete** (hardcoded):
  - Role ID: 1385817366729986050
  - Role ID: 1385822657882099743
  - Role ID: 1385818907264155729
  - Role ID: 1385819323959873650
  - Role ID: 1385819737199476836
  - Role ID: 1385820001369591980
  - Role ID: 1385820367930790038
  - Role ID: 1385820692599279646

### Functionality
1. Checks if user is authorized
2. Verifies password matches
3. Deletes specified roles from the server
4. Returns embed with results (deleted roles, errors, or not found roles)
5. All responses are ephemeral (only visible to command user)

## Project Architecture
- **Language**: Python 3.11
- **Frameworks**: 
  - discord.py (v2.6.4) - Discord bot functionality
  - Flask (v3.1.2) - Web server for UptimeRobot monitoring
  - pymongo (v4.15.3) - MongoDB driver for persistent data storage
- **Database**:
  - MongoDB Atlas - Cloud database for strike history
  - Collections:
    - `strikes` - Complete strike history with timestamps and metadata
    - `stats` - Server-wide statistics (reserved for future use)
- **File Structure**:
  - `bot.py` - Main bot file with command logic, strike system, database integration, and web server
  - `strike_config.json` - Per-guild configuration for strike system (auto-generated)
  - `pyproject.toml` - Python dependencies
  - `.gitignore` - Excludes Python cache, virtual environments, and config files
  
## Environment Variables
- `DISCORD_BOT_TOKEN` - Discord bot authentication token (stored in Replit Secrets)
- `MONGODB_URI` - MongoDB connection string for persistent strike data (stored in Replit Secrets)

## How to Use

### Setting Up Strike System
1. Create three roles in your Discord server for Strike 1, Strike 2, and Strike 3
2. (Optional) Create a text channel for strike logs
3. Use `/configstrikes` to set up the strike roles and log channel
4. (Optional) Use `/configmodroles` to set which roles can use moderation commands
5. Use `/strikeinfo` to verify your configuration

### Using Strike System
1. When a member violates rules, use `/strike @member reason`
2. Bot automatically assigns the appropriate strike role
3. Member receives a DM with strike details
4. Strike is logged in the configured log channel AND saved to MongoDB
5. If they receive another strike after Strike 3, member is automatically kicked
6. Use `/removestrike @member` to remove a specific strike level (with database cleanup)
7. Use `/strikehistory @member` to view a member's complete strike record
8. Use `/strikestats` to view server-wide statistics and analytics
9. Use `/clearstrikes @member reason` to reset a member's strikes (with audit trail)

### Using Role Deletion Command
1. Bot runs automatically via the "Discord Bot" workflow
2. In Discord, use `/initiumnovum password:<password>` 
3. If authorized and password is correct, specified roles will be deleted
4. Bot responds with success/error message via embed

## Technical Details
- Bot uses slash commands (app_commands)
- Requires `guilds`, `members`, and `message_content` intents
- Role deletion uses role IDs for reliability
- All operations are server-specific (works correctly when bot is in multiple servers)
- Strike configuration is stored per-guild in JSON format
- Strike system handles role progression automatically
- DM failures are handled gracefully (logged but don't prevent strike)
- **MongoDB Integration**:
  - Persistent storage of all strike history with full metadata
  - Connection initialized on bot startup with automatic retry
  - Graceful fallback if database is unavailable
  - Efficient queries with proper indexing on guild_id and user_id
  - UTC timestamps for all records
  - Supports aggregation queries for statistics
- Color-coded embeds for visual clarity:
  - Strike 1: #FFE66D (Yellow)
  - Strike 2: #FF6B6B (Red)
  - Strike 3: #2C2F33 (Dark Gray)
  - Success: #00FF7F (Spring Green)
  - Error: Red
  - Config: #5865F2 (Blurple)

## UptimeRobot Integration
- Flask web server runs on port 5000 alongside Discord bot
- Available endpoints:
  - `/` - Returns "Bot is alive!" 
  - `/ping` - Returns "pong" (recommended for UptimeRobot)
- Web server runs in a daemon thread to not block Discord bot
- Configure UptimeRobot to monitor: `https://<your-repl-url>/ping` every 5 minutes
