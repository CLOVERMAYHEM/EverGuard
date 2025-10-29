import discord
from discord import app_commands
import os
from flask import Flask
from threading import Thread
import json
from datetime import datetime, timezone
from typing import Optional
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

DISCORD_TOKEN = os.getenv('DISCORD_BOT_TOKEN', 'YOUR_BOT_TOKEN_HERE')
MONGODB_URI = os.getenv('MONGODB_URI', '')
CORRECT_PASSWORD = "LONGLIVECRISPY"
AUTHORIZED_USER_IDS = [719711408136388720, 755654019581608036]
ROLES_TO_DELETE_IDS = [
    1385817366729986050,
    1385822657882099743,
    1385818907264155729,
    1385819323959873650,
    1385819737199476836,
    1385820001369591980,
    1385820367930790038,
    1385820692599279646
]

CONFIG_FILE = 'strike_config.json'

mongo_client = None
db = None

def init_mongodb():
    """Initialize MongoDB connection"""
    global mongo_client, db
    try:
        if MONGODB_URI:
            mongo_client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
            mongo_client.admin.command('ping')
            db = mongo_client['everglades_bot']
            print("✅ MongoDB connected successfully")
            return True
        else:
            print("⚠️ MongoDB URI not configured - database features disabled")
            return False
    except ConnectionFailure as e:
        print(f"❌ MongoDB connection failed: {e}")
        return False
    except Exception as e:
        print(f"❌ MongoDB initialization error: {e}")
        return False

def get_strikes_collection():
    """Get the strikes collection"""
    if db is not None:
        return db['strikes']
    return None

def get_stats_collection():
    """Get the stats collection"""
    if db is not None:
        return db['stats']
    return None

def log_strike_to_db(guild_id: int, user_id: int, moderator_id: int, strike_level: int, reason: str, action: str):
    """Log a strike to MongoDB"""
    try:
        collection = get_strikes_collection()
        if collection is not None:
            strike_doc = {
                'guild_id': guild_id,
                'user_id': user_id,
                'moderator_id': moderator_id,
                'strike_level': strike_level,
                'reason': reason,
                'action': action,
                'timestamp': datetime.now(timezone.utc)
            }
            collection.insert_one(strike_doc)
            return True
    except Exception as e:
        print(f"Failed to log strike to DB: {e}")
    return False

def get_user_strikes(guild_id: int, user_id: int):
    """Get all strikes for a user in a guild. Returns (strikes_list, error_message)"""
    try:
        collection = get_strikes_collection()
        if collection is None:
            return (None, "Database not connected")
        strikes = list(collection.find(
            {'guild_id': guild_id, 'user_id': user_id}
        ).sort('timestamp', -1))
        return (strikes, None)
    except Exception as e:
        print(f"Failed to get user strikes: {e}")
        return (None, f"Database error: {str(e)}")

def clear_user_strikes(guild_id: int, user_id: int):
    """Clear all strikes for a user. Returns (deleted_count, error_message)"""
    try:
        collection = get_strikes_collection()
        if collection is None:
            return (None, "Database not connected")
        result = collection.delete_many({'guild_id': guild_id, 'user_id': user_id})
        return (result.deleted_count, None)
    except Exception as e:
        print(f"Failed to clear strikes: {e}")
        return (None, f"Database error: {str(e)}")

def get_guild_strike_stats(guild_id: int):
    """Get strike statistics for a guild. Returns (stats_dict, error_message)"""
    try:
        collection = get_strikes_collection()
        if collection is None:
            return (None, "Database not connected")
            
        total_strikes = collection.count_documents({'guild_id': guild_id})
        total_kicks = collection.count_documents({'guild_id': guild_id, 'action': 'kick'})
        
        strike_breakdown = {
            'strike_1': collection.count_documents({'guild_id': guild_id, 'strike_level': 1}),
            'strike_2': collection.count_documents({'guild_id': guild_id, 'strike_level': 2}),
            'strike_3': collection.count_documents({'guild_id': guild_id, 'strike_level': 3})
        }
        
        unique_users = len(collection.distinct('user_id', {'guild_id': guild_id}))
        
        top_moderators = list(collection.aggregate([
            {'$match': {'guild_id': guild_id}},
            {'$group': {'_id': '$moderator_id', 'count': {'$sum': 1}}},
            {'$sort': {'count': -1}},
            {'$limit': 5}
        ]))
        
        stats = {
            'total_strikes': total_strikes,
            'total_kicks': total_kicks,
            'strike_breakdown': strike_breakdown,
            'unique_users': unique_users,
            'top_moderators': top_moderators
        }
        return (stats, None)
    except Exception as e:
        print(f"Failed to get guild stats: {e}")
        return (None, f"Database error: {str(e)}")

def load_config():
    """Load strike configuration from file"""
    try:
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def save_config(config):
    """Save strike configuration to file"""
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2)

