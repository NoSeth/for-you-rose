# Sana Özel ✦ — Matrix Full-ASCII Rose & Envelope

*"Sana tek bir şey verebilseydim, kendini benim gözümden görmeni sağlardım."*

A **100% pure ASCII / Matrix-code generative-art gift** inspired by `kinet.dev` — every single pixel of the woven silver envelope, 3D ruby heart seal, morphing stardust vortex, living rosebud, and blooming crimson rose is crafted from **digits, symbols, and ASCII characters** (`0-9`, `@#%&*+=:;~-/\<>?!$()[]^.,'"`), with silky-smooth 60 FPS animations and zero photographs shown on screen.

Includes **both**:
1. **Interactive Web Experience (GitHub Pages):** `index.html`, `style.css`, `app.js` — click/tap the 3D crimson ASCII heart seal to split it into ASCII sparks, open the folding ASCII flap, read the Turkish monospace letter, watch the envelope dissolve into a swirling Matrix vortex, and move your cursor/finger across the living blooming ASCII rose to trigger interactive hologram ripples. Includes subtle Web Audio API harp chimes.
2. **Vertical 1080×1920 @ 30fps MP4 Video:** `for_you_rose.mp4` (17.0s, rendered by `render_video.py`) ready to share directly on WhatsApp or Instagram.

## Kullanım

- **Web:** [index.html](index.html) dosyasına çift tıklayarak tarayıcıda açabilirsiniz (`assets/rose_ascii.js` sayesinde sunucu / CORS ayarı gerekmez).
- **Kısayollar:** `Space` / `Enter` mührü kırar ve güle geçer, `R` baştan oynatır, `M` sesi açar/kapatır.
- **GitHub Pages:** Repo ayarlarından **Settings → Pages → Build and deployment → Branch: `main` / `(root)` → Save**.
- **Video yeniden üretme:**
  ```bash
  pip install -r requirements.txt
  python render_video.py
  ```

## Dosyalar

- `index.html`, `style.css`, `app.js` — 60 FPS Canvas Matrix-ASCII motoru ve interaktif deneyim
- `assets/rose_ascii.js`, `assets/rose_ascii.json` — `96×128` tam ASCII gül goncası & tam açmış gül dönüşüm haritası
- `render_video.py` — 1080×1920 HDR bloom + ACES ton eşlemeli ASCII video oluşturucu
- `for_you_rose.mp4` — Paylaşıma hazır dikey video (17.0s)
- `requirements.txt` — Python bağımlılıkları (`numpy`, `opencv-python`, `Pillow`)
