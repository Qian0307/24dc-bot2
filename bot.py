import discord
from discord.ext import commands, tasks
import asyncio
import yt_dlp
import os
from collections import deque

# ─── 設定 ───────────────────────────────────────────────
TOKEN = os.environ.get("DISCORD_TOKEN")
AUTO_JOIN_CHANNEL_ID = int(os.environ.get("AUTO_JOIN_CHANNEL_ID", 0))  # 自動掛機的語音頻道 ID

# yt-dlp 選項
YDL_OPTS = {
    "format": "bestaudio/best",
    "quiet": True,
    "no_warnings": True,
    "extract_flat": False,
    "postprocessors": [{
        "key": "FFmpegExtractAudio",
        "preferredcodec": "opus",
    }],
}

FFMPEG_OPTS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}

# ─── Bot 初始化 ──────────────────────────────────────────
intents = discord.Intents.default()
intents.voice_states = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# 每個 guild 的播放佇列與狀態
queues: dict[int, deque] = {}
now_playing: dict[int, dict] = {}


# ─── 工具函式 ────────────────────────────────────────────
def get_queue(guild_id: int) -> deque:
    if guild_id not in queues:
        queues[guild_id] = deque()
    return queues[guild_id]


async def fetch_info(url: str) -> dict | None:
    """用 yt-dlp 取得音訊資訊（非同步）"""
    loop = asyncio.get_event_loop()
    with yt_dlp.YoutubeDL(YDL_OPTS) as ydl:
        try:
            info = await loop.run_in_executor(
                None, lambda: ydl.extract_info(url, download=False)
            )
            return info
        except Exception as e:
            print(f"yt-dlp 錯誤: {e}")
            return None


def play_next(guild: discord.Guild):
    """播放佇列下一首"""
    queue = get_queue(guild.id)
    vc = guild.voice_client

    if not vc or not queue:
        now_playing.pop(guild.id, None)
        return

    info = queue.popleft()
    now_playing[guild.id] = info
    url = info["url"]

    source = discord.FFmpegPCMAudio(url, **FFMPEG_OPTS)
    source = discord.PCMVolumeTransformer(source, volume=0.5)

    def after_play(error):
        if error:
            print(f"播放錯誤: {error}")
        play_next(guild)

    vc.play(source, after=after_play)


# ─── 自動掛機 ────────────────────────────────────────────
@tasks.loop(minutes=1)
async def auto_rejoin():
    """每分鐘檢查，若機器人不在指定頻道就自動重連"""
    if AUTO_JOIN_CHANNEL_ID == 0:
        return
    channel = bot.get_channel(AUTO_JOIN_CHANNEL_ID)
    if not channel or not isinstance(channel, discord.VoiceChannel):
        return
    guild = channel.guild
    vc = guild.voice_client

    if vc is None:
        try:
            await channel.connect()
            print(f"[自動重連] 已加入 {channel.name}")
        except Exception as e:
            print(f"[自動重連] 失敗: {e}")
    elif vc.channel.id != AUTO_JOIN_CHANNEL_ID:
        await vc.move_to(channel)


# ─── 事件 ────────────────────────────────────────────────
@bot.event
async def on_ready():
    print(f"✅ 機器人上線：{bot.user} (ID: {bot.user.id})")
    try:
        synced = await bot.tree.sync()
        print(f"✅ 同步了 {len(synced)} 個 Slash Command")
    except Exception as e:
        print(f"❌ Slash Command 同步失敗: {e}")

    await bot.change_presence(
        activity=discord.Activity(type=discord.ActivityType.listening, name="音樂 🎵")
    )
    auto_rejoin.start()


@bot.event
async def on_voice_state_update(member, before, after):
    """機器人被踢出語音房時自動重連"""
    if member.id != bot.user.id:
        return
    if before.channel and after.channel is None:
        print("[語音] 機器人被移出頻道，等待重連...")


# ─── Slash Commands ──────────────────────────────────────
@bot.tree.command(name="join", description="讓機器人加入你的語音頻道")
async def join(interaction: discord.Interaction):
    if not interaction.user.voice:
        await interaction.response.send_message("❌ 你必須先加入語音頻道！", ephemeral=True)
        return

    channel = interaction.user.voice.channel
    vc = interaction.guild.voice_client

    if vc:
        await vc.move_to(channel)
        await interaction.response.send_message(f"✅ 已移動到 **{channel.name}**")
    else:
        await channel.connect()
        await interaction.response.send_message(f"✅ 已加入 **{channel.name}**")


