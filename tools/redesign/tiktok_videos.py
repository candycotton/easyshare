"""Silent TikTok videos from the post images: 1080x1920, each slide held for its reading time,
an explicit silent audio track, so TikTok never auto-adds music."""
import json, subprocess, sys
from pathlib import Path
from PIL import Image

REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
IMG, OUT = REPO / "almeemra" / "img", REPO / "almeemra" / "tiktok"
BASE = "https://raw.githubusercontent.com/candycotton/easyshare/master/almeemra/tiktok"
FROM_DAY = int(sys.argv[2]) if len(sys.argv) > 2 else 8


def frame(src, dst):
    im = Image.open(src).convert("RGB")
    bg = im.getpixel((8, 8))                      # extend the post's own background colour
    c = Image.new("RGB", (1080, 1920), bg)
    c.paste(im, (0, (1920 - im.height) // 2))
    c.save(dst, quality=94)


def video(images, secs, dst):
    tmp = dst.with_suffix("")
    tmp.mkdir(exist_ok=True)
    lst = []
    for i, (src, s) in enumerate(zip(images, secs)):
        f = tmp / f"{i}.jpg"; frame(src, f)
        lst += [f"file '{f}'", f"duration {s}"]
    lst.append(f"file '{tmp / f'{len(images) - 1}.jpg'}'")
    (tmp / "list.txt").write_text("\n".join(lst))
    total = sum(secs)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"),
                    "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                    "-vf", "fps=30,format=yuv420p", "-t", str(total), "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "aac", "-b:a", "64k",
                    "-movflags", "+faststart", str(dst)], check=True)
    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    man_p = REPO / "almeemra" / "manifest.json"
    man = json.loads(man_p.read_text(encoding="utf-8"))
    n = 0
    for d in man["days"]:
        if d["day"] < FROM_DAY:
            continue
        dn = f"d{d['day']:02d}"
        for slot, key in (("morning", "m"), ("evening", "e")):
            if slot in d:
                imgs = [IMG / u.rsplit("/", 1)[1] for u in d[slot]["image_urls"]]
                secs = [6] + [9] * (len(imgs) - 1)          # cover 6 s, each dhikr 9 s
                out = OUT / f"{dn}-{key}.mp4"
                video(imgs, secs, out); n += 1
                d[slot]["tiktok_video_url"] = f"{BASE}/{out.name}"
        if "midday" in d:
            out = OUT / f"{dn}-d.mp4"
            video([IMG / d["midday"]["image_url"].rsplit("/", 1)[1]], [10], out); n += 1
            d["midday"]["tiktok_video_url"] = f"{BASE}/{out.name}"
    man_p.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("videos:", n)


if __name__ == "__main__":
    main()
