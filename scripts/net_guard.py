#!/usr/bin/env python3
"""net_guard.py — 出口请求安全边界：协议/域名/IP/重定向都先校验再过。

三类入口（均为 contextmanager，配合 `with fetch_checked(req) as r:` 使用）：
  fetch_checked()          B 站 API / 上传端点：只允许 https + B站域名白名单 + 解析后公网 IP
  fetch_checked_local()    Ollama 等本机端点：只允许 http(s) + 127.0.0.1/localhost/::1
  fetch_checked_provider() 第三方模型 provider：http(s)，解析后必须为公网地址（挡内网/云元数据）
三者都禁止跟随重定向、禁止 URL 里携带凭据。
"""
import ipaddress
import socket
import urllib.request
from contextlib import contextmanager
from urllib.parse import urlparse

ALLOWED_DOMAINS = ("bilibili.com", "bilivideo.com", "hdslb.com")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _is_public(ip):
    return (ip.is_global and not ip.is_private and not ip.is_loopback
            and not ip.is_link_local and not ip.is_multicast and not ip.is_reserved)


def safe_url(url):
    u = urlparse(url)
    if u.scheme != "https":
        raise ValueError("只允许 https")
    if u.username or u.password or u.port not in (None, 443):
        raise ValueError("URL 不允许携带凭据或非 443 端口")
    host = (u.hostname or "").lower()
    if not any(host == d or host.endswith("." + d) for d in ALLOWED_DOMAINS):
        raise ValueError("目标域名不在白名单: %s" % host)
    for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM):
        if not _is_public(ipaddress.ip_address(info[4][0])):
            raise ValueError("目标解析到非公网 IP，已拒绝")
    return url


def safe_local_url(url):
    u = urlparse(url)
    if u.scheme not in ("http", "https"):
        raise ValueError("只允许 http/https")
    host = (u.hostname or "").lower()
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("只允许本机地址")
    for info in socket.getaddrinfo(host, u.port or 80, type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(info[4][0]).is_loopback:
            raise ValueError("本机地址解析结果不是环回地址")
    return url


def safe_provider_url(url):
    u = urlparse(url)
    if u.scheme not in ("http", "https"):
        raise ValueError("只允许 http/https")
    if u.username or u.password:
        raise ValueError("URL 不允许携带凭据")
    host = (u.hostname or "").lower()
    if not host:
        raise ValueError("缺少主机名")
    port = u.port or (443 if u.scheme == "https" else 80)
    for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
        if not _is_public(ipaddress.ip_address(info[4][0])):
            raise ValueError("目标解析到非公网 IP，已拒绝")
    return url


def _new_req(url, req):
    return urllib.request.Request(url, data=req.data,
                                  headers=dict(req.header_items()), method=req.method)


@contextmanager
def fetch_checked(req, timeout=25):
    url = safe_url(req.full_url)
    nreq = _new_req(url, req)
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(nreq, timeout=timeout) as r:
        yield r


@contextmanager
def fetch_checked_local(req, timeout=60):
    url = safe_local_url(req.full_url)
    nreq = _new_req(url, req)
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(nreq, timeout=timeout) as r:
        yield r


@contextmanager
def fetch_checked_provider(req, timeout=90):
    url = safe_provider_url(req.full_url)
    nreq = _new_req(url, req)
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(nreq, timeout=timeout) as r:
        yield r
