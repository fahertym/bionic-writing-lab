"""Validation and rendering helpers for optional bylines and artwork."""

from __future__ import annotations

import re
import shutil
import json
from pathlib import Path
from urllib.parse import urlsplit


AUTHOR_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
IMAGE_PATH = re.compile(r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.(?:avif|gif|jpe?g|png|webp)", re.IGNORECASE)


def text_value(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_author_registry(registry: object, label: str) -> list[str]:
    if not isinstance(registry, dict):
        return [f"{label}: authors must be an object keyed by author ID"]
    errors = []
    for author_id, profile in registry.items():
        if not AUTHOR_ID.fullmatch(author_id):
            errors.append(f"{label}: invalid author ID '{author_id}'")
        if not isinstance(profile, dict) or not text_value(profile.get("name")):
            errors.append(f"{label}: author '{author_id}' needs a display name")
        elif "bio" in profile and not text_value(profile["bio"]):
            errors.append(f"{label}: author '{author_id}' bio must be nonempty text")
    return errors


def validate_byline(work: dict, registry: object, label: str) -> list[str]:
    errors = []
    if not text_value(work.get("author")):
        errors.append(f"{label}: author must be a nonempty portable byline")
    if "author_ids" not in work:
        return errors
    ids = work["author_ids"]
    if not isinstance(ids, list) or not ids or not all(isinstance(item, str) for item in ids):
        return errors + [f"{label}: author_ids must be a nonempty list of author IDs"]
    if len(ids) != len(set(ids)):
        errors.append(f"{label}: author_ids must not repeat an author")
    if isinstance(registry, dict):
        errors.extend(f"{label}: unknown author ID '{item}'" for item in ids if item not in registry)
    return errors


def resolve_byline(work: dict, registry: dict) -> list[dict]:
    ids = work.get("author_ids")
    if not ids:
        legacy_name = work["author"]
        matches = [key for key, profile in registry.items() if profile["name"] == legacy_name]
        if len(matches) != 1:
            return [{"name": legacy_name}]
        ids = matches
    return [{"id": key, "name": registry[key]["name"], "route": f"/authors/{key}/"} for key in ids]


def resolve_artwork_file(root: Path, reference: str) -> Path:
    if not isinstance(reference, str) or not IMAGE_PATH.fullmatch(reference):
        raise ValueError("image must be a relative raster path")
    path = (root / reference).resolve()
    if root.is_symlink() or path != root.resolve() / reference or not path.is_file():
        raise ValueError("image must exist in site/artwork without symlinks")
    return path


def validate_image(image: object, root: Path, label: str, *, social: bool = False) -> list[str]:
    if not isinstance(image, dict):
        return [f"{label}: must be an image object"]
    errors = []
    for field in ("width", "height"):
        if type(image.get(field)) is not int or image[field] <= 0:
            errors.append(f"{label}: {field} must be a positive integer")
    for field in ("alt", "caption", "credit"):
        if (field == "alt" or field in image) and not text_value(image.get(field)):
            errors.append(f"{label}: {field} must be nonempty text")
    try:
        source = resolve_artwork_file(root, image.get("src"))
        if social and source.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            errors.append(f"{label}: social images must be JPEG, PNG, or WebP")
    except ValueError as exc:
        errors.append(f"{label}.src: {exc}")

    allowed = {"src", "width", "height", "alt"}
    if not social:
        allowed.update({"caption", "credit", "variants", "crop", "focal_point"})
        if "crop" in image and image["crop"] not in ("portrait", "square", "landscape"):
            errors.append(f"{label}: crop must be portrait, square, or landscape")
        if "focal_point" in image:
            point = image["focal_point"]
            if "crop" not in image or not isinstance(point, list) or len(point) != 2 or not all(
                type(value) is int and 0 <= value <= 100 for value in point
            ):
                errors.append(f"{label}: focal_point requires a crop and two integer percentages from 0 to 100")
    errors.extend(f"{label}: unknown image field '{field}'" for field in sorted(image.keys() - allowed))
    variants = image.get("variants", [])
    if not isinstance(variants, list):
        return errors + [f"{label}: variants must be a list"]
    widths = {image["width"]} if type(image.get("width")) is int else set()
    for index, variant in enumerate(variants, 1):
        variant_label = f"{label}.variants[{index}]"
        if not isinstance(variant, dict) or variant.keys() != {"src", "width"}:
            errors.append(f"{variant_label}: variants require src and width")
            continue
        width = variant["width"]
        if type(width) is not int or width <= 0 or width in widths:
            errors.append(f"{variant_label}: width must be positive and distinct")
        else:
            widths.add(width)
        try:
            resolve_artwork_file(root, variant["src"])
        except ValueError as exc:
            errors.append(f"{variant_label}.src: {exc}")
    return errors


def read_artwork_license(root: Path, reference: str) -> dict | None:
    """Read the optional public license notice from the artwork rights record."""
    if not isinstance(reference, str) or not IMAGE_PATH.fullmatch(reference):
        return None
    path = root / f"{reference}.json"
    if not path.exists():
        return None
    if root.is_symlink() or path.resolve() != root.resolve() / f"{reference}.json":
        raise ValueError("artwork rights records must stay within provenance/artwork/")
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("could not read the artwork rights record") from exc
    if not isinstance(record, dict):
        raise ValueError("artwork rights record must be an object")
    license_info = record.get("public_license")
    if license_info is None:
        return None
    if not isinstance(license_info, dict) or not text_value(license_info.get("label")):
        raise ValueError("public_license requires a label")
    url = license_info.get("url")
    if url is not None:
        if not text_value(url) or any(character.isspace() for character in url):
            raise ValueError("public license URL must be HTTPS")
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("public license URL must be HTTPS")
    return {"label": license_info["label"], "url": url}


def artwork_route(reference: str) -> str:
    return f"/assets/artwork/{reference}"


def copy_publication_artwork(work: dict, artwork_root: Path, output: Path) -> None:
    for field in ("artwork", "social_image"):
        image = work.get(field)
        if not image:
            continue
        for source in [image, *image.get("variants", [])]:
            reference = source["src"]
            destination = output / artwork_route(reference).lstrip("/")
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not destination.is_file():
                shutil.copyfile(resolve_artwork_file(artwork_root, reference), destination)
