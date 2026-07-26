"""
FOTNAITO_01'S Bot - WhatsApp Lyrics Finder
GitHub Codespaces version
"""

import httpx
import re
from flask import Flask, request
import asyncio

app = Flask(__name__)

# ============ CONFIGURATION ============
EVOLUTION_API_URL = "http://localhost:8080"
EVOLUTION_API_KEY = "FOTNAITO_SUPER_SECRET_2026"
INSTANCE_NAME = "fotnaito_bot"
LYRICS_API_URL = "https://api.lyrics.ovh/v1"


# ============ HELPER FUNCTIONS ============

async def send_whatsapp_message(phone_number: str, message: str):
    """Send a text message back to the user via Evolution API"""
    url = f"{EVOLUTION_API_URL}/message/sendText/{INSTANCE_NAME}"
    
    headers = {
        "apikey": EVOLUTION_API_KEY,
        "Content-Type": "application/json"
    }
    
    payload = {
        "number": phone_number,
        "text": message,
        "options": {
            "delay": 1200,
            "presence": "composing"
        }
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, headers=headers, json=payload, timeout=30)
            return response.status_code == 201
        except Exception as e:
            print(f"Error sending message: {e}")
            return False


async def fetch_lyrics(song: str, artist: str = "") -> str:
    """Fetch lyrics from the free API"""
    song = song.strip()
    artist = artist.strip()
    
    if artist:
        url = f"{LYRICS_API_URL}/{artist}/{song}"
    else:
        url = f"{LYRICS_API_URL}/{song}"
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, timeout=15)
            data = response.json()
            
            if "lyrics" in data and data["lyrics"]:
                lyrics = data["lyrics"]
                lyrics = re.sub(r'\n{3,}', '\n\n', lyrics)
                return lyrics
            return None
                
        except Exception as e:
            print(f"Error fetching lyrics: {e}")
            return None


def split_long_message(text: str, max_length: int = 1500) -> list:
    """Split long text into chunks that fit WhatsApp messages"""
    if len(text) <= max_length:
        return [text]
    
    chunks = []
    current_chunk = ""
    
    for line in text.split('\n'):
        if len(current_chunk) + len(line) + 1 > max_length:
            if current_chunk:
                chunks.append(current_chunk.strip())
            current_chunk = line + '\n'
        else:
            current_chunk += line + '\n'
    
    if current_chunk:
        chunks.append(current_chunk.strip())
    
    return chunks


def run_async(coro):
    """Helper to run async functions from Flask routes"""
    return asyncio.run(coro)


# ============ WEBHOOK ENDPOINT ============

@app.route("/webhook", methods=["POST"])
def webhook():
    """Receive messages from Evolution API"""
    body = request.get_json()
    
    try:
        message_data = body.get("data", {})
        
        # Get the sender's phone number
        phone = message_data.get("key", {}).get("remoteJid", "")
        if "@" in phone:
            phone = phone.split("@")[0]
        
        # Get the message text
        msg_body = ""
        if "message" in message_data:
            msg = message_data["message"]
            if "conversation" in msg:
                msg_body = msg["conversation"]
            elif "extendedTextMessage" in msg:
                msg_body = msg["extendedTextMessage"].get("text", "")
        
        print(f"📩 Message from {phone}: {msg_body}")
        
        # Ignore empty messages or status updates
        if not msg_body or not phone:
            return {"status": "ignored"}
        
        text_lower = msg_body.lower().strip()
        
        # ============ COMMAND HANDLING ============
        
        # Help command
        if text_lower in ["help", "start", "hi", "hello", "hey", ".help"]:
            help_text = (
                "🎵 *Welcome to FOTNAITO_01'S Bot!*\n\n"
                "I can find song lyrics for you! 🎤\n\n"
                "*How to use me:*\n"
                "• `.lyrics <song name>`\n"
                "• `.lyrics <song name> - <artist>`\n\n"
                "*Examples:*\n"
                "• `.lyrics Bohemian Rhapsody`\n"
                "• `.lyrics Shape of You - Ed Sheeran`\n"
                "• `.lyrics Hotel California - Eagles`\n\n"
                "Just send me a song name and I'll find the lyrics! 🎶"
            )
            run_async(send_whatsapp_message(phone, help_text))
            return {"status": "sent_help"}
        
        # Lyrics command (accepts both "lyrics" and ".lyrics")
        if text_lower.startswith("lyrics ") or text_lower.startswith(".lyrics "):
            
            # Remove prefix
            if text_lower.startswith(".lyrics "):
                query = msg_body[8:].strip()
            else:
                query = msg_body[7:].strip()
            
            if not query:
                run_async(send_whatsapp_message(phone, "❌ Please tell me a song name!\nExample: `.lyrics Imagine - John Lennon`"))
                return {"status": "empty_query"}
            
            # Parse song and artist
            song = query
            artist = ""
            
            if " - " in query:
                parts = query.split(" - ", 1)
                song = parts[0].strip()
                artist = parts[1].strip()
            
            # Send "searching" message
            run_async(send_whatsapp_message(
                phone, 
                f"🔍 Searching for lyrics...\n🎵 *{song}*" + (f"\n👤 *{artist}*" if artist else "")
            ))
            
            # Fetch lyrics
            lyrics = run_async(fetch_lyrics(song, artist))
            
            if lyrics:
                header = f"🎵 *{song.title()}*" + (f" - {artist.title()}" if artist else "") + "\n\n"
                full_text = header + lyrics
                
                chunks = split_long_message(full_text)
                
                for i, chunk in enumerate(chunks):
                    if i > 0:
                        chunk = "...(continued)\n\n" + chunk
                    run_async(send_whatsapp_message(phone, chunk))
                
                run_async(send_whatsapp_message(phone, "—\n🤖 *FOTNAITO_01'S Bot* | Send `.help` for more"))
                
            else:
                not_found = (
                    f"😔 Sorry, I couldn't find lyrics for:\n"
                    f"🎵 *{song}*" + (f" - {artist}" if artist else "") + "\n\n"
                    f"Tips:\n"
                    f"• Check the spelling\n"
                    f"• Try adding the artist: `.lyrics Song Name - Artist Name`\n"
                    f"• Use simpler song titles"
                )
                run_async(send_whatsapp_message(phone, not_found))
            
            return {"status": "lyrics_sent"}
        
        # Unknown command
        run_async(send_whatsapp_message(
            phone,
            "🤔 I didn't understand that.\n\n"
            "Send `.help` to see how to use me, or try:\n"
            "`.lyrics <song name>`"
        ))
        return {"status": "unknown_command"}
        
    except Exception as e:
        print(f"❌ Error processing webhook: {e}")
        return {"status": "error", "detail": str(e)}


@app.route("/")
def root():
    """Health check"""
    return {
        "bot": "FOTNAITO_01'S Bot",
        "status": "running",
        "commands": [".lyrics <song>", ".help"]
    }


@app.route("/health")
def health():
    """Simple health check - UptimeRobot pings this"""
    return {"status": "ok", "bot": "FOTNAITO_01'S Bot"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
