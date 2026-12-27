import vlc, yt_dlp

player = vlc.MediaPlayer()


def play_music(query):
    opts = {"format": "bestaudio", "quiet": True, "noplaylist": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch1:{query}", download=False)
    player.set_mrl(info["entries"][0]["url"])
    player.audio_set_volume(80)
    player.play()


def pause_music():
    player.pause()
    return "Music paused."


def resume_music():
    player.play()
    return "Music resumed."


def stop_music():
    player.stop()
    return "Music stopped."