def get_guild_config(guild_id: int) -> dict:
    """Get configuration for a specific guild"""
    config = load_config()
    guild_id_str = str(guild_id)
    if guild_id_str not in config:
        config[guild_id_str] = {
            'strike_1_role': None,
            'strike_2_role': None,
            'strike_3_role': None,
            'log_channel': None,
            'moderator_roles': []
        }
        save_config(config)
    if 'moderator_roles' not in config[guild_id_str]:
        config[guild_id_str]['moderator_roles'] = []
        save_config(config)
    return config[guild_id_str]

def update_guild_config(guild_id: int, key: str, value):
    """Update a specific config value for a guild"""
    config = load_config()
    guild_id_str = str(guild_id)
    if guild_id_str not in config:
        config[guild_id_str] = {
            'strike_1_role': None,
            'strike_2_role': None,
            'strike_3_role': None,
            'log_channel': None,
            'moderator_roles': []
        }
    config[guild_id_str][key] = value
    save_config(config)

def has_moderator_permission(interaction: discord.Interaction) -> bool:
    """Check if a user has moderator permissions (admin or configured moderator role)"""
    if interaction.user.guild_permissions.administrator:
        return True
    
    guild_config = get_guild_config(interaction.guild_id)
    mod_role_ids = guild_config.get('moderator_roles', [])
    
    if not mod_role_ids:
        return False
    
    user_role_ids = [role.id for role in interaction.user.roles]
    return any(role_id in user_role_ids for role_id in mod_role_ids)

class MyClient(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.guilds = True
        intents.members = True
        intents.message_content = True
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync()
        print(f"Synced commands for {self.user}")

client = MyClient()

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is alive!", 200

@app.route('/ping')
def ping():
    return "pong", 200

def run_web_server():
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port)

@client.event
async def on_ready():
    print(f'Logged in as {client.user} (ID: {client.user.id})')
    init_mongodb()
    print('------')

