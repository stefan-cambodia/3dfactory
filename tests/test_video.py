"""Entrée vidéo : choix des images nettes d'un tour filmé, sur de petites vidéos fabriquées ici avec ffmpeg."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import chantrea_3d  # noqa: E402
from processing import preflight  # noqa: E402
from processing.image_analysis import video  # noqa: E402
from test_image_analysis import motion, scene  # noqa: E402

pytestmark = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg absent")
FPS = 10


def make_video(folder: Path, name: str, frames: list[np.ndarray], *extra: str) -> Path:
    src = folder / (name + "_images")
    src.mkdir()
    for i, frame in enumerate(frames):
        Image.fromarray(frame).save(src / f"f_{i:03d}.png")
    out = folder / name
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(src / "f_%03d.png"),
                        "-pix_fmt", "yuv420p", "-q:v", "2", *extra, str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return out


def panning_frames(count: int = 30, blurred=lambda i: i % 2 == 1) -> list[np.ndarray]:
    """Caméra qui glisse le long d'une grande scène ; une image sur deux est bougée."""
    wide = scene(3, (2400, 480))
    frames = []
    for i in range(count):
        x = i * 55
        frame = wide[:, x:x + 640].copy()
        frames.append(motion(frame, 17) if blurred(i) else frame)
    return frames


def test_probe_and_sharpest_frame_of_each_window(tmp_path):
    path = make_video(tmp_path, "tour.mp4", panning_frames())
    info = video.probe(path)
    assert (info["width"], info["height"]) == (640, 480) and info["fps"] == FPS and not info["hdr"]
    assert abs(info["duration_s"] - 3.0) < 0.2

    scores = video.score_frames(path, info, sample_fps=FPS)
    assert len(scores) == 30
    sharp = np.mean([s["sharpness"] for s in scores[0::2]])
    blurry = np.mean([s["sharpness"] for s in scores[1::2]])
    assert sharp > 3 * blurry                                    # la note sépare bien nettes et bougées

    chosen = video.choose_frames(scores, 5)
    assert len(chosen) == 5 and all(c["index"] % 2 == 0 for c in chosen)     # jamais une image bougée
    assert [c["index"] // 6 for c in chosen] == [0, 1, 2, 3, 4]              # une par tranche de temps

    frames = video.extract_frames(path, info, chosen, tmp_path / "out", sample_fps=FPS)
    assert [f["name"] for f in frames] == sorted(f["name"] for f in frames)  # noms dans l'ordre du temps
    for f, c in zip(frames, chosen):
        with Image.open(tmp_path / "out" / f["name"]) as im:
            assert im.size == (640, 480) and im.format == "JPEG"
            grey = np.asarray(im.convert("L"), dtype=np.float32)
        # C'est bien l'image notée qui a été écrite : même netteté à la compression près, loin d'une image bougée.
        assert video.sharpness(grey) > 0.6 * c["sharpness"] > blurry


def test_still_camera_keeps_one_frame(tmp_path):
    path = make_video(tmp_path, "fixe.mp4", [scene(5, (640, 480))] * 20)
    info = video.probe(path)
    chosen = video.choose_frames(video.score_frames(path, info, sample_fps=FPS), 5)
    assert len(chosen) == 1


def test_rotated_phone_video_comes_out_upright(tmp_path):
    flat = make_video(tmp_path, "paysage.mp4", panning_frames(10, blurred=lambda i: False))
    turned = tmp_path / "portrait.mp4"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-display_rotation:v:0", "90", "-i", str(flat), "-c", "copy",
                        str(turned)], capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("cette version de ffmpeg n'écrit pas la rotation : " + r.stderr[:80])
    info = video.probe(turned)
    assert abs(info["rotation"]) == 90 and (info["width"], info["height"]) == (480, 640)
    report = video.frames_from_video(turned, tmp_path / "out", count=2, sample_fps=FPS, log=lambda *_: None)
    with Image.open(tmp_path / "out" / report["frames"][0]["name"]) as im:
        assert im.size == (480, 640)


def test_unreadable_video_is_refused(tmp_path):
    bad = tmp_path / "vide.mp4"
    bad.write_bytes(b"\x00" * 64)
    with pytest.raises(ValueError):
        video.probe(bad)


