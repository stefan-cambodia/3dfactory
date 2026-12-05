"""Import, analyse et préparation des photos, sur des images fabriquées ici (aucune photo réelle)."""
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from processing.image_analysis import importer, prepare, quality  # noqa: E402


def scene(seed: int, size=(1200, 900)) -> np.ndarray:
    """Image nette, riche en contours dans toutes les directions : polygones et disques sur un fond dégradé."""
    rng = np.random.default_rng(seed)
    w, h = size
    img = np.tile(np.linspace(90, 150, w, dtype=np.float32), (h, 1))
    img = np.dstack([img, img * 0.95, img * 0.9]).astype(np.uint8)
    for _ in range(60):
        colour = tuple(int(c) for c in rng.integers(20, 235, 3))
        if rng.random() < 0.5:
            pts = (rng.integers(0, [w, h], (int(rng.integers(3, 7)), 2))).astype(np.int32)
            centre = pts.mean(axis=0)
            pts = ((pts - centre) * 0.25 + centre).astype(np.int32)
            cv2.fillPoly(img, [pts], colour, lineType=cv2.LINE_AA)
        else:
            centre = tuple(int(v) for v in rng.integers(0, [w, h]))
            cv2.circle(img, centre, int(rng.integers(15, 90)), colour, -1, lineType=cv2.LINE_AA)
    return img


