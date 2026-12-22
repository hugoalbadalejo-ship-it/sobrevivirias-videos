# Escena de prueba en estilo bloques (El ascensor)

Personaje y escenario propios, hechos por código con three.js. Requiere Node, Playwright (Chromium), Python con numpy y ffmpeg.

```bash
npm install
python3 sfx.py
ffmpeg -y -f f32le -ar 44100 -ac 1 -i mix.f32 -af loudnorm=I=-14.7:TP=-1.5:LRA=7 -ar 48000 -ac 2 mix.wav
node render.js frames 0 1 1080
ffmpeg -y -framerate 30 -i frames/%04d.jpg -i mix.wav -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest -movflags +faststart out.mp4
```

Fotogramas sueltos: `node render.js shots 1.0,4.9,8.9 0 540`
