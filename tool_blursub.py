import re
import subprocess
import easyocr
from pathlib import Path

def has_chinese(text):
    return re.search(r'[\u4e00-\u9fff]', text) is not None
def detect_subtitle_box(video, langs=("ch_sim","en")):
    import cv2
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    # Bắt buộc kèm 'en' khi có 'ch_sim' hoặc 'ch_tra'
    reader = easyocr.Reader(list(langs), gpu=True)

    ok_box = None
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        results = reader.readtext(frame)
        for bbox, text, prob in results:
            if prob < 0.5:
                continue
            if not has_chinese(text):
                continue
            xs = [p[0] for p in bbox]; ys = [p[1] for p in bbox]
            x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
            wbox, hbox = x2 - x1, y2 - y1
            if wbox > 0.6*w and hbox < 0.2*h:
                ok_box = (x1, y1, wbox, hbox)
                break
        if ok_box:
            break
    cap.release()
    return ok_box, w, h


def blur_subtitle_ffmpeg(input_path, output_path):
    box, W, H = detect_subtitle_box(input_path)
    if not box:
        print("⚠️ Không tìm thấy subtitle tiếng Trung.")
        Path(output_path).write_bytes(Path(input_path).read_bytes())
        return

    x, y, bw, bh = map(int, box)
    # tính theo tỉ lệ
    crop_w = bw
    crop_h = bh
    crop_x = x
    crop_y = y

    filter_complex = f"""
    [0:v]split=2[top][bottom];
    [bottom]crop=w={crop_w}:h={crop_h}:x={crop_x}:y={crop_y},boxblur=12:12[blurred];
    [top][blurred]overlay=x={crop_x}:y={crop_y}[base]
    """

    cmd = [
        "ffmpeg","-y","-i",str(input_path),
        "-filter_complex",filter_complex,
        "-map","[base]","-map","0:a?","-c:a","copy",
        "-c:v","libx264","-crf","18","-preset","fast",
        str(output_path)
    ]
    subprocess.run(cmd,check=True)

# === RUN ===
blur_subtitle_ffmpeg("input.mp4","output.mp4")