def save(array: np.ndarray, path: Path, **kwargs) -> Path:
    Image.fromarray(array).save(path, **kwargs)
    return path


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def motion(img: np.ndarray, length: int) -> np.ndarray:
    kernel = np.zeros((length, length), np.float32)
    kernel[length // 2, :] = 1.0 / length
    return cv2.filter2D(img, -1, kernel)


# ------------------------------------------------------------------------------------------------------------ flou
def test_blur_estimate_follows_added_blur():
    grey = cv2.cvtColor(scene(1), cv2.COLOR_RGB2GRAY).astype(np.float32)
    sharp = quality.blur_px(grey)["worst"]
    assert sharp < 1.3
    for sigma in (2.0, 3.0):
        est = quality.blur_px(cv2.GaussianBlur(grey, (0, 0), sigma))["worst"]
        assert abs(est - np.hypot(sigma, sharp)) < 0.45        # les flous s'ajoutent en quadrature


def test_blur_estimate_sees_one_direction_motion():
    grey = cv2.cvtColor(scene(2), cv2.COLOR_RGB2GRAY).astype(np.float32)
    est = quality.blur_px(motion(grey, 13))
    assert est["worst"] >= quality.BLUR_REJECT_PX              # la direction du bougé
    assert est["overall"] < est["worst"]                        # les autres contours restent nets


def test_flat_image_has_no_estimate():
    assert quality.blur_px(np.full((600, 800), 128, np.float32))["worst"] is None


# ---------------------------------------------------------------------------------------------------------- import
def test_import_copies_once_and_leaves_sources_alone(tmp_path):
    src, obj = tmp_path / "Mes Photos", tmp_path / "data" / "objet"
    src.mkdir()
    for i in range(3):
        save(scene(i, (400, 300)), src / f"IMG_{i}.JPG", quality=90)
    (src / "zz_copie_IMG_0.jpg").write_bytes((src / "IMG_0.JPG").read_bytes())
    (src / "notes.txt").write_text("pas une photo")
    (src / "tour.mp4").write_bytes(b"\x00" * 10)
    (src / ".cache").write_text("fichier caché")
    before = {p.name: sha(p) for p in src.iterdir()}

    manifest = importer.import_photos([src], obj, {"jpg", "jpeg", "png"}, object_id="objet", log=lambda *_: None)
    assert [p["name"] for p in manifest["photos"]] == ["IMG_0.JPG", "IMG_1.JPG", "IMG_2.JPG"]
    assert manifest["last_import"]["duplicates"] == [{"file": "zz_copie_IMG_0.jpg", "same_as": "IMG_0.JPG"}]
    assert {i["file"]: i["reason"].split(" ")[0] for i in manifest["last_import"]["ignored"]} == \
        {"notes.txt": "format", "tour.mp4": "vidéo"}
    for p in manifest["photos"]:
        assert sha(obj / "original" / p["name"]) == p["sha256"] == before[p["name"]]
    assert {p.name: sha(p) for p in src.iterdir()} == before             # sources intactes
    assert not list((obj / "original").glob("*.part"))

    again = importer.import_photos([src], obj, {"jpg", "jpeg", "png"}, object_id="objet", log=lambda *_: None)
    assert again["last_import"]["added"] == [] and len(again["photos"]) == 3

    # Même nom à la casse près, autre contenu (le disque de données ne distingue pas la casse) : numéroté.
    other = tmp_path / "autre"
    other.mkdir()
    save(scene(9, (400, 300)), other / "img_0.jpg", quality=90)
    third = importer.import_photos([other], obj, {"jpg"}, object_id="objet", log=lambda *_: None)
    assert third["last_import"]["added"] == ["img_0_2.jpg"] and len(third["photos"]) == 4


def test_slugify():
    assert importer.slugify("Statue Naga — Angkor (été)") == "statue-naga-angkor-ete"
    assert importer.slugify("objet001") == "objet001"
    assert importer.slugify("///") == "objet"


# --------------------------------------------------------------------------------------------------------- analyse
def test_analysis_flags_blur_duplicates_and_broken_files(tmp_path):
    paths = [save(scene(i), tmp_path / f"vue_{i:02d}.jpg", quality=92) for i in range(8)]
    paths.append(save(motion(scene(20), 21), tmp_path / "bougee.jpg", quality=92))
    paths.append(save(scene(3), tmp_path / "vue_03_copie.jpg", quality=70))        # même image, réencodée
    broken = tmp_path / "tronquee.jpg"
    broken.write_bytes(paths[0].read_bytes()[:2000])
    paths.append(broken)

    report = quality.analyze_set(paths, min_count=5, recommended_count=20, log=lambda *_: None)
    by_name = {p["name"]: p for p in report["photos"]}
    assert report["count"] == 11 and report["usable"] == 9
    assert not by_name["bougee.jpg"]["use"] and "floue" in by_name["bougee.jpg"]["issues"][0]
    assert not by_name["tronquee.jpg"]["use"] and not by_name["tronquee.jpg"]["readable"]
    assert all(by_name[f"vue_{i:02d}.jpg"]["verdict"] == "ok" for i in range(8))
    assert [(n["a"], n["b"]) for n in report["near_duplicates"]] == [("vue_03.jpg", "vue_03_copie.jpg")]
    assert report["verdict"] == "avertissements" and report["single_camera"]
    assert "photo_key" not in report                              # posé par la commande, pas par l'analyse
    text = quality.format_report(report)
    assert "bougee.jpg" in text and "presque identiques" in text


def test_analysis_blocks_too_few_photos(tmp_path):
    paths = [save(scene(i, (800, 600)), tmp_path / f"v{i}.jpg") for i in range(3)]
    report = quality.analyze_set(paths, min_count=5, recommended_count=20, log=lambda *_: None)
    assert report["verdict"] == "bloquant" and report["messages"][0]["level"] == "bloquant"


def test_analysis_sees_mixed_framing_and_exposure(tmp_path):
    paths = [save(scene(i), tmp_path / f"v{i}.jpg") for i in range(5)]
    paths.append(save(np.rot90(scene(7)).copy(), tmp_path / "portrait.jpg"))
    burnt = scene(8).astype(np.int32) * 3
    paths.append(save(np.clip(burnt, 0, 255).astype(np.uint8), tmp_path / "brulee.jpg"))
    report = quality.analyze_set(paths, log=lambda *_: None)
    assert not report["single_camera"]                             # deux tailles : pas de caméra unique
    assert any("portrait et paysage" in m["text"] for m in report["messages"])
    by_name = {p["name"]: p for p in report["photos"]}
    assert by_name["brulee.jpg"]["use"] and "brûlée" in by_name["brulee.jpg"]["issues"][0]


def test_gps_is_flagged_not_copied(tmp_path):
    exif = Image.Exif()
    exif[0x010F], exif[0x0110] = "Marque", "Modele X"
    exif.get_ifd(0x8825)[2] = (11.0, 33.0, 0.0)                    # latitude
    exif.get_ifd(0x8769)[0x920A] = 4.2
    path = save(scene(4, (800, 600)), tmp_path / "gps.jpg", exif=exif.tobytes())
    entry, _ = quality.analyze_photo(path)
    assert entry["has_gps"] is True and entry["model"] == "Modele X" and entry["focal_mm"] == 4.2
    assert "11.0" not in json.dumps(entry) and "33.0" not in json.dumps(entry)


# ----------------------------------------------------------------------------------------------------- préparation
def _entry(path: Path) -> dict:
    return {"name": path.name, "sha256": sha(path)}


def test_prepare_rotates_resizes_and_keeps_only_focal_exif(tmp_path):
    original, work = tmp_path / "original", tmp_path / "work"
    original.mkdir()
    exif = Image.Exif()
    exif[0x010F], exif[0x0110], exif[0x0112] = "Marque", "Modele X", 6      # 6 : à tourner de 90° pour l'afficher
    exif.get_ifd(0x8769)[0x920A] = 4.2
    exif.get_ifd(0x8769)[0xA405] = 26
    exif.get_ifd(0x8769)[0x9003] = "2026:12:04 10:00:00"
    exif.get_ifd(0x8825)[2] = (11.0, 33.0, 0.0)
    big = cv2.resize(scene(5), (2000, 1500), interpolation=cv2.INTER_CUBIC)
    from PIL import ImageCms
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    a = save(big, original / "IMG_1.JPG", quality=92, exif=exif.tobytes(), comment=b"note personnelle",
             icc_profile=srgb)
    with Image.open(a) as im:
        assert im.info.get("comment") == b"note personnelle" and im.info.get("icc_profile")
    b = save(scene(6, (640, 480)), original / "plan.png")
    photos = [_entry(a), _entry(b)]

    report = prepare.prepare(photos, original, work, max_side=1000, log=lambda *_: None)
    assert report["made"] == 2 and report["fingerprint"] == prepare.planned_fingerprint(photos, max_side=1000)
    with Image.open(work / "images" / "IMG_1.jpg") as im:
        assert im.size == (750, 1000) and im.format == "JPEG"       # debout, réduite, proportions gardées
        out = im.getexif()
        assert out.get(0x0110) == "Modele X" and out.get(0x0112) in (None, 1)
        sub = out.get_ifd(0x8769)
        assert float(sub[0x920A]) == pytest.approx(4.2) and sub[0xA405] == 26 and 0x9003 not in sub
        assert not out.get_ifd(0x8825)                              # pas de position GPS
        assert "icc_profile" not in im.info and "comment" not in im.info
    with Image.open(work / "images" / "plan.jpg") as im:
        assert im.size == (640, 480) and im.format == "JPEG"
    first = {e["name"]: e for e in report["photos"]}
    assert first["IMG_1.JPG"]["rotated"] and first["IMG_1.JPG"]["resized"] and not first["plan.png"]["resized"]

    # Reprise : rien n'est refait.
    again = prepare.prepare(photos, original, work, max_side=1000, log=lambda *_: None)
    assert again["made"] == 0 and again["reused"] == 2 and again["fingerprint"] == report["fingerprint"]
    # Une photo retirée du lot : sa copie de travail disparaît, l'empreinte change, l'original reste.
    fewer = prepare.prepare(photos[:1], original, work, max_side=1000, log=lambda *_: None)
    assert fewer["removed_stale"] == ["plan.jpg"] and not (work / "images" / "plan.jpg").exists()
    assert fewer["fingerprint"] != report["fingerprint"] and b.exists()


def test_prepare_reads_heic_and_separates_same_stems(tmp_path):
    pillow_heif = pytest.importorskip("pillow_heif")
    pillow_heif.register_heif_opener()
    original, work = tmp_path / "original", tmp_path / "work"
    original.mkdir()
    a = original / "IMG_7.HEIC"
    Image.fromarray(scene(11, (640, 480))).save(a, format="HEIF", quality=90)
    b = save(scene(12, (640, 480)), original / "IMG_7.jpg")
    report = prepare.prepare([_entry(a), _entry(b)], original, work, log=lambda *_: None)
    assert sorted(e["output"] for e in report["photos"]) == ["IMG_7.jpg", "IMG_7_2.jpg"]
    for e in report["photos"]:
        with Image.open(work / "images" / e["output"]) as im:
            assert im.format == "JPEG" and im.size == (640, 480)
    entry, h = quality.analyze_photo(a)
    assert entry["readable"] and h is not None


def test_gopro_lens_undistortion_follows_the_polynomial():
    """θ = 1,4 r (r : distance au centre / demi-diagonale) : un point vu à l'angle θ vient de r = θ / 1,4."""
    import math
    from processing.image_analysis.lens import Undistorter
    w, h = 800, 600
    und = Undistorter({"coefficients": [0, 1.4]}, w, h)
    norm = math.hypot(w, h) / 2
    assert abs(und.focal - norm / 1.4) < 1e-6
    # pixel de sortie à 300 px à droite du centre
    x, y = int(w / 2 + 300 - 0.5), int(h / 2 - 0.5)
    theta = math.atan((x - w / 2 + 0.5) / und.focal)
    expected = w / 2 - 0.5 + theta / 1.4 * norm
    assert abs(und.map_x[y, x] - expected) < 0.05 and abs(und.map_y[y, x] - (h / 2 - 0.5)) < 1
    assert abs(und.map_x[h // 2, w // 2] - (w // 2)) < 1                     # le centre ne bouge pas
