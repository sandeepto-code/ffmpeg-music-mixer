import os
import random
import subprocess
import requests
import asyncio
import edge_tts

GROQ_API_KEY = os.environ["GROQ_API_KEY"]
PEXELS_API_KEY = os.environ["PEXELS_API_KEY"]
VOICE = "en-US-GuyNeural"
WORK = "work"
os.makedirs(WORK, exist_ok=True)


def write_quote():
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
        json={
            "model": "llama-3.3-70b-versatile",
            "messages": [{
                "role": "user",
                "content": "Write ONE original motivational quote, 25 to 35 words, calm and deep. Reply with only the quote and nothing else.",
            }],
        },
        timeout=60,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip().strip('"')


def write_title(quote):
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
        json={
            "model": "llama-3.3-70b-versatile",
            "messages": [{
                "role": "user",
                "content": f"Write a YouTube Shorts title under 60 characters for this quote, no hashtags, no quotes marks. Reply with only the title.\n\n{quote}",
            }],
        },
        timeout=60,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip().strip('"')


async def _speak(text, path):
    await edge_tts.Communicate(text, VOICE, rate="-10%").save(path)


def make_voice(quote):
    path = f"{WORK}/voice.mp3"
    asyncio.run(_speak(quote, path))
    return path


def audio_length(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", path,
    ])
    return float(out.decode().strip())
    def get_clips(needed_seconds):
    queries = ["sunrise mountains", "ocean waves", "forest light", "city night", "clouds sky", "running road"]
    random.shuffle(queries)
    paths, total = [], 0.0
    for q in queries:
        if total >= needed_seconds:
            break
        r = requests.get(
            "https://api.pexels.com/videos/search",
            headers={"Authorization": PEXELS_API_KEY},
            params={"query": q, "orientation": "portrait", "per_page": 5},
            timeout=60,
        )
        r.raise_for_status()
        videos = r.json().get("videos", [])
        if not videos:
            continue
        video = random.choice(videos)
        files = sorted(video["video_files"], key=lambda f: abs(f.get("width", 0) - 720))
        url = files[0]["link"]
        path = f"{WORK}/clip{len(paths)}.mp4"
        with open(path, "wb") as f:
            f.write(requests.get(url, timeout=120).content)
        paths.append(path)
        total += float(video.get("duration", 8))
    return paths


def build_video(clips, voice_path, quote, out_path):
    length = audio_length(voice_path) + 1.0
    per_clip = length / len(clips)
    parts = []
    for i, c in enumerate(clips):
        p = f"{WORK}/part{i}.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", c, "-t", str(per_clip),
            "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1",
            "-an", "-r", "30", p,
        ], check=True)
        parts.append(p)
    with open(f"{WORK}/list.txt", "w") as f:
        for p in parts:
            f.write(f"file '{os.path.basename(p)}'\n")
    joined = f"{WORK}/joined.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{WORK}/list.txt",
        "-c", "copy", joined,
    ], check=True)
    subprocess.run([
        "ffmpeg", "-y", "-i", joined, "-i", voice_path,
        "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-c:a", "aac",
        "-shortest", "-pix_fmt", "yuv420p", out_path,
    ], check=True)
    return out_path


if __name__ == "__main__":
    quote = write_quote()
    title = write_title(quote)
    print("Quote:", quote)
    print("Title:", title)
    voice = make_voice(quote)
    clips = get_clips(audio_length(voice) + 1.0)
    out = build_video(clips, voice, quote, f"{WORK}/final.mp4")
    print("Video ready:", out)
    # Upload to YouTube is added in the next step, after permission is set up.
