"""
DISCORD BOT (Python/discord.py)
Sends job alerts with Apply/Skip buttons
Uses deferred interaction responses to avoid "interaction failed" timeout
"""

import os
import discord
from discord.ext import commands
import asyncio

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
_channel_id = None
_apply_callback = None
_skip_callback = None


class JobView(discord.ui.View):
    def __init__(self, job_id: int):
        super().__init__(timeout=None)
        self.job_id = job_id

    @discord.ui.button(label="✅ Apply Karo", style=discord.ButtonStyle.success)
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        # CRITICAL: defer immediately to avoid "This interaction failed"
        await interaction.response.defer()

        button.disabled = True
        button.label = "⚙️ Applying..."
        await interaction.message.edit(view=self)

        if _apply_callback:
            result = await _apply_callback(self.job_id)
            button.label = "✅ Applied!" if result.get("success") else "⚠️ Failed"
        else:
            button.label = "✅ Marked"

        await interaction.message.edit(view=self)

    @discord.ui.button(label="❌ Skip", style=discord.ButtonStyle.danger)
    async def skip(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()

        for child in self.children:
            child.disabled = True
        button.label = "❌ Skipped"
        await interaction.message.edit(view=self)

        if _skip_callback:
            await _skip_callback(self.job_id)


def build_embed(job: dict) -> discord.Embed:
    match_score = job.get("match_score", 0)
    bar_filled = round(match_score / 10)
    bar = "█" * bar_filled + "░" * (10 - bar_filled)

    embed = discord.Embed(
        title=job["title"],
        description=f"**{job['company']}**",
        color=discord.Color.gold(),
        url=job.get("source_url")
    )
    embed.add_field(name="📍 Location", value=job.get("location", "—"), inline=True)
    embed.add_field(name="💰 Salary", value=job.get("salary", "Not specified"), inline=True)
    embed.add_field(name="🌐 Source", value=job.get("source", "—"), inline=True)
    embed.add_field(name="📊 CV Match", value=f"{bar} **{match_score}%**", inline=False)
    embed.add_field(name="📋 Apply Via", value="📧 Email" if job.get("apply_via") == "email" else "🌐 Portal", inline=True)
    embed.set_footer(text=f"Job ID: {job['id']}")

    return embed


async def send_job_alert(job: dict):
    """Send a job notification with Apply/Skip buttons to the configured channel."""
    if not _channel_id:
        print("Discord channel not configured")
        return False

    try:
        channel = bot.get_channel(_channel_id)
        if not channel:
            channel = await bot.fetch_channel(_channel_id)

        embed = build_embed(job)
        view = JobView(job_id=job["id"])
        await channel.send(embed=embed, view=view)
        return True
    except Exception as e:
        print(f"Discord send error: {e}")
        return False


def setup_discord(apply_callback, skip_callback):
    """Register callbacks for Apply/Skip button actions."""
    global _apply_callback, _skip_callback, _channel_id
    _apply_callback = apply_callback
    _skip_callback = skip_callback
    _channel_id = int(os.getenv("DISCORD_CHANNEL_ID", "0")) if os.getenv("DISCORD_CHANNEL_ID") else None


@bot.event
async def on_ready():
    print(f"✅ Discord bot logged in as {bot.user}")


async def start_bot():
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        print("⚠️  DISCORD_TOKEN not set — Discord disabled")
        return
    try:
        await bot.start(token)
    except Exception as e:
        print(f"Discord bot error: {e}")
