import json, subprocess, sys
# TEMPLATE (marketing-video skill). Set ROOT, SRC, the whisper JSON path, KEEP and FIX for your project.
# Usage: python3 -I scripts/cut.py  ->  video/public/head.mp4, video/public/voice.wav, video/src/words.json
ROOT = '/path/to/project'
SRC = f'{ROOT}/raw.mov'
# (start, end, hold): hold adds seconds of silence after the segment. The visualizer fills the frame
# during a hold, so the frozen video frame is never on screen.
KEEP = [(0.00, 11.97, 2.8), (12.95, 19.58, 1.4)]  # example from the QA Swarm video
# Mishears of product names only; list each one in the report to the user.
FIX = {'E2E': 'e2e'}
FIX_BEFORE = {}  # word -> word to insert before it

v, a, parts = [], [], []
for i, (s, e, h) in enumerate(KEEP):
    d = e - s
    v.append(f'[0:v]trim={s}:{e},setpts=PTS-STARTPTS' + (f',tpad=stop_mode=clone:stop_duration={h}' if h else '') + f'[v{i}]')
    a.append(f'[0:a]atrim={s}:{e},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={d-0.02:.3f}:d=0.02' + (f',apad=pad_dur={h}' if h else '') + f'[a{i}]')
n = len(KEEP)
graph = ';'.join(v + a) + ';' + ''.join(f'[v{i}][a{i}]' for i in range(n)) + f'concat=n={n}:v=1:a=1[vo][ao]'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', SRC, '-filter_complex', graph,
    '-map', '[vo]', '-c:v', 'libx264', '-crf', '12', '-preset', 'medium', '-g', '15', '-pix_fmt', 'yuv420p', '-an', f'{ROOT}/video/public/head.mp4',
    '-map', '[ao]', '-c:a', 'pcm_s16le', '-ar', '48000', f'{ROOT}/video/public/voice.wav'], check=True)

words = json.load(open(f'{ROOT}/work/audio16k.json'))
out, offset = [], 0.0
cuts, holds = [], []
for s, e, h in KEEP:
    for seg in words['segments']:
        for w in seg['words']:
            if w['end'] > s + 0.05 and w['start'] < e:
                raw = w['word'].strip()
                core = raw.rstrip('.,')
                if raw in FIX_BEFORE or core in FIX_BEFORE:
                    out.append({'w': FIX_BEFORE.get(core, ''), 's': round(w['start'] - s + offset, 3), 'e': round(w['start'] - s + offset + 0.12, 3)})
                text = FIX.get(raw, FIX.get(core, core) + raw[len(core):]) if raw not in FIX else FIX[raw]
                out.append({'w': text, 's': round(max(0, w['start'] - s) + offset, 3), 'e': round(min(e, w['end']) - s + offset, 3)})
    offset += e - s
    if h:
        holds.append([round(offset, 3), round(offset + h, 3)])
        offset += h
    cuts.append(round(offset, 3))
json.dump({'words': out, 'cuts': cuts[:-1], 'holds': holds, 'duration': round(offset, 3)}, open(f'{ROOT}/video/src/words.json', 'w'), indent=0)
print(offset, cuts)
print(' '.join(w['w'] for w in out))
