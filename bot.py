import os
import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv
from mcrcon import MCRcon
import paramiko

# Load secrets
load_dotenv()
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
RCON_HOST = os.getenv('RCON_HOST')
RCON_PASSWORD = os.getenv('RCON_PASSWORD')
RCON_PORT = int(os.getenv('RCON_PORT', 25575))

SSH_USER = os.getenv('SSH_USER')
SSH_KEY_PATH = os.getenv('SSH_KEY_PATH')
ALERT_CHANNEL_ID = int(os.getenv('ALERT_CHANNEL_ID', 0))

# Initialize bot
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="/", intents=intents)

# The Background Monitoring Loop
@tasks.loop(minutes=5)
async def monitor_resources():
    if ALERT_CHANNEL_ID == 0:
        return

    channel = bot.get_channel(ALERT_CHANNEL_ID)
    if not channel:
        print("Error: Could not find the alert channel. Check your ALERT_CHANNEL_ID.")
        return

    try:
        # 1. Establish an SSH connection using the Key File
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        # Connect using key_filename instead of password
        ssh.connect(RCON_HOST, username=SSH_USER, key_filename=SSH_KEY_PATH, timeout=5.0)

        # 2. Run a bash command to calculate RAM usage percentage
        stdin, stdout, stderr = ssh.exec_command("free -m | awk 'NR==2{printf \"%.2f\", $3*100/$2 }'")
        ram_output = stdout.read().decode().strip()

        # 3. Close the connection cleanly
        ssh.close()

        if ram_output:
            ram_percent = float(ram_output)
            print(f"Current Server RAM: {ram_percent}%")

            # 4. Trigger the Discord alert if RAM is critically high
            if ram_percent > 90.0:
                embed = discord.Embed(
                    title="CRITICAL: High Memory Usage",
                    description=f"The ATM10 server is currently using **{ram_percent}%** of available RAM. Server lag or a crash is imminent.",
                    color=discord.Color.red()
                )
                await channel.send(embed=embed)

    except paramiko.ssh_exception.AuthenticationException:
        print("SSH Error: Authentication failed. Check your SSH_KEY_PATH.")
    except Exception as e:
        print(f"Failed to monitor resources: {e}")

@bot.event
async def on_ready():
    print(f"Success! Logged in as {bot.user.name}")
    print("Watching the ATM10 server...")

    if not monitor_resources.is_running():
        monitor_resources.start()

@bot.command(name="status")
async def status(ctx):
    await ctx.send("Pinging the ATM10 server...", delete_after=2.0)
    try:
        with MCRcon(RCON_HOST, RCON_PASSWORD, port=RCON_PORT) as mcr:
            response = mcr.command("list")
            embed = discord.Embed(
                title="ATM10 Server Status",
                color=discord.Color.green()
            )
            embed.add_field(name="Players Online", value=response, inline=False)
            await ctx.send(embed=embed)
    except ConnectionRefusedError:
        embed = discord.Embed(
            title="ATM10 Server Offline",
            description="The server is unreachable. It might be offline or currently rebooting.",
            color=discord.Color.gold()
        )
        await ctx.send(embed=embed)
    except Exception as e:
        embed = discord.Embed(
            title="RCON Connection Error",
            description="Could not communicate with the server console.",
            color=discord.Color.red()
        )
        embed.add_field(name="Error Detail", value=f"`{str(e)}`", inline=False)
        await ctx.send(embed=embed)

if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)