def test_import_from_video_through_the_command(tmp_path, monkeypatch, capsys):
    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setenv("CHANTREA_DATA_ROOT", str(root))
    real = chantrea_3d.settings.load

    def load():
        cfg = real()
        cfg["resources"]["min_free_data_disk_gb"] = 0
        return cfg

    monkeypatch.setattr(chantrea_3d.settings, "load", load)
    monkeypatch.setattr(preflight, "power", lambda: {"on_ac": True, "battery_percent": 100})
    path = make_video(tmp_path, "Tour Lampe.mp4", panning_frames())
    before = path.read_bytes()

    assert chantrea_3d.main(["import", str(path), "--frames", "5", "--sample-fps", str(FPS)]) == 0
    obj = root / "input/objects/tour-lampe"
    manifest = json.loads((obj / "import.json").read_text())
    assert len(manifest["photos"]) == 5 == len(list((obj / "original").iterdir()))
    assert all(p["origin"]["video"] == "Tour Lampe.mp4" and "source" not in p for p in manifest["photos"])
    assert manifest["videos"][0]["kept"] == 5 and manifest["videos"][0]["examined"] == 30
    assert not (root / "cache/video_frames/tour-lampe").exists()         # dossier d'attente retiré
    assert path.read_bytes() == before                                    # vidéo d'origine intacte

    # Relancé : les mêmes images sont reconnues, rien n'est ajouté.
    assert chantrea_3d.main(["import", str(path), "--frames", "5", "--sample-fps", str(FPS)]) == 0
    assert len(json.loads((obj / "import.json").read_text())["photos"]) == 5
    assert chantrea_3d.main(["analyze", "tour-lampe"]) == 0              # 5 images : avertissement, pas blocage

    # Batterie basse sans secteur : pas d'extraction vers le disque de données.
    monkeypatch.setattr(preflight, "power", lambda: {"on_ac": False, "battery_percent": 12})
    capsys.readouterr()
    assert chantrea_3d.main(["import", str(path), "--id", "autre"]) == 2
    assert "batterie à 12 %" in capsys.readouterr().out and not (root / "input/objects/autre").exists()


def test_hdr_video_is_detected_and_converted(tmp_path):
    """La chaîne HDR vers SDR s'exécute ; la justesse des couleurs n'est pas vérifiée ici."""
    path = tmp_path / "hdr.mp4"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=10:duration=1",
                        "-c:v", "libx265", "-x265-params",
                        "log-level=error:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc",
                        "-pix_fmt", "yuv420p10le", str(path)], capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("pas d'encodeur HEVC 10 bits dans ce ffmpeg")
    info = video.probe(path)
    assert info["hdr"] and info["color_transfer"] == "smpte2084"
    report = video.frames_from_video(path, tmp_path / "out", count=2, sample_fps=FPS, log=lambda *_: None)
    assert len(report["frames"]) == 2
    with Image.open(tmp_path / "out" / report["frames"][0]["name"]) as im:
        assert im.size == (320, 240) and np.asarray(im).std() > 20          # une vraie image, pas un aplat


def test_crop_bottom_and_lens_correction_on_extracted_frames(tmp_path):
    from processing.image_analysis import lens as lens_mod
    path = make_video(tmp_path, "poitrine.mp4", panning_frames(12, blurred=lambda i: False))
    info = video.probe(path)
    chosen = video.choose_frames(video.score_frames(path, info, sample_fps=FPS), 3)
    und = lens_mod.Undistorter({"coefficients": [0, 1.4]}, 640, 480)
    frames = video.extract_frames(path, info, chosen, tmp_path / "out", sample_fps=FPS, undistort=und, crop_bottom=0.4)
    with Image.open(tmp_path / "out" / frames[0]["name"]) as im:
        assert im.size == (640, 288)                                  # 40 % du bas retirés


def test_grab_frame_without_gopro_lens_is_kept_as_is(tmp_path):
    path = make_video(tmp_path, "tel.mp4", panning_frames(12, blurred=lambda i: False))
    r = video.grab_frame(path, 0.5, tmp_path / "img")
    assert r["undistorted"] is None and "pas de polynôme" in r["note"]
    with Image.open(r["path"]) as im:
        assert im.size == (640, 480)
    with pytest.raises(ValueError):
        video.grab_frame(path, 99, tmp_path / "img")
