# 本文件负责本地或远程图片加载、格式转换、裁剪和 JPEG 输出。
from __future__ import annotations

import io
import ipaddress
import socket
import time
from pathlib import Path

import httpx
from PIL import Image, ImageOps

from .app_config import cfg

MAX_REMOTE_BYTES = 8 * 1024 * 1024
MAX_REMOTE_PIXELS = 16_000_000


def _public_ip(host: str) -> str | None:
    for family, _, _, _, address in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM):
        if family not in (socket.AF_INET, socket.AF_INET6):
            continue
        ip = ipaddress.ip_address(address[0])
        if ip.is_global and not ip.is_multicast and not ip.is_reserved:
            return str(ip)
    return None


def _read_remote(response: httpx.Response, deadline: float) -> Image.Image | None:
    if response.status_code != 200 or response.headers.get("content-encoding", "identity").lower() != "identity":
        return None
    if int(response.headers.get("content-length", "0")) > MAX_REMOTE_BYTES:
        return None
    data = io.BytesIO()
    for chunk in response.iter_raw():
        if time.monotonic() > deadline or data.tell() + len(chunk) > MAX_REMOTE_BYTES:
            return None
        data.write(chunk)
    data.seek(0)
    with Image.open(data, formats=("JPEG", "PNG", "WEBP")) as image:
        if image.width * image.height > MAX_REMOTE_PIXELS or getattr(image, "is_animated", False):
            return None
        return image.convert("RGBA")


def load_url_image(url: str, timeout: float = 5.0) -> Image.Image | None:
    """只连接白名单域名解析出的公网 IP，TLS 仍核对原域名。"""
    allowed = cfg("remote_images", "allowed_hosts", [])
    if cfg("remote_images", "enabled") is not True or not isinstance(allowed, list):
        return None
    try:
        target = httpx.URL(url)
        host = target.raw_host.decode("ascii")
        if (not host or target.scheme != "https" or target.port not in (None, 443) or target.userinfo
                or host not in {entry.strip().lower() for entry in allowed if isinstance(entry, str)}):
            return None
        deadline = time.monotonic() + timeout
        ip = _public_ip(host)
        if not ip or time.monotonic() >= deadline:
            return None
        # 避免请求阶段再次解析域名，也不使用环境代理或自动跳转。
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=timeout) as client:
            with client.stream("GET", target.copy_with(host=ip),
                               headers={"Host": host, "Accept-Encoding": "identity"},
                               extensions={"sni_hostname": host}) as response:
                return _read_remote(response, deadline)
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None


def load_local_image(path: Path) -> Image.Image | None:
    """📁 从本地路径打开图片。"""
    try:
        if path.exists() and path.is_file():
            return Image.open(path)
    except Exception:
        return None
    return None


def ensure_rgba(image: Image.Image) -> Image.Image:
    """🧊 确保图片带透明通道。"""
    return image.convert("RGBA")


def ensure_rgb(image: Image.Image) -> Image.Image:
    """🎨 确保图片是普通 RGB 模式。"""
    if image.mode == "RGB":
        return image
    return image.convert("RGB")


def resize_and_crop(image: Image.Image, width: int, height: int) -> Image.Image:
    """✂️ 按目标比例居中裁剪图片。"""
    # 只对目标比例的区域采样，避免极窄或极宽的图片产生巨大中间画布。
    return ImageOps.fit(ensure_rgb(image), (width, height), method=Image.Resampling.LANCZOS)


def image_to_jpeg_bytes(image: Image.Image, quality: int = 85) -> bytes:
    """📦 把图片编码成 JPEG bytes。"""
    buffer = io.BytesIO()
    ensure_rgb(image).save(buffer, format="JPEG", quality=quality)
    return buffer.getvalue()
