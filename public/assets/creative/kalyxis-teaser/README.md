# Kalyxis teaser, 13 s, 720p, pure Python
- `kalyxis_teaser.py`: the whole film (Pillow + NumPy; ffmpeg is only the encoder). No HTML, no browser.
- Render: `python3 kalyxis_teaser.py render MUSIC.mp4 out.mp4` (audio is taken from MUSIC.mp4, trimmed to 13 s)
- Stills: `python3 kalyxis_teaser.py still 2.5 6.0`; checks: `python3 kalyxis_teaser.py audit` (safe area + contrast)
- Needs: Python 3.10+, `pip install pillow numpy`, ffmpeg.  `fonts/` and `assets/` (new logo `app-icon-source.jpg`, noise tile) sit next to the script.
