import os
import discord
from discord.ext import commands
from mcrcon import MCRcon
import paramiko
import asyncio

class Flush(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.rcon_host = os.getenv('RCON_HOST')
        self.rcon_password = os.getenv('RCON_PASSWORD')
        self.rcon_port = int(os.getenv('RCON_PORT', 25575))
        self.ssh_user = os.getenv('SSH_USER')
        self.ssh_key_path = os.getenv('SSH_KEY_PATH')

    @commands.command(name="flush")
    @commands.has_permissions(administrator=True)
    async def flush_memory(self, ctx):
        await ctx.send("Attempting to run Deep Clean (Linux Flush + Java GC)...", delete_after=3.0)
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            ssh.connect(self.rcon_host, username=self.ssh_user, key_filename=self.ssh_key_path, timeout=5.0)

            # Get RAM before
            stdin, stdout, stderr = ssh.exec_command("free -m | awk 'NR==2{printf \"%.2f\", $3*100/$2 }'")
            ram_before = stdout.read().decode().strip()

            # Execute Linux flush
            ssh.exec_command("sync; echo 3 > /proc/sys/vm/drop_caches")
            await asyncio.sleep(2)

            # Execute Java flush
            with MCRcon(self.rcon_host, self.rcon_password, port=self.rcon_port) as mcr:
                mcr.command("atl force_refresh")

            await asyncio.sleep(5)

            # Get RAM after
            stdin, stdout, stderr = ssh.exec_command("free -m | awk 'NR==2{printf \"%.2f\", $3*100/$2 }'")
            ram_after = stdout.read().decode().strip()
            ssh.close()

            embed = discord.Embed(
                title="Manual Deep Clean Executed",
                description="OS caches cleared and Java Garbage Collection triggered.",
                color=discord.Color.blue()
            )
            embed.add_field(name="RAM Before", value=f"{ram_before}%", inline=True)
            embed.add_field(name="RAM After", value=f"{ram_after}%", inline=True)
            await ctx.send(embed=embed)

        except Exception as e:
            await ctx.send(f"Failed to execute deep clean: `{str(e)}`")

async def setup(bot):
    await bot.add_cog(Flush(bot))