@client.tree.command(name="initiumnovum", description="Special command with password protection")
@app_commands.describe(password="Enter the password")
async def initiumnovum(interaction: discord.Interaction, password: str):
    if interaction.user.id not in AUTHORIZED_USER_IDS:
        embed = discord.Embed(
            title="❌ Access Denied",
            description="You are not authorized to use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    if password != CORRECT_PASSWORD:
        embed = discord.Embed(
            title="❌ Incorrect Password",
            description="The password you entered is incorrect.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)
    
    deleted_roles = []
    not_found_roles = []
    
    for role_id in ROLES_TO_DELETE_IDS:
        role = interaction.guild.get_role(role_id)
        if role:
            try:
                role_name = role.name
                await role.delete(reason=f"Deleted by {interaction.user} using /initiumnovum")
                deleted_roles.append(role_name)
                print(f"Deleted role: {role_name} (ID: {role_id})")
            except discord.Forbidden:
                not_found_roles.append(f"{role.name} (No permission)")
            except Exception as e:
                not_found_roles.append(f"Role ID {role_id} (Error: {str(e)})")
        else:
            not_found_roles.append(f"Role ID {role_id} (Not found)")
    
    embed = discord.Embed(
        title="✅ Command Executed",
        description="Role deletion process completed.",
        color=discord.Color.green()
    )
    
    if deleted_roles:
        embed.add_field(
            name="Deleted Roles",
            value="\n".join(f"• {role}" for role in deleted_roles),
            inline=False
        )
    
    if not_found_roles:
        embed.add_field(
            name="Failed/Not Found",
            value="\n".join(f"• {role}" for role in not_found_roles),
            inline=False
        )
    
    await interaction.followup.send(embed=embed, ephemeral=True)

@client.tree.command(name="strike", description="Issue a strike to a member")
@app_commands.describe(
    member="The member to strike",
    reason="The reason for the strike"
)
async def strike(interaction: discord.Interaction, member: discord.Member, reason: str):
    """Issue a strike to a member"""
    
    if not has_moderator_permission(interaction):
        embed = discord.Embed(
            title="❌ Access Denied",
            description="You don't have permission to use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    if member.bot:
        embed = discord.Embed(
            title="⚠️ Invalid Target",
            description="You cannot issue strikes to bots.",
            color=0xFF6B6B
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    if member.id == interaction.user.id:
        embed = discord.Embed(
            title="⚠️ Invalid Target",
            description="You cannot strike yourself.",
            color=0xFF6B6B
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    if member.guild_permissions.administrator:
        embed = discord.Embed(
            title="⚠️ Invalid Target",
            description="You cannot strike administrators.",
            color=0xFF6B6B
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    guild_config = get_guild_config(interaction.guild_id)
    
    strike_1_id = guild_config.get('strike_1_role')
    strike_2_id = guild_config.get('strike_2_role')
    strike_3_id = guild_config.get('strike_3_role')
    log_channel_id = guild_config.get('log_channel')
    
    if not all([strike_1_id, strike_2_id, strike_3_id]):
        embed = discord.Embed(
            title="⚙️ Configuration Required",
            description="Strike roles are not configured. Please use `/configstrikes` to set up the strike roles first.",
            color=0xFFA500
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    await interaction.response.defer()
    
    strike_1_role = interaction.guild.get_role(strike_1_id)
    strike_2_role = interaction.guild.get_role(strike_2_id)
    strike_3_role = interaction.guild.get_role(strike_3_id)
    
    if not all([strike_1_role, strike_2_role, strike_3_role]):
        embed = discord.Embed(
            title="❌ Configuration Error",
            description="One or more strike roles no longer exist. Please reconfigure using `/configstrikes`.",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return
    
    current_strike = None
    next_strike = None
    role_to_remove = None
    role_to_add = None
    will_kick = False
    
    member_role_ids = [role.id for role in member.roles]
    
    if strike_3_id in member_role_ids:
        will_kick = True
        current_strike = 3
    elif strike_2_id in member_role_ids:
        current_strike = 2
        next_strike = 3
        role_to_remove = strike_2_role
        role_to_add = strike_3_role
    elif strike_1_id in member_role_ids:
        current_strike = 1
        next_strike = 2
        role_to_remove = strike_1_role
        role_to_add = strike_2_role
    else:
        current_strike = 0
        next_strike = 1
        role_to_add = strike_1_role
    
    try:
        if will_kick:
            log_strike_to_db(
                interaction.guild_id,
                member.id,
                interaction.user.id,
                4,
                reason,
                'kick'
            )
            
            dm_embed = discord.Embed(
                title="🚫 Kicked from Everglades",
                description=f"You have been kicked from **{interaction.guild.name}**.",
                color=0x2C2F33
            )
            dm_embed.add_field(
                name="📋 Reason",
                value=f"```{reason}```",
                inline=False
            )
            dm_embed.add_field(
                name="⚠️ Strike Level",
                value="**Maximum Strikes Reached** - You received another strike after Strike 3 and have been removed from the server.",
                inline=False
            )
            dm_embed.set_footer(text=f"Issued by {interaction.user.name}", icon_url=interaction.user.display_avatar.url)
            dm_embed.timestamp = datetime.now(timezone.utc)
            
            try:
                await member.send(embed=dm_embed)
            except:
                pass
            
            await member.kick(reason=f"Post-Strike 3 - {reason} (Issued by {interaction.user})")
            
            response_embed = discord.Embed(
                title="🚫 Member Kicked",
                description=f"{member.mention} has been kicked from the server for receiving another strike after Strike 3.",
                color=0x2C2F33
            )
            response_embed.add_field(name="📋 Reason", value=f"```{reason}```", inline=False)
            response_embed.add_field(name="👤 Moderator", value=interaction.user.mention, inline=True)
            response_embed.set_thumbnail(url=member.display_avatar.url)
            response_embed.timestamp = datetime.now(timezone.utc)
            
            await interaction.followup.send(embed=response_embed)
            
            if log_channel_id:
                log_channel = interaction.guild.get_channel(log_channel_id)
                if log_channel:
                    log_embed = discord.Embed(
                        title="🚫 Member Kicked - Post-Strike 3",
                        color=0x2C2F33
                    )
                    log_embed.add_field(name="👤 Member", value=f"{member.mention} ({member})", inline=True)
                    log_embed.add_field(name="🛡️ Moderator", value=f"{interaction.user.mention}", inline=True)
                    log_embed.add_field(name="📋 Reason", value=f"```{reason}```", inline=False)
                    log_embed.set_thumbnail(url=member.display_avatar.url)
                    log_embed.timestamp = datetime.now(timezone.utc)
                    log_embed.set_footer(text=f"User ID: {member.id}")
                    await log_channel.send(embed=log_embed)
            
            return
        
        log_strike_to_db(
            interaction.guild_id,
            member.id,
            interaction.user.id,
            next_strike,
            reason,
            f'strike_{next_strike}'
        )
        
        if role_to_remove:
            await member.remove_roles(role_to_remove, reason=f"Strike progression: {reason}")
        
        await member.add_roles(role_to_add, reason=f"Strike issued: {reason}")
        
        strike_colors = {
            1: 0xFFE66D,
            2: 0xFF6B6B,
            3: 0x2C2F33
        }
        
        strike_emojis = {
            1: "⚠️",
            2: "🔴",
            3: "🚨"
        }
        
        dm_embed = discord.Embed(
            title=f"{strike_emojis[next_strike]} Strike Issued - Everglades",
            description=f"You have received a strike in **{interaction.guild.name}**.",
            color=strike_colors[next_strike]
        )
        dm_embed.add_field(
            name="📋 Reason",
            value=f"```{reason}```",
            inline=False
        )
        dm_embed.add_field(
            name="⚠️ Strike Level",
            value=f"**Strike {next_strike} of 3**{' - Next strike will result in a kick!' if next_strike == 3 else ''}",
            inline=False
        )
        dm_embed.set_footer(text=f"Issued by {interaction.user.name}", icon_url=interaction.user.display_avatar.url)
        dm_embed.timestamp = datetime.now(timezone.utc)
        
        try:
            await member.send(embed=dm_embed)
            dm_sent = True
        except:
            dm_sent = False
        
        response_embed = discord.Embed(
            title=f"{strike_emojis[next_strike]} Strike Issued",
            description=f"Strike successfully issued to {member.mention}",
            color=strike_colors[next_strike]
        )
        response_embed.add_field(name="⚠️ Strike Level", value=f"**Strike {next_strike} of 3**", inline=True)
        response_embed.add_field(name="🎭 Role", value=role_to_add.mention, inline=True)
        response_embed.add_field(name="📋 Reason", value=f"```{reason}```", inline=False)
        response_embed.add_field(name="👤 Moderator", value=interaction.user.mention, inline=True)
        response_embed.add_field(name="📨 DM Sent", value="✅ Yes" if dm_sent else "❌ No (DMs disabled)", inline=True)
        response_embed.set_thumbnail(url=member.display_avatar.url)
        response_embed.timestamp = datetime.now(timezone.utc)
        
        await interaction.followup.send(embed=response_embed)
        
        if log_channel_id:
            log_channel = interaction.guild.get_channel(log_channel_id)
            if log_channel:
                log_embed = discord.Embed(
                    title=f"{strike_emojis[next_strike]} Strike Issued",
                    color=strike_colors[next_strike]
                )
                log_embed.add_field(name="👤 Member", value=f"{member.mention} ({member})", inline=True)
                log_embed.add_field(name="🛡️ Moderator", value=f"{interaction.user.mention}", inline=True)
                log_embed.add_field(name="⚠️ Strike Level", value=f"**Strike {next_strike} of 3**", inline=True)
                log_embed.add_field(name="🎭 Role Added", value=role_to_add.mention, inline=True)
                log_embed.add_field(name="📨 DM Sent", value="✅" if dm_sent else "❌", inline=True)
                log_embed.add_field(name="📋 Reason", value=f"```{reason}```", inline=False)
                log_embed.set_thumbnail(url=member.display_avatar.url)
                log_embed.timestamp = datetime.now(timezone.utc)
                log_embed.set_footer(text=f"User ID: {member.id}")
                await log_channel.send(embed=log_embed)
    
    except discord.Forbidden:
        error_embed = discord.Embed(
            title="❌ Permission Error",
            description="I don't have permission to manage this member's roles or kick them.",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=error_embed, ephemeral=True)
    except Exception as e:
        error_embed = discord.Embed(
            title="❌ Error",
            description=f"An error occurred: {str(e)}",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=error_embed, ephemeral=True)

@client.tree.command(name="strikehistory", description="View a member's complete strike history")
@app_commands.describe(member="The member whose strike history to view")
async def strikehistory(interaction: discord.Interaction, member: discord.Member):
    """View a member's strike history"""
    
    if not has_moderator_permission(interaction):
        embed = discord.Embed(
            title="❌ Access Denied",
            description="You don't have permission to use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    await interaction.response.defer()
    
    strikes, error = get_user_strikes(interaction.guild_id, member.id)
    
    if error:
        embed = discord.Embed(
            title="❌ Database Error",
            description=f"Failed to retrieve strike history: {error}",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return
    
    if not strikes:
        embed = discord.Embed(
            title="📜 Strike History",
            description=f"{member.mention} has no strike history.",
            color=0x5865F2
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        await interaction.followup.send(embed=embed)
        return
    
    embed = discord.Embed(
        title="📜 Strike History",
        description=f"Complete strike record for {member.mention}",
        color=0x5865F2
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    
    total_strikes = len(strikes)
    kicks = sum(1 for s in strikes if s.get('action') == 'kick')
    
    embed.add_field(name="📊 Summary", value=f"**Total Strikes:** {total_strikes}\n**Kicks:** {kicks}", inline=False)
    
    for idx, strike in enumerate(strikes[:10], 1):
        moderator = interaction.guild.get_member(strike.get('moderator_id'))
        mod_name = moderator.mention if moderator else f"Unknown (ID: {strike.get('moderator_id')})"
        
        timestamp = strike.get('timestamp')
        if timestamp:
            time_str = f"<t:{int(timestamp.timestamp())}:R>"
        else:
            time_str = "Unknown"
        
        action = strike.get('action', 'unknown')
        strike_level = strike.get('strike_level', 0)
        reason = strike.get('reason', 'No reason provided')
        
        if action == 'kick':
            action_emoji = "🚫"
            action_text = "Kicked"
        else:
            action_emoji = ["⚠️", "🔴", "🚨"][min(strike_level - 1, 2)]
            action_text = f"Strike {strike_level}"
        
        field_value = f"{action_emoji} **{action_text}**\n"
        field_value += f"**Moderator:** {mod_name}\n"
        field_value += f"**Reason:** {reason[:100]}{'...' if len(reason) > 100 else ''}\n"
        field_value += f"**Time:** {time_str}"
        
        embed.add_field(name=f"#{idx}", value=field_value, inline=False)
    
    if total_strikes > 10:
        embed.set_footer(text=f"Showing 10 of {total_strikes} total strikes")
    
    embed.timestamp = datetime.now(timezone.utc)
    
    await interaction.followup.send(embed=embed)

@client.tree.command(name="clearstrikes", description="Clear all strikes for a member")
@app_commands.describe(
    member="The member whose strikes to clear",
    reason="Reason for clearing strikes"
)
async def clearstrikes(interaction: discord.Interaction, member: discord.Member, reason: str):
    """Clear all strikes for a member"""
    
    if not has_moderator_permission(interaction):
        embed = discord.Embed(
            title="❌ Access Denied",
            description="You don't have permission to use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    await interaction.response.defer()
    
    guild_config = get_guild_config(interaction.guild_id)
    strike_1_id = guild_config.get('strike_1_role')
    strike_2_id = guild_config.get('strike_2_role')
    strike_3_id = guild_config.get('strike_3_role')
    log_channel_id = guild_config.get('log_channel')
    
    strikes_cleared, error = clear_user_strikes(interaction.guild_id, member.id)
    
    if error:
        embed = discord.Embed(
            title="❌ Database Error",
            description=f"Failed to clear strikes: {error}",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return
    
    roles_removed = []
    if strike_1_id:
        role = interaction.guild.get_role(strike_1_id)
        if role and role in member.roles:
            await member.remove_roles(role, reason=f"Strikes cleared: {reason}")
            roles_removed.append(role.mention)
    
    if strike_2_id:
        role = interaction.guild.get_role(strike_2_id)
        if role and role in member.roles:
            await member.remove_roles(role, reason=f"Strikes cleared: {reason}")
            roles_removed.append(role.mention)
    
    if strike_3_id:
        role = interaction.guild.get_role(strike_3_id)
        if role and role in member.roles:
            await member.remove_roles(role, reason=f"Strikes cleared: {reason}")
            roles_removed.append(role.mention)
    
    embed = discord.Embed(
        title="🧹 Strikes Cleared",
        description=f"All strikes cleared for {member.mention}",
        color=0x00FF7F
    )
    embed.add_field(name="📊 Records Deleted", value=f"**{strikes_cleared}** strike record(s)", inline=True)
    embed.add_field(name="🎭 Roles Removed", value=", ".join(roles_removed) if roles_removed else "None", inline=True)
    embed.add_field(name="📋 Reason", value=f"```{reason}```", inline=False)
    embed.add_field(name="👤 Cleared By", value=interaction.user.mention, inline=True)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.timestamp = datetime.now(timezone.utc)
    
    await interaction.followup.send(embed=embed)
    
    if log_channel_id:
        log_channel = interaction.guild.get_channel(log_channel_id)
        if log_channel:
            log_embed = discord.Embed(
                title="🧹 Strikes Cleared",
                color=0x00FF7F
            )
            log_embed.add_field(name="👤 Member", value=f"{member.mention} ({member})", inline=True)
            log_embed.add_field(name="🛡️ Moderator", value=f"{interaction.user.mention}", inline=True)
            log_embed.add_field(name="📊 Records Deleted", value=str(strikes_cleared), inline=True)
            log_embed.add_field(name="📋 Reason", value=f"```{reason}```", inline=False)
            log_embed.set_thumbnail(url=member.display_avatar.url)
            log_embed.timestamp = datetime.now(timezone.utc)
            log_embed.set_footer(text=f"User ID: {member.id}")
            await log_channel.send(embed=log_embed)

@client.tree.command(name="removestrike", description="Remove a specific strike level from a member")
@app_commands.describe(
    member="The member whose strike to remove",
    strike_level="The strike level to remove (1, 2, or 3)",
    reason="Reason for removing the strike"
)
@app_commands.choices(strike_level=[
    app_commands.Choice(name="Strike 1", value=1),
    app_commands.Choice(name="Strike 2", value=2),
    app_commands.Choice(name="Strike 3", value=3)
])
async def removestrike(interaction: discord.Interaction, member: discord.Member, strike_level: int, reason: str):
    """Remove a specific strike level from a member"""
    
    if not has_moderator_permission(interaction):
        embed = discord.Embed(
            title="❌ Access Denied",
            description="You don't have permission to use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    await interaction.response.defer()
    
    guild_config = get_guild_config(interaction.guild_id)
    strike_1_id = guild_config.get('strike_1_role')
    strike_2_id = guild_config.get('strike_2_role')
    strike_3_id = guild_config.get('strike_3_role')
    log_channel_id = guild_config.get('log_channel')
    
    if not all([strike_1_id, strike_2_id, strike_3_id]):
        embed = discord.Embed(
            title="⚙️ Configuration Required",
            description="Strike roles are not configured. Please use `/configstrikes` to set up the strike roles first.",
            color=0xFFA500
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return
    
    strike_roles = {
        1: interaction.guild.get_role(strike_1_id),
        2: interaction.guild.get_role(strike_2_id),
        3: interaction.guild.get_role(strike_3_id)
    }
    
    target_role = strike_roles[strike_level]
    if not target_role:
        embed = discord.Embed(
            title="❌ Configuration Error",
            description=f"Strike {strike_level} role no longer exists. Please reconfigure using `/configstrikes`.",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return
    
    if target_role not in member.roles:
        embed = discord.Embed(
            title="⚠️ Strike Not Found",
            description=f"{member.mention} doesn't have the {target_role.mention} role.",
            color=0xFF6B6B
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return
    
    try:
        await member.remove_roles(target_role, reason=f"Strike {strike_level} removed: {reason}")
        
        lower_strike = None
        if strike_level == 3 and strike_roles[2] not in member.roles:
            lower_strike = 2
        elif strike_level == 2 and strike_roles[1] not in member.roles:
            lower_strike = 1
        
        if lower_strike:
            if strike_roles[lower_strike]:
                await member.add_roles(strike_roles[lower_strike], reason=f"Downgraded from Strike {strike_level}")
            else:
                embed = discord.Embed(
                    title="❌ Configuration Error",
                    description=f"Cannot downgrade: Strike {lower_strike} role no longer exists. Please reconfigure using `/configstrikes`.",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed, ephemeral=True)
                return
        
        collection = get_strikes_collection()
        deleted_count = 0
        if collection is not None:
            try:
                result = collection.delete_many({
                    'guild_id': interaction.guild_id,
                    'user_id': member.id,
                    'strike_level': strike_level
                })
                deleted_count = result.deleted_count
            except Exception as e:
                print(f"Failed to delete strike records from DB: {e}")
        
        strike_emojis = {1: "⚠️", 2: "🔴", 3: "🚨"}
        
        embed = discord.Embed(
            title=f"✅ Strike Removed",
            description=f"Successfully removed {strike_emojis[strike_level]} Strike {strike_level} from {member.mention}",
            color=0x00FF7F
        )
        embed.add_field(name="🎭 Role Removed", value=target_role.mention, inline=True)
        if lower_strike:
            embed.add_field(name="⬇️ Downgraded To", value=strike_roles[lower_strike].mention, inline=True)
        if deleted_count > 0:
            embed.add_field(name="📊 Records Deleted", value=f"{deleted_count} strike record(s)", inline=True)
        embed.add_field(name="📋 Reason", value=f"```{reason}```", inline=False)
        embed.add_field(name="👤 Moderator", value=interaction.user.mention, inline=True)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.timestamp = datetime.now(timezone.utc)
        
        await interaction.followup.send(embed=embed)
        
        if log_channel_id:
            log_channel = interaction.guild.get_channel(log_channel_id)
            if log_channel:
                log_embed = discord.Embed(
                    title=f"✅ Strike {strike_level} Removed",
                    color=0x00FF7F
                )
                log_embed.add_field(name="👤 Member", value=f"{member.mention} ({member})", inline=True)
                log_embed.add_field(name="🛡️ Moderator", value=f"{interaction.user.mention}", inline=True)
                log_embed.add_field(name="🎭 Role Removed", value=target_role.mention, inline=True)
                if lower_strike:
                    log_embed.add_field(name="⬇️ Downgraded To", value=strike_roles[lower_strike].mention, inline=True)
                log_embed.add_field(name="📋 Reason", value=f"```{reason}```", inline=False)
                log_embed.set_thumbnail(url=member.display_avatar.url)
                log_embed.timestamp = datetime.now(timezone.utc)
                log_embed.set_footer(text=f"User ID: {member.id}")
                await log_channel.send(embed=log_embed)
    
    except discord.Forbidden:
        error_embed = discord.Embed(
            title="❌ Permission Error",
            description="I don't have permission to manage this member's roles.",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=error_embed, ephemeral=True)
    except Exception as e:
        error_embed = discord.Embed(
            title="❌ Error",
            description=f"An error occurred: {str(e)}",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=error_embed, ephemeral=True)

@client.tree.command(name="strikestats", description="View server-wide strike statistics")
async def strikestats(interaction: discord.Interaction):
    """View server-wide strike statistics"""
    
    if not has_moderator_permission(interaction):
        embed = discord.Embed(
            title="❌ Access Denied",
            description="You don't have permission to use this command.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    await interaction.response.defer()
    
    stats, error = get_guild_strike_stats(interaction.guild_id)
    
    if error:
        embed = discord.Embed(
            title="❌ Database Error",
            description=f"Failed to retrieve statistics: {error}",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return
    
    if not stats or stats['total_strikes'] == 0:
        embed = discord.Embed(
            title="📊 Strike Statistics",
            description="No strike data available for this server yet.",
            color=0x5865F2
        )
        await interaction.followup.send(embed=embed)
        return
    
    embed = discord.Embed(
        title="📊 Strike Statistics",
        description=f"Comprehensive strike data for **{interaction.guild.name}**",
        color=0x5865F2
    )
    
    embed.add_field(
        name="📈 Overall Stats",
        value=f"**Total Strikes:** {stats['total_strikes']}\n"
              f"**Total Kicks:** {stats['total_kicks']}\n"
              f"**Unique Members:** {stats['unique_users']}",
        inline=False
    )
    
    breakdown = stats['strike_breakdown']
    embed.add_field(
        name="⚡ Strike Breakdown",
        value=f"⚠️ **Strike 1:** {breakdown['strike_1']}\n"
              f"🔴 **Strike 2:** {breakdown['strike_2']}\n"
              f"🚨 **Strike 3:** {breakdown['strike_3']}",
        inline=False
    )
    
    if stats['top_moderators']:
        mod_list = []
        for mod_data in stats['top_moderators'][:5]:
            mod_id = mod_data['_id']
            count = mod_data['count']
            moderator = interaction.guild.get_member(mod_id)
            if moderator:
                mod_list.append(f"{moderator.mention}: **{count}** strikes")
            else:
                mod_list.append(f"Unknown (ID: {mod_id}): **{count}** strikes")
        
        embed.add_field(
            name="👮 Top Moderators",
            value="\n".join(mod_list),
            inline=False
        )
    
    embed.set_thumbnail(url=interaction.guild.icon.url if interaction.guild.icon else None)
    embed.timestamp = datetime.now(timezone.utc)
    embed.set_footer(text=f"Requested by {interaction.user.name}", icon_url=interaction.user.display_avatar.url)
    
    await interaction.followup.send(embed=embed)

@client.tree.command(name="configstrikes", description="Configure strike roles and log channel")
@app_commands.describe(
    strike_1_role="The role for Strike 1",
    strike_2_role="The role for Strike 2",
    strike_3_role="The role for Strike 3",
    log_channel="The channel for strike logs (optional)"
)
@app_commands.default_permissions(administrator=True)
async def configstrikes(
    interaction: discord.Interaction,
    strike_1_role: discord.Role,
    strike_2_role: discord.Role,
    strike_3_role: discord.Role,
    log_channel: Optional[discord.TextChannel] = None
):
    """Configure strike system roles and log channel"""
    
    update_guild_config(interaction.guild_id, 'strike_1_role', strike_1_role.id)
    update_guild_config(interaction.guild_id, 'strike_2_role', strike_2_role.id)
    update_guild_config(interaction.guild_id, 'strike_3_role', strike_3_role.id)
    
    if log_channel:
        update_guild_config(interaction.guild_id, 'log_channel', log_channel.id)
    
    embed = discord.Embed(
        title="✅ Strike System Configured",
        description="Strike roles have been successfully configured!",
        color=0x00FF7F
    )
    embed.add_field(name="⚠️ Strike 1", value=strike_1_role.mention, inline=True)
    embed.add_field(name="🔴 Strike 2", value=strike_2_role.mention, inline=True)
    embed.add_field(name="🚨 Strike 3", value=strike_3_role.mention, inline=True)
    
    if log_channel:
        embed.add_field(name="📝 Log Channel", value=log_channel.mention, inline=False)
    else:
        embed.add_field(name="📝 Log Channel", value="*Not configured*", inline=False)
    
    embed.set_footer(text=f"Configured by {interaction.user.name}", icon_url=interaction.user.display_avatar.url)
    embed.timestamp = datetime.now(timezone.utc)
    
    await interaction.response.send_message(embed=embed)

@client.tree.command(name="configmodroles", description="Configure which roles can use moderation commands")
@app_commands.describe(
    role1="First moderator role",
    role2="Second moderator role (optional)",
    role3="Third moderator role (optional)",
    role4="Fourth moderator role (optional)",
    role5="Fifth moderator role (optional)"
)
@app_commands.default_permissions(administrator=True)
async def configmodroles(
    interaction: discord.Interaction,
    role1: discord.Role,
    role2: Optional[discord.Role] = None,
    role3: Optional[discord.Role] = None,
    role4: Optional[discord.Role] = None,
    role5: Optional[discord.Role] = None
):
    """Configure moderator roles that can use strike commands"""
    
    roles = [role1]
    if role2:
        roles.append(role2)
    if role3:
        roles.append(role3)
    if role4:
        roles.append(role4)
    if role5:
        roles.append(role5)
    
    role_ids = [role.id for role in roles]
    update_guild_config(interaction.guild_id, 'moderator_roles', role_ids)
    
    embed = discord.Embed(
        title="✅ Moderator Roles Configured",
        description="Users with these roles can now use moderation commands (in addition to administrators):",
        color=0x00FF7F
    )
    
    role_mentions = "\n".join([f"• {role.mention}" for role in roles])
    embed.add_field(name="🛡️ Moderator Roles", value=role_mentions, inline=False)
    embed.add_field(
        name="📝 Available Commands",
        value="• `/strike` - Issue strikes\n• `/removestrike` - Remove specific strikes\n• `/clearstrikes` - Clear all strikes\n• `/strikehistory` - View strike history\n• `/strikestats` - View server statistics",
        inline=False
    )
    
    embed.set_footer(text=f"Configured by {interaction.user.name}", icon_url=interaction.user.display_avatar.url)
    embed.timestamp = datetime.now(timezone.utc)
    
    await interaction.response.send_message(embed=embed)

@client.tree.command(name="strikeinfo", description="View the current strike system configuration")
@app_commands.default_permissions(administrator=True)
async def strikeinfo(interaction: discord.Interaction):
    """View strike system configuration"""
    
    guild_config = get_guild_config(interaction.guild_id)
    
    strike_1_id = guild_config.get('strike_1_role')
    strike_2_id = guild_config.get('strike_2_role')
    strike_3_id = guild_config.get('strike_3_role')
    log_channel_id = guild_config.get('log_channel')
    moderator_role_ids = guild_config.get('moderator_roles', [])
    
    embed = discord.Embed(
        title="⚙️ Strike System Configuration",
        description="Current configuration for the strike system",
        color=0x5865F2
    )
    
    if strike_1_id:
        strike_1_role = interaction.guild.get_role(strike_1_id)
        embed.add_field(
            name="⚠️ Strike 1",
            value=strike_1_role.mention if strike_1_role else "*Role not found*",
            inline=True
        )
    else:
        embed.add_field(name="⚠️ Strike 1", value="*Not configured*", inline=True)
    
    if strike_2_id:
        strike_2_role = interaction.guild.get_role(strike_2_id)
        embed.add_field(
            name="🔴 Strike 2",
            value=strike_2_role.mention if strike_2_role else "*Role not found*",
            inline=True
        )
    else:
        embed.add_field(name="🔴 Strike 2", value="*Not configured*", inline=True)
    
    if strike_3_id:
        strike_3_role = interaction.guild.get_role(strike_3_id)
        embed.add_field(
            name="🚨 Strike 3",
            value=strike_3_role.mention if strike_3_role else "*Role not found*",
            inline=True
        )
    else:
        embed.add_field(name="🚨 Strike 3", value="*Not configured*", inline=True)
    
    if log_channel_id:
        log_channel = interaction.guild.get_channel(log_channel_id)
        embed.add_field(
            name="📝 Log Channel",
            value=log_channel.mention if log_channel else "*Channel not found*",
            inline=False
        )
    else:
        embed.add_field(name="📝 Log Channel", value="*Not configured*", inline=False)
    
    if moderator_role_ids:
        mod_roles = []
        for role_id in moderator_role_ids:
            role = interaction.guild.get_role(role_id)
            if role:
                mod_roles.append(role.mention)
            else:
                mod_roles.append(f"*Role not found (ID: {role_id})*")
        embed.add_field(
            name="🛡️ Moderator Roles",
            value="\n".join(mod_roles),
            inline=False
        )
    else:
        embed.add_field(name="🛡️ Moderator Roles", value="*Not configured (Only administrators can use commands)*", inline=False)
    
    db_status = "✅ Connected" if db is not None else "❌ Disconnected"
    embed.add_field(name="💾 Database", value=db_status, inline=False)
    
    embed.set_footer(text=f"Requested by {interaction.user.name}", icon_url=interaction.user.display_avatar.url)
    embed.timestamp = datetime.now(timezone.utc)
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

if __name__ == "__main__":
    if DISCORD_TOKEN == 'YOUR_BOT_TOKEN_HERE':
        print("ERROR: Please set your Discord bot token!")
        print("Set the DISCORD_BOT_TOKEN environment variable or update bot.py")
    else:
        port = int(os.getenv('PORT', 5000))
        web_server = Thread(target=run_web_server)
        web_server.daemon = True
        web_server.start()
        print(f"Web server started on port {port}")
        client.run(DISCORD_TOKEN)
