import os
import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv
from mcrcon import MCRcon
import paramiko
import asyncio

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
        print("Error: Could not find the alert channel.")
        return

    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(RCON_HOST, username=SSH_USER, key_filename=SSH_KEY_PATH, timeout=5.0)

        stdin, stdout, stderr = ssh.exec_command("free -m | awk 'NR==2{printf \"%.2f\", $3*100/$2 }'")
        ram_output = stdout.read().decode().strip()

        if ram_output:
            ram_percent = float(ram_output)
            print(f"Current Server RAM: {ram_percent}%")

            # AUTO-TRIGGER DEEP CLEAN AT 98%
            if ram_percent >= 98.0:
                embed_warn = discord.Embed(
                    title="CRITICAL: 98% RAM Reached",
                    description="Server is at critical capacity. Auto-triggering deep clean sequence (Linux Flush + Java GC)...",
                    color=discord.Color.dark_red()
                )
                await channel.send(embed=embed_warn)

                ssh.exec_command("sync; echo 3 > /proc/sys/vm/drop_caches")
                await asyncio.sleep(2)

                try:
                    with MCRcon(RCON_HOST, RCON_PASSWORD, port=RCON_PORT) as mcr:
                        mcr.command("atl force_refresh")
                except Exception as e:
                    await channel.send(f"Note: Linux cache cleared, but failed to send Java refresh command: {e}")

                await asyncio.sleep(5)
                stdin, stdout, stderr = ssh.exec_command("free -m | awk 'NR==2{printf \"%.2f\", $3*100/$2 }'")
                new_ram = stdout.read().decode().strip()

                embed_result = discord.Embed(
                    title="Deep Clean Complete",
                    color=discord.Color.blue()
                )
                embed_result.add_field(name="RAM Before", value=f"{ram_percent}%", inline=True)
                embed_result.add_field(name="RAM After", value=f"{new_ram}%", inline=True)
                await channel.send(embed_result)

            # STANDARD WARNING AT 95%
            elif ram_percent >= 95.0:
                embed = discord.Embed(
                    title="WARNING: High Memory Usage",
                    description=f"The ATM10 server is currently using **{ram_percent}%** of available RAM.",
                    color=discord.Color.orange()
                )
                await channel.send(embed=embed)

        ssh.close()
    except Exception as e:
        print(f"Failed to monitor resources: {e}")

@bot.event
async def on_ready():
    print(f"Success! Logged in as {bot.user.name}")
    print("Watching the ATM10 server...")
    if not monitor_resources.is_running():
        monitor_resources.start()

async def main():
    async with bot:
        # Load the individual command files
        await bot.load_extension("commands.status")
        await bot.load_extension("commands.flush")
        await bot.start(DISCORD_TOKEN)

if __name__ == "__main__":
    asyncio.run(main())
