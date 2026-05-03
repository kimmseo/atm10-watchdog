import os
import discord
from discord.ext import commands
from mcrcon import MCRcon

class Status(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.rcon_host = os.getenv('RCON_HOST')
        self.rcon_password = os.getenv('RCON_PASSWORD')
        self.rcon_port = int(os.getenv('RCON_PORT', 25575))

    @commands.command(name="status")
    async def status_cmd(self, ctx):
        await ctx.send("Pinging the ATM10 server...", delete_after=2.0)
        try:
            with MCRcon(self.rcon_host, self.rcon_password, port=self.rcon_port) as mcr:
                response = mcr.command("list")
                embed = discord.Embed(
                    title="ATM10 Server Status",
                    color=discord.Color.green()
                )
                embed.add_field(name="Players Online", value=response, inline=False)
                await ctx.send(embed=embed)
        except Exception as e:
            await ctx.send(f"RCON Error: `{str(e)}`")

async def setup(bot):
    await bot.add_cog(Status(bot))
