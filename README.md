# 🎵 Discord 語音機器人

24 小時掛機 + 音樂播放 + Slash Commands

---

## 📋 指令列表

| 指令 | 說明 |
|------|------|
| `/join` | 加入你的語音頻道 |
| `/leave` | 離開語音頻道 |
| `/play <關鍵字或網址>` | 播放 YouTube 音樂 |
| `/pause` | 暫停播放 |
| `/resume` | 繼續播放 |
| `/skip` | 跳過這首 |
| `/stop` | 停止並清空佇列 |
| `/queue` | 查看播放佇列 |
| `/nowplaying` | 查看目前播放的歌曲 |

---

## 🚀 部署步驟

### 第一步：建立 Discord Bot

1. 前往 https://discord.com/developers/applications
2. 點選「New Application」，輸入名稱
3. 左側選「Bot」→ 點「Add Bot」
4. 開啟以下權限：
   - ✅ `MESSAGE CONTENT INTENT`
   - ✅ `SERVER MEMBERS INTENT`
   - ✅ `PRESENCE INTENT`
5. 點「Reset Token」複製你的 **Bot Token**

### 第二步：邀請機器人進伺服器

使用以下連結（替換 `YOUR_CLIENT_ID`）：

```
https://discord.com/api/oauth2/authorize?client_id=YOUR_CLIENT_ID&permissions=3214336&scope=bot%20applications.commands
```

需要的權限：
- Connect（連接語音）
- Speak（說話）
- Send Messages
- Use Slash Commands
- Embed Links

### 第三步：設定自動掛機頻道（選用）

若要讓機器人 24 小時固定待在某個語音頻道：
1. 右鍵點選目標語音頻道 → 複製頻道 ID（需開啟開發者模式）
2. 設定環境變數 `AUTO_JOIN_CHANNEL_ID` 為該 ID

---

### 第四步：部署到 Railway

1. 前往 https://railway.app 並登入（用 GitHub）
2. 點「New Project」→「Deploy from GitHub repo」
3. 上傳或連結這個資料夾的 GitHub repo
4. 在 Railway 專案中點「Variables」，新增：
   ```
   DISCORD_TOKEN = 你的 Bot Token
   AUTO_JOIN_CHANNEL_ID = 語音頻道 ID（選用）
   ```
5. Railway 會自動偵測 `nixpacks.toml` 並安裝 FFmpeg
6. 部署完成後，在「Settings」→「Service」中確認是 **Worker** 類型（非 Web）

---

## 🛠️ 本機測試

```bash
# 安裝依賴（需先安裝 ffmpeg）
pip install -r requirements.txt

# macOS: brew install ffmpeg
# Ubuntu: sudo apt install ffmpeg

# 設定環境變數
export DISCORD_TOKEN="你的token"
export AUTO_JOIN_CHANNEL_ID="頻道ID"  # 選用

# 啟動
python bot.py
```

---

## ⚠️ 注意事項

- Railway 免費方案每月有 500 小時額度，若要真正 24 小時建議升級 $5/月方案
- yt-dlp 需要定期更新：`pip install -U yt-dlp`
- 若遇到 YouTube 封鎖，可在 `YDL_OPTS` 加入 cookie 設定