@bot.tree.command(name="leave", description="讓機器人離開語音頻道")
async def leave(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if not vc:
        await interaction.response.send_message("❌ 機器人目前不在語音頻道", ephemeral=True)
        return

    queues.pop(interaction.guild.id, None)
    now_playing.pop(interaction.guild.id, None)
    await vc.disconnect()
    await interaction.response.send_message("👋 已離開語音頻道")


@bot.tree.command(name="play", description="播放 YouTube 音樂（輸入網址或關鍵字）")
async def play(interaction: discord.Interaction, query: str):
    if not interaction.user.voice:
        await interaction.response.send_message("❌ 你必須先加入語音頻道！", ephemeral=True)
        return

    await interaction.response.defer(thinking=True)

    vc = interaction.guild.voice_client
    if not vc:
        vc = await interaction.user.voice.channel.connect()

    # 搜尋或直接用 URL
    if not query.startswith("http"):
        query = f"ytsearch:{query}"

    info = await fetch_info(query)
    if not info:
        await interaction.followup.send("❌ 找不到影片，請換個關鍵字或網址")
        return

    # 處理搜尋結果或播放清單
    if "entries" in info:
        info = info["entries"][0]

    track = {
        "title": info.get("title", "未知"),
        "url": info["url"],
        "duration": info.get("duration", 0),
        "webpage_url": info.get("webpage_url", ""),
        "requester": interaction.user.display_name,
    }

    queue = get_queue(interaction.guild.id)

    if vc.is_playing() or vc.is_paused():
        queue.append(track)
        await interaction.followup.send(
            f"➕ 已加入佇列：**{track['title']}**（第 {len(queue)} 首）"
        )
    else:
        queue.append(track)
        play_next(interaction.guild)
        await interaction.followup.send(f"▶️ 開始播放：**{track['title']}**")


@bot.tree.command(name="pause", description="暫停播放")
async def pause(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if vc and vc.is_playing():
        vc.pause()
        await interaction.response.send_message("⏸️ 已暫停")
    else:
        await interaction.response.send_message("❌ 目前沒有在播放", ephemeral=True)


@bot.tree.command(name="resume", description="繼續播放")
async def resume(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if vc and vc.is_paused():
        vc.resume()
        await interaction.response.send_message("▶️ 繼續播放")
    else:
        await interaction.response.send_message("❌ 目前沒有暫停中的音樂", ephemeral=True)


@bot.tree.command(name="skip", description="跳過目前這首")
async def skip(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if vc and (vc.is_playing() or vc.is_paused()):
        vc.stop()
        await interaction.response.send_message("⏭️ 已跳過")
    else:
        await interaction.response.send_message("❌ 目前沒有在播放", ephemeral=True)


@bot.tree.command(name="queue", description="查看播放佇列")
async def queue_cmd(interaction: discord.Interaction):
    queue = get_queue(interaction.guild.id)
    current = now_playing.get(interaction.guild.id)

    if not current and not queue:
        await interaction.response.send_message("📭 佇列是空的", ephemeral=True)
        return

    lines = []
    if current:
        lines.append(f"▶️ **正在播放：** {current['title']} — *{current['requester']}*")

    if queue:
        lines.append("\n**📋 播放佇列：**")
        for i, track in enumerate(queue, 1):
            lines.append(f"`{i}.` {track['title']} — *{track['requester']}*")

    embed = discord.Embed(
        title="🎵 音樂佇列",
        description="\n".join(lines),
        color=0x5865F2,
    )
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="stop", description="停止播放並清空佇列")
async def stop(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if not vc:
        await interaction.response.send_message("❌ 機器人不在語音頻道", ephemeral=True)
        return

    queues.pop(interaction.guild.id, None)
    now_playing.pop(interaction.guild.id, None)
    vc.stop()
    await interaction.response.send_message("⏹️ 已停止並清空佇列")


@bot.tree.command(name="nowplaying", description="查看目前播放的歌曲")
async def nowplaying(interaction: discord.Interaction):
    current = now_playing.get(interaction.guild.id)
    if not current:
        await interaction.response.send_message("❌ 目前沒有在播放任何歌曲", ephemeral=True)
        return

    embed = discord.Embed(
        title="🎵 正在播放",
        description=f"**{current['title']}**",
        color=0x5865F2,
        url=current.get("webpage_url", ""),
    )
    embed.set_footer(text=f"由 {current['requester']} 點播")
    await interaction.response.send_message(embed=embed)


# ─── 啟動 ────────────────────────────────────────────────
if __name__ == "__main__":
    bot.run(TOKEN)